package it.mycinema.app;

import java.net.URI;
import java.net.URISyntaxException;

final class NavigazioneWeb {
    enum Destinazione { INTERNA, BROWSER, BLOCCATA }

    private NavigazioneWeb() {}

    static Destinazione decidi(String configurata, String richiesta, boolean framePrincipale) {
        URI destinazione = indirizzoHttp(richiesta);
        if (destinazione == null) return Destinazione.BLOCCATA;

        URI origine = indirizzoHttp(configurata);
        if (origine != null && origine.getScheme().equalsIgnoreCase(destinazione.getScheme())
                && origine.getHost().equalsIgnoreCase(destinazione.getHost())
                && porta(origine) == porta(destinazione)) {
            return Destinazione.INTERNA;
        }
        return framePrincipale ? Destinazione.BROWSER : Destinazione.BLOCCATA;
    }

    static String origine(String indirizzo) {
        URI uri = indirizzoHttp(indirizzo);
        return uri == null ? null : uri.getScheme() + "://" + uri.getHost() + ":" + porta(uri);
    }

    private static URI indirizzoHttp(String valore) {
        if (valore == null) return null;
        try {
            URI uri = new URI(valore);
            if (!"https".equalsIgnoreCase(uri.getScheme()) && !"http".equalsIgnoreCase(uri.getScheme())) return null;
            if (uri.getHost() == null || uri.getRawUserInfo() != null || uri.getPort() == 0 || uri.getPort() > 65535) return null;
            return uri;
        } catch (URISyntaxException errore) {
            return null;
        }
    }

    private static int porta(URI uri) {
        if (uri.getPort() != -1) return uri.getPort();
        return "https".equalsIgnoreCase(uri.getScheme()) ? 443 : 80;
    }
}
