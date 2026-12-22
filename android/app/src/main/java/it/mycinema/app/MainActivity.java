package it.mycinema.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Handler;
import android.os.Looper;
import android.app.PictureInPictureParams;
import android.app.RemoteAction;
import android.content.BroadcastReceiver;
import android.content.IntentFilter;
import android.graphics.drawable.Icon;
import java.util.ArrayList;
import java.util.List;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.InputType;
import android.util.Rational;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URL;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import androidx.webkit.ScriptHandler;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * MyCinema per Android: apre la web app del PC (indirizzo scelto al primo avvio) e le dà accesso, tramite
 * l'oggetto JavaScript «MyCinemaAndroid», a ciò che una pagina web non può fare: luminosità e volume del telefono,
 * schermo sempre acceso, schermo intero in orizzontale e riquadro PiP (anche automatico premendo Home).
 */
public class MainActivity extends Activity {
    private static final String PREF = "mycinema";
    private static final String CHIAVE_INDIRIZZO = "indirizzo";
    private static final int PORTA_PREDEFINITA = 47672;

    private WebView web;
    private static final String CANALE_WEB = "MyCinemaCanaleAndroid";
    private ScriptHandler scriptPonte;
    private FrameLayout contenitore;
    private View vistaSchermoIntero;
    private WebChromeClient.CustomViewCallback richiamoSchermoIntero;
    private SharedPreferences prefs;
    private volatile boolean videoInCorso = false;
    private boolean playerAttivo = false;
    private boolean playerAttivoEsplicito = false;
    private boolean attivitaVisibile = false;
    private MediaSession sessioneMedia;
    private String identitaMedia;
    // What the page says about the current title; UI thread only. Older PCs never send it.
    private String mediaTitolo, mediaSottotitolo, mediaCopertinaUrl;
    private boolean mediaProssimo = false;
    private Bitmap mediaCopertina;
    private long mediaPosizione = 0, mediaDurata = 0, mediaQuando = 0;
    private float mediaVelocita = 0f;
    private String metadatiInviati;
    private final ExecutorService scaricaCopertine = Executors.newSingleThreadExecutor();
    private static final int LIMITE_MESSAGGIO = 256, LIMITE_MESSAGGIO_MEDIA = 2048;
    private static final int LIMITE_COPERTINA = 4 * 1024 * 1024, LATO_COPERTINA = 512;
    private static final String AZIONE_MEDIA = "it.mycinema.app.COMANDO_MEDIA";
    private static final String SCHEMA_MEDIA = "mycinema-media";
    private static final String CANALE_MEDIA = "mycinema_media_pip";
    private static final int NOTIFICA_MEDIA = 47673;
    private boolean schermoInteroAttivo = false;
    private volatile boolean rotazioneLibera = false;
    private boolean erroreMostrato = false;
    private volatile boolean inRiproduzione = false;
    private volatile String modoPip = "normale";   // normale | sigla:<sigla|riassunto> | prossimo
    private static final String AZIONE_PIP = "it.mycinema.app.COMANDO_PIP";
    // pulsanti del riquadro PiP: indietro 10 s, pausa/riprendi, avanti 10 s
    private final BroadcastReceiver comandiPip = new BroadcastReceiver() {
        @Override
        public void onReceive(Context c, Intent i) {
            if (!attivitaVisibile || !isInPictureInPictureMode() || web == null) return;
            String cmd = i.getStringExtra("cmd");
            if (!"indietro".equals(cmd) && !"avanti".equals(cmd) && !"pausa".equals(cmd)
                    && !"sigla".equals(cmd) && !"prossimo".equals(cmd)) return;
            web.evaluateJavascript("window.mycinemaComando&&window.mycinemaComando('" + cmd + "')", null);
        }
    };

    // Notification actions are independent from PiP and tied to the current native session.
    private final BroadcastReceiver comandiMedia = new BroadcastReceiver() {
        @Override
        public void onReceive(Context c, Intent i) {
            if (!AZIONE_MEDIA.equals(i.getAction()) || i.getData() == null) return;
            String cmd = NotificaMedia.comando(identitaMedia, i.getData().getSchemeSpecificPart(), i.getStringExtra("cmd"), mediaProssimo);
            if (cmd != null) comandoMedia(sessioneMedia, cmd);
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREF, MODE_PRIVATE);
        contenitore = new FrameLayout(this);
        contenitore.setBackgroundColor(Color.BLACK);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#07070b"));
        contenitore.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(contenitore);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        s.setUserAgentString(s.getUserAgentString() + " MyCinemaAndroid/" + versione());
        // niente zoom col pizzico (app e player): l'interfaccia è già fatta per lo schermo del telefono
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);

