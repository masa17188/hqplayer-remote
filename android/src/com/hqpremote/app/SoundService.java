package com.hqpremote.app;

import android.app.KeyguardManager;
import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioPlaybackCaptureConfiguration;
import android.media.AudioRecord;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.service.quicksettings.TileService;

/**
 * Records what the phone plays (Android 10 and later, with the user's consent each time) and sends it to HQPlayer.
 * The phone's own speaker is turned down as soon as HQPlayer plays, and put back at the end.
 */
public class SoundService extends Service {
    private static final int RATE = 48000, BLOCK = RATE / 25 * 4;       // 40 ms, 16 bit stereo
    private static final String STOP = "stop";

    static volatile boolean running;
    static volatile String word = "";        // what the PC says, see SoundLink

    private final Handler ui = new Handler(Looper.getMainLooper());
    private MediaProjection projection;
    private AudioRecord rec;
    private SoundLink link;
    private volatile boolean on;
    private WifiManager.WifiLock wifi;
    private PowerManager.WakeLock cpu;
    private int before = -1;                 // the phone's volume before it was turned down
    private volatile long mutedAt;
    private volatile boolean noMute;         // this phone records after its volume control: it cannot be turned down
    private int start;

    static void start(Context c, int code, Intent data) {
        c.startForegroundService(new Intent(c, SoundService.class).putExtra("code", code).putExtra("data", data));
    }

    static void stop(Context c) {
        if (running) c.startService(new Intent(c, SoundService.class).setAction(STOP));
    }

    @Override
    public IBinder onBind(Intent i) { return null; }

