package com.mayabandhan.app

import android.app.Activity
import android.net.Uri
import android.webkit.JavascriptInterface
import org.json.JSONObject
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import java.io.File
import java.util.concurrent.Executors

class LocalAiBridge(private val activity: MainActivity) {
    private val executor = Executors.newSingleThreadExecutor()
    @Volatile private var engine: Engine? = null
    @Volatile private var loadedPath: String? = null
    private val prefs = activity.getSharedPreferences("maya_settings", Activity.MODE_PRIVATE)

    @JavascriptInterface fun hasModel(): Boolean {
        val path = prefs.getString("local_model_path", null) ?: return false
        return File(path).let { it.exists() && it.length() > 100_000_000L }
    }

    @JavascriptInterface fun chooseModel() { activity.runOnUiThread { activity.openLocalModelPicker() } }

    fun acceptModel(uri: Uri?) {
        if (uri == null) return
        executor.execute {
            try {
                val target = File(activity.filesDir, "maya-model.litertlm")
                activity.contentResolver.openInputStream(uri)?.use { input -> target.outputStream().use { output -> input.copyTo(output) } } ?: throw IllegalStateException("Model file could not be opened")
                if (!target.exists() || target.length() < 100_000_000L) { target.delete(); throw IllegalStateException("This does not look like a valid language model file") }
                prefs.edit().putString("local_model_path", target.absolutePath).apply()
                releaseEngine()
                callback("window.onLocalAIModelReady && window.onLocalAIModelReady(true,'')")
            } catch (e: Exception) {
                callback("window.onLocalAIModelReady && window.onLocalAIModelReady(false," + JSONObject.quote(e.message ?: "Model setup failed") + ")")
            }
        }
    }

    @JavascriptInterface fun generate(prompt: String, requestId: String) {
        executor.execute {
            try {
                val path = prefs.getString("local_model_path", null) ?: throw IllegalStateException("প্রথমে অ্যাপ আপডেট থেকে মডেল ফাইল বেছে নাও।")
                if (!File(path).exists()) throw IllegalStateException("মডেল ফাইল পাওয়া যাচ্ছে না। আবার নির্বাচন করো।")
                if (engine == null || loadedPath != path) {
                    releaseEngine()
                    val next = Engine(EngineConfig(modelPath = path, backend = Backend.CPU()))
                    next.initialize()
                    engine = next
                    loadedPath = path
                }
                val conversation = engine!!.createConversation()
                val answer = try { conversation.sendMessage(prompt).toString() } finally { conversation.close() }
                if (answer.isNullOrBlank()) throw IllegalStateException("মডেল কোনো উত্তর দেয়নি।")
                callback("window.onLocalAIResult && window.onLocalAIResult(" + JSONObject.quote(requestId) + ",true," + JSONObject.quote(answer) + ")")
            } catch (e: Exception) {
                callback("window.onLocalAIResult && window.onLocalAIResult(" + JSONObject.quote(requestId) + ",false," + JSONObject.quote(e.message ?: "Local model error") + ")")
            }
        }
    }

    private fun callback(script: String) { activity.runOnUiThread { activity.runLocalAiJavascript(script) } }
    @Synchronized fun releaseEngine() { try { engine?.close() } catch (_: Exception) {}; engine = null; loadedPath = null }
    fun shutdown() { releaseEngine(); executor.shutdown() }
}