        IntentFilter filtro = new IntentFilter(AZIONE_PIP);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(comandiPip, filtro, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(comandiPip, filtro);
        IntentFilter filtroMedia = new IntentFilter(AZIONE_MEDIA);
        filtroMedia.addDataScheme(SCHEMA_MEDIA);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(comandiMedia, filtroMedia, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(comandiMedia, filtroMedia);
        web.setWebViewClient(new Navigazione());
        web.setWebChromeClient(new Cromo());

        String indirizzo = prefs.getString(CHIAVE_INDIRIZZO, null);
        configuraPonte(indirizzo);
        // All'avvio si manda subito il segnale di risveglio (Wake on LAN) al PC: se dorme si accende mentre l'app
        // carica (la pagina «Il PC non risponde» riprova da sola); se è già acceso il segnale non fa niente.
        if (savedInstanceState == null) svegliaPc(true);
        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else if (indirizzo == null) {
            chiediIndirizzo(false);
        } else {
            web.loadUrl(indirizzo);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        web.saveState(outState);
    }

    // ------------------------------------------------------------------ indirizzo del PC
    private static String normalizza(String testo) {
        String t = testo == null ? "" : testo.trim();
        if (t.isEmpty()) return null;
        if (!t.startsWith("http://") && !t.startsWith("https://")) t = "http://" + t;
        Uri u = Uri.parse(t);
        if (u.getHost() == null || u.getHost().isEmpty()) return null;
        // indirizzo di casa senza porta: quella di MyCinema per il telefono
        if ("http".equals(u.getScheme()) && u.getPort() == -1) {
            t = "http://" + u.getHost() + ":" + PORTA_PREDEFINITA + (u.getPath() == null ? "" : u.getPath());
        }
        while (t.endsWith("/")) t = t.substring(0, t.length() - 1);
        return t + "/";
    }

    private String origine(String url) {
        Uri u = Uri.parse(url);
        return u.getScheme() + "://" + u.getHost() + (u.getPort() == -1 ? "" : ":" + u.getPort());
    }

    private String testo(int risorsa) {
        String scelta = prefs.getString("lingua_interfaccia", "");
        if (!"it".equals(scelta) && !"en".equals(scelta)) return getString(risorsa);
        android.content.res.Configuration config = new android.content.res.Configuration(getResources().getConfiguration());
        config.setLocale(java.util.Locale.forLanguageTag(scelta));
        return createConfigurationContext(config).getString(risorsa);
    }

    private void chiediIndirizzo(boolean annullabile) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad / 2, pad, 0);
        TextView spiega = new TextView(this);
        spiega.setText(testo(R.string.address_help));
        box.addView(spiega);
        EditText campo = new EditText(this);
        campo.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        campo.setSingleLine(true);
        campo.setHint("http://192.168.1.10:47672");
        String attuale = prefs.getString(CHIAVE_INDIRIZZO, null);
        if (attuale != null) campo.setText(attuale);
        box.addView(campo);
        AlertDialog.Builder b = new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle(testo(R.string.address_title))
                .setView(box)
                .setCancelable(annullabile)
                .setPositiveButton(testo(R.string.connect), (d, w) -> {
                    String url = normalizza(campo.getText().toString());
                    if (url == null) { chiediIndirizzo(annullabile); return; }
                    prefs.edit().putString(CHIAVE_INDIRIZZO, url).apply();
                    erroreMostrato = false;
                    configuraPonte(url);
                    web.clearHistory();
                    web.loadUrl(url);
                });
        if (annullabile) b.setNegativeButton(testo(R.string.cancel), null);
        b.show();
    }

    private void mostraErrore() {
        if (erroreMostrato || isFinishing()) return;
        erroreMostrato = true;
        AlertDialog.Builder b = new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle(testo(R.string.offline_title))
                .setMessage(testo(R.string.offline_help))
                .setCancelable(false)
                .setPositiveButton(testo(R.string.retry), (d, w) -> { erroreMostrato = false; web.reload(); })
                .setNegativeButton(testo(R.string.change_address), (d, w) -> { erroreMostrato = false; chiediIndirizzo(true); });
        if (prefs.getString("mac", null) != null) {
            b.setNeutralButton(testo(R.string.wake), (d, w) -> { erroreMostrato = false; svegliaPc(); });
        }
        b.show();
    }

    /** Wake on LAN: «pacchetto magico» (6×FF + 16 volte il MAC) in broadcast sulla rete di casa, porte 9 e 7. */
    private void svegliaPc() { svegliaPc(false); }

