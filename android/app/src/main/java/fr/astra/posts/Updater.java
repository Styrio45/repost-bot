package fr.astra.posts;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.util.Log;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * The app keeps itself up to date: it downloads the version published on GitHub and installs it over
 * itself. Android 12 and later do it without a question, once you have allowed the app to install its
 * updates; older ones ask you to confirm. Android refuses an update that has another signature.
 */
final class Updater {
    static final String INSTALL = "fr.astra.posts.INSTALL", ANSWER = "fr.astra.posts.ANSWER";
    static final AtomicInteger VISIBLE = new AtomicInteger();   // screens of the app that are open
    // in Queue.prefs: "u:ready" + "u:name" the newer version waiting in update.apk, "u:tried" + "u:tries"
    // the version that was being installed and how many times, "u:told" the version the notification is about

    private Updater() {
    }

    private static File apk(Context c) {
        return new File(c.getFilesDir(), "update.apk");
    }

    /** You allowed the app to install its updates (Android 7 has one switch for the whole phone). */
    static boolean allowed(Context c) {
        return Build.VERSION.SDK_INT < 26 || c.getPackageManager().canRequestPackageInstalls();
    }

    /** The newer version that waits on the phone, 0 when there is none. */
    static int ready(Context c) {
        int version = Queue.prefs(c).getInt("u:ready", 0);
        return version > BuildConfig.VERSION_CODE ? version : 0;
    }

    /** Android will need your tap: it is too old, not allowed yet, or it refused to do it alone. */
    static boolean needsYou(Context c) {
        SharedPreferences p = Queue.prefs(c);
        return ready(c) > 0 && (Build.VERSION.SDK_INT < 31 || !allowed(c)
                || p.getInt("u:tried", 0) == ready(c) && p.getInt("u:tries", 0) >= 2);
    }

    /** With every refresh of the queue: gets a newer version, then installs it when you don't use the app. */
    static synchronized void check(Context c) {
        try {
            JSONObject app = new JSONObject(Net.text(BuildConfig.DATA + "app.json", null));
            if (app.getInt("version") > Math.max(ready(c), BuildConfig.VERSION_CODE)) download(c, app.getString("url"));
        } catch (IOException | JSONException e) {
            Log.w(Queue.TAG, "no news about updates: " + e.getMessage());
        }
        if (needsYou(c) && Queue.prefs(c).getInt("u:told", 0) != ready(c)) {
            Queue.prefs(c).edit().putInt("u:told", ready(c)).commit();
            Notifier.update(c, Queue.prefs(c).getString("u:name", ""));
        }
        alone(c);
    }

    /** Installs a version that is ready if Android needs no answer from you and you are not busy here. */
    static void alone(Context c) {
        if (ready(c) > 0 && !needsYou(c) && quiet(c)) install(c);
    }

    private static void download(Context c, String url) throws IOException {
        if (!url.startsWith(BuildConfig.VIDEOS)) throw new IOException("unexpected address");
        File part = new File(apk(c).getPath() + ".part");
        HttpURLConnection h = Net.open(url, null);
        try (InputStream in = h.getInputStream(); OutputStream out = new FileOutputStream(part)) {
            copy(in, out);
        } finally {
            h.disconnect();
        }
        PackageInfo p = c.getPackageManager().getPackageArchiveInfo(part.getPath(), 0);
        if (p == null || !p.packageName.equals(c.getPackageName()) || p.versionCode <= BuildConfig.VERSION_CODE
                || !part.renameTo(apk(c))) {                // cut off, or not replaced on GitHub yet: next time
            part.delete();
            throw new IOException("not a newer version of this app");
        }
        Queue.prefs(c).edit().putInt("u:ready", p.versionCode).putString("u:name", p.versionName).commit();
        Queue.changed();
    }

    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buf = new byte[65536];
        for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
    }

    /** An update closes the app: not while you look at it, nor around the time of a clip you publish. */
    private static boolean quiet(Context c) {
        long now = System.currentTimeMillis();
        for (JSONObject it : Queue.all(c)) {
            String id = it.optString("id");
            long in = Queue.at(it) - now;
            if ((Queue.open(c, it) || Queue.snap(it)) && (in < 15 * Queue.MIN && in > -Queue.HOUR
                    || Queue.state(c, id).equals("handed") && now - Queue.stamp(c, id) < Queue.HOUR)) return false;
        }
        return VISIBLE.get() == 0;
    }

    /** Hands update.apk to Android, which answers in answer(). */
    static synchronized void install(Context c) {
        int version = ready(c);
        if (version == 0) return;
        SharedPreferences prefs = Queue.prefs(c);
        PackageInstaller pi = c.getPackageManager().getPackageInstaller();
        int id = -1;
        try {
            for (PackageInstaller.SessionInfo old : pi.getMySessions()) pi.abandonSession(old.getSessionId());
            PackageInstaller.SessionParams p =
                    new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            p.setAppPackageName(c.getPackageName());
            if (Build.VERSION.SDK_INT >= 31)
                p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
            id = pi.createSession(p);
            try (PackageInstaller.Session s = pi.openSession(id)) {
                try (InputStream in = new FileInputStream(apk(c)); OutputStream out = s.openWrite("app", 0, apk(c).length())) {
                    copy(in, out);
                    s.fsync(out);
                }
                int tries = prefs.getInt("u:tried", 0) == version ? prefs.getInt("u:tries", 0) : 0;
                prefs.edit().putInt("u:tried", version).putInt("u:tries", tries + 1).commit();
                s.commit(PendingIntent.getBroadcast(c, 0, new Intent(c, AlarmReceiver.class).setAction(ANSWER),
                        PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0))
                        .getIntentSender());
            }
        } catch (IOException | RuntimeException e) {
            Log.w(Queue.TAG, "update not installed: " + e);
            if (id != -1) try {
                pi.abandonSession(id);
            } catch (RuntimeException ignored) {
            }
            prefs.edit().remove("u:ready").commit();        // downloaded again next time
        }
    }

    /** What Android says about the installation. When it works, this version is already gone. */
    @SuppressWarnings("deprecation")
    static void answer(Context c, Intent i) {
        int status = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_SUCCESS) return;
        Log.w(Queue.TAG, "update: " + status + " " + i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
        Intent question = i.getParcelableExtra(Intent.EXTRA_INTENT);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION && question != null && VISIBLE.get() > 0)
            c.startActivity(question.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        Queue.changed();
    }

    /** The first moment of a new version. */
    static void replaced(Context c) {
        SharedPreferences p = Queue.prefs(c);
        if (p.getInt("u:tried", 0) == BuildConfig.VERSION_CODE) Notifier.updated(c, BuildConfig.VERSION_NAME);
        else Notifier.noUpdate(c);                          // you installed it yourself
        apk(c).delete();
        p.edit().remove("u:ready").remove("u:name").remove("u:tried").remove("u:tries").remove("u:told").commit();
    }
}
