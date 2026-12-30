package fr.astra.posts;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONObject;

import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

/** Every 15 minutes, even with the app closed: refreshes the queue and your numbers, sets the
 *  alarms, downloads the next videos, tells you what was published and updates the app. */
public class StatusJob extends JobService {
    private static final int JOB_ID = 1;
    private static final AtomicBoolean DOWNLOADING = new AtomicBoolean();

    static void schedule(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (js.getPendingJob(JOB_ID) != null) return;
        js.schedule(new JobInfo.Builder(JOB_ID, new ComponentName(c, StatusJob.class))
                .setPeriodic(15 * 60 * 1000L)
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPersisted(true)                     // still there after a reboot
                .build());
    }

    @Override
    public boolean onStartJob(final JobParameters params) {
        new Thread(() -> {
            refresh(getApplicationContext());
            jobFinished(params, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }

    static void refresh(Context c) {
        synchronized (StatusJob.class) {
            Queue.sync(c);
            Alarms.schedule(c);
            try {
                automatic(c);
            } catch (Exception ignored) {               // no network or bad read: next time
            }
            Profile.refresh(c);
        }
        if (!DOWNLOADING.compareAndSet(false, true)) return;
        try {
            Queue.downloadNext(c);
        } finally {
            DOWNLOADING.set(false);
        }
        Updater.check(c);                               // last: an update ends this process
    }

    /** Automatic publishing: what went wrong (and without a queue, what was published too). */
    private static void automatic(Context c) throws Exception {
        boolean queue = !Queue.items(c).isEmpty();
        if (queue && !Queue.automatic(c)) return;
        JSONObject slots = new JSONObject(Net.text(BuildConfig.SLOTS, null)).getJSONObject("slots");
        SharedPreferences prefs = c.getSharedPreferences("status", MODE_PRIVATE);
        Set<String> seen = new HashSet<>(prefs.getStringSet("seen", new HashSet<>()));
        boolean first = !prefs.contains("seen");        // first run: no flood of old posts
        Set<String> now = new HashSet<>();
        for (Iterator<String> it = slots.keys(); it.hasNext(); ) {
            String slot = it.next();
            JSONObject s = slots.getJSONObject(slot);
            String state = s.optString("state");
            if (!state.equals("failed") && (queue || !state.equals("posted"))) continue;
            String key = slot + "|" + state;
            now.add(key);
            if (first || seen.contains(key)) continue;
            boolean failed = state.equals("failed");
            String detail = s.optString("detail"), head = s.optString("head");      // its own words when it is no publication
            if (!head.isEmpty() && !detail.isEmpty()) {
                Notifier.show(c, key.hashCode(), head, detail, s.optString("link"));
                continue;
            }
            Notifier.show(c, key.hashCode(), failed ? "❌ Publication échouée" : "✅ Publié sur TikTok",
                    s.optString("title", "Post") + (failed && !detail.isEmpty() ? " — " + detail : ""),
                    s.optString("link"));
        }
        prefs.edit().putStringSet("seen", now).apply();
    }
}