    /** silenzioso: all'avvio dell'app, senza avvisi né ricaricamenti (se il PC è già acceso non succede niente). */
    private void svegliaPc(boolean silenzioso) {
        final String mac = prefs.getString("mac", null);
        final String casa = prefs.getString(CHIAVE_INDIRIZZO, "");
        if (mac == null) return;
        if (!silenzioso) Toast.makeText(this, testo(R.string.waking), Toast.LENGTH_LONG).show();
        new Thread(() -> {
            try {
                byte[] m = new byte[6];
                String[] parti = mac.split(":");
                for (int i = 0; i < 6; i++) m[i] = (byte) Integer.parseInt(parti[i], 16);
                byte[] dati = new byte[6 + 16 * 6];
                for (int i = 0; i < 6; i++) dati[i] = (byte) 0xFF;
                for (int i = 6; i < dati.length; i += 6) System.arraycopy(m, 0, dati, i, 6);
                List<String> destinazioni = new ArrayList<>();
                destinazioni.add("255.255.255.255");
                String host = Uri.parse(casa).getHost();
                if (host != null && host.matches("\\d+\\.\\d+\\.\\d+\\.\\d+")) {
                    destinazioni.add(host.substring(0, host.lastIndexOf('.')) + ".255");
                }
                try (DatagramSocket s = new DatagramSocket()) {
                    s.setBroadcast(true);
                    for (int giro = 0; giro < 3; giro++) {
                        for (String d : destinazioni) {
                            InetAddress a = InetAddress.getByName(d);
                            s.send(new DatagramPacket(dati, dati.length, a, 9));
                            s.send(new DatagramPacket(dati, dati.length, a, 7));
                        }
                        Thread.sleep(300);
                    }
                }
            } catch (Exception e) { /* niente: si riprova comunque */ }
        }).start();
        if (!silenzioso) aspettaPc(casa);
    }

    private volatile int attesaPc = 0;

    /** Dopo il risveglio: prova il PC ogni 1,5 s (per al massimo 2 minuti) e ricarica appena risponde,
     *  invece di aspettare un tempo fisso. Un nuovo «Sveglia» annulla l'attesa precedente. */
    private void aspettaPc(String casa) {
        if (casa == null || casa.isEmpty()) return;
        final int mia = ++attesaPc;
        final String prova = origine(casa) + "/manifest.json";
        new Thread(() -> {
            long fine = System.currentTimeMillis() + 120000;
            while (mia == attesaPc && System.currentTimeMillis() < fine && !isFinishing()) {
                java.net.HttpURLConnection c = null;
                try {
                    c = (java.net.HttpURLConnection) new java.net.URL(prova).openConnection();
                    c.setConnectTimeout(1500);
                    c.setReadTimeout(1500);
                    c.setUseCaches(false);
                    if (c.getResponseCode() == 200) {
                        runOnUiThread(() -> { if (mia == attesaPc) { erroreMostrato = false; web.reload(); } });
                        return;
                    }
                } catch (Exception e) {
                    /* PC ancora addormentato: riprovo */
                } finally {
                    if (c != null) c.disconnect();
                }
                try { Thread.sleep(1500); } catch (InterruptedException e) { return; }
            }
            if (mia == attesaPc) runOnUiThread(() -> { if (!isFinishing()) web.reload(); });
        }).start();
    }

