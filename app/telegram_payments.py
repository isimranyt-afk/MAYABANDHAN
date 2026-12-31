"""Telegram payment review alerts for MAYABANDHAN.

All Telegram credentials are read only from server environment variables.
"""
import hashlib
import json
import mimetypes
import os
import time
import urllib.request
import uuid


def _token():
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def _chat_id():
    return os.getenv("TELEGRAM_CHAT_ID", "").strip()


def webhook_secret():
    token = _token()
    chat = _chat_id()
    if not token or not chat:
        return ""
    return hashlib.sha256((token + ":" + chat + ":maya-payment-review").encode()).hexdigest()


def _api(method, payload=None, files=None, timeout=20):
    token = _token()
    if not token:
        return None
    url = f"https://api.telegram.org/bot{token}/{method}"
    if files:
        boundary = "----MayaTelegram" + uuid.uuid4().hex
        body = bytearray()
        for key, value in (payload or {}).items():
            body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
        for key, (filename, content_type, data) in files.items():
            body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"; filename=\"{filename}\"\r\nContent-Type: {content_type}\r\n\r\n".encode())
            body.extend(data)
            body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode())
        request = urllib.request.Request(url, data=bytes(body), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        data = json.dumps(payload or {}).encode()
        request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result if result.get("ok") else None
    except Exception as exc:
        print(f"[TELEGRAM] {method} failed: {type(exc).__name__}: {exc}")
        return None


def ensure_webhook():
    token = _token()
    chat = _chat_id()
    base = (os.getenv("PUBLIC_APP_URL") or os.getenv("RENDER_EXTERNAL_URL") or "https://mayabandhan.onrender.com").strip().rstrip("/")
    secret = webhook_secret()
    if not token or not chat or not base or not secret:
        return False
    result = _api("setWebhook", {
        "url": base + "/api/telegram/payment-webhook",
        "secret_token": secret,
        "allowed_updates": ["callback_query", "message"],
        "drop_pending_updates": False,
    })
    return bool(result)


def send_ready():
    """Confirm Telegram messaging and payment-review webhook are both configured."""
    if not _token() or not _chat_id():
        print("[TELEGRAM_READY] missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
        return False
    if not ensure_webhook():
        print("[TELEGRAM_READY] webhook registration failed")
        return False
    result = _api("sendMessage", {
        "chat_id": _chat_id(),
        "text": "🟢 MAYABANDHAN TELEGRAM READY\\nStatus: Connected successfully\\nPayment review buttons: Webhook configured\\nTime: " + time.strftime("%d-%m-%Y %H:%M:%S UTC", time.gmtime()),
        "disable_web_page_preview": True,
    })
    if not result:
        print("[TELEGRAM_READY] test message delivery failed")
        return False
    print("[TELEGRAM_READY] test message delivered")
    return True


def send_alive():
    if not _token() or not _chat_id():
        return False
    result = _api("sendMessage", {
        "chat_id": _chat_id(),
        "text": "🟢 MAYABANDHAN SERVER ALIVE\\nStatus: Online\\nTime: " + time.strftime("%d-%m-%Y %H:%M:%S UTC", time.gmtime()),
        "disable_web_page_preview": True,
    })
    return bool(result)

_error_alert_last_sent = {}
_ERROR_ALERT_DEDUPE_SECONDS = 300


def send_error_alert(method, path, status_code, error_type):
    """Send a concise, deduplicated server-failure alert to the configured admin chat."""
    if not _token() or not _chat_id():
        print("[TELEGRAM_ERROR_ALERT] missing bot credentials or chat ID")
        return False
    clean_path = str(path or "/").split("?", 1)[0][:180]
    fingerprint = (str(method)[:12], clean_path, int(status_code), str(error_type)[:80])
    now = time.time()
    previous = _error_alert_last_sent.get(fingerprint, 0)
    if now - previous < _ERROR_ALERT_DEDUPE_SECONDS:
        return True
    text = (
        "🚨 MAYABANDHAN SERVER ERROR\\n"
        f"Status: {int(status_code)}\\n"
        f"Request: {str(method)[:12]} {clean_path}\\n"
        f"Error: {str(error_type)[:120]}\\n"
        "Action: Please inspect Render logs."
    )
    result = _api("sendMessage", {
        "chat_id": _chat_id(),
        "text": text,
        "disable_web_page_preview": True,
    })
    if result:
        _error_alert_last_sent[fingerprint] = now
        print("[TELEGRAM_ERROR_ALERT] delivered")
        return True
    print("[TELEGRAM_ERROR_ALERT] delivery failed")
    return False


def send_payment_alert(upload_id, user_id, user_name, plan_id, amount, reason, screenshot, content_type):
    if not _token() or not _chat_id():
        return False
    ensure_webhook()
    plan_labels = {
        "monthly": "Normal · 1 Month", "two_months": "Normal · 2 Months",
        "three_months": "Normal · 3 Months", "six_months": "Normal · 6 Months",
        "yearly": "Normal · 1 Year", "pro_monthly": "MAYA PRO · 1 Month",
        "pro_two_months": "MAYA PRO · 2 Months", "pro_three_months": "MAYA PRO · 3 Months",
        "pro_six_months": "MAYA PRO · 6 Months", "pro_yearly": "MAYA PRO · 1 Year",
    }
    caption = (
        "⚠️ MAYABANDHAN PAYMENT REVIEW\n"
        f"UID: {user_id}\n"
        f"Name: {user_name or 'Unknown'}\n"
        f"Plan: {plan_labels.get(plan_id, plan_id or 'Not selected')}\n"
        f"Amount: ₹{amount if amount is not None else 'Not verified'}\n"
        f"Status: NEEDS ADMIN CONFIRMATION\n"
        f"Reason: {(reason or 'Payment verification needs review')[:700]}\n"
        f"Request: {upload_id}"
    )
    keyboard = {"inline_keyboard": [[
        {"text": "🟢 CONFIRM", "callback_data": f"maya_pay:approve:{upload_id}"},
        {"text": "🔴 REJECT", "callback_data": f"maya_pay:reject:{upload_id}"},
    ]]}
    filename = "payment-screenshot"
    extension = mimetypes.guess_extension(content_type or "") or ".jpg"
    if extension == ".jpe":
        extension = ".jpg"
    result = _api("sendPhoto", {
        "chat_id": _chat_id(),
        "caption": caption,
        "reply_markup": json.dumps(keyboard, ensure_ascii=False),
    }, {"photo": (filename + extension, content_type or "image/jpeg", bytes(screenshot or b""))}, timeout=35)
    return bool(result)


def answer_callback(callback_query_id, text, show_alert=False):
    return _api("answerCallbackQuery", {
        "callback_query_id": callback_query_id,
        "text": str(text)[:180],
        "show_alert": bool(show_alert),
    })


def edit_review_message(chat_id, message_id, caption, approved):
    return _api("editMessageCaption", {
        "chat_id": chat_id,
        "message_id": message_id,
        "caption": caption[:1024],
        "reply_markup": json.dumps({"inline_keyboard": []}),
    })


def send_rejection_reason_prompt(upload_id):
    if not _token() or not _chat_id():
        return None
    result = _api("sendMessage", {
        "chat_id": _chat_id(),
        "text": (
            "📝 MAYABANDHAN PAYMENT REJECTION REASON\\n"
            f"Request: {upload_id}\\n"
            "Reply directly to this message with the reason. The exact reason will be sent to the user."
        ),
        "reply_markup": json.dumps({"force_reply": True, "input_field_placeholder": "Write the rejection reason"}),
        "disable_web_page_preview": True,
    })
    if not result:
        return None
    return (result.get("result") or {}).get("message_id")


def send_review_notice(text, reply_to_message_id=None):
    if not _token() or not _chat_id():
        return False
    payload = {"chat_id": _chat_id(), "text": str(text)[:900], "disable_web_page_preview": True}
    if reply_to_message_id:
        payload["reply_to_message_id"] = int(reply_to_message_id)
    return bool(_api("sendMessage", payload))
