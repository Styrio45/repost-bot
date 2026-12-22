package fr.astra.posts;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Your own Buffer, on the phone: the clips prepared by the bot, their videos (downloaded in
 * advance, so posting time needs no computer and no server) and what you did with each clip.
 *
 * Local state of a clip: "" nothing yet, "handed" opened in TikTok, "done" you said it is
 * published, "seen" the phone saw one more video on your profile, "skipped" you don't want it.
 * Clips of the list "auto" go out by themselves (the bot gave them to Buffer): nothing to do for
 * them, the phone only looks at your profile and tells you when they are online.
 */
final class Queue {
    static final String TAG = "Astra";
    static final long MIN = 60_000L, HOUR = 60 * MIN;
    static final Map<String, Integer> PROGRESS = new ConcurrentHashMap<>();
    private static final Map<String, Object> LOCKS = new ConcurrentHashMap<>();
    static volatile Runnable listener;              // the page, when it is open

    private Queue() {
    }

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("queue", Context.MODE_PRIVATE);
    }

    static void changed() {
        Runnable r = listener;
        if (r != null) r.run();
    }

    // ---------- the bot's queue ----------

    private static JSONObject feed(Context c) {
        try {
            return new JSONObject(prefs(c).getString("json", "{}"));
        } catch (JSONException e) {
            return new JSONObject();
        }
    }

    static String account(Context c) {
        return feed(c).optString("account", "astraquantinutum40k");
    }

    /** The bot publishes by itself (its queue is still shown here). */
    static boolean automatic(Context c) {
        return feed(c).optString("mode").equals("auto");
    }

    /** Every clip of the queue, soonest first. */
    static List<JSONObject> items(Context c) {
        List<JSONObject> out = new ArrayList<>();
        JSONObject feed = feed(c);
        for (String list : new String[]{"items", "auto"}) {
            JSONArray a = feed.optJSONArray(list);
            for (int i = 0; a != null && i < a.length(); i++) {
                JSONObject it = a.optJSONObject(i);
                if (it != null && it.optString("id").matches("[A-Za-z0-9_-]{1,64}")) out.add(it);
            }
        }
        Collections.sort(out, (x, y) -> Long.compare(at(x), at(y)));
        return out;
    }

    static JSONObject item(Context c, String id) {
        for (JSONObject it : items(c)) if (it.optString("id").equals(id)) return it;
        return null;
    }

    static long at(JSONObject it) {
        return it.optLong("ts") * 1000;
    }

    static boolean published(JSONObject it) {
        return it.optString("state").equals("published");
    }

    /** Goes out by itself at its time. */
    static boolean auto(JSONObject it) {
        return it.optBoolean("auto") && !published(it);
    }

    /** Still to be published by you. */
    static boolean open(Context c, JSONObject it) {
        String s = state(c, it.optString("id"));
        return !published(it) && !auto(it) && !s.equals("done") && !s.equals("seen") && !s.equals("skipped");
    }

    /** Reads the bot's queue. False without network or with an unusable answer: the old one stays. */
    static boolean sync(Context c) {
        try {
            String body = Net.text(BuildConfig.DATA + "queue.json", null);
            new JSONObject(body).getJSONArray("items");
            Set<String> before = new HashSet<>();
            Map<String, Long> slots = new HashMap<>();
            for (JSONObject it : items(c)) {
                if (published(it)) before.add(it.optString("id"));
                slots.put(it.optString("id"), at(it));
            }
            boolean first = !prefs(c).contains("json");
            prefs(c).edit().putString("json", body).putLong("synced", System.currentTimeMillis()).commit();
            for (JSONObject it : items(c)) {
                String id = it.optString("id"), s = state(c, id);
                if (published(it)) {                        // the bot saw it on the profile
                    if (first || before.contains(id) || s.equals("seen")) continue;
                    Notifier.published(c, it);
                    Profile.stale = true;
                } else if (auto(it)) {
                    if (s.equals("seen")) continue;
                    Notifier.cancel(c, id);                 // no more reminder, whatever you did with it before
                    if (!s.isEmpty()) set(c, id, "");
                } else if (s.equals("handed") && at(it) > stamp(c, id) + 30 * MIN && at(it) > slots.getOrDefault(id, 0L)) {
                    set(c, id, "");                         // moved to a later slot: it never went out
                }
            }
            clean(c);
            changed();
            return true;
        } catch (IOException | JSONException e) {
            Log.w(TAG, "queue not refreshed: " + e.getMessage());
            return false;
        }
    }

    // ---------- what you did with a clip ----------

    static String state(Context c, String id) {
        return prefs(c).getString("s:" + id, "");
    }

    static long stamp(Context c, String id) {
        return prefs(c).getLong("t:" + id, 0);
    }

    static void set(Context c, String id, String state) {
        prefs(c).edit().putString("s:" + id, state).putLong("t:" + id, System.currentTimeMillis()).commit();
        changed();
    }

    static String caption(Context c, JSONObject it) {
        return prefs(c).getString("c:" + it.optString("id"), it.optString("caption"));
    }

    // ---------- videos ----------

    static File file(Context c, String id) {
        File dir = new File(c.getFilesDir(), "videos");
        dir.mkdirs();
        return new File(dir, id + ".mp4");
    }

    static boolean has(Context c, JSONObject it) {
        File f = file(c, it.optString("id"));
        return f.exists() && (it.optLong("bytes") <= 0 || f.length() == it.optLong("bytes"));
    }

    /** The clip's video, downloaded if needed and checked against the bot's size and fingerprint. */
    static File video(Context c, JSONObject it) throws IOException {
        String id = it.optString("id"), url = it.optString("video"), sha = it.optString("sha256");
        File f = file(c, id);
        LOCKS.putIfAbsent(id, new Object());
        synchronized (LOCKS.get(id)) {                      // the job and the button may both want it
            if (has(c, it)) return f;
            if (!url.startsWith(BuildConfig.VIDEOS)) throw new IOException("unexpected address");
            File part = new File(f.getPath() + ".part");
            HttpURLConnection h = Net.open(url, null);
            try (InputStream in = h.getInputStream(); FileOutputStream out = new FileOutputStream(part)) {
                MessageDigest md = MessageDigest.getInstance("SHA-256");
                long total = Math.max(it.optLong("bytes"), 1), done = 0;
                byte[] buf = new byte[65536];
                for (int n; (n = in.read(buf)) > 0; ) {
                    out.write(buf, 0, n);
                    md.update(buf, 0, n);
                    done += n;
                    int p = (int) Math.min(99, done * 100 / total);
                    Integer old = PROGRESS.put(id, p);
                    if (old == null || p / 5 != old / 5) changed();
                }
                StringBuilder hex = new StringBuilder();
                for (byte b : md.digest()) hex.append(String.format("%02x", b));
                if (!sha.isEmpty() && !sha.equalsIgnoreCase(hex.toString())) throw new IOException("damaged download");
            } catch (NoSuchAlgorithmException e) {
                throw new IOException(e);
            } finally {
                h.disconnect();
                PROGRESS.remove(id);
            }
            if (!part.renameTo(f)) throw new IOException("no space");
            changed();
            return f;
        }
    }

    /** Videos of the next 3 days (12 hours on mobile data, 24 when the bot publishes by itself). */
    static void downloadNext(Context c) {
        ConnectivityManager cm = (ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
        long limit = System.currentTimeMillis() + (cm.isActiveNetworkMetered() ? 12 : automatic(c) ? 24 : 72) * HOUR;
        int n = 0;
        for (JSONObject old : items(c)) {
            JSONObject it = item(c, old.optString("id"));   // as it is now: a download can take minutes
            if (it == null || !open(c, it) || at(it) > limit || n++ >= 9 || has(c, it)) continue;
            try {
                video(c, it);
            } catch (IOException e) {
                Log.w(TAG, "video not downloaded: " + e.getMessage());
            }
        }
    }

    /** Forgets the videos of clips that are published or gone from the queue. */
    private static void clean(Context c) {
        Set<String> keep = new HashSet<>();
        long old = System.currentTimeMillis() - 24 * HOUR;
        for (JSONObject it : items(c)) {
            String id = it.optString("id");
            if (open(c, it) || !published(it) && stamp(c, id) > old) keep.add(id);
            else Gallery.remove(c, id);
        }
        File[] files = new File(c.getFilesDir(), "videos").listFiles();
        for (File f : files == null ? new File[0] : files) {
            String id = f.getName().replaceAll("\\.mp4(\\.part)?$", "");
            if (!keep.contains(id) && !PROGRESS.containsKey(id)) f.delete();
        }
    }
}
