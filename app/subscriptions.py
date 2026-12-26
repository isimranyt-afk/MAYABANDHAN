"""MAYABANDHAN no-gateway subscription flow.

This module performs heuristic OCR-text matching for user-uploaded payment receipts.
It is intentionally explicit that receipt text matching is not bank-side settlement proof.
"""
import os, re, time, secrets, asyncio, hashlib, subprocess
import threading
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import Response

PLANS = [
    {"id":"monthly","label":"1 Month","days":30,"amount":99},
    {"id":"two_months","label":"2 Months","days":60,"amount":179},
    {"id":"three_months","label":"3 Months","days":90,"amount":249},
    {"id":"six_months","label":"6 Months","days":180,"amount":399},
    {"id":"yearly","label":"1 Year","days":365,"amount":499},
]
PAYEE_NAMES = ("MAYABANDHAN",)
MAX_UPLOAD = 8 * 1024 * 1024
RETENTION = 24 * 60 * 60
WINDOW = 2 * 60 * 60


_RAPID_OCR_ENGINE = None
_RAPID_OCR_LOCK = threading.Lock()
_OCR_AMOUNT_PATTERN = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9,]+(?:\.\d{1,2})?)|"
    r"\b([0-9,]+(?:\.\d{1,2})?)\s*(?:inr|rs\.?|rupees?)\b|"
    r"(?:amount|paid|total)\s*[:#-]?\s*(?:₹|rs\.?|inr)?\s*([0-9,]+(?:\.\d{1,2})?)",
    re.I,
)


