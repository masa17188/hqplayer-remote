package com.hqpremote.app;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.UUID;

/**
 * Sends sound to HQP Remote on the PC (soundin.py): one connection, plain samples, 16 bit stereo, low byte first.
 * Plain Java without Android, so it can be tested on a PC. A gap in the Wi-Fi is bridged: up to 3 seconds are kept and sent afterwards.
 */
final class SoundLink {
    static final int PORT = 18019;           // the casting helper of HQP Remote

    interface Ear { void say(String word); } // connecting, wait, silent, plays, quiet, busy, refused, off, no hqplayer, old, other

    private final String host, name, id = UUID.randomUUID().toString();
    private final int port, rate, most;
    private final Ear ear;
    private final ArrayDeque<byte[]> q = new ArrayDeque<>();
    private int held;
    private volatile boolean on = true;
    private volatile Socket sock;
    volatile long sent, dropped;

    SoundLink(String host, int port, int rate, String name, Ear ear) {
        this.host = host;
        this.port = port;
        this.rate = rate;
        this.name = name.replaceAll("[^\\x20-\\x7e]", "").trim();
        this.ear = ear;
        most = rate * 4 * 3;
        new Thread(this::run, "hqp-sound").start();
    }

    /** From the recording thread; never waits. */
    void put(byte[] b, int n) {
        byte[] c = new byte[n];
        System.arraycopy(b, 0, c, 0, n);
        synchronized (q) {
            q.add(c);
            held += n;
            while (held > most) {
                int k = q.remove().length;
                held -= k;
                dropped += k;
            }
            q.notify();
        }
    }

    void close() {
        on = false;
        synchronized (q) { q.notify(); }
        shut();
    }

    private void shut() {
        Socket s = sock;
        sock = null;
        try {
            if (s != null) s.close();
        } catch (Exception ignored) {
        }
    }

    private void run() {
        while (on) {
            String end = "connecting";
            try (Socket s = new Socket()) {
                sock = s;
                s.setTcpNoDelay(true);
                s.setSendBufferSize(rate);   // a quarter of a second: what waits in there cannot be taken back
                s.connect(new InetSocketAddress(host, port), 3000);
                s.setSoTimeout(6000);
                OutputStream o = s.getOutputStream();
                o.write(("POST /sound HTTP/1.1\r\nHost: " + host + ":" + port + "\r\nX-HQP: sound\r\nX-Rate: " + rate + "\r\nX-Id: " + id
                        + "\r\nX-Name: " + name + "\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
                o.flush();
                BufferedReader r = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.US_ASCII));
                String a = r.readLine();
                int code = a == null || a.length() < 12 ? 0 : Integer.parseInt(a.substring(9, 12));
                if (code != 200) {
                    end = code == 403 ? "off" : code == 503 ? "no hqplayer" : code == 0 ? "connecting" : "old";     // old: the PC side does not know it yet
                } else {
                    for (String l = r.readLine(); l != null && !l.isEmpty(); ) l = r.readLine();
                    Thread t = new Thread(() -> listen(r, s), "hqp-sound-word");
                    t.start();
                    while (on && sock == s) {
                        byte[] b;
                        synchronized (q) {
                            while (q.isEmpty() && on && sock == s) q.wait(500);
                            b = q.poll();
                            if (b != null) held -= b.length;
                        }
                        if (b != null) {
                            o.write(b);
                            sent += b.length;
                        }
                    }
                }
            } catch (InterruptedException e) {
                return;
            } catch (Exception ignored) {    // PC away, Wi-Fi gone: again in a moment
            }
            if (!on) return;
            ear.say(end);
            try {
                Thread.sleep(end.equals("connecting") ? 300 : 3000);
            } catch (InterruptedException e) {
                return;
            }
        }
    }

    /** One word from the PC every second; none for six seconds means that the connection is dead. */
    private void listen(BufferedReader r, Socket s) {
        try {
            for (String l = r.readLine(); l != null; l = r.readLine()) {
                if (l.equals("other")) {     // another phone has taken over
                    on = false;
                    ear.say(l);
                    break;
                }
                if (on && sock == s) ear.say(l);
            }
        } catch (Exception ignored) {
        }
        if (sock == s) shut();
        synchronized (q) { q.notify(); }
    }
}
