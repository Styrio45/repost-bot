package fr.astra.posts;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import org.json.JSONObject;

import java.io.IOException;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Looks at your public TikTok profile to see whether the post is really online. */
final class Profile {
    private static final Pattern COUNT = Pattern.compile("\"videoCount\"\\s*:\\s*\"?(\\d+)");
    private static final String BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            + "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

    private Profile() {
    }

    /** Number of videos on the profile, or -1 when TikTok did not say. */
    static int videos(Context c) {
        try {
            Matcher m = COUNT.matcher(Net.text(BuildConfig.PROFILE + Queue.account(c), BROWSER));
            return m.find() ? Integer.parseInt(m.group(1)) : -1;
        } catch (IOException | RuntimeException e) {
            Log.w(Queue.TAG, "profile not read: " + e.getMessage());
            return -1;
        }
    }

    /** TikTok has just been opened with this clip: remember how many videos there were before. */
    static void before(Context c, String id) {
        Alarms.check(c, id, 0);
        Queue.prefs(c).edit().putInt("b:" + id, videos(c)).commit();
    }

    static void check(Context c, String id) {
        SharedPreferences p = Queue.prefs(c);
        JSONObject it = Queue.item(c, id);
        if (it == null || !Queue.state(c, id).equals("handed")) return;
        int before = p.getInt("b:" + id, -1), now = before < 0 ? -1 : videos(c), step = p.getInt("k:" + id, 0);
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
        if (step == 2) Notifier.ask(c, it);                 // 20 minutes later: ask you
        if (step + 1 < Alarms.CHECKS.length) Alarms.check(c, id, step + 1);
    }
}
