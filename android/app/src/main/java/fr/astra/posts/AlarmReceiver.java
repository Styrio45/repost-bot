package fr.astra.posts;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public class AlarmReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent i) {
        Context c = context.getApplicationContext();
        String action = String.valueOf(i.getAction()), id = String.valueOf(i.getStringExtra("id"));
        Queue.prefs(c).edit().remove(action + id).commit();         // this alarm has rung
        switch (action) {
            case Alarms.DUE:
                Alarms.due(c, id);
                break;
            case Alarms.REMIND:
                Alarms.remind(c, id);
                break;
            case Alarms.LATER:
                Alarms.later(c, id, 15);
                break;
            case Alarms.DONE:
                Notifier.cancel(c, id);
                Queue.set(c, id, "done");
                break;
            case Alarms.CHECK:
                PendingResult wait = goAsync();
                new Thread(() -> {
                    try {
                        Profile.check(c, id);
                    } finally {
                        wait.finish();
                    }
                }).start();
                break;
            default:                                        // restart, update or new clock: alarms were lost
                Alarms.schedule(c);
                StatusJob.schedule(c);
        }
    }
}
