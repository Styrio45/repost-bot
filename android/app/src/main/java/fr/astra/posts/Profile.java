package fr.astra.posts;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Looks at your public TikTok profile: your real numbers, and whether a post is really online. */
final class Profile {
    private static final String DATA = "id=\"__UNIVERSAL_DATA_FOR_REHYDRATION__\"";
    private static final Pattern COUNT = Pattern.compile("\"videoCount\"\\s*:\\s*\"?(\\d+)");
    private static final String BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            + "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

    static volatile boolean stale;                          // a post was confirmed: your numbers changed

    private Profile() {
    }

    /** The last good reading {followers, likes, videos, t}, or null when there was none yet. */
    static JSONObject last(Context c) {
        try {
            return new JSONObject(Queue.prefs(c).getString("profile", ""));
        } catch (JSONException e) {
            return null;
        }
    }

    /** Reads your numbers again when the last ones are older than 10 minutes. */
    static void refresh(Context c) {
        JSONObject p = last(c);
        if (!stale && p != null && Math.abs(System.currentTimeMillis() - p.optLong("t")) < 10 * Queue.MIN) return;
        stale = false;
        read(c);
    }

    /** Reads the page once and keeps its numbers (a failed read keeps the old ones).
     *  Returns how many videos the profile has, or -1 when TikTok did not say. */
    static int read(Context c) {
        String account = Queue.account(c), page;
        try {
            page = Net.text(BuildConfig.PROFILE + account, BROWSER);
        } catch (IOException | RuntimeException e) {
            Log.w(Queue.TAG, "profile not read: " + e.getMessage());
            return -1;
        }
        try {
            int start = page.indexOf('>', page.indexOf(DATA)) + 1;
            JSONObject info = new JSONObject(page.substring(start, page.indexOf("</script>", start)))
                    .getJSONObject("__DEFAULT_SCOPE__").getJSONObject("webapp.user-detail").getJSONObject("userInfo");
            if (!account.equalsIgnoreCase(info.getJSONObject("user").getString("uniqueId"))) return -1;
            long followers = number(info, "followerCount"), likes = number(info, "heartCount"),
                    videos = number(info, "videoCount");
            if (followers >= 0 && likes >= 0 && videos >= 0) {
                Queue.prefs(c).edit().putString("profile", new JSONObject().put("followers", followers)
                        .put("likes", likes).put("videos", videos).put("t", System.currentTimeMillis()).toString()).commit();
                Queue.changed();
            }
            if (videos >= 0) return (int) videos;
        } catch (JSONException | RuntimeException e) {
            Log.w(Queue.TAG, "profile page in another form: " + e.getMessage());
        }
        Matcher m = COUNT.matcher(page);                    // still enough to confirm a post
        return m.find() ? Integer.parseInt(m.group(1)) : -1;
    }

    /** "statsV2" has strings, "stats" numbers (a huge one overflows there and turns negative). */
    private static long number(JSONObject info, String name) {
        JSONObject a = info.optJSONObject("statsV2"), b = info.optJSONObject("stats");
        return Math.max(a == null ? -1 : a.optLong(name, -1), b == null ? -1 : b.optLong(name, -1));
    }

    /** TikTok has just been opened with this clip, or it goes out by itself in 3 minutes: remember how
     *  many videos there were before. */
    static void before(Context c, String id) {
        Alarms.check(c, id, 0);
        Queue.prefs(c).edit().putInt("b:" + id, read(c)).commit();
    }

    static void check(Context c, String id) {
        SharedPreferences p = Queue.prefs(c);
        JSONObject it = Queue.item(c, id);
        boolean auto = it != null && Queue.auto(it);
        if (it == null || !auto && !Queue.state(c, id).equals("handed")) return;
        int before = p.getInt("b:" + id, -1), now = before < 0 ? -1 : read(c), step = p.getInt("k:" + id, 0);
        if (before >= 0 && now > before) {
            for (JSONObject o : Queue.items(c)) {           // one new video confirms one clip only
                String other = o.optString("id");
                if (!other.equals(id) && Queue.state(c, other).equals("handed") && p.getInt("b:" + other, -1) == before)
                    p.edit().putInt("b:" + other, before + 1).commit();
            }
            Queue.set(c, id, "seen");
            Notifier.published(c, it);
            return;
        }
        if (step == 2 && !auto) Notifier.ask(c, it);        // 20 minutes later: ask you
        if (step + 1 < Alarms.CHECKS.length) Alarms.check(c, id, step + 1);
    }
}
