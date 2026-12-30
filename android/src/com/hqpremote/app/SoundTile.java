package com.hqpremote.app;

import android.app.PendingIntent;
import android.content.Intent;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

/** "Phone to HQPlayer" in the quick-settings panel: start and stop without leaving the video. */
public class SoundTile extends TileService {
    @Override
    public void onStartListening() {
        Tile t = getQsTile();
        if (t == null) return;
        boolean on = SoundService.running;
        t.setLabel(getString(R.string.s_tile));
        t.setState(on ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        if (Build.VERSION.SDK_INT >= 29) t.setSubtitle(getString(on ? "plays".equals(SoundService.word) ? R.string.s_t_on : R.string.s_t_wait : R.string.s_t_off));
        t.updateTile();
    }

    @Override
    public void onClick() {
        if (SoundService.running) {
            SoundService.stop(this);
            return;
        }
        Intent i = new Intent(this, CastActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, 3, i, PendingIntent.FLAG_IMMUTABLE));
        else startActivityAndCollapse(i);
    }
}
