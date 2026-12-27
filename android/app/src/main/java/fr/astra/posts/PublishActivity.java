package fr.astra.posts;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.IOException;

/** One tap: the caption is copied, TikTok (or Snapchat) opens with the video already loaded. */
public class PublishActivity extends Activity {
    // TikTok (Europe, America), TikTok (Asia), TikTok Lite
    private static final String[] TIKTOK = {"com.zhiliaoapp.musically", "com.ss.android.ugc.trill",
            "com.tiktok.lite.go", "com.zhiliaoapp.musically.go"}, SNAPCHAT = {"com.snapchat.android"};
    private String id;
    private TextView text;
    private Runnable ready;                                 // opens TikTok, once the video is there
    private boolean front, sure = true;                     // sure: Snapchat is on the right account

    static Intent intent(Context c, String id) {
        return new Intent(c, PublishActivity.class).setData(Uri.parse("astra:" + id)).putExtra("id", id)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }

    static PendingIntent pending(Context c, String id) {
        return PendingIntent.getActivity(c, 0, intent(c, id),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static Intent send(Uri video) {
        Intent i = new Intent(Intent.ACTION_SEND).setType("video/mp4").putExtra(Intent.EXTRA_STREAM, video)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        i.setClipData(ClipData.newRawUri("video", video));
        // TikTok still open from an earlier clip: the same intent again would only bring it back, without the video
        if (Build.VERSION.SDK_INT >= 29) i.setIdentifier(String.valueOf(System.currentTimeMillis()));
        else i.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return i;
    }

    /** The installed TikTok (or Snapchat) app that accepts a video, or null. */
    static String installed(Context c, boolean snap) {
        for (String p : snap ? SNAPCHAT : TIKTOK) {
            Intent i = new Intent(Intent.ACTION_SEND).setType("video/mp4").setPackage(p);
            if (i.resolveActivity(c.getPackageManager()) != null) return p;
        }
        return null;
    }

    static void copyCaption(Context c, JSONObject it) {
        ((ClipboardManager) c.getSystemService(CLIPBOARD_SERVICE))
                .setPrimaryClip(ClipData.newPlainText("Légende", Queue.caption(c, it)));
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        text = new TextView(this);
        int pad = (int) (24 * getResources().getDisplayMetrics().density);
        text.setPadding(pad, pad, pad, pad);
        text.setTextSize(17);
        text.setText("Préparation de la vidéo…");
        setContentView(text);
        id = String.valueOf(getIntent().getStringExtra("id"));
        JSONObject it = Queue.item(this, id);
        if (it != null && Queue.snap(it)) account(it);
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, 1);
        else prepare();
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] what, int[] result) {
        prepare();
    }

    /** Snapchat shows one of your accounts at a time: we ask when this video is not for the last one you used here. */
    private void account(JSONObject it) {
        Context c = getApplicationContext();
        String name = it.optString("snap");
        Intent snapchat = getPackageManager().getLaunchIntentForPackage(SNAPCHAT[0]);
        if (snapchat == null || name.equals(Queue.prefs(c).getString("account", ""))) return;
        sure = false;
        new AlertDialog.Builder(this).setTitle("Compte " + name)
                .setMessage("Snapchat est bien ouvert sur ce compte ?")
                .setPositiveButton("Oui, continuer", (d, w) -> {
                    sure = true;
                    go();
                })
                .setNegativeButton("Changer de compte", (d, w) -> {
                    Queue.prefs(c).edit().putString("account", name).commit();
                    startActivity(snapchat);
                    Notifier.due(c, it, false);             // over Snapchat: you touch it once the account is changed
                    finish();
                })
                .setOnCancelListener(d -> finish()).show();
    }

    private void go() {
        if (ready != null && front && sure) ready.run();
    }

    /** Android opens TikTok only from the screen: if you left during a download, it opens when you come back. */
    @Override
    protected void onResume() {
        super.onResume();
        front = true;
        go();
    }

    @Override
    protected void onPause() {
        super.onPause();
        front = false;
    }

    @Override
    protected void onStart() {
        super.onStart();
        Updater.VISIBLE.incrementAndGet();
    }

    @Override
    protected void onStop() {
        super.onStop();
        Updater.VISIBLE.decrementAndGet();
    }

    private void prepare() {
        Context c = getApplicationContext();
        new Thread(() -> {
            try {
                JSONObject it = Queue.item(c, id);
                if (it == null) throw new IOException("ce clip n'est plus dans la file");
                if (!Queue.has(c, it)) runOnUiThread(() -> text.setText("Téléchargement de la vidéo…"));
                Uri video = Gallery.put(c, id, Queue.video(c, it));
                runOnUiThread(() -> {
                    ready = () -> open(it, video);
                    go();
                });
            } catch (IOException | RuntimeException e) {
                runOnUiThread(() -> {
                    Toast.makeText(c, "Vidéo indisponible : " + e.getMessage(), Toast.LENGTH_LONG).show();
                    finish();
                });
            }
        }).start();
    }

    private void open(JSONObject it, Uri video) {
        if (isFinishing()) return;                          // you went back meanwhile
        Context c = getApplicationContext();
        copyCaption(c, it);
        boolean snap = Queue.snap(it);
        String app = installed(c, snap);
        if (app != null) c.grantUriPermission(app, video, Intent.FLAG_GRANT_READ_URI_PERMISSION);    // as TikTok asks
        try {
            startActivity(app != null ? send(video).setPackage(app) : Intent.createChooser(send(video), "Publier avec"));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(c, (snap ? "Snapchat" : "TikTok") + " n'est pas installé : la vidéo est dans ta galerie", Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        Toast.makeText(c, snap ? "Texte copié : choisis Spotlight, puis colle-le" : "Légende copiée : colle-la dans TikTok", Toast.LENGTH_LONG).show();
        Notifier.cancel(c, id);
        if (snap) Queue.prefs(c).edit().putString("account", it.optString("snap")).commit();
        Queue.set(c, id, "handed");
        Alarms.schedule(c);
        if (!snap) new Thread(() -> Profile.before(c, id)).start();
        finish();
    }
}
