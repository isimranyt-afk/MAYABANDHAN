package com.mayabandhan.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.JavascriptInterface;
import android.view.Menu;
import android.view.MenuItem;
import android.widget.EditText;
import android.widget.Toast;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.view.ViewGroup;
import android.Manifest;
import android.content.Intent;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.RecognitionListener;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private WebView web;
    private SharedPreferences prefs;
    private SpeechRecognizer speechRecognizer;
    private String pendingLanguage = "bn";
    private boolean waitingForPermission = false;
    private static final int AUDIO_PERMISSION_REQUEST = 731;
    private static final String DEFAULT_URL = "https://mayabandhan.onrender.com/?source=pwa";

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
        web.addJavascriptInterface(new VoiceBridge(), "AndroidVoice");
        web.addJavascriptInterface(new ExternalBrowserBridge(), "AndroidExternal");
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !"https".equalsIgnoreCase(request.getUrl().getScheme());
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, android.webkit.WebResourceError error) {
                if (request.isForMainFrame()) Toast.makeText(MainActivity.this, "সার্ভার ঠিকানা পরীক্ষা করুন। উপরের ⋮ মেনু থেকে পরিবর্তন করুন।", Toast.LENGTH_LONG).show();
            }
        });
        setContentView(web);
        String url = prefs.getString("url", DEFAULT_URL);
        if (url.isEmpty()) askServerUrl(); else load(url);
    }

    private class VoiceBridge {
        @JavascriptInterface public void startListening(String language) { runOnUiThread(() -> beginNativeListening(language)); }
        @JavascriptInterface public void stopListening() {
            runOnUiThread(() -> { if (speechRecognizer != null) try { speechRecognizer.stopListening(); } catch (Exception e) { notifyVoiceError(); } });
        }
    }

    private class ExternalBrowserBridge {
        @JavascriptInterface public void openUrl(String value) {
            runOnUiThread(() -> {
                try {
                    android.net.Uri uri = android.net.Uri.parse(value);
                    if (!"https".equalsIgnoreCase(uri.getScheme())
                            || !"aistudio.google.com".equalsIgnoreCase(uri.getHost())
                            || !("/apikey".equals(uri.getPath()) || "/app/apikey".equals(uri.getPath()))) {
                        return;
                    }
                    Intent chrome = new Intent(Intent.ACTION_VIEW, uri);
                    chrome.setPackage("com.android.chrome");
                    try {
                        startActivity(chrome);
                    } catch (android.content.ActivityNotFoundException e) {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    }
                } catch (Exception e) {
                    Toast.makeText(MainActivity.this, "Google AI Studio খুলতে পারছি না। Chrome পরীক্ষা করুন।", Toast.LENGTH_LONG).show();
                }
            });
        }
    }

    private void beginNativeListening(String language) {
        pendingLanguage = language == null ? "bn" : language;
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            waitingForPermission = true;
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, AUDIO_PERMISSION_REQUEST);
            return;
        }
        startNativeRecognizer();
    }

    private void startNativeRecognizer() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            notifyVoiceError();
            Toast.makeText(this, "এই ডিভাইসে ভয়েস রিকগনিশন সার্ভিস পাওয়া যায়নি।", Toast.LENGTH_LONG).show();
            return;
        }
        try {
            if (speechRecognizer != null) speechRecognizer.destroy();
            speechRecognizer = SpeechRecognizer.createSpeechRecognizer(this);
            speechRecognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) {}
                @Override public void onBeginningOfSpeech() {}
                @Override public void onRmsChanged(float rmsdB) {}
                @Override public void onBufferReceived(byte[] buffer) {}
                @Override public void onEndOfSpeech() {}
                @Override public void onError(int error) { notifyVoiceError(); }
                @Override public void onResults(Bundle results) {
                    ArrayList<String> matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (matches != null && !matches.isEmpty()) {
                        web.evaluateJavascript("window.onNativeVoiceResult && window.onNativeVoiceResult(" + org.json.JSONObject.quote(matches.get(0)) + ")", null);
                    } else notifyVoiceError();
                }
                @Override public void onPartialResults(Bundle results) {}
                @Override public void onEvent(int eventType, Bundle params) {}
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            String locale = pendingLanguage.equals("hi") ? "hi-IN" : pendingLanguage.equals("en") ? "en-IN" : "bn-BD";
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, locale);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, locale);
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false);
            speechRecognizer.startListening(intent);
        } catch (Exception e) { notifyVoiceError(); }
    }

    private void notifyVoiceError() {
        runOnUiThread(() -> { if (web != null) web.evaluateJavascript("window.onNativeVoiceError && window.onNativeVoiceError()", null); });
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == AUDIO_PERMISSION_REQUEST) {
            boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            if (granted && waitingForPermission) startNativeRecognizer(); else notifyVoiceError();
            waitingForPermission = false;
        }
    }

    private void load(String value) {
        String url = value.trim();
        if (!url.startsWith("https://")) {
            Toast.makeText(this, "HTTPS URL দিতে হবে", Toast.LENGTH_LONG).show();
            askServerUrl();
            return;
        }
        // Native Android WebView should enter the installed-app experience, not the browser install gate.
        if (!url.matches(".*[?&]source=pwa(?:&.*)?$")) {
            url = url + (url.contains("?") ? "&" : "?") + "source=pwa";
        }
        prefs.edit().putString("url", url).apply();
        web.loadUrl(url);
    }

    private void askServerUrl() {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setHint("https://your-service.onrender.com");
        input.setText(prefs.getString("url", DEFAULT_URL));
        new AlertDialog.Builder(this).setTitle("MAYABANDHAN server")
            .setMessage("তোমার Render সার্ভারের HTTPS ঠিকানা লিখো।").setView(input).setCancelable(false)
            .setPositiveButton("চালু করো", (d, w) -> load(input.getText().toString())).show();
    }

    @Override public boolean onCreateOptionsMenu(Menu menu) { menu.add("সার্ভার ঠিকানা পরিবর্তন"); menu.add("রিফ্রেশ"); return true; }
    @Override public boolean onOptionsItemSelected(MenuItem item) {
        if ("রিফ্রেশ".contentEquals(item.getTitle())) web.reload(); else askServerUrl();
        return true;
    }
    @Override public void onBackPressed() { if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed(); }
    @Override protected void onDestroy() {
        if (speechRecognizer != null) { speechRecognizer.destroy(); speechRecognizer = null; }
        if (web != null) { web.stopLoading(); web.destroy(); }
        super.onDestroy();
    }
}