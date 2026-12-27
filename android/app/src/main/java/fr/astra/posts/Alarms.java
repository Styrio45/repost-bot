package fr.astra.posts;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;

import org.json.JSONObject;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** Exact alarms at your posting times. They need no network, no computer and no open app. */
final class Alarms {
    static final String DUE = "fr.astra.posts.DUE", REMIND = "fr.astra.posts.REMIND", LATER = "fr.astra.posts.LATER",
            DONE = "fr.astra.posts.DONE", CHECK = "fr.astra.posts.CHECK";
    private static final long[] REMINDERS = {20, 40};       // minutes, while the clip is not published
    static final long[] CHECKS = {3, 5, 12, 25};            // minutes: looks for the video on the profile
    private static final long BEFORE = 3 * Queue.MIN;       // a clip that goes out by itself: counts your videos first

    private Alarms() {
    }

    static PendingIntent broadcast(Context c, String action, String id) {
        return PendingIntent.getBroadcast(c, 0, new Intent(c, AlarmReceiver.class).setAction(action)
                        .setData(Uri.parse("astra:" + id)).putExtra("id", id),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static AlarmManager manager(Context c) {
        return (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
    }

    private static void set(Context c, String action, String id, long when) {
        if (!action.equals(DUE)) Queue.prefs(c).edit().putLong(action + id, when).commit();   // for schedule()
        AlarmManager am = manager(c);
        if (Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms())
            am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, when, broadcast(c, action, id));
        else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, when, broadcast(c, action, id));
    }

    /** One alarm per clip not published yet. Called after every change, a restart or an update. */
    static synchronized void schedule(Context c) {
        long now = System.currentTimeMillis();
        Set<String> set = new HashSet<>();
        Map<String, String> missed = new HashMap<>();       // one for each account
        for (JSONObject it : Queue.all(c)) {
            String id = it.optString("id");
            boolean auto = Queue.auto(it) && !Queue.state(c, id).equals("seen");
            if (!auto && !Queue.open(c, it)) continue;
            for (String action : new String[]{REMIND, CHECK}) {     // lost in a restart (not the one ringing now)
                long when = Queue.prefs(c).getLong(action + id, 0);
                if (when > now || when > 0 && when < now - Queue.MIN) set(c, action, id, Math.max(when, now));
            }
            if (Queue.state(c, id).equals("handed")) continue;
            long at = Queue.at(it) - (auto ? BEFORE : 0);
            if (at > now) {
                if (set.size() < 30) {
                    set(c, DUE, id, at);
                    set.add(id);
                }
            } else if (!auto && at > now - 6 * Queue.HOUR && Queue.prefs(c).getLong("n:" + id, 0) != at) {
                missed.put(it.optString("snap"), id);       // the phone was off: only the latest one
            }
        }
        for (String id : Queue.prefs(c).getStringSet("alarms", new HashSet<>()))
            if (!set.contains(id)) manager(c).cancel(broadcast(c, DUE, id));
        Queue.prefs(c).edit().putStringSet("alarms", set).commit();
        for (String id : missed.values()) due(c, id);
    }

    static void due(Context c, String id) {
        JSONObject it = Queue.item(c, id);
        if (it == null || !Queue.open(c, it) || Queue.state(c, id).equals("handed")) return;
        Queue.prefs(c).edit().putLong("n:" + id, Queue.at(it)).putInt("r:" + id, 0).commit();
        if (Queue.snap(it)) for (JSONObject x : Queue.snaps(c))     // one at a time for each account: the others are in the app
            if (x.optString("snap").equals(it.optString("snap"))) Notifier.cancel(c, x.optString("id"));
        Notifier.due(c, it, false);
        if (!Queue.snap(it)) set(c, REMIND, id, System.currentTimeMillis() + REMINDERS[0] * Queue.MIN);
        Queue.changed();
    }

    static void remind(Context c, String id) {
        JSONObject it = Queue.item(c, id);
        if (it == null || !Queue.open(c, it) || Queue.state(c, id).equals("handed")) return;
        Notifier.due(c, it, true);
        int n = Queue.prefs(c).getInt("r:" + id, 0) + 1;
        Queue.prefs(c).edit().putInt("r:" + id, n).commit();
        if (n < REMINDERS.length && !Queue.snap(it)) set(c, REMIND, id, System.currentTimeMillis() + REMINDERS[n] * Queue.MIN);
    }

    static void later(Context c, String id, int minutes) {
        Notifier.cancel(c, id);
        set(c, REMIND, id, System.currentTimeMillis() + Math.max(1, Math.min(minutes, 24 * 60)) * Queue.MIN);
    }

    static void check(Context c, String id, int step) {
        Queue.prefs(c).edit().putInt("k:" + id, step).commit();
        set(c, CHECK, id, System.currentTimeMillis() + CHECKS[step] * Queue.MIN);
    }
}
