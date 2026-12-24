package io.github.site_tally;

import android.annotation.TargetApi;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.res.Configuration;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.window.OnBackInvokedDispatcher;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;

/**
 * A window for the app in assets/app, the same files as on the web. The app has no
 * permission to use the network, so nothing written in it can leave the phone.
 */
public final class Main extends Activity {
    /** Set aside by Google for files inside an app; the records belong to this address, so it must never change. */
    private static final String HOST = "appassets.androidplatform.net";
    private static final Map<String, String> TYPES = Map.of(
            "html", "text/html", "js", "text/javascript", "css", "text/css", "svg", "image/svg+xml",
            "png", "image/png", "webmanifest", "application/manifest+json");

    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.bar)); // until the page is there; white would blind at night
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.setWebViewClient(new Pages());
        web.addJavascriptInterface(new Phone(), "phone");

        FrameLayout frame = new FrameLayout(this);
        frame.addView(web);
        if (Build.VERSION.SDK_INT >= 30) keepClear(frame); // Android 10 and older do this themselves
        setContentView(frame);
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::back);
        }
        if (state == null || web.restoreState(state) == null) web.loadUrl("https://" + HOST + "/");
    }

    /** Leaves room for the bars, the camera and the keyboard. */
    @TargetApi(30)
    @SuppressWarnings("deprecation") // from Android 15 on it is always so; 11 to 14 have to be asked
    private void keepClear(View frame) {
        getWindow().setDecorFitsSystemWindows(false);
        frame.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            view.setPadding(i.left, i.top, i.right, i.bottom);
            return WindowInsets.CONSUMED;
        });
    }

    /** Android may end the app in the background; it comes back on the same screen. */
    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        web.saveState(state);
    }

    /** Day turned into night (values-night/): the page follows without starting again, so nothing half typed is lost. */
    @Override
    public void onConfigurationChanged(Configuration now) {
        super.onConfigurationChanged(now);
        getTheme().applyStyle(R.style.App, true);
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation") // Android 12 and older
    public void onBackPressed() {
        back();
    }

    /** An open question is closed first, then one screen back, then out of the app. */
    private void back() {
        web.evaluateJavascript("(() => { const d = document.querySelector('dialog[open]'); d?.close(); return Boolean(d); })()", closed -> {
            if ("true".equals(closed)) return;
            if (web.canGoBack()) web.goBack(); else moveTaskToBack(true);
        });
    }

    private final class Pages extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            String path = request.getUrl().getPath();
            if (!HOST.equals(request.getUrl().getHost()) || path == null) return none();
            if (path.equals("/")) path = "/index.html";
            String type = TYPES.get(path.substring(path.lastIndexOf('.') + 1));
            try {
                return type == null ? none() : new WebResourceResponse(type, "utf-8", getAssets().open("app" + path));
            } catch (IOException e) {
                return none();
            }
        }

        private WebResourceResponse none() {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", Map.of(), new ByteArrayInputStream(new byte[0]));
        }

        /** Links to anywhere else open in the browser. */
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri address = request.getUrl();
            if (HOST.equals(address.getHost())) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, address));
            } catch (ActivityNotFoundException e) {
                // no browser on this phone
            }
            return true;
        }

        /** Android took the memory of the page: draw it anew. What was saved is on the disk. */
        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            recreate();
            return true;
        }
    }

    /** What the page cannot do by itself inside an app (app/js/host.js). */
    private final class Phone {
        @JavascriptInterface
        public void share(String text) {
            startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null));
        }

        @JavascriptInterface
        public void copy(String text) {
            getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Site Tally", text));
        }

        @JavascriptInterface
        public String copied() {
            ClipData clip = getSystemService(ClipboardManager.class).getPrimaryClip();
            CharSequence text = clip == null || clip.getItemCount() == 0 ? null : clip.getItemAt(0).coerceToText(Main.this);
            return text == null ? "" : text.toString();
        }

        // Every event a second time, one on each line (app/js/db.js). Where the phone cannot do it, the page hears of it.

        private final File records = new File(getFilesDir(), "records.jsonl");

        @JavascriptInterface
        public String read() throws IOException {
            return records.exists() ? new String(Files.readAllBytes(records.toPath()), StandardCharsets.UTF_8) : "";
        }

        @JavascriptInterface
        public void append(String text) throws IOException {
            write(records, text, true);
        }

        @JavascriptInterface
        public void replace(String text) throws IOException {
            File fresh = new File(getFilesDir(), "records.new");
            write(fresh, text, false);
            if (!fresh.renameTo(records)) throw new IOException("The old file could not be replaced");
        }

        /** Returns when the text is on the disk, not before. */
        private void write(File file, String text, boolean append) throws IOException {
            try (FileOutputStream out = new FileOutputStream(file, append)) {
                out.write(text.getBytes(StandardCharsets.UTF_8));
                out.getFD().sync();
            }
        }
    }
}
