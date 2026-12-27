package fr.astra.posts;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.Log;
import android.view.Gravity;
import android.view.ViewGroup;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebViewRenderProcess;
import android.webkit.WebViewRenderProcessClient;
import android.widget.TextView;

/** The app's screen: the page docs/status.html, which can use the phone through Bridge. */
public class MainActivity extends Activity {
    private volatile WebView web;
    private long loaded, ended;
    private int ends;                               // how many times in a row the page ended by itself
    private boolean visible;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        open();
        if (Build.VERSION.SDK_INT >= 33 && !Notifier.allowed(this))
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        StatusJob.schedule(this);
        load();
        update(getIntent());
    }

    /** An empty page, ready to load: when the app starts, and after the old one ended. */
    private void open() {
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);          // always the latest page; offline: its service worker
        web.setBackgroundColor(0xFF0F1115);
        web.addJavascriptInterface(new Bridge(this), "AstraNative");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (Uri.parse(BuildConfig.HOME).getHost().equals(u.getHost())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));       // TikTok, GitHub: outside
                } catch (ActivityNotFoundException ignored) {
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) loaded = 0;         // no network: loaded again when you come back
            }

            /** The process of the page is gone: no memory left, or it was stuck. Without this, Android closes the app. */
            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                Log.w(Queue.TAG, "the page ended, a new one opens");
                if (v == web) again();
                v.destroy();
                return true;
            }
        });
        if (Build.VERSION.SDK_INT >= 29) web.setWebViewRenderProcessClient(new Stuck());
        setContentView(web);
    }

    /** The page no longer answers your finger. Android says it again every 5 seconds: the second time, the page is ended. */
    private static final class Stuck extends WebViewRenderProcessClient {
        private int times;

        @Override
        public void onRenderProcessUnresponsive(WebView v, WebViewRenderProcess p) {
            if (++times >= 2 && p != null) p.terminate();   // then onRenderProcessGone
        }

        @Override
        public void onRenderProcessResponsive(WebView v, WebViewRenderProcess p) {
            times = 0;
        }
    }

    private void again() {
        long now = System.currentTimeMillis();
        ends = now - ended < Queue.MIN ? ends + 1 : 1;
        ended = now;
        open();
        loaded = 0;                                         // you are elsewhere: it loads when you come back
        if (visible && ends < 4) load();
        else if (visible) sorry();
    }

    /** It ended four times in a row: not for ever. */
    private void sorry() {
        TextView t = new TextView(this);
        t.setText("La page s'est arrêtée plusieurs fois.\nTouche ici pour la rouvrir.");
        t.setTextSize(17);
        t.setTextColor(0xFFF4F5F7);
        t.setBackgroundColor(0xFF0F1115);
        t.setGravity(Gravity.CENTER);
        t.setOnClickListener(v -> {
            ends = 0;
            load();
        });
        setContentView(t);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        update(i);
    }

    /** You touched the notification "Mise à jour prête". */
    private void update(Intent i) {
        Context c = getApplicationContext();
        if (Updater.INSTALL.equals(i.getAction())) new Thread(() -> Updater.install(c)).start();
    }

    private void load() {
        if (web.getParent() == null) setContentView(web);   // the message of sorry() was there
        loaded = System.currentTimeMillis();
        web.loadUrl(BuildConfig.HOME);
    }

    /** Refreshes the queue now, without waiting for the 15-minute job. */
    void refresh() {
        Context c = getApplicationContext();
        new Thread(() -> StatusJob.refresh(c)).start();
    }

    void askNotifications() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);
        else settings();
    }

    void allowUpdates() {
        if (Build.VERSION.SDK_INT >= 26) startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:" + getPackageName())));
    }

    private void settings() {
        startActivity(Build.VERSION.SDK_INT >= 26
                ? new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())
                : new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] what, int[] result) {
        boolean yes = result.length > 0 && result[0] == PackageManager.PERMISSION_GRANTED;
        if (code == 2 && !yes && Build.VERSION.SDK_INT >= 33
                && !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) settings();
        if (yes) Alarms.schedule(getApplicationContext());
        Queue.changed();
    }

    @Override
    protected void onResume() {
        super.onResume();
        Queue.listener = () -> web.post(() -> web.evaluateJavascript("window.onAstra&&window.onAstra()", null));
        if (System.currentTimeMillis() - loaded > 3 * Queue.HOUR) load();    // a newer page may be online
        Queue.changed();
        refresh();
    }

    @Override
    protected void onPause() {
        super.onPause();
        Queue.listener = null;
    }

    @Override
    protected void onStart() {
        super.onStart();
        visible = true;
        Updater.VISIBLE.incrementAndGet();
    }

    /** You left: a good moment for an update, if one is waiting. */
    @Override
    protected void onStop() {
        super.onStop();
        visible = false;
        Updater.VISIBLE.decrementAndGet();
        Context c = getApplicationContext();
        new Handler(Looper.getMainLooper()).postDelayed(() -> new Thread(() -> Updater.alone(c)).start(), 3000);
    }

    /** Android opens the app again after some changes of the phone's settings: the old page must not stay in memory. */
    @Override
    protected void onDestroy() {
        super.onDestroy();
        if (web.getParent() != null) ((ViewGroup) web.getParent()).removeView(web);
        web.destroy();
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