    private class Navigazione extends WebViewClient {
        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
            super.onPageStarted(view, url, favicon);
            playerAttivo = false;
            playerAttivoEsplicito = false;
            videoInCorso = false;
            inRiproduzione = false;
            chiudiSessioneMedia();
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri url = request.getUrl();
            String casa = prefs.getString(CHIAVE_INDIRIZZO, null);
            NavigazioneWeb.Destinazione scelta = NavigazioneWeb.decidi(casa, url.toString(), request.isForMainFrame());
            if (scelta == NavigazioneWeb.Destinazione.INTERNA) return false;
            if (scelta == NavigazioneWeb.Destinazione.BROWSER) {
                try { startActivity(new Intent(Intent.ACTION_VIEW, url)); } catch (Exception e) { /* niente */ }
            }
            return true;
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) mostraErrore();
        }
    }

    // Schermo intero chiesto dalla pagina (requestFullscreen): la vista del video copre tutto.
    private class Cromo extends WebChromeClient {
        // Niente icona grigia «play» prima del primo fotogramma: un'immagine nera di 1 pixel
        @Override
        public android.graphics.Bitmap getDefaultVideoPoster() {
            android.graphics.Bitmap b = android.graphics.Bitmap.createBitmap(1, 1, android.graphics.Bitmap.Config.ARGB_8888);
            b.eraseColor(Color.BLACK);
            return b;
        }

        @Override
        public void onShowCustomView(View view, CustomViewCallback callback) {
            if (vistaSchermoIntero != null) { callback.onCustomViewHidden(); return; }
            vistaSchermoIntero = view;
            richiamoSchermoIntero = callback;
            contenitore.addView(view, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            impostaSchermoIntero(true);
        }

        @Override
        public void onHideCustomView() {
            if (vistaSchermoIntero == null) return;
            contenitore.removeView(vistaSchermoIntero);
            vistaSchermoIntero = null;
            if (richiamoSchermoIntero != null) richiamoSchermoIntero.onCustomViewHidden();
            richiamoSchermoIntero = null;
            impostaSchermoIntero(false);
        }
    }

    // ------------------------------------------------------------------ funzioni del telefono
    private void impostaSchermoIntero(boolean si) {
        schermoInteroAttivo = si;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            getWindow().setDecorFitsSystemWindows(!si);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                if (si) {
                    c.hide(WindowInsets.Type.systemBars());
                    c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                } else {
                    c.show(WindowInsets.Type.systemBars());
                }
            }
        } else {
            int flag = si ? (View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE) : 0;
            getWindow().getDecorView().setSystemUiVisibility(flag);
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = si ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
                    : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT;
            getWindow().setAttributes(lp);
        }
        setRequestedOrientation(!si ? ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
                : rotazioneLibera ? ActivityInfo.SCREEN_ORIENTATION_FULL_USER
                : ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
    }

    private RemoteAction pulsantePip(int icona, String nome, String cmd, int codice) {
        Intent i = new Intent(AZIONE_PIP).setPackage(getPackageName()).putExtra("cmd", cmd);
        PendingIntent pi = PendingIntent.getBroadcast(this, codice, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new RemoteAction(Icon.createWithResource(this, icona), nome, nome, pi);
    }

    private PictureInPictureParams parametriPip() {
        List<RemoteAction> azioni = new ArrayList<>();
        String modo = modoPip;
        // durante sigla/riassunto il pulsante di sinistra salta; quando c'è il prossimo episodio, quello di destra
        if (modo.startsWith("sigla")) {
            azioni.add(pulsantePip(R.drawable.pip_salta, modo.endsWith("riassunto") ? testo(R.string.skip_recap) : testo(R.string.skip_intro), "sigla", 4));
        } else {
            azioni.add(pulsantePip(R.drawable.pip_indietro, testo(R.string.back_10), "indietro", 1));
        }
        azioni.add(inRiproduzione ? pulsantePip(R.drawable.pip_pausa, testo(R.string.pause), "pausa", 2)
                : pulsantePip(R.drawable.pip_play, testo(R.string.resume), "pausa", 2));
        if ("prossimo".equals(modo)) {
            azioni.add(pulsantePip(R.drawable.pip_prossimo, testo(R.string.next_episode), "prossimo", 5));
        } else {
            azioni.add(pulsantePip(R.drawable.pip_avanti, testo(R.string.next_10), "avanti", 3));
        }
        return new PictureInPictureParams.Builder().setAspectRatio(new Rational(16, 9)).setActions(azioni).build();
    }

    private void aggiornaPip() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && isInPictureInPictureMode()) {
            try { setPictureInPictureParams(parametriPip()); } catch (Exception e) { /* niente */ }
        }
    }

    // One session for the visible player, including PiP; no background playback service.
    private boolean mediaConsentiti() {
        return NotificaMedia.attiva(attivitaVisibile, playerAttivo, web != null, isFinishing() || isDestroyed());
    }

    private void comandoMedia(MediaSession sessione, String comando) {
        if (sessione == null || sessioneMedia != sessione || !mediaConsentiti()
                || NotificaMedia.comando(identitaMedia, identitaMedia, comando, mediaProssimo) == null) return;
        web.evaluateJavascript("window.mycinemaComando&&window.mycinemaComando('" + comando + "')", null);
    }

    private void spostaMedia(MediaSession sessione, long posizione) {
        String comando = NotificaMedia.vai(posizione, mediaDurata);
        if (comando == null || sessione == null || sessioneMedia != sessione || !mediaConsentiti()) return;
        web.evaluateJavascript("window.mycinemaComando&&window.mycinemaComando('" + comando + "')", null);
    }

    private void dimenticaMedia() {
        mediaTitolo = mediaSottotitolo = mediaCopertinaUrl = null;
        mediaCopertina = null;
        mediaProssimo = false;
        mediaPosizione = mediaDurata = mediaQuando = 0;
        mediaVelocita = 0f;
    }

    private void caricaCopertina(String url) {
        if (java.util.Objects.equals(url, mediaCopertinaUrl)) return;
        mediaCopertinaUrl = url;
        mediaCopertina = null;
        if (url == null) return;
        String cookie = CookieManager.getInstance().getCookie(url);
        try {
            scaricaCopertine.execute(() -> {
                Bitmap immagine = scaricaImmagine(url, cookie);
                if (immagine != null) runOnUiThread(() -> {
                    if (!url.equals(mediaCopertinaUrl)) return;   // another title in the meantime
                    mediaCopertina = immagine;
                    aggiornaSessioneMedia();
                });
            });
        } catch (java.util.concurrent.RejectedExecutionException errore) { /* activity closing */ }
    }

    private static Bitmap scaricaImmagine(String url, String cookie) {
        HttpURLConnection connessione = null;
        try {
            connessione = (HttpURLConnection) new URL(url).openConnection();
            connessione.setInstanceFollowRedirects(false);
            connessione.setConnectTimeout(8000);
            connessione.setReadTimeout(8000);
            if (cookie != null) connessione.setRequestProperty("Cookie", cookie);
            if (connessione.getResponseCode() != HttpURLConnection.HTTP_OK) return null;
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            try (InputStream flusso = connessione.getInputStream()) {
                byte[] blocco = new byte[16384];
                int letti;
                while ((letti = flusso.read(blocco)) != -1) {
                    if (buffer.size() + letti > LIMITE_COPERTINA) return null;
                    buffer.write(blocco, 0, letti);
                }
            }
            byte[] dati = buffer.toByteArray();
            BitmapFactory.Options opzioni = new BitmapFactory.Options();
            opzioni.inJustDecodeBounds = true;
            BitmapFactory.decodeByteArray(dati, 0, dati.length, opzioni);
            if (opzioni.outWidth <= 0 || opzioni.outHeight <= 0) return null;
            opzioni.inSampleSize = NotificaMedia.riduzione(opzioni.outWidth, opzioni.outHeight, LATO_COPERTINA);
            opzioni.inJustDecodeBounds = false;
            return BitmapFactory.decodeByteArray(dati, 0, dati.length, opzioni);
        } catch (IOException | RuntimeException errore) {
            return null;   // artwork is optional: controls keep working
        } finally {
            if (connessione != null) connessione.disconnect();
        }
    }

    private PendingIntent apriDaNotifica() {
        Intent i = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(this, 20, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private void aggiornaMetadati() {
        String titolo = mediaTitolo != null ? mediaTitolo : "MyCinema";
        String firma = titolo + "\n" + mediaSottotitolo + "\n" + mediaDurata + "\n" + System.identityHashCode(mediaCopertina);
        if (firma.equals(metadatiInviati)) return;
        MediaMetadata.Builder dati = new MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, titolo)
                .putString(MediaMetadata.METADATA_KEY_ARTIST, mediaSottotitolo != null ? mediaSottotitolo : "MyCinema");
        if (mediaDurata > 0) dati.putLong(MediaMetadata.METADATA_KEY_DURATION, mediaDurata);
        if (mediaCopertina != null) dati.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, mediaCopertina);
        sessioneMedia.setMetadata(dati.build());
        metadatiInviati = firma;
    }

    private PlaybackState statoMedia() {
        boolean tempo = mediaDurata > 0;
        long azioni = PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_FAST_FORWARD
                | PlaybackState.ACTION_REWIND | PlaybackState.ACTION_PLAY_PAUSE;
        if (tempo) azioni |= PlaybackState.ACTION_SEEK_TO;
        if (mediaProssimo) azioni |= PlaybackState.ACTION_SKIP_TO_NEXT;
        int stato = !inRiproduzione ? PlaybackState.STATE_PAUSED
                : tempo && mediaVelocita <= 0f ? PlaybackState.STATE_BUFFERING : PlaybackState.STATE_PLAYING;
        PlaybackState.Builder b = new PlaybackState.Builder().setActions(azioni)
                // Android 13+ draws the buttons from here and ignores rewind and fast forward: they need custom actions.
                .addCustomAction("indietro", testo(R.string.back_10), R.drawable.pip_indietro)
                .addCustomAction("avanti", testo(R.string.next_10), R.drawable.pip_avanti);
        if (tempo) b.setState(stato, mediaPosizione, stato == PlaybackState.STATE_PLAYING ? mediaVelocita : 0f, mediaQuando);
        else b.setState(stato, PlaybackState.PLAYBACK_POSITION_UNKNOWN, inRiproduzione ? 1f : 0f);
        return b.build();
    }

    private RemoteAction pulsanteMedia(int icona, String nome, String cmd, int codice) {
        Intent i = new Intent(AZIONE_MEDIA).setPackage(getPackageName())
                .setData(Uri.fromParts(SCHEMA_MEDIA, identitaMedia, null)).putExtra("cmd", cmd);
        PendingIntent pi = PendingIntent.getBroadcast(this, codice, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new RemoteAction(Icon.createWithResource(this, icona), nome, nome, pi);
    }

    private void aggiornaSessioneMedia() {
        if (!mediaConsentiti()) {
            chiudiSessioneMedia();
            return;
        }
        NotificationManager gestore = getSystemService(NotificationManager.class);
        if (gestore == null) return;
        try {
            if (sessioneMedia == null) {
                gestore.createNotificationChannel(new NotificationChannel(CANALE_MEDIA, "MyCinema", NotificationManager.IMPORTANCE_LOW));
                final MediaSession nuova = new MediaSession(this, "MyCinema");
                identitaMedia = java.util.UUID.randomUUID().toString();
                sessioneMedia = nuova;
                nuova.setCallback(new MediaSession.Callback() {
                    @Override public void onPlay() { comandoMedia(nuova, "play"); }
                    @Override public void onPause() { comandoMedia(nuova, "pause"); }
                    @Override public void onFastForward() { comandoMedia(nuova, "avanti"); }
                    @Override public void onRewind() { comandoMedia(nuova, "indietro"); }
                    @Override public void onSkipToNext() { comandoMedia(nuova, "prossimo"); }
                    @Override public void onCustomAction(String azione, Bundle extra) { comandoMedia(nuova, azione); }
                    @Override public void onSeekTo(long posizione) { spostaMedia(nuova, posizione); }
                }, new Handler(Looper.getMainLooper()));
                nuova.setSessionActivity(apriDaNotifica());
                metadatiInviati = null;
                nuova.setActive(true);
            }
            aggiornaMetadati();
            sessioneMedia.setPlaybackState(statoMedia());
            RemoteAction indietro = pulsanteMedia(R.drawable.pip_indietro, testo(R.string.back_10), "indietro", 11);
            RemoteAction pausa = pulsanteMedia(inRiproduzione ? R.drawable.pip_pausa : R.drawable.pip_play,
                    testo(inRiproduzione ? R.string.pause : R.string.resume), inRiproduzione ? "pause" : "play",
                    inRiproduzione ? 12 : 14);
            RemoteAction avanti = pulsanteMedia(R.drawable.pip_avanti, testo(R.string.next_10), "avanti", 13);
            Notification.Builder notifica = new Notification.Builder(this, CANALE_MEDIA)
                    .setSmallIcon(R.drawable.pip_play).setContentTitle(mediaTitolo != null ? mediaTitolo : "MyCinema")
                    .setContentText(mediaSottotitolo).setLargeIcon(mediaCopertina).setContentIntent(apriDaNotifica())
                    .setVisibility(Notification.VISIBILITY_PRIVATE).setOnlyAlertOnce(true)
                    .setOngoing(inRiproduzione)
                    .setStyle(new Notification.MediaStyle().setMediaSession(sessioneMedia.getSessionToken()).setShowActionsInCompactView(0, 1, 2));
            List<RemoteAction> azioni = new ArrayList<>(java.util.Arrays.asList(indietro, pausa, avanti));
            if (mediaProssimo) azioni.add(pulsanteMedia(R.drawable.pip_prossimo, testo(R.string.next_episode), "prossimo", 15));
            for (RemoteAction azione : azioni) {
                notifica.addAction(new Notification.Action.Builder(azione.getIcon(), azione.getTitle(), azione.getActionIntent()).build());
            }
            gestore.notify(NOTIFICA_MEDIA, notifica.build());
        } catch (RuntimeException errore) {
            chiudiSessioneMedia();
            android.util.Log.w("MyCinema", "Sessione media non disponibile", errore);
        }
    }

    private void chiudiSessioneMedia() {
        if (sessioneMedia == null) return;
        MediaSession precedente = sessioneMedia;
        sessioneMedia = null;
        identitaMedia = null;
        precedente.setActive(false);
        precedente.release();
        NotificationManager gestore = getSystemService(NotificationManager.class);
        if (gestore != null) gestore.cancel(NOTIFICA_MEDIA);
    }

    private boolean entraPip() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return false;
        try {
            return enterPictureInPictureMode(parametriPip());
        } catch (Exception e) {
            return false;
        }
    }

    private AudioManager audio() {
        return (AudioManager) getSystemService(Context.AUDIO_SERVICE);
    }

    private String versione() {
        try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception e) { return "?"; }
    }

    private void rimuoviPonte() {
        if (scriptPonte != null) {
            scriptPonte.remove();
            scriptPonte = null;
        }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.removeWebMessageListener(web, CANALE_WEB);
        }
    }

    private void configuraPonte(String indirizzo) {
        rimuoviPonte();
        String origine = NavigazioneWeb.origine(indirizzo);
        if (origine == null || !WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)
                || !WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) return;

        Ponte ponte = new Ponte();
        Set<String> origini = Collections.singleton(origine);
        try (InputStream asset = getAssets().open("ponte_web.js")) {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] blocco = new byte[4096];
            int letti;
            while ((letti = asset.read(blocco)) != -1) buffer.write(blocco, 0, letti);
            String facciata = new String(buffer.toByteArray(), StandardCharsets.UTF_8);
            String stato = ponte.stato().toString();
            WebViewCompat.addWebMessageListener(web, CANALE_WEB, origini,
                    (vista, messaggio, sorgente, principale, risposta) -> {
                String configurata = prefs.getString(CHIAVE_INDIRIZZO, null);
                if (vista != web || !principale || sorgente == null
                        || !origine.equals(NavigazioneWeb.origine(configurata))
                        || NavigazioneWeb.decidi(origine, sorgente.toString(), true)
                           != NavigazioneWeb.Destinazione.INTERNA
                        || messaggio.getType() != androidx.webkit.WebMessageCompat.TYPE_STRING) return;
                String testo = messaggio.getData();
                if (testo == null || testo.length() > (testo.startsWith("[\"mediaInfo\",") ? LIMITE_MESSAGGIO_MEDIA : LIMITE_MESSAGGIO)) return;
                try {
                    JSONArray comando = new JSONArray(testo);
                    if (comando.length() < 1 || comando.length() > 2 || !(comando.opt(0) instanceof String)) return;
                    if ("stato".equals(comando.optString(0)) && comando.length() == 1) {
                        risposta.postMessage(ponte.stato().toString());
                    } else {
                        ponte.esegui(comando.optString(0), comando.opt(1));
                    }
                } catch (JSONException errore) { /* messaggio non valido */ }
            });
            scriptPonte = WebViewCompat.addDocumentStartJavaScript(web,
                    "if (window === window.top) (" + facciata + ")(" + stato + ");", origini);
        } catch (IOException | JSONException | IllegalArgumentException errore) {
            rimuoviPonte();
            android.util.Log.w("MyCinema", "Ponte WebView non inizializzato", errore);
        }
    }

    /** Ciò che la pagina può chiedere al telefono. Solo regolazioni dello schermo e dell'audio: nessun dato. */
    private class Ponte {
        JSONObject stato() throws JSONException {
            return new JSONObject().put("versione", MainActivity.this.versione())
                    .put("luminosita", luminositaAttuale()).put("volume", volumeAttuale())
                    .put("wake", puoSvegliare()).put("pip", pipDisponibile());
        }

        void esegui(String nome, Object valore) {
            if (valore instanceof Boolean) {
                boolean si = (Boolean) valore;
                switch (nome) {
                    case "schermoAcceso": schermoAcceso(si); break;
                    case "schermoIntero": schermoIntero(si); break;
                    case "videoInCorso": videoInCorso(si); break;
                    case "playerAttivo": runOnUiThread(() -> { playerAttivoEsplicito = true; playerAttivo = si; if (!si) inRiproduzione = false; dimenticaMedia(); aggiornaSessioneMedia(); }); break;
                    case "rotazioneLibera": rotazioneLibera(si); break;
                    case "statoRiproduzione": statoRiproduzione(si); break;
                }
            } else if (valore instanceof Number) {
                float numero = ((Number) valore).floatValue();
                if (!Float.isFinite(numero)) return;
                if ("volume".equals(nome)) volume(numero);
                if ("luminosita".equals(nome)) luminosita(numero);
            } else if (valore instanceof String) {
                String testo = (String) valore;
                switch (nome) {
                    case "linguaInterfaccia": linguaInterfaccia(testo); break;
                    case "azioniPip": azioniPip(testo); break;
                    case "mediaInfo": mediaInfo(testo); break;
                    case "mediaTempo": mediaTempo(testo); break;
                    case "memorizzaSveglia": memorizzaSveglia(testo); break;
                }
            } else if (valore == null) {
                switch (nome) {
                    case "sveglia": sveglia(); break;
                    case "pip": pip(); break;
                    case "cambiaIndirizzo": cambiaIndirizzo(); break;
                }
            }
        }

        void mediaInfo(String testo) {
            try {
                JSONObject dati = new JSONObject(testo);
                String titolo = NotificaMedia.testo(dati.optString("t")), sotto = NotificaMedia.testo(dati.optString("s"));
                String copertina = NotificaMedia.copertina(NavigazioneWeb.origine(prefs.getString(CHIAVE_INDIRIZZO, null)), dati.optString("i"));
                boolean prossimo = dati.optBoolean("n");
                runOnUiThread(() -> {
                    if (!playerAttivo) return;
                    mediaTitolo = titolo;
                    mediaSottotitolo = sotto;
                    mediaProssimo = prossimo;
                    caricaCopertina(copertina);
                    aggiornaSessioneMedia();
                });
            } catch (JSONException errore) { /* messaggio non valido */ }
        }

        /** [position ms, duration ms, speed]; sent only on changes, the system advances the bar by itself. */
        void mediaTempo(String testo) {
            try {
                JSONArray dati = new JSONArray(testo);
                long posizione = dati.getLong(0), durata = dati.getLong(1);
                double velocita = dati.getDouble(2);
                if (posizione < 0 || durata <= 0 || !(velocita >= 0 && velocita <= 4)) return;
                runOnUiThread(() -> {
                    if (!playerAttivo) return;
                    mediaDurata = durata;
                    mediaPosizione = Math.min(posizione, durata);
                    mediaVelocita = (float) velocita;
                    mediaQuando = SystemClock.elapsedRealtime();
                    aggiornaSessioneMedia();
                });
            } catch (JSONException errore) { /* messaggio non valido */ }
        }

        void linguaInterfaccia(String codice) {
            if ("it".equals(codice) || "en".equals(codice)) {
                prefs.edit().putString("lingua_interfaccia", codice).apply();
            }
        }

        void luminosita(final float valore) {
            runOnUiThread(() -> {
                WindowManager.LayoutParams lp = getWindow().getAttributes();
                lp.screenBrightness = valore < 0 ? WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE
                        : Math.max(0.01f, Math.min(1f, valore));
                getWindow().setAttributes(lp);
            });
        }

        float luminositaAttuale() {
            float v = getWindow().getAttributes().screenBrightness;
            if (v >= 0) return v;
            try {
                return Math.max(0.01f, Math.min(1f, Settings.System.getInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS) / 255f));
            } catch (Exception e) {
                return 0.5f;
            }
        }

        void volume(float frazione) {
            AudioManager a = audio();
            int max = a.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
            int v = Math.round(Math.max(0f, Math.min(1f, frazione)) * max);
            a.setStreamVolume(AudioManager.STREAM_MUSIC, v, 0);
        }

        float volumeAttuale() {
            AudioManager a = audio();
            int max = a.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
            return max <= 0 ? 0f : a.getStreamVolume(AudioManager.STREAM_MUSIC) / (float) max;
        }

        void schermoAcceso(final boolean si) {
            runOnUiThread(() -> {
                if (si) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            });
        }

        void schermoIntero(final boolean si) {
            runOnUiThread(() -> impostaSchermoIntero(si));
        }

        void videoInCorso(boolean si) {
            videoInCorso = si;
            // Older servers only signal playing, not whether the player is still open.
            // Do not leave a stale normal-playback notification after their false signal.
            runOnUiThread(() -> {
                if (!playerAttivoEsplicito) {
                    playerAttivo = si;
                    if (!si) inRiproduzione = false;
                    aggiornaSessioneMedia();
                }
            });
        }

        void rotazioneLibera(final boolean si) {
            rotazioneLibera = si;
            runOnUiThread(() -> { if (schermoInteroAttivo) impostaSchermoIntero(true); });
        }

        void azioniPip(String modo) {
            if (modo == null || !(modo.equals("normale") || modo.equals("prossimo") || modo.startsWith("sigla:"))) return;
            modoPip = modo;
            runOnUiThread(MainActivity.this::aggiornaPip);
        }

        void statoRiproduzione(boolean si) {
            inRiproduzione = si;
            runOnUiThread(() -> { aggiornaPip(); aggiornaSessioneMedia(); });
        }

        boolean puoSvegliare() { return prefs.getString("mac", null) != null; }

        void sveglia() { runOnUiThread(MainActivity.this::svegliaPc); }

        void memorizzaSveglia(String mac) {
            if (mac != null && mac.matches("([0-9A-F]{2}:){5}[0-9A-F]{2}")) prefs.edit().putString("mac", mac).apply();
        }

        boolean pipDisponibile() { return Build.VERSION.SDK_INT >= Build.VERSION_CODES.O; }

        void pip() { runOnUiThread(MainActivity.this::entraPip); }

        void cambiaIndirizzo() { runOnUiThread(() -> chiediIndirizzo(true)); }
    }

    // ------------------------------------------------------------------ ciclo di vita
    @Override
    protected void onUserLeaveHint() {
        super.onUserLeaveHint();
        // premendo Home durante un video: continua nel riquadro
        if (videoInCorso) entraPip();
    }

    @Override
    public void onPictureInPictureModeChanged(boolean inPip, Configuration nuova) {
        super.onPictureInPictureModeChanged(inPip, nuova);
        web.evaluateJavascript("window.dispatchEvent(new CustomEvent('mycinema-pip',{detail:" + inPip + "}))", null);
        aggiornaSessioneMedia(); // keep the same session when returning to the visible player
        if (!inPip && schermoInteroAttivo) impostaSchermoIntero(true);
    }

    @Override
    protected void onPause() {
        super.onPause();
        inPausaDa = System.currentTimeMillis();
        CookieManager.getInstance().flush();
        // nel riquadro PiP il video deve continuare
        boolean pip = Build.VERSION.SDK_INT >= Build.VERSION_CODES.N && isInPictureInPictureMode();
        if (!pip) web.onPause();
    }

    private long inPausaDa = 0;

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        // tornando nell'app dopo un po' (il PC potrebbe essersi addormentato): di nuovo il segnale di risveglio
        if (inPausaDa > 0 && System.currentTimeMillis() - inPausaDa > 5 * 60 * 1000) svegliaPc(true);
        inPausaDa = 0;
    }

    @Override
    protected void onStart() {
        super.onStart();
        attivitaVisibile = true;
        aggiornaSessioneMedia();
    }

    @Override
    protected void onStop() {
        attivitaVisibile = false;
        super.onStop();
        chiudiSessioneMedia();
        // riquadro PiP chiuso con la X: il video si ferma
        boolean pip = Build.VERSION.SDK_INT >= Build.VERSION_CODES.N && isInPictureInPictureMode();
        if (!pip) web.evaluateJavascript("(function(){var v=document.querySelector('.player-video');if(v&&!v.paused)v.pause();})()", null);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent evento) {
        boolean gestito = super.dispatchKeyEvent(evento);
        int tasto = evento.getKeyCode();
        if (scriptPonte != null && evento.getAction() == KeyEvent.ACTION_UP
                && (tasto == KeyEvent.KEYCODE_VOLUME_UP || tasto == KeyEvent.KEYCODE_VOLUME_DOWN
                    || tasto == KeyEvent.KEYCODE_VOLUME_MUTE)) {
            web.evaluateJavascript("window.dispatchEvent(new Event('mycinema-volume-nativo'))", null);
        }
        return gestito;
    }

    @Override
    public void onBackPressed() {
        if (vistaSchermoIntero != null) { web.getWebChromeClient().onHideCustomView(); return; }
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        chiudiSessioneMedia();
        scaricaCopertine.shutdownNow();
        try { unregisterReceiver(comandiPip); } catch (Exception e) { /* niente */ }
        try { unregisterReceiver(comandiMedia); } catch (Exception e) { /* niente */ }
        if (web != null) {
            rimuoviPonte();
            web.destroy();
        }
        super.onDestroy();
    }
}