def _rapid_ocr_screenshot(raw):
    """Recognize a receipt with RapidOCR's small ONNX Runtime CPU models."""
    global _RAPID_OCR_ENGINE
    import cv2
    import numpy as np
    from rapidocr import RapidOCR

    image = cv2.imdecode(np.frombuffer(bytes(raw), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Uploaded image could not be decoded")
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest > 2200:
        scale = 2200.0 / longest
        image = cv2.resize(image, (max(1, int(width * scale)), max(1, int(height * scale))),
                           interpolation=cv2.INTER_AREA)
    cv2.setNumThreads(1)
    with _RAPID_OCR_LOCK:
        if _RAPID_OCR_ENGINE is None:
            _RAPID_OCR_ENGINE = RapidOCR()
        result = _RAPID_OCR_ENGINE(image)
    lines = getattr(result, "txts", None) if result is not None else None
    return "\n".join(str(line).strip() for line in (lines or ()) if str(line).strip()).strip()


def _tesseract_ocr_screenshot(raw):
    """Compatibility fallback for receipts RapidOCR cannot read completely."""
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng", "--oem", "1", "--psm", "6"],
            input=bytes(raw), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=20, check=False,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
    except FileNotFoundError:
        raise HTTPException(503, "সার্ভারের OCR চালু নেই")
    except subprocess.TimeoutExpired:
        raise HTTPException(422, "স্ক্রিনশট পড়তে বেশি সময় লাগছে; পরিষ্কার ছবি দিয়ে আবার চেষ্টা করুন")
    if result.returncode != 0:
        raise HTTPException(422, "স্ক্রিনশটের তথ্য পড়া যায়নি")
    return result.stdout.decode("utf-8", errors="replace").strip()


def _ocr_screenshot(raw):
    """Use RapidOCR first, with Tesseract only as a recovery pass."""
    rapid_text = ""
    try:
        rapid_text = _rapid_ocr_screenshot(raw)
    except Exception as exc:
        print(f"[SUBSCRIPTION_OCR] RapidOCR unavailable: {type(exc).__name__}: {exc}")

    has_merchant = "MAYABANDHAN" in rapid_text
    has_amount = bool(_OCR_AMOUNT_PATTERN.search(rapid_text))
    if has_merchant and has_amount:
        return rapid_text, "RapidOCR"

    try:
        fallback_text = _tesseract_ocr_screenshot(raw)
    except HTTPException:
        if rapid_text:
            return rapid_text, "RapidOCR"
        raise
    combined = "\n".join(part for part in (rapid_text, fallback_text) if part).strip()
    if not combined:
        raise HTTPException(422, "স্ক্রিনশটের তথ্য পড়া যায়নি")
    return combined, "RapidOCR + Tesseract fallback" if rapid_text else "Tesseract fallback"

def _norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())

def _cleanup(c, folder):
    now = time.time()
    rows = c.execute("SELECT id,screenshot_path FROM subscription_payments WHERE delete_after<=?", (now,)).fetchall()
    for row in rows:
        try:
            Path(row["screenshot_path"]).unlink(missing_ok=True)
        except Exception:
            pass
        c.execute("UPDATE subscription_payments SET screenshot_path='' WHERE id=?", (row["id"],))
    c.execute("DELETE FROM subscription_uploads WHERE delete_after<=?", (now,))
    # Expired temporary session rows are not useful after the upload window.
    c.execute("DELETE FROM subscription_sessions WHERE last_activity<?", (now - 7*24*60*60,))

def _activate(c, uid, plan_id, days, source, source_id):
    now = time.time()
    old = c.execute("SELECT expires_at FROM subscriptions WHERE user_id=?", (uid,)).fetchone()
    start = max(now, float(old["expires_at"])) if old and float(old["expires_at"] or 0) > now else now
    expiry = start + int(days) * 86400
    c.execute("""INSERT INTO subscriptions(user_id,plan_id,started_at,expires_at,source)
        VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        plan_id=excluded.plan_id,started_at=excluded.started_at,expires_at=excluded.expires_at,source=excluded.source""",
        (uid, plan_id, start, expiry, source))
    c.execute("""INSERT INTO subscription_grants(user_id,source,source_id,days,created)
        VALUES(?,?,?,?,?) ON CONFLICT(user_id,source,source_id) DO NOTHING""",
        (uid, source, str(source_id), int(days), now))
    return expiry

def init_schema(db):
    c = db()
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_sessions (
        user_id TEXT PRIMARY KEY, last_activity REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscriptions (
        user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
        expires_at REAL NOT NULL, source TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_payments (
        id TEXT PRIMARY KEY, user_id TEXT NOT NULL, utr TEXT NOT NULL UNIQUE,
        amount INTEGER NOT NULL, recipient TEXT NOT NULL, status TEXT NOT NULL, screenshot_hash TEXT,
        screenshot_path TEXT NOT NULL DEFAULT '', created REAL NOT NULL, delete_after REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_grants (
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        days INTEGER NOT NULL, created REAL NOT NULL,
        PRIMARY KEY(user_id,source,source_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_uploads (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, screenshot_hash TEXT NOT NULL UNIQUE, screenshot_data BYTEA NOT NULL, content_type TEXT NOT NULL, created REAL NOT NULL, delete_after REAL NOT NULL, status TEXT NOT NULL DEFAULT 'pending', failure_reason TEXT NOT NULL DEFAULT '')""")
    c.execute("CREATE INDEX IF NOT EXISTS idx_app_subscription_uploads_user ON subscription_uploads(user_id,created)")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_subscription_payments_hash ON subscription_payments(screenshot_hash)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_subscription_payments_user ON subscription_payments(user_id,created)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_subscriptions_expiry ON subscriptions(expires_at)")
    c.commit()
    c.close()

def purge_expired_screenshots(db):
    c = db()
    try:
        _cleanup(c, None)
        c.commit()
    finally:
        c.close()

async def subscription_cleanup_loop(db):
    while True:
        try:
            purge_expired_screenshots(db)
        except Exception as exc:
            print(f"[SUBSCRIPTION_CLEANUP] {type(exc).__name__}: {exc}")
        await asyncio.sleep(3600)

def create_router(db, require_user, require_admin):
    router = APIRouter()

    @router.get("/api/subscription/plans")
    def subscription_plans(request: Request):
        return {"ok": True, "plans": PLANS, "payee_names": list(PAYEE_NAMES),
                "qr_codes": ["/static/payment-qr-1.jpg", "/static/payment-qr-2.jpg", "/static/payment-qr-3.jpg"]}

    @router.post("/api/subscription/session/{user_id}")
    def subscription_session(user_id: str, request: Request):
        require_user(request, user_id)
        c = db()
        now = time.time()
        c.execute("""INSERT INTO subscription_sessions(user_id,last_activity) VALUES(?,?)
            ON CONFLICT(user_id) DO UPDATE SET last_activity=excluded.last_activity""", (user_id, now))
        c.commit()
        c.close()
        return {"ok": True, "expires_at": now + WINDOW}

    @router.get("/api/subscription/me/{user_id}")
    def subscription_me(user_id: str, request: Request):
        require_user(request, user_id)
        c = db()
        row = c.execute("SELECT plan_id,started_at,expires_at,source FROM subscriptions WHERE user_id=?", (user_id,)).fetchone()
        c.close()
        active = bool(row and float(row["expires_at"] or 0) > time.time())
        return {"ok": True, "active": active, "subscription": dict(row) if row else None}

    @router.post("/api/subscription/upload/{user_id}")
    async def subscription_upload(user_id: str, request: Request,
            screenshot: UploadFile = File(...), ocr_text: str = Form(""), plan_id: str = Form("")):
        require_user(request, user_id)
        raw = await screenshot.read(MAX_UPLOAD + 1)
        if not raw or len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "ছবির সাইজ ৮ MB-এর মধ্যে রাখুন")
        if not (raw.startswith(b"\xff\xd8\xff") or raw.startswith(b"\x89PNG\r\n\x1a\n") or
                (raw.startswith(b"RIFF") and raw[8:12] == b"WEBP") or raw.startswith((b"GIF87a",b"GIF89a")) or raw.startswith(b"BM")):
            raise HTTPException(400, "শুধু JPG, PNG, WEBP বা GIF পেমেন্টের ছবি আপলোড করুন")
        plan = next((p for p in PLANS if p["id"] == plan_id), None)
        if not plan: raise HTTPException(400, "নির্বাচিত Subscription Plan পাওয়া যায়নি")
        text = (ocr_text or "").strip()
        amount_match = re.search(r"(?:₹|rs\.?|inr)\s*([0-9,]+(?:\.\d{1,2})?)|\b([0-9,]+(?:\.\d{1,2})?)\s*(?:inr|rs\.?|rupees?)\b", text, re.I)
        if not amount_match:
            amount_match = re.search(r"(?:amount|paid|total)\s*[:#-]?\s*(?:₹|rs\.?|inr)?\s*([0-9,]+(?:\.\d{1,2})?)", text, re.I)
        if not amount_match: raise HTTPException(422, "স্ক্রিনশট থেকে Amount পড়া যায়নি")
        amount_value = float((amount_match.group(1) or amount_match.group(2)).replace(",",""))
        if round(amount_value,2) != float(plan["amount"]): raise HTTPException(422, "পেমেন্টের Amount নির্বাচিত Plan-এর Amount-এর সঙ্গে মেলেনি")
        amount = int(round(amount_value))
        c=db();now=time.time()
        file_path=None
        try:
            ref="AMOUNT-"+secrets.token_hex(12)
            digest=hashlib.sha256(raw+secrets.token_bytes(16)).hexdigest()
            folder=Path(os.getenv("DATA_DIR","/tmp"))/"subscription-payments";folder.mkdir(parents=True,exist_ok=True)
            file_path=folder/(secrets.token_hex(20)+".img");file_path.write_bytes(raw)
            c.execute("""INSERT INTO subscription_payments(id,user_id,utr,amount,recipient,status,screenshot_hash,screenshot_path,created,delete_after)
                VALUES(?,?,?,?,?,'matched',?,?,?,?)""",
                (secrets.token_hex(16),user_id,ref,amount,"",digest,str(file_path),now,now+RETENTION))
            expiry=_activate(c,user_id,plan["id"],plan["days"],"payment",ref)
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (user_id,"subscription","Subscription Successful","",now,f"subscription:{ref}"))
            c.commit()
            return {"ok":True,"status":"Done","plan":plan,"expires_at":expiry,"message":"Subscription চালু হয়েছে"}
        except Exception:
            c.rollback()
            if file_path:
                try: file_path.unlink(missing_ok=True)
                except Exception: pass
            raise
        finally:
            c.close()



    @router.post("/api/subscription/receipt-upload/{user_id}")
    async def subscription_receipt_upload(user_id: str, request: Request, screenshot: UploadFile = File(...)):
        require_user(request, user_id)
        raw = await screenshot.read(MAX_UPLOAD + 1)
        if not raw or len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "ছবির সাইজ ৮ MB-এর মধ্যে রাখুন")
        mime = None
        if len(raw) >= 3 and raw[0:3] == bytes([255,216,255]): mime = "image/jpeg"
        elif raw.startswith(bytes([137,80,78,71,13,10,26,10])): mime = "image/png"
        elif raw.startswith(b"RIFF") and raw[8:12] == b"WEBP": mime = "image/webp"
        elif raw.startswith((b"GIF87a",b"GIF89a")): mime = "image/gif"
        elif raw.startswith(b"BM"): mime = "image/bmp"
        if not mime:
            raise HTTPException(400, "শুধু JPG, PNG, WEBP, GIF বা BMP পেমেন্টের ছবি আপলোড করুন")
        digest = hashlib.sha256(raw).hexdigest()
        c = db()
        try:
            now = time.time()
            _cleanup(c, None)
            used = c.execute("SELECT 1 FROM subscription_payments WHERE screenshot_hash=? LIMIT 1", (digest,)).fetchone()
            pending = c.execute("SELECT id,status,user_id FROM subscription_uploads WHERE screenshot_hash=?", (digest,)).fetchone()
            if used: raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            if pending:
                if pending["status"] == "pending" and pending["user_id"] == user_id:
                    return {"ok":True,"uploaded":True,"status":"pending","upload_id":pending["id"]}
                raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            upload_id = secrets.token_hex(16)
            c.execute("""INSERT INTO subscription_uploads
                (id,user_id,screenshot_hash,screenshot_data,content_type,created,delete_after,status,failure_reason)
                VALUES(?,?,?,?,?,?,?,'pending','')""",
                (upload_id,user_id,digest,raw,mime,now,now+RETENTION))
            c.commit()
            print(f"[SUBSCRIPTION_UPLOAD] stored upload_id={upload_id} user_id={user_id} bytes={len(raw)}")
            return {"ok":True,"uploaded":True,"status":"pending","upload_id":upload_id}
        finally:
            c.close()

    @router.post("/api/subscription/verify-upload/{user_id}/{upload_id}")
    async def subscription_verify_upload(user_id: str, upload_id: str, request: Request,
            ocr_text: str = Form(""), plan_id: str = Form("")):
        require_user(request, user_id)
        c = db()
        try:
            now = time.time()
            _cleanup(c, None)
            upload = c.execute("SELECT * FROM subscription_uploads WHERE id=? AND user_id=?", (upload_id,user_id)).fetchone()
            if not upload: raise HTTPException(404, "আপলোড করা স্ক্রিনশট পাওয়া যায়নি")
            if upload["status"] != "pending": raise HTTPException(409, "এই স্ক্রিনশটের যাচাই ইতিমধ্যে সম্পন্ন হয়েছে")
            plan = next((p for p in PLANS if p["id"] == plan_id), None)
            if not plan: raise HTTPException(400, "নির্বাচিত Subscription Plan পাওয়া যায়নি")
            # OCR runs on the server from the stored original image; client text is ignored.
            text, ocr_engine = await asyncio.to_thread(_ocr_screenshot, upload["screenshot_data"])
            if len(text)>12000:
                raise HTTPException(422, "স্ক্রিনশটের তথ্য পড়া যায়নি")
            # Require the exact uppercase English merchant name anywhere in OCR text.
            # Prefixes/suffixes and any UPI app/layout are allowed.
            if "MAYABANDHAN" not in text:
                raise HTTPException(422, "প্রাপকের নাম মেলেনি")
            amount_match = re.search(r"(?:₹|rs\.?|inr)\s*([0-9,]+(?:\.\d{1,2})?)|\b([0-9,]+(?:\.\d{1,2})?)\s*(?:inr|rs\.?|rupees?)\b", text, re.I)
            if not amount_match:
                amount_match = re.search(r"(?:amount|paid|total)\s*[:#-]?\s*(?:₹|rs\.?|inr)?\s*([0-9,]+(?:\.\d{1,2})?)", text, re.I)
            if not amount_match:
                raise HTTPException(422, "স্ক্রিনশট থেকে Amount পড়া যায়নি")
            amount_value = float((amount_match.group(1) or amount_match.group(2)).replace(",",""))
            if round(amount_value,2) != float(plan["amount"]):
                raise HTTPException(422, "পেমেন্টের Amount নির্বাচিত Plan-এর Amount-এর সঙ্গে মেলেনি")
            # Require the configured recipient name and exact selected-plan amount.
            amount = int(round(amount_value))
            payment_ref = "AMOUNT-" + upload_id
            payment_hash = hashlib.sha256((str(upload["screenshot_hash"]) + ":" + upload_id).encode()).hexdigest()
            c.execute("""INSERT INTO subscription_payments
                (id,user_id,utr,amount,recipient,status,screenshot_hash,screenshot_path,created,delete_after)
                VALUES(?,?,?,?,?,'matched',?,'',?,?)""",
                (secrets.token_hex(16),user_id,payment_ref,amount,"",payment_hash,now,now+RETENTION))
            expiry = _activate(c,user_id,plan["id"],plan["days"],"payment",payment_ref)
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (user_id,"subscription","Subscription Successful","",now,f"subscription:{upload_id}"))
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (user_id,)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != user_id:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,user_id))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                count = int(paid["n"] or 0)
                for milestone,months in ((3,1),(6,2),(9,3)):
                    if count>=milestone:
                        cur = c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                            VALUES(?,?,?,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                            (referral["referrer_id"],milestone,months,now))
                        if cur.rowcount:
                            _activate(c,referral["referrer_id"],f"referral_{milestone}",months*30,"referral",f"{milestone}:{referral['referrer_id']}")
                            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                                (referral["referrer_id"],"referral_reward","Referral Reward Unlocked","",now,f"referral-reward:{milestone}"))
            c.execute("UPDATE subscription_uploads SET status='verified',failure_reason='' WHERE id=?", (upload_id,))
            c.commit()
            print(f"[SUBSCRIPTION_VERIFY] amount_matched upload_id={upload_id} user_id={user_id} plan={plan['id']} amount={amount}")
            return {"ok":True,"uploaded":True,"status":"verified","plan":plan,"expires_at":expiry,"message":"Subscription চালু হয়েছে","ocr_engine":ocr_engine,"ocr_text":text[:4000]}
        finally:
            c.close()


    @router.get("/api/admin/live-call-config")
    def admin_live_call_config(request: Request):
        require_admin(request)
        has_json = bool(os.getenv("TURN_ICE_SERVERS_JSON","").strip())
        has_metered = bool(os.getenv("METERED_APP_DOMAIN","").strip() and os.getenv("METERED_TURN_API_KEY","").strip())
        return {"turn_configured": has_json or has_metered,
                "turn_json_configured": has_json, "metered_credentials_configured": has_metered}

    @router.get("/api/admin/subscription-uploads")
    def admin_subscription_uploads(request: Request):
        require_admin(request)
        c = db()
        try:
            _cleanup(c,None)
            rows = c.execute("""SELECT p.id,p.user_id,p.created,p.status,p.failure_reason,u.name,p.content_type
                FROM subscription_uploads p LEFT JOIN users u ON u.id=p.user_id
                WHERE p.status='pending' ORDER BY p.created DESC LIMIT 100""").fetchall()
            return {"ok":True,"uploads":[dict(row) for row in rows]}
        finally:
            c.close()

    @router.get("/api/admin/subscription-uploads/{upload_id}/image")
    def admin_subscription_upload_image(upload_id: str, request: Request):
        require_admin(request)
        c = db()
        try:
            row = c.execute("SELECT screenshot_data,content_type FROM subscription_uploads WHERE id=?", (upload_id,)).fetchone()
            if not row or not row["screenshot_data"]: raise HTTPException(404,"স্ক্রিনশট পাওয়া যায়নি")
            return Response(content=bytes(row["screenshot_data"]),media_type=row["content_type"],headers={"Cache-Control":"no-store"})
        finally:
            c.close()

    @router.post("/api/admin/subscription-uploads/{upload_id}/approve")
    def admin_approve_subscription_upload(upload_id: str, request: Request):
        require_admin(request)
        plan_id = request.query_params.get("plan_id","monthly")
        plan = next((p for p in PLANS if p["id"]==plan_id),None)
        if not plan: raise HTTPException(400,"Invalid subscription plan")
        c = db()
        try:
            now = time.time()
            row = c.execute("SELECT user_id,status FROM subscription_uploads WHERE id=?", (upload_id,)).fetchone()
            if not row: raise HTTPException(404,"আপলোড পাওয়া যায়নি")
            if row["status"]!="pending": raise HTTPException(409,"এই আপলোডের রিভিউ সম্পন্ন হয়েছে")
            expiry = _activate(c,row["user_id"],plan["id"],plan["days"],"admin_payment_review",upload_id)
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (row["user_id"],)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != row["user_id"]:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,row["user_id"]))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                count = int(paid["n"] or 0)
                for milestone,months in ((3,1),(6,2),(9,3)):
                    if count>=milestone:
                        cur = c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                            VALUES(?,?,?,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                            (referral["referrer_id"],milestone,months,now))
                        if cur.rowcount:
                            _activate(c,referral["referrer_id"],f"referral_{milestone}",months*30,"referral",f"{milestone}:{referral['referrer_id']}")
            c.execute("UPDATE subscription_uploads SET status='approved',failure_reason='' WHERE id=?", (upload_id,))
            c.commit()
            print(f"[SUBSCRIPTION_REVIEW] admin-approved upload_id={upload_id} user_id={row['user_id']} plan={plan['id']}")
            return {"ok":True,"expires_at":expiry,"plan":plan}
        finally:
            c.close()

    @router.post("/api/admin/subscription-uploads/{upload_id}/reject")
    def admin_reject_subscription_upload(upload_id: str, request: Request):
        require_admin(request)
        c = db()
        try:
            row = c.execute("SELECT status FROM subscription_uploads WHERE id=?", (upload_id,)).fetchone()
            if not row: raise HTTPException(404,"আপলোড পাওয়া যায়নি")
            if row["status"]!="pending": raise HTTPException(409,"এই আপলোডের রিভিউ সম্পন্ন হয়েছে")
            c.execute("UPDATE subscription_uploads SET status='rejected',failure_reason='Admin rejected' WHERE id=?", (upload_id,))
            c.commit()
            return {"ok":True}
        finally:
            c.close()

    @router.get("/api/admin/subscriptions")
    def admin_subscriptions(request: Request):
        require_admin(request)
        c = db()
        now = time.time()
        rows = c.execute("""SELECT s.user_id,s.plan_id,s.started_at,s.expires_at,s.source,u.name
            FROM subscriptions s LEFT JOIN users u ON u.id=s.user_id
            ORDER BY s.expires_at DESC""").fetchall()
        active = sum(1 for row in rows if float(row["expires_at"] or 0) > now)
        c.close()
        return {"ok": True, "total": len(rows), "active": active,
                "subscriptions": [dict(row) for row in rows]}

    @router.post("/api/admin/subscriptions/grant/{user_id}")
    def admin_grant_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        exists = c.execute("SELECT id FROM users WHERE id=?", (user_id,)).fetchone()
        if not exists:
            c.close()
            raise HTTPException(404, "UID পাওয়া যায়নি")
        expiry = _activate(c, user_id, "admin_free_month", 30, "admin", secrets.token_hex(12))
        c.commit()
        c.close()
        return {"ok": True, "expires_at": expiry}

    @router.delete("/api/admin/subscriptions/{user_id}")
    def admin_cancel_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        cur = c.execute("DELETE FROM subscriptions WHERE user_id=?", (user_id,))
        c.commit()
        c.close()
        if not cur.rowcount:
            raise HTTPException(404, "Active subscription পাওয়া যায়নি")
        return {"ok": True}

    return router
