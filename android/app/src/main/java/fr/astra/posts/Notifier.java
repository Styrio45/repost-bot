package fr.astra.posts;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.os.Build;

import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/** Every notification of the app. One per clip: a newer one replaces the older one. */
final class Notifier {
    private static final String REMINDERS = "rappels", POSTS = "posts", UPDATES = "mises-a-jour";

    private Notifier() {
    }

    private static NotificationManager manager(Context c) {
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(
                    REMINDERS, "C'est l'heure de publier", NotificationManager.IMPORTANCE_HIGH));
            nm.createNotificationChannel(new NotificationChannel(
                    POSTS, "Publications confirmées", NotificationManager.IMPORTANCE_HIGH));
            nm.createNotificationChannel(new NotificationChannel(        // no sound: they can come at night
                    UPDATES, "Mises à jour de l'application", NotificationManager.IMPORTANCE_LOW));
        }
        return nm;
    }

    static boolean allowed(Context c) {
        return manager(c).areNotificationsEnabled();
    }

    private static Notification.Builder builder(Context c, String channel, String title, String text) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(c, channel)
                : new Notification.Builder(c).setPriority(Notification.PRIORITY_HIGH).setDefaults(Notification.DEFAULT_ALL);
        return b.setSmallIcon(R.drawable.ic_stat).setColor(0xFFE0A93B)
                .setContentTitle(title).setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setAutoCancel(true);
    }

    /** Something for you to do: in a group of its own. Otherwise Android folds four or more into one line without buttons. */
    private static void todo(Context c, int key, String channel, Notification.Builder b) {
        String group = "todo" + key;
        manager(c).notify(key, b.setGroup(group).build());
        Notification.Builder whole = Build.VERSION.SDK_INT >= 26        // Android wants one for the group: silent, never seen
                ? new Notification.Builder(c, channel).setGroupAlertBehavior(Notification.GROUP_ALERT_CHILDREN)
                : new Notification.Builder(c);
        manager(c).notify(~key, whole.setSmallIcon(R.drawable.ic_stat).setColor(0xFFE0A93B)
                .setGroup(group).setGroupSummary(true).setAutoCancel(true).build());
    }

    /** Something to know. */
    private static void tell(Context c, int key, Notification.Builder b) {
        manager(c).cancel(~key);                            // it was something to do before
        manager(c).notify(key, b.build());
    }

    private static void cancel(Context c, int key) {
        manager(c).cancel(key);
        manager(c).cancel(~key);
    }

    private static Notification.Action action(String label, PendingIntent p) {
        return new Notification.Action.Builder(null, label, p).build();
    }

    static String time(long at) {
        SimpleDateFormat f = new SimpleDateFormat("HH:mm", Locale.FRANCE);
        f.setTimeZone(TimeZone.getTimeZone("Europe/Paris"));
        return f.format(new Date(at));
    }

    private static String clip(JSONObject it) {
        String who = it.optString("creator");
        return it.optString("title", "Clip") + (who.isEmpty() ? "" : " — @" + who);
    }

    /** Posting time: one tap opens TikTok (or Snapchat) with the video, the caption is already copied. */
    static void due(Context c, JSONObject it, boolean again) {
        String id = it.optString("id");
        PendingIntent publish = PublishActivity.pending(c, id);
        Notification.Builder b = builder(c, REMINDERS, (again ? "Rappel · " : "")     // the account first: Android cuts long titles
                + (Queue.snap(it) ? it.optString("snap") + " · Snapchat" : time(Queue.at(it)) + " · ton TikTok est prêt"), clip(it))
                .setCategory(Notification.CATEGORY_REMINDER)
                .setContentIntent(publish)
                .addAction(action("Publier", publish))
                .addAction(action("Dans 15 min", Alarms.broadcast(c, Alarms.LATER, id)));
        Bitmap frame = frame(c, id);
        if (frame != null) b.setLargeIcon(frame);
        todo(c, id.hashCode(), REMINDERS, b);
    }

    /** The video was not seen on the profile some time after TikTok was opened. */
    static void ask(Context c, JSONObject it) {
        String id = it.optString("id");
        todo(c, id.hashCode(), REMINDERS, builder(c, REMINDERS, "Tu as publié ce TikTok ?", clip(it))
                .setContentIntent(PublishActivity.pending(c, id))
                .addAction(action("Oui, c'est publié", Alarms.broadcast(c, Alarms.DONE, id)))
                .addAction(action("Pas encore", PublishActivity.pending(c, id))));
    }

    static void published(Context c, JSONObject it) {
        String id = it.optString("id");
        show(c, id.hashCode(), "✅ Publié sur TikTok", clip(it), it.optString("link"));
    }

    static void show(Context c, int key, String title, String text, String link) {
        Intent open = link.startsWith("https://") ? new Intent(Intent.ACTION_VIEW, Uri.parse(link))
                : new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        tell(c, key, builder(c, POSTS, title, text)
                .setContentIntent(PendingIntent.getActivity(c, key, open,
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE)));
    }

    /** An update that Android does not install without you. */
    static void update(Context c, String version) {
        todo(c, 2, UPDATES, update(c, "Mise à jour prête", "Touche ici pour installer la version " + version + ".", Updater.INSTALL));
    }

    static void updated(Context c, String version) {
        tell(c, 2, update(c, "Application mise à jour ✓", "La version " + version + " s'est installée. Rien à faire.", Intent.ACTION_MAIN));
    }

    private static Notification.Builder update(Context c, String title, String text, String action) {
        return builder(c, UPDATES, title, text)
                .setContentIntent(PendingIntent.getActivity(c, 2, new Intent(c, MainActivity.class).setAction(action)
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                        PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
    }

    static void noUpdate(Context c) {
        cancel(c, 2);
    }

    static void cancel(Context c, String id) {
        cancel(c, id.hashCode());
    }

    private static Bitmap frame(Context c, String id) {
        java.io.File f = Queue.file(c, id);
        if (!f.exists()) return null;
        MediaMetadataRetriever m = new MediaMetadataRetriever();
        try {
            m.setDataSource(f.getPath());
            Bitmap b = m.getFrameAtTime(1_000_000);
            if (b == null) return null;
            int side = Math.min(b.getWidth(), b.getHeight());
            Bitmap square = Bitmap.createBitmap(b, (b.getWidth() - side) / 2, (b.getHeight() - side) / 2, side, side);
            return Bitmap.createScaledBitmap(square, 256, 256, true);
        } catch (RuntimeException e) {
            return null;
        } finally {
            try {
                m.release();
            } catch (Exception ignored) {
            }
        }
    }
}
