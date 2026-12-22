package fr.astra.posts;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Astra posts: the bot's management app (live posts, statistics, Meta) in full screen. */
public class MainActivity extends Activity {
    private static final String HOME = "https://styrio45.github.io/repost-bot/status.html";
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);   // always the latest numbers
        web.setBackgroundColor(0xFF0F1115);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if ("styrio45.github.io".equals(u.getHost())) return false;
                startActivity(new Intent(Intent.ACTION_VIEW, u));   // Instagram / GitHub links open outside
                return true;
            }
        });
        setContentView(web);
        // notifications of published / failed posts, also when the app is closed
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
        StatusJob.schedule(this);
        new Thread(() -> {
            try {
                StatusJob.check(getApplicationContext());
            } catch (Exception ignored) {
            }
        }).start();
        if (state != null) web.restoreState(state); else web.loadUrl(HOME);
    }

    @Override protected void onResume() { super.onResume(); if (web != null) web.reload(); }
    @Override protected void onSaveInstanceState(Bundle out) { super.onSaveInstanceState(out); web.saveState(out); }
    @Override public void onBackPressed() { if (web.canGoBack()) web.goBack(); else super.onBackPressed(); }
}
