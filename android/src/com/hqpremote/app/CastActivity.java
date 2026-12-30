package com.hqpremote.app;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.projection.MediaProjectionConfig;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import android.widget.Toast;

/** Invisible: asks Android's two questions (recording, sharing), then starts SoundService. */
public class CastActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (b != null) return;               // turned while a question is open
        if (Build.VERSION.SDK_INT < 29) end(R.string.s_android10);
        else if (SoundService.running) end(0);
        else if (!Net.configured(this)) {
            startActivity(new Intent(this, MainActivity.class));
            end(0);
        } else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 1);
        else ask();
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] p, int[] r) {
        if (r.length > 0 && r[0] == PackageManager.PERMISSION_GRANTED) ask();
        else end(R.string.s_norec);
    }

    private void ask() {
        MediaProjectionManager m = getSystemService(MediaProjectionManager.class);
        startActivityForResult(Build.VERSION.SDK_INT >= 34 ? m.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay())
                : m.createScreenCaptureIntent(), 2);
    }

    @Override
    protected void onActivityResult(int req, int code, Intent data) {
        if (code == RESULT_OK && data != null) SoundService.start(this, code, data);
        end(0);
    }

    private void end(int say) {
        if (say != 0) Toast.makeText(this, say, Toast.LENGTH_LONG).show();
        finish();
        overridePendingTransition(0, 0);
    }
}
