package fr.astra.faketiktok;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.graphics.Bitmap;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.util.Log;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/** Takes a shared video like TikTok and Snapchat do, then shows and logs what really arrived: its size, its
 *  fingerprint and the text in the clipboard. The test script waits for the log line "got {...}", or
 *  "opened …" when it was opened without a video. */
public class ShareActivity extends Activity {
    private TextView text;
    private ImageView picture;
    private long bytes;
    private boolean playable;
    private String sha256, caption;                         // null: not read yet

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        text = new TextView(this);
        text.setTextSize(16);
        picture = new ImageView(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, 2 * pad, pad, pad);
        box.addView(text);
        box.addView(picture);
        setContentView(box);
        show();
        Uri video = getIntent().getParcelableExtra(Intent.EXTRA_STREAM);
        if (video == null) Log.i("FakeTikTok", "opened " + getPackageName());
        else new Thread(() -> read(video)).start();
    }

    private void read(Uri video) {
        long total = 0;
        StringBuilder hex = new StringBuilder();
        try (InputStream in = getContentResolver().openInputStream(video)) {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[65536];
            for (int n; (n = in.read(buf)) > 0; total += n) md.update(buf, 0, n);
            for (byte b : md.digest()) hex.append(String.format("%02x", b));
        } catch (Exception e) {
            hex.append(e);                                  // shown and logged in place of the fingerprint
        }
        long size = total;
        Bitmap frame = frame(video);
        runOnUiThread(() -> {
            bytes = size;
            sha256 = hex.toString();
            playable = frame != null;
            picture.setImageBitmap(frame);
            show();
        });
    }

    private Bitmap frame(Uri video) {
        MediaMetadataRetriever m = new MediaMetadataRetriever();
        try {
            m.setDataSource(this, video);
            return m.getFrameAtTime(1_000_000);
        } catch (RuntimeException e) {
            return null;
        } finally {
            try {
                m.release();
            } catch (Exception ignored) {
            }
        }
    }

    /** Since Android 10 only the app in front may read the clipboard, as when you paste in TikTok. */
    @Override
    public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (!focus || caption != null) return;
        ClipData clip = ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).getPrimaryClip();
        caption = clip == null ? "" : String.valueOf(clip.getItemAt(0).getText());
        show();
    }

    private void show() {
        text.setText("FAUSSE APPLICATION (test) " + getPackageName() + "\n\nVidéo reçue : " + (sha256 == null ? "…" : bytes + " octets\nsha256 " + sha256)
                + "\n\nPresse-papiers :\n" + (caption == null ? "…" : caption) + "\n");
        if (sha256 == null || caption == null) return;
        try {
            Log.i("FakeTikTok", "got " + new JSONObject().put("app", getPackageName()).put("bytes", bytes).put("sha256", sha256)
                    .put("type", getIntent().getType()).put("playable", playable)
                    .put("caption64", Base64.encodeToString(caption.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP)));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }
}
