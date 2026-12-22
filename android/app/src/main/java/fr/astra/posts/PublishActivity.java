package fr.astra.posts;

import android.Manifest;
import android.app.Activity;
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

/** One tap: the caption is copied, TikTok opens with the video already loaded. */
public class PublishActivity extends Activity {
    // TikTok (Europe, America), TikTok (Asia), TikTok Lite
    private static final String[] TIKTOK = {"com.zhiliaoapp.musically", "com.ss.android.ugc.trill",
            "com.tiktok.lite.go", "com.zhiliaoapp.musically.go"};
    private String id;
    private TextView text;
    private Runnable ready;                                 // opens TikTok, once the video is there
    private boolean front;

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

    /** The installed TikTok app that accepts a video, or null. */
    static String tiktok(Context c) {
        for (String p : TIKTOK) {
            Intent i = new Intent(Intent.ACTION_SEND).setType("video/mp4").setPackage(p);
            if (i.resolveActivity(c.getPackageManager()) != null) return p;
        }
        return null;
    }

    static void copyCaption(Context c, JSONObject it) {
        ((ClipboardManager) c.getSystemService(CLIPBOARD_SERVICE))
                .setPrimaryClip(ClipData.newPlainText("Légende TikTok", Queue.caption(c, it)));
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
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}, 1);
        else prepare();
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] what, int[] result) {
        prepare();
    }

    /** Android opens TikTok only from the screen: if you left during a download, it opens when you come back. */
    @Override
    protected void onResume() {
        super.onResume();
        front = true;
        if (ready != null) ready.run();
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
                    if (front) ready.run();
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
        String app = tiktok(c);
        if (app != null) c.grantUriPermission(app, video, Intent.FLAG_GRANT_READ_URI_PERMISSION);    // as TikTok asks
        try {
            startActivity(app != null ? send(video).setPackage(app) : Intent.createChooser(send(video), "Publier avec"));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(c, "TikTok n'est pas installé : la vidéo est dans ta galerie", Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        Toast.makeText(c, "Légende copiée : colle-la dans TikTok", Toast.LENGTH_LONG).show();
        Notifier.cancel(c, id);
        Queue.set(c, id, "handed");
        Alarms.schedule(c);
        new Thread(() -> Profile.before(c, id)).start();
        finish();
    }
}
