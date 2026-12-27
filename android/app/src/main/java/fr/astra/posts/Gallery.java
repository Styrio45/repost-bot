package fr.astra.posts;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** Puts a clip in the phone's gallery (Films/Astra): TikTok or Snapchat reads it from there, and you can
 *  also pick it by hand. The copy is removed once the clip is published. */
final class Gallery {
    private Gallery() {
    }

    static Uri put(Context c, String id, File video) throws IOException {
        String saved = Queue.prefs(c).getString("u:" + id, "");
        if (!saved.isEmpty() && readable(c, Uri.parse(saved))) return Uri.parse(saved);
        String name = "astra_" + id + ".mp4";
        Uri uri;
        if (Build.VERSION.SDK_INT >= 29) {
            ContentResolver r = c.getContentResolver();
            ContentValues v = new ContentValues();
            v.put(MediaStore.Video.Media.DISPLAY_NAME, name);
            v.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4");
            v.put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/Astra");
            v.put(MediaStore.Video.Media.IS_PENDING, 1);
            uri = r.insert(MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v);
            if (uri == null) throw new IOException("gallery refused the video");
            try (InputStream in = new FileInputStream(video); OutputStream out = r.openOutputStream(uri)) {
                copy(in, out);
            } catch (IOException e) {
                r.delete(uri, null, null);
                throw e;
            }
            v.clear();
            v.put(MediaStore.Video.Media.IS_PENDING, 0);
            r.update(uri, v, null, null);
        } else {
            File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES), "Astra");
            dir.mkdirs();
            File f = new File(dir, name);
            try (InputStream in = new FileInputStream(video); OutputStream out = new FileOutputStream(f)) {
                copy(in, out);
            }
            Uri[] found = new Uri[1];
            CountDownLatch wait = new CountDownLatch(1);
            MediaScannerConnection.scanFile(c, new String[]{f.getPath()}, new String[]{"video/mp4"}, (p, u) -> {
                found[0] = u;
                wait.countDown();
            });
            try {
                wait.await(15, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            uri = found[0];
            if (uri == null) throw new IOException("gallery refused the video");
        }
        Queue.prefs(c).edit().putString("u:" + id, uri.toString()).commit();
        return uri;
    }

    static void remove(Context c, String id) {
        String saved = Queue.prefs(c).getString("u:" + id, "");
        if (saved.isEmpty()) return;
        try {
            c.getContentResolver().delete(Uri.parse(saved), null, null);
        } catch (RuntimeException ignored) {                // you moved or deleted it yourself
        }
        Queue.prefs(c).edit().remove("u:" + id).apply();
    }

    private static boolean readable(Context c, Uri u) {
        try (InputStream in = c.getContentResolver().openInputStream(u)) {
            return in != null && in.read() >= 0;
        } catch (IOException | RuntimeException e) {
            return false;
        }
    }

    private static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buf = new byte[65536];
        for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
    }
}