    @Override
    public int onStartCommand(Intent i, int flags, int id) {
        start = id;
        if (i == null || STOP.equals(i.getAction())) {
            finish(null);
            return START_NOT_STICKY;
        }
        Notif.channels(this);
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(Notif.ID_SOUND, note(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } catch (Exception e) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (on) return START_NOT_STICKY;
        Intent data = i.getParcelableExtra("data");
        try {
            begin(i.getIntExtra("code", 0), data);
        } catch (Exception e) {
            finish(getString(R.string.s_failed) + e.getClass().getSimpleName());
        }
        return START_NOT_STICKY;
    }

    private void begin(int code, Intent data) {
        projection = getSystemService(MediaProjectionManager.class).getMediaProjection(code, data);
        projection.registerCallback(new MediaProjection.Callback() {
            @Override public void onStop() {         // stopped by Android: the screen was locked, or by the user in the status bar
                KeyguardManager k = getSystemService(KeyguardManager.class);
                PowerManager p = getSystemService(PowerManager.class);
                boolean locked = k != null && k.isKeyguardLocked() || p != null && !p.isInteractive();
                if (on) finish(locked ? getString(R.string.s_locked) : null);
            }
        }, ui);
        AudioPlaybackCaptureConfiguration what = new AudioPlaybackCaptureConfiguration.Builder(projection)
                .addMatchingUsage(AudioAttributes.USAGE_MEDIA)
                .addMatchingUsage(AudioAttributes.USAGE_GAME)
                .addMatchingUsage(AudioAttributes.USAGE_UNKNOWN).build();
        rec = new AudioRecord.Builder().setAudioPlaybackCaptureConfig(what)
                .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(RATE).setChannelMask(AudioFormat.CHANNEL_IN_STEREO).build())
                .setBufferSizeInBytes(RATE * 4).build();
        noMute = false;
        mutedAt = 0;
        cpu = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "hqp:sound");
        cpu.acquire(6 * 3600 * 1000L);
        wifi = getApplicationContext().getSystemService(WifiManager.class).createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "hqp:sound");
        wifi.acquire();
        rec.startRecording();
        if (rec.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING) throw new IllegalStateException();
        on = running = true;
        word = "connecting";
        link = new SoundLink(Net.host(this).replaceAll(":\\d+$", ""), SoundLink.PORT, RATE, Build.MANUFACTURER + " " + Build.MODEL,
                w -> ui.post(() -> heard(w)));
        new Thread(this::record, "hqp-record").start();
        tile();
    }

    private void record() {
        android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_URGENT_AUDIO);
        byte[] b = new byte[BLOCK];
        long loud = 0;                       // when there was sound before the phone was turned down
        long since = 0;
        AudioRecord r = rec;
        SoundLink l = link;
        while (on && l == link) {
            int n = r.read(b, 0, b.length);
            if (n <= 0) {
                if (on && l == link) ui.post(() -> finish(getString(R.string.s_failed) + "AudioRecord"));
                break;
            }
            l.put(b, n);
            boolean any = false;
            for (int i = 0; i < n && !any; i++) any = b[i] != 0;
            long now = android.os.SystemClock.elapsedRealtime(), m = mutedAt;
            if (m == 0) {
                if (any) loud = now;
            } else if (m != since) {         // some phones record what comes after the volume control: then the phone must stay audible
                if (any && now - m > 400) since = m;
                else if (now - m > 1500 && m - loud < 300) {
                    since = m;
                    ui.post(this::hearable);
                } else if (m - loud >= 300) since = m;
            }
        }
        r.release();
    }

    // ------------------------------------------------------------------ on the main thread

    private void heard(String w) {
        if (!on) return;
        if (w.equals("other")) {
            finish(getString(R.string.s_other));
            return;
        }
        if (w.equals("plays")) quiet();
        if (w.equals(word)) return;
        word = w;
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null) nm.notify(Notif.ID_SOUND, note());
        tile();
    }

    private void quiet() {
        AudioManager a = getSystemService(AudioManager.class);
        if (before >= 0 || noMute || a.isVolumeFixed()) return;
        int v = a.getStreamVolume(AudioManager.STREAM_MUSIC);
        if (v == 0) return;
        try {
            a.setStreamVolume(AudioManager.STREAM_MUSIC, 0, 0);
            before = v;
            mutedAt = android.os.SystemClock.elapsedRealtime();
        } catch (SecurityException ignored) {
        }
    }

    /** Turned down, the recording is silent too: turn up again. */
    private void hearable() {
        if (!on) return;
        noMute = true;
        restore();
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null) nm.notify(Notif.ID_SOUND, note());
    }

    private void restore() {
        if (before < 0) return;
        AudioManager a = getSystemService(AudioManager.class);
        try {
            if (a.getStreamVolume(AudioManager.STREAM_MUSIC) == 0) a.setStreamVolume(AudioManager.STREAM_MUSIC, before, 0);
        } catch (SecurityException ignored) {
        }
        before = -1;
    }

    /** End. The player is paused first, so that the phone does not suddenly sound at its old volume. */
    private void finish(String why) {
        boolean was = on;
        int id = start;
        on = running = false;
        word = "";
        if (link != null) link.close();
        try {
            if (rec != null) rec.stop();
        } catch (IllegalStateException ignored) {
        }
        if (projection != null) projection.stop();
        if (wifi != null && wifi.isHeld()) wifi.release();
        if (cpu != null && cpu.isHeld()) cpu.release();
        if (why != null) Notif.show(this, Notif.ID_SOUND_END, Notif.CH_POWER, getString(R.string.s_title), why, new Intent(this, CastActivity.class));
        tile();
        if (was && before >= 0) {
            AudioManager a = getSystemService(AudioManager.class);
            AudioFocusRequest f = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(
                    new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build()).build();
            a.requestAudioFocus(f);
            ui.postDelayed(() -> {
                restore();
                a.abandonAudioFocusRequest(f);
                stopSelf(id);
            }, 700);
        } else stopSelf(id);
    }

    @Override
    public void onDestroy() {
        if (on) finish(null);
        restore();
        super.onDestroy();
    }

    private void tile() {
        TileService.requestListeningState(this, new ComponentName(this, SoundTile.class));
    }

    static int text(String w) {
        switch (w) {
            case "plays": return R.string.s_plays;
            case "silent": return R.string.s_silent;
            case "quiet": return R.string.s_quiet;
            case "busy": return R.string.s_busy;
            case "off": return R.string.s_off;
            case "no hqplayer": return R.string.s_nohq;
            case "refused": return R.string.s_refused;
            case "old": return R.string.s_old;
            default: return R.string.s_connecting;
        }
    }

    private Notification note() {
        PendingIntent stop = PendingIntent.getService(this, 2, new Intent(this, SoundService.class).setAction(STOP), PendingIntent.FLAG_IMMUTABLE);
        String t = getString(noMute && word.equals("plays") ? R.string.s_loud : text(word));
        return new Notification.Builder(this, Notif.CH_SOUND).setSmallIcon(R.drawable.ic_sound).setContentTitle(getString(R.string.s_title))
                .setContentText(t).setStyle(new Notification.BigTextStyle().bigText(t)).setContentIntent(Notif.openApp(this)).setOngoing(true).setShowWhen(false)
                .addAction(new Notification.Action.Builder(null, getString(R.string.s_stop), stop).build()).build();
    }
}
