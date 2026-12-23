package com.mayabandhan.app

import android.app.Activity
import android.net.Uri
import android.webkit.JavascriptInterface
import org.json.JSONObject
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.Executors

class LocalAiBridge(private val activity: MainActivity) {
    private val executor = Executors.newSingleThreadExecutor()
    @Volatile private var engine: Engine? = null
    @Volatile private var loadedPath: String? = null
    private val prefs = activity.getSharedPreferences("maya_settings", Activity.MODE_PRIVATE)

    companion object {
        private const val MODEL_URL = "https://huggingface.co/cuesetac/gemma-3-1b-it-litertlm/resolve/main/Gemma3-1B-IT_multi-prefill-seq_q4_ekv4096.litertlm"
        private const val MODEL_BYTES = 584417280L
        private const val MODEL_SHA256 = "1325ae366d31950f137c9c357b9fa89448b176d76998180c08ceaca78bba98be"
    }

    @JavascriptInterface fun hasModel(): Boolean {
        val path = prefs.getString("local_model_path", null) ?: return false
        return File(path).let { it.exists() && it.length() == MODEL_BYTES }
    }

    @JavascriptInterface fun chooseModel() { activity.runOnUiThread { activity.openLocalModelPicker() } }

    @JavascriptInterface fun downloadModel() {
        executor.execute {
            val target = File(activity.filesDir, "maya-model.litertlm")
            val partial = File(activity.filesDir, "maya-model.litertlm.part")
            var connection: HttpURLConnection? = null
            try {
                if (hasModel()) {
                    callback("window.onLocalAIModelReady && window.onLocalAIModelReady(true,'')")
                    return@execute
                }
                partial.delete()
                connection = (URL(MODEL_URL).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 30000
                    readTimeout = 120000
                    instanceFollowRedirects = true
                    setRequestProperty("User-Agent", "MAYABANDHAN-Android")
                }
                connection.connect()
                if (connection.responseCode !in 200..299) throw IllegalStateException("মডেল ডাউনলোড সার্ভার থেকে উত্তর পাওয়া যায়নি: HTTP " + connection.responseCode)
                val digest = MessageDigest.getInstance("SHA-256")
                var total = 0L
                var lastProgress = -1
                connection.inputStream.use { input ->
                    partial.outputStream().buffered().use { output ->
                        val buffer = ByteArray(1024 * 1024)
                        while (true) {
                            val count = input.read(buffer)
                            if (count < 0) break
                            output.write(buffer, 0, count)
                            digest.update(buffer, 0, count)
                            total += count
                            val percent = ((total * 100) / MODEL_BYTES).toInt().coerceIn(0, 99)
                            if (percent != lastProgress) { lastProgress = percent; callback("window.onLocalAIDownloadProgress && window.onLocalAIDownloadProgress($percent)") }
                        }
                    }
                }
                val hash = digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
                if (total != MODEL_BYTES || hash != MODEL_SHA256) {
                    partial.delete()
                    throw IllegalStateException("ডাউনলোড করা মডেল যাচাই করা যায়নি। ফাইলটি মুছে দেওয়া হয়েছে।")
                }
                if (target.exists()) target.delete()
                if (!partial.renameTo(target)) throw IllegalStateException("মডেল ফাইল সংরক্ষণ করা যায়নি।")
                prefs.edit().putString("local_model_path", target.absolutePath).apply()
                releaseEngine()
                callback("window.onLocalAIDownloadProgress && window.onLocalAIDownloadProgress(100)")
                callback("window.onLocalAIModelReady && window.onLocalAIModelReady(true,'')")
            } catch (e: Exception) {
                partial.delete()
                callback("window.onLocalAIModelReady && window.onLocalAIModelReady(false," + JSONObject.quote(e.message ?: "Model download failed") + ")")
            } finally {
                connection?.disconnect()
            }
        }
    }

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
                val path = prefs.getString("local_model_path", null) ?: throw IllegalStateException("প্রথমে অ্যাপ আপডেট থেকে AI মডেল ডাউনলোড করো।")
                if (!File(path).exists()) throw IllegalStateException("মডেল ফাইল পাওয়া যাচ্ছে না। আবার ডাউনলোড করো।")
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