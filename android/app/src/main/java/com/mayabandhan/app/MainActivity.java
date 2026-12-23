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
import android.net.Uri;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.RecognitionListener;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private WebView web;
    private LocalAiBridge localAiBridge;
    private static final int MODEL_PICKER_REQUEST = 732;
    private SharedPreferences prefs;
    private SpeechRecognizer speechRecognizer;
    private String pendingLanguage = "bn";
    private boolean waitingForPermission = false;
    private static final int AUDIO_PERMISSION_REQUEST = 731;
    private static final String DEFAULT_URL = "https://mayabandhan.onrender.com";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("maya_settings", MODE_PRIVATE);
        localAiBridge = new LocalAiBridge(this);
        web = new WebView(this);
        web.setLayoutParams(new ViewGroup.LayoutParams(-1, -1));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setLoadsImagesAutomatically(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMixedContentMode(0);
        web.addJavascriptInterface(new VoiceBridge(), "AndroidVoice");
        web.addJavascriptInterface(localAiBridge, "AndroidLocalAI");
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

    public void openLocalModelPicker() {
        try {
            Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("*/*");
            startActivityForResult(intent, MODEL_PICKER_REQUEST);
        } catch (Exception e) {
            Toast.makeText(this, "মডেল ফাইল বেছে নেওয়া যাচ্ছে না।", Toast.LENGTH_LONG).show();
        }
    }

    public void runLocalAiJavascript(String script) {
        if (web != null) web.evaluateJavascript(script, null);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == MODEL_PICKER_REQUEST && resultCode == RESULT_OK && data != null) {
            Uri uri = data.getData();
            if (uri != null && localAiBridge != null) localAiBridge.acceptModel(uri);
        }
    }

    private class VoiceBridge {
        @JavascriptInterface public void startListening(String language) { runOnUiThread(() -> beginNativeListening(language)); }
        @JavascriptInterface public void stopListening() {
            runOnUiThread(() -> { if (speechRecognizer != null) try { speechRecognizer.stopListening(); } catch (Exception e) { notifyVoiceError(); } });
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
        prefs.edit().putString("url", url.replaceAll("/+$", "")).apply();
        web.loadUrl(prefs.getString("url", url.replaceAll("/+$", "")));
    }

    private void askServerUrl() {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setHint("https://your-service.onrender.com");
        input.setText(prefs.getString("url", DEFAULT_URL));
        new AlertDialog.Builder(this).setTitle("Love Is Everything server")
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
        if (localAiBridge != null) localAiBridge.shutdown();
        if (web != null) { web.stopLoading(); web.destroy(); }
        super.onDestroy();
    }
}