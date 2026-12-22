package fr.astra.posts;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

/** Every 15 minutes, even with the app closed: reads the bot's live status and notifies
 *  each post that was published or that failed. */
public class StatusJob extends JobService {
    private static final String FEED =
            "https://raw.githubusercontent.com/Styrio45/repost-bot/pc-status/data/slots.json";
    private static final String CHANNEL = "posts";
    private static final int JOB_ID = 1;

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
            try {
                check(getApplicationContext());
            } catch (Exception ignored) {               // no network or bad read: next time
            }
            jobFinished(params, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }

    static void check(Context c) throws Exception {
        HttpURLConnection h = (HttpURLConnection) new URL(FEED).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(15000);
        h.setUseCaches(false);
        if (h.getResponseCode() != 200) return;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (InputStream in = h.getInputStream()) {
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
        }
        JSONObject slots = new JSONObject(out.toString("UTF-8")).getJSONObject("slots");
        SharedPreferences prefs = c.getSharedPreferences("status", MODE_PRIVATE);
        Set<String> seen = new HashSet<>(prefs.getStringSet("seen", new HashSet<>()));
        boolean first = !prefs.contains("seen");        // first run: no flood of old posts
        Set<String> now = new HashSet<>();
        for (Iterator<String> it = slots.keys(); it.hasNext(); ) {
            String slot = it.next();
            JSONObject s = slots.getJSONObject(slot);
            String state = s.optString("state");
            if (!state.equals("posted") && !state.equals("failed")) continue;
            String key = slot + "|" + state;
            now.add(key);
            if (!first && !seen.contains(key)) notify(c, key, state, s);
        }
        prefs.edit().putStringSet("seen", now).apply();
    }

    private static void notify(Context c, String key, String state, JSONObject s) {
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(
                    CHANNEL, "Publications", NotificationManager.IMPORTANCE_HIGH));
        }
        String detail = s.optString("detail");
        boolean failed = state.equals("failed");
        String head = failed ? "❌ Publication échouée"
                : detail.contains("brouillon") ? "📥 Brouillon envoyé sur TikTok" : "✅ Publié sur TikTok";
        String text = s.optString("title", "Post") + (failed && !detail.isEmpty() ? " — " + detail : "");
        String link = s.optString("link");
        Intent open = link.startsWith("https://")
                ? new Intent(Intent.ACTION_VIEW, Uri.parse(link))
                : new Intent(c, MainActivity.class);
        PendingIntent tap = PendingIntent.getActivity(c, key.hashCode(), open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(c, CHANNEL) : new Notification.Builder(c);
        nm.notify(key.hashCode(), b.setSmallIcon(R.drawable.ic_stat)
                .setContentTitle(head)
                .setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setContentIntent(tap)
                .setAutoCancel(true)
                .build());
    }
}
