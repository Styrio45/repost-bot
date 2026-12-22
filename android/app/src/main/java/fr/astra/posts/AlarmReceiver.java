package fr.astra.posts;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

import org.json.JSONObject;

public class AlarmReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent i) {
        Context c = context.getApplicationContext();
        String action = String.valueOf(i.getAction()), id = String.valueOf(i.getStringExtra("id"));
        Queue.prefs(c).edit().remove(action + id).commit();         // this alarm has rung
        switch (action) {
            case Alarms.DUE:
                JSONObject it = Queue.item(c, id);
                if (it == null || !Queue.auto(it)) {
                    Alarms.due(c, id);                          // at once, even without network
                    background(() -> {                          // it may have changed since the last read:
                        if (Queue.sync(c)) Alarms.schedule(c);  // then its reminder goes away
                    });
                } else background(() -> Profile.before(c, id));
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
                background(() -> Profile.check(c, id));
                break;
            case Updater.ANSWER:
                Updater.answer(c, i);
                break;
            default:                                        // restart, update or new clock: alarms were lost
                if (action.equals(Intent.ACTION_MY_PACKAGE_REPLACED)) Updater.replaced(c);
                Alarms.schedule(c);
                StatusJob.schedule(c);
        }
    }

    /** For what needs the network: Android keeps the app awake until it is done. */
    private void background(Runnable work) {
        PendingResult wait = goAsync();
        new Thread(() -> {
            try {
                work.run();
            } finally {
                wait.finish();
            }
        }).start();
    }
}
