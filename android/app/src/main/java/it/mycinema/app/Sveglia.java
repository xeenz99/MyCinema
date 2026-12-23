package it.mycinema.app;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;

/** Wake on LAN: «pacchetto magico» (6×FF + 16 volte il MAC) in broadcast sulla rete di casa, porte 9 e 7. */
final class Sveglia {
    private Sveglia() {}

    static byte[] pacchetto(String mac) {
        String[] parti = mac.split(":");
        byte[] dati = new byte[6 + 16 * 6];
        for (int i = 0; i < 6; i++) dati[i] = (byte) 0xFF;
        for (int i = 6; i < dati.length; i++) dati[i] = (byte) Integer.parseInt(parti[i % 6], 16);
        return dati;
    }

    static List<String> destinazioni(String casa) {
        List<String> elenco = new ArrayList<>();
        elenco.add("255.255.255.255");
        String host = null;
        try { host = URI.create(casa).getHost(); } catch (RuntimeException errore) { /* indirizzo non valido */ }
        if (host != null && host.matches("\\d+\\.\\d+\\.\\d+\\.\\d+")) elenco.add(host.substring(0, host.lastIndexOf('.')) + ".255");
        return elenco;
    }

    /** In sottofondo. Se il PC è già acceso non succede niente. */
    static void invia(String mac, String casa) {
        if (mac == null) return;
        new Thread(() -> {
            try (DatagramSocket s = new DatagramSocket()) {
                byte[] dati = pacchetto(mac);
                s.setBroadcast(true);
                for (int giro = 0; giro < 3; giro++) {
                    for (String d : destinazioni(casa)) {
                        InetAddress a = InetAddress.getByName(d);
                        s.send(new DatagramPacket(dati, dati.length, a, 9));
                        s.send(new DatagramPacket(dati, dati.length, a, 7));
                    }
                    Thread.sleep(300);
                }
            } catch (Exception e) { /* niente: si riprova comunque */ }
        }).start();
    }
}
