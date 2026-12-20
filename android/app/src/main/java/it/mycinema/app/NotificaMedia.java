package it.mycinema.app;

/** Lifecycle and session-bound notification action policy, independent of the Android framework. */
final class NotificaMedia {
    private NotificaMedia() {}

    static boolean attiva(boolean visibile, boolean player, boolean web, boolean chiusura) {
        return visibile && player && web && !chiusura;
    }

    static String comando(String sessione, String ricevuta, String cmd) {
        if (sessione == null || !sessione.equals(ricevuta) || cmd == null) return null;
        switch (cmd) {
            case "play": case "pause": case "indietro": case "avanti":
                return cmd;
            default:
                return null;
        }
    }
}
