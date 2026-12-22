package it.mycinema.app;

/** Lifecycle and session-bound notification action policy, independent of the Android framework. */
final class NotificaMedia {
    private NotificaMedia() {}

    static boolean attiva(boolean visibile, boolean player, boolean web, boolean chiusura) {
        return visibile && player && web && !chiusura;
    }

    static String comando(String sessione, String ricevuta, String cmd) {
        return comando(sessione, ricevuta, cmd, false);
    }

    /** «prossimo» is accepted only while the page says that a next episode exists. */
    static String comando(String sessione, String ricevuta, String cmd, boolean prossimo) {
        if (sessione == null || !sessione.equals(ricevuta) || cmd == null) return null;
        switch (cmd) {
            case "play": case "pause": case "indietro": case "avanti":
                return cmd;
            case "prossimo":
                return prossimo ? cmd : null;
            default:
                return null;
        }
    }

    /** Seek requested from the system progress bar, clamped to the title. Whole seconds: no locale decimals. */
    static String vai(long posizioneMs, long durataMs) {
        if (durataMs <= 0 || posizioneMs < 0) return null;
        return "vai:" + Math.min(posizioneMs, durataMs) / 1000;
    }

    static String testo(String valore) {
        if (valore == null) return null;
        String pulito = valore.replaceAll("\\p{Cntrl}+", " ").trim();
        if (pulito.isEmpty()) return null;
        return pulito.length() > 200 ? pulito.substring(0, 200) : pulito;
    }

    /** Artwork comes only from the image endpoint of the configured PC: the session cookie goes nowhere else. */
    static String copertina(String origine, String percorso) {
        if (origine == null || percorso == null || percorso.length() > 1500
                || !percorso.matches("/img\\?u=[A-Za-z0-9%._~-]+")) return null;
        String url = origine + percorso;
        return NavigazioneWeb.decidi(origine, url, true) == NavigazioneWeb.Destinazione.INTERNA ? url : null;
    }

    /** Power of two that keeps the longest side at or above the target. */
    static int riduzione(int larghezza, int altezza, int lato) {
        int fattore = 1;
        while (Math.max(larghezza, altezza) / (fattore * 2) >= lato) fattore *= 2;
        return fattore;
    }
}
