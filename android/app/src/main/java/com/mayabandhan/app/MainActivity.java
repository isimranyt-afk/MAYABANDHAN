package com.mayabandhan.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.view.Menu;
import android.view.MenuItem;
import android.widget.EditText;
import android.widget.Toast;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.view.ViewGroup;

public class MainActivity extends Activity {
    private WebView web;
    private SharedPreferences prefs;
    private static final String DEFAULT_URL = "https://mayabandhan.onrender.com";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("maya_settings", MODE_PRIVATE);
        web = new WebView(this);
        web.setLayoutParams(new ViewGroup.LayoutParams(-1, -1));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setLoadsImagesAutomatically(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(0);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String scheme = request.getUrl().getScheme();
                return !"https".equalsIgnoreCase(scheme);
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, android.webkit.WebResourceError error) {
                if (request.isForMainFrame()) Toast.makeText(MainActivity.this, "সার্ভার ঠিকানা পরীক্ষা করুন। উপরের ⋮ মেনু থেকে পরিবর্তন করুন।", Toast.LENGTH_LONG).show();
            }
        });
        setContentView(web);
        String url = prefs.getString("url", DEFAULT_URL);
        if (url.isEmpty()) askServerUrl(); else load(url);
    }

    private void load(String value) {
        String url = value.trim();
        if (!url.startsWith("https://")) {
            Toast.makeText(this, "HTTPS URL দিতে হবে", Toast.LENGTH_LONG).show();
            askServerUrl();
            return;
        }
        prefs.edit().putString("url", url.replaceAll("/+$", "")).apply();
        web.loadUrl(prefs.getString("url", url.replaceAll("/+$", "")));
    }

    private void askServerUrl() {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setHint("https://your-service.onrender.com");
        input.setText(prefs.getString("url", DEFAULT_URL));
        new AlertDialog.Builder(this)
            .setTitle("Love Is Everything server")
            .setMessage("তোমার Render সার্ভারের HTTPS ঠিকানা লিখো।")
            .setView(input)
            .setCancelable(false)
            .setPositiveButton("চালু করো", (d, w) -> load(input.getText().toString()))
            .show();
    }

    @Override public boolean onCreateOptionsMenu(Menu menu) {
        menu.add("সার্ভার ঠিকানা পরিবর্তন");
        menu.add("রিফ্রেশ");
        return true;
    }
    @Override public boolean onOptionsItemSelected(MenuItem item) {
        if ("রিফ্রেশ".contentEquals(item.getTitle())) web.reload(); else askServerUrl();
        return true;
    }
    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed();
    }
    @Override protected void onDestroy() {
        if (web != null) { web.stopLoading(); web.destroy(); }
        super.onDestroy();
    }
}
