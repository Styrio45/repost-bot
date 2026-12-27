package fr.astra.posts;

import android.content.Context;
import android.webkit.JavascriptInterface;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;

/** What the page (docs/status.html) can ask the app: window.AstraNative. Clips are named by their
 *  id in the bot's queue only, never by an address or a file. */
final class Bridge {
    private final MainActivity a;
    private final Context c;

    Bridge(MainActivity a) {
        this.a = a;
        this.c = a.getApplicationContext();
    }

    @JavascriptInterface
    public String info() {
        JSONObject items = new JSONObject(), out = new JSONObject();
        try {
            for (JSONObject it : Queue.all(c)) {
                String id = it.optString("id");
                Integer p = Queue.PROGRESS.get(id);
                JSONObject o = new JSONObject()
                        .put("file", p != null ? "loading" : Queue.has(c, it) ? "yes" : "no")
                        .put("progress", p != null ? p : Queue.has(c, it) ? 100 : 0)
                        .put("state", Queue.state(c, id)).put("t", Queue.stamp(c, id));
                if (Queue.prefs(c).contains("c:" + id)) o.put("caption", Queue.caption(c, it));
                items.put(id, o);
            }
            out.put("version", BuildConfig.VERSION_CODE).put("notifications", Notifier.allowed(c))
                    .put("tiktok", PublishActivity.installed(c, false) != null)
                    .put("snapchat", PublishActivity.installed(c, true) != null)
                    .put("synced", Queue.prefs(c).getLong("synced", 0)).put("items", items)
                    .put("updates", Updater.allowed(c)).put("update", Updater.needsYou(c) ? Updater.ready(c) : 0)
                    .put("profile", Profile.last(c));       // null: no such key
        } catch (JSONException ignored) {
        }
        return out.toString();
    }

    @JavascriptInterface
    public void publish(String id) {
        JSONObject it = Queue.item(c, id);
        if (it != null && !Queue.auto(it)) a.startActivity(PublishActivity.intent(a, id));
    }

    @JavascriptInterface
    public void copy(String id) {
        JSONObject it = Queue.item(c, id);
        if (it != null) PublishActivity.copyCaption(c, it);
    }

    @JavascriptInterface
    public void caption(String id, String text) {
        JSONObject it = Queue.item(c, id);
        if (it == null) return;
        if (text == null || text.trim().isEmpty() || text.equals(it.optString("caption")))
            Queue.prefs(c).edit().remove("c:" + id).commit();
        else Queue.prefs(c).edit().putString("c:" + id, text.substring(0, Math.min(text.length(), 4000))).commit();
        Queue.changed();
    }

    @JavascriptInterface
    public void done(String id, boolean yes) {
        mark(id, yes ? "done" : "");
    }

    @JavascriptInterface
    public void skip(String id, boolean yes) {
        mark(id, yes ? "skipped" : "");
    }

    private void mark(String id, String state) {
        if (Queue.item(c, id) == null) return;
        if (!state.isEmpty()) Notifier.cancel(c, id);
        Queue.set(c, id, state);
        Alarms.schedule(c);
    }

    @JavascriptInterface
    public void later(String id, int minutes) {
        if (Queue.item(c, id) != null) Alarms.later(c, id, minutes);
    }

    @JavascriptInterface
    public void save(String id) {
        JSONObject it = Queue.item(c, id);
        if (it == null) return;
        new Thread(() -> {
            String said;
            try {
                Gallery.put(c, id, Queue.video(c, it));
                said = "Vidéo enregistrée dans ta galerie (Movies/Astra)";
            } catch (IOException | RuntimeException e) {
                said = "Vidéo non enregistrée : " + e.getMessage();
            }
            String text = said;
            a.runOnUiThread(() -> Toast.makeText(c, text, Toast.LENGTH_LONG).show());
        }).start();
    }

    @JavascriptInterface
    public void askNotifications() {
        a.runOnUiThread(a::askNotifications);
    }

    /** Opens Android's switch "install unknown apps" for this app: its updates then come by themselves. */
    @JavascriptInterface
    public void allowUpdates() {
        a.runOnUiThread(a::allowUpdates);
    }

    @JavascriptInterface
    public void update() {
        new Thread(() -> Updater.install(c)).start();
    }

    /** Shows the reminder you will get, with a real clip of the queue when there is one. */
    @JavascriptInterface
    public void test() {
        for (JSONObject it : Queue.all(c)) {
            if (Queue.open(c, it)) {
                Notifier.due(c, it, false);
                return;
            }
        }
        Notifier.show(c, 1, "Les notifications fonctionnent", "Tu seras prévenu à chaque publication.", "");
    }

    @JavascriptInterface
    public void sync() {
        a.refresh();
    }
}
