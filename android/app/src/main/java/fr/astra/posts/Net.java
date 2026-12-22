package fr.astra.posts;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

final class Net {
    private Net() {
    }

    static HttpURLConnection open(String url, String agent) throws IOException {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(15000);
        h.setReadTimeout(20000);
        h.setUseCaches(false);
        if (agent != null) h.setRequestProperty("User-Agent", agent);
        int code = h.getResponseCode();
        if (code != 200) {
            h.disconnect();
            throw new IOException("HTTP " + code + " " + url);
        }
        return h;
    }

    static String text(String url, String agent) throws IOException {
        HttpURLConnection h = open(url, agent);
        try (InputStream in = h.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            for (int n; (n = in.read(buf)) > 0; ) out.write(buf, 0, n);
            return out.toString("UTF-8");
        } finally {
            h.disconnect();
        }
    }
}
