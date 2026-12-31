"""MAYABANDHAN no-gateway subscription flow.

This module performs heuristic OCR-text matching for user-uploaded payment receipts.
It is intentionally explicit that receipt text matching is not bank-side settlement proof.
"""
import os, re, time, secrets, asyncio, hashlib, subprocess, hmac
from datetime import datetime, timezone, timedelta
import threading
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import Response
from .payment_ocr import extract_payment_amount, _DIGITS

PLANS = [
    {"id":"monthly","label":"1 Month","days":30,"amount":99},
    {"id":"two_months","label":"2 Months","days":60,"amount":179},
    {"id":"three_months","label":"3 Months","days":90,"amount":249},
    {"id":"six_months","label":"6 Months","days":180,"amount":399},
    {"id":"yearly","label":"1 Year","days":365,"amount":499,"tier":"normal"},
    {"id":"pro_monthly","label":"Pro · 1 Month","days":30,"amount":198,"tier":"pro"},
    {"id":"pro_two_months","label":"Pro · 2 Months","days":60,"amount":358,"tier":"pro"},
    {"id":"pro_three_months","label":"Pro · 3 Months","days":90,"amount":498,"tier":"pro"},
    {"id":"pro_six_months","label":"Pro · 6 Months","days":180,"amount":798,"tier":"pro"},
    {"id":"pro_yearly","label":"Pro · 1 Year","days":365,"amount":998,"tier":"pro"},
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

    has_merchant = _norm("MAYABANDHAN") in _norm(rapid_text)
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


def _extract_utr(text):
    """Extract a transaction reference only when OCR labels it as a UTR/UPI ID."""
    value = str(text or "").translate(_DIGITS)
    patterns = (
        r"\bUTR(?:\s*(?:NO|NUMBER)\.?)?\s*[:#-]?\s*([A-Z0-9]{8,30})\b",
        r"\bUPI\s+(?:TRANSACTION\s+ID|REF(?:ERENCE)?\s+NO\.?)\s*[:#-]?\s*([A-Z0-9]{8,30})\b",
        r"\bTRANSACTION\s+ID\s*[:#-]?\s*([A-Z0-9]{8,30})\b",
        r"\bBANK\s+REF(?:ERENCE)?\s+NO\.?\s*[:#-]?\s*([A-Z0-9]{8,30})\b",
    )
    for pattern in patterns:
        match = re.search(pattern, value, re.I)
        if match:
            return match.group(1).upper()
    return None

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


def _ensure_pro_period_schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS pro_subscription_periods (
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")


def _restore_current_pro_start(c, now=None):
    """Repair legacy Pro rows whose start was overwritten by a queued renewal."""
    stamp = time.time() if now is None else float(now)
    c.execute("""UPDATE subscriptions SET started_at=(
            SELECT MIN(p.starts_at) FROM pro_subscription_periods p
            WHERE p.user_id=subscriptions.user_id AND p.starts_at<=? AND p.ends_at>?
              AND (p.revoked_at IS NULL OR p.revoked_at>?)
        )
        WHERE substr(plan_id,1,4)='pro_' AND started_at>?
          AND EXISTS (SELECT 1 FROM pro_subscription_periods p
              WHERE p.user_id=subscriptions.user_id AND p.starts_at<=? AND p.ends_at>?
                AND (p.revoked_at IS NULL OR p.revoked_at>?))""",
        (stamp, stamp, stamp, stamp, stamp, stamp, stamp))


def _activate(c, uid, plan_id, days, source, source_id):
    now = time.time()
    # Claim the grant first so duplicate or concurrent processing cannot extend twice.
    claim = c.execute("""INSERT INTO subscription_grants(user_id,source,source_id,days,created)
        VALUES(?,?,?,?,?) ON CONFLICT(user_id,source,source_id) DO NOTHING""",
        (uid, source, str(source_id), int(days), now))
    if claim.rowcount != 1:
        existing = c.execute("SELECT expires_at FROM subscriptions WHERE user_id=?", (uid,)).fetchone()
        return float(existing["expires_at"] or 0) if existing else None

    old = c.execute("SELECT plan_id,started_at,expires_at,source FROM subscriptions WHERE user_id=?", (uid,)).fetchone()
    old_active = bool(old and float(old["expires_at"] or 0) > now)
    if str(plan_id).startswith("pro_"):
        # Preserve the remaining Normal entitlement before switching the active row to Pro.
        if old_active and not str(old["plan_id"] or "").startswith("pro_"):
            c.execute("""INSERT INTO subscription_pro_backups(user_id,plan_id,started_at,expires_at,source)
                VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO NOTHING""",
                (uid, old["plan_id"], old["started_at"], old["expires_at"], old["source"]))
        elif not old_active:
            c.execute("DELETE FROM subscription_pro_backups WHERE user_id=?", (uid,))
    start = max(now, float(old["expires_at"])) if old_active else now
    expiry = start + int(days) * 86400
    # When an active Pro plan is extended, keep its original start timestamp so
    # current Pro identity remains active while the new interval is queued.
    row_start = (float(old["started_at"]) if old_active
                 and str(old["plan_id"] or "").startswith("pro_")
                 and str(plan_id).startswith("pro_") else start)
    c.execute("""INSERT INTO subscriptions(user_id,plan_id,started_at,expires_at,source)
        VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        plan_id=excluded.plan_id,started_at=excluded.started_at,expires_at=excluded.expires_at,source=excluded.source""",
        (uid, plan_id, row_start, expiry, source))
    if str(plan_id).startswith("pro_"):
        _ensure_pro_period_schema(c)
        c.execute("""INSERT INTO pro_subscription_periods(user_id,source,source_id,starts_at,ends_at,revoked_at)
            VALUES(?,?,?,?,?,NULL) ON CONFLICT(user_id,source,source_id) DO NOTHING""",
            (uid, source, str(source_id), start, expiry))
    return expiry


def _cancel_pro_subscription(c, uid, now=None):
    """Cancel Pro and restore any still-valid Normal time that was active before Pro."""
    stamp = time.time() if now is None else float(now)
    current = c.execute("SELECT plan_id FROM subscriptions WHERE user_id=?", (uid,)).fetchone()
    if not current or not str(current["plan_id"] or "").startswith("pro_"):
        return False
    # Revoke all queued/current Pro periods at this instant. Past overlap remains historical.
    _ensure_pro_period_schema(c)
    c.execute("UPDATE pro_subscription_periods SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
              (stamp, uid))
    backup = c.execute("""SELECT plan_id,started_at,expires_at,source
        FROM subscription_pro_backups WHERE user_id=?""", (uid,)).fetchone()
    if backup and float(backup["expires_at"] or 0) > stamp:
        c.execute("""UPDATE subscriptions SET plan_id=?,started_at=?,expires_at=?,source=?
            WHERE user_id=?""",
            (backup["plan_id"], backup["started_at"], backup["expires_at"], backup["source"], uid))
    else:
        c.execute("DELETE FROM subscriptions WHERE user_id=?", (uid,))
    c.execute("DELETE FROM subscription_pro_backups WHERE user_id=?", (uid,))
    return True


def public_subscription_state(c, user_id, now=None):
    """Return the server-authoritative active tier and expiry for public profile rendering."""
    stamp = time.time() if now is None else float(now)
    row = c.execute("SELECT plan_id,started_at,expires_at FROM subscriptions WHERE user_id=?", (str(user_id),)).fetchone()
    if not row or float(row["expires_at"] or 0) <= stamp:
        return {"pro_active": False, "pro_expires_at": None, "subscription_tier": "normal"}
    if str(row["plan_id"] or "").startswith("pro_") and float(row["started_at"] or 0) > stamp:
        # Pro is queued behind an existing Normal entitlement and is not active yet.
        return {"pro_active": False, "pro_expires_at": None, "subscription_tier": "normal"}
    plan_id = str(row["plan_id"] or "")
    is_pro = plan_id.startswith("pro_")
    return {"pro_active": is_pro, "pro_expires_at": float(row["expires_at"]) if is_pro else None,
            "subscription_tier": "pro" if is_pro else "normal"}



def pro_active_during_month(c, user_id, month_key, now=None):
    """Whether Pro was actually active at any moment in an IST calendar month."""
    stamp = time.time() if now is None else float(now)
    try:
        year, month = (int(part) for part in str(month_key).split("-", 1))
        if month < 1 or month > 12:
            return False
    except (TypeError, ValueError):
        return False
    ist = timezone(timedelta(hours=5, minutes=30))
    month_start = datetime(year, month, 1, tzinfo=ist).timestamp()
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    month_end = datetime(next_year, next_month, 1, tzinfo=ist).timestamp()
    _ensure_pro_period_schema(c)
    row = c.execute("""SELECT 1 FROM pro_subscription_periods
        WHERE user_id=? AND starts_at<? AND starts_at<=? AND ends_at>?
          AND (revoked_at IS NULL OR revoked_at>?)
          AND (revoked_at IS NULL OR starts_at<revoked_at)
        LIMIT 1""", (str(user_id), month_end, stamp, month_start, month_start)).fetchone()
    return bool(row)

def grant_referral_rewards(c, referrer_id, paid_count=None, now=None):
    """Grant one free 30-day extension for every three verified paid referrals."""
    stamp = time.time() if now is None else float(now)
    if paid_count is None:
        row = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL",
                        (referrer_id,)).fetchone()
        paid_count = int(row["n"] or 0)
    granted = 0
    for milestone in range(3, int(paid_count) + 1, 3):
        c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
            VALUES(?,?,1,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
            (referrer_id, milestone, stamp))
        # Older versions could create a reward-ledger credit without activating it.
        # Normalize the ledger to one month per milestone and backfill only missing grants.
        c.execute("UPDATE referral_reward_ledger SET months=1 WHERE user_id=? AND milestone=?",
                  (referrer_id, milestone))
        source_id = f"{milestone}:{referrer_id}"
        existing_grant = c.execute("""SELECT 1 FROM subscription_grants
            WHERE user_id=? AND source='referral' AND source_id=?""",
            (referrer_id, source_id)).fetchone()
        if not existing_grant:
            _activate(c, referrer_id, f"referral_{milestone}", 30, "referral", source_id)
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (referrer_id, "referral_reward", "Referral Reward Unlocked", "", stamp,
                 f"referral-reward:{milestone}"))
            granted += 1
    return granted

def init_schema(db):
    c = db()
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_sessions (
        user_id TEXT PRIMARY KEY, last_activity REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscriptions (
        user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
        expires_at REAL NOT NULL, source TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_pro_backups (
        user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
        expires_at REAL NOT NULL, source TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS pro_subscription_periods (
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    # Backfill the currently active Pro entitlement; historical grants remain represented
    # by future grants from this point onward and existing saved point colors.
    c.execute("""INSERT INTO pro_subscription_periods(user_id,source,source_id,starts_at,ends_at,revoked_at)
        SELECT s.user_id,s.source,'legacy-current',s.started_at,s.expires_at,NULL
        FROM subscriptions s
        WHERE substr(s.plan_id,1,4)='pro_'
          AND NOT EXISTS (SELECT 1 FROM pro_subscription_periods p WHERE p.user_id=s.user_id)
        ON CONFLICT(user_id,source,source_id) DO NOTHING""")
    # Repair legacy Pro rows whose start was overwritten by a queued renewal.
    _restore_current_pro_start(c)
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_payments (
        id TEXT PRIMARY KEY, user_id TEXT NOT NULL, utr TEXT NOT NULL UNIQUE,
        amount INTEGER NOT NULL, recipient TEXT NOT NULL, status TEXT NOT NULL, screenshot_hash TEXT,
        screenshot_path TEXT NOT NULL DEFAULT '', created REAL NOT NULL, delete_after REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS telegram_payment_rejection_prompts (upload_id TEXT PRIMARY KEY, chat_id TEXT NOT NULL, prompt_message_id TEXT NOT NULL, created REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_grants (
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        days INTEGER NOT NULL, created REAL NOT NULL,
        PRIMARY KEY(user_id,source,source_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS subscription_uploads (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, screenshot_hash TEXT NOT NULL UNIQUE, screenshot_data BYTEA NOT NULL, content_type TEXT NOT NULL, created REAL NOT NULL, delete_after REAL NOT NULL, status TEXT NOT NULL DEFAULT 'pending', failure_reason TEXT NOT NULL DEFAULT '', requested_plan_id TEXT NOT NULL DEFAULT '', telegram_notified_at REAL)""")
    migrations = (("requested_plan_id", "TEXT NOT NULL DEFAULT ''"), ("telegram_notified_at", "REAL"))
    if os.getenv("DATABASE_URL", "").strip():
        # PostgreSQL marks the whole transaction failed when a duplicate-column
        # ALTER raises, even if Python catches the exception. IF NOT EXISTS keeps
        # this additive migration safe on every startup.
        for column, definition in migrations:
            c.execute(f"ALTER TABLE subscription_uploads ADD COLUMN IF NOT EXISTS {column} {definition}")
    else:
        # SQLite has no ADD COLUMN IF NOT EXISTS on all supported versions.
        for column, definition in migrations:
            try:
                c.execute(f"ALTER TABLE subscription_uploads ADD COLUMN {column} {definition}")
            except Exception:
                pass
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

def _telegram_review_upload(db, upload_id, action, rejection_reason=""):
    """Apply Telegram admin review with the same subscription grant ledger as Admin Panel."""
    c = db()
    try:
        row = c.execute("""SELECT p.user_id,p.status,p.requested_plan_id
            FROM subscription_uploads p WHERE p.id=?""", (upload_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Payment request not found")
        if row["status"] != "pending":
            raise HTTPException(409, "This payment request was already reviewed")
        now = time.time()
        if action == "approve":
            plan = next((p for p in PLANS if p["id"] == row["requested_plan_id"]), None)
            if not plan:
                raise HTTPException(422, "Selected plan is missing; review this request in Admin Panel")
            expiry = _activate(c, row["user_id"], plan["id"], plan["days"], "admin_payment_review", upload_id)
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (row["user_id"],"subscription","Subscription Approved","আপনার পেমেন্ট অনুমোদিত হয়েছে এবং নির্বাচিত Subscription চালু হয়েছে।",now,f"admin-subscription-approved:{upload_id}"))
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (row["user_id"],)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != row["user_id"]:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,row["user_id"]))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                grant_referral_rewards(c, referral["referrer_id"], int(paid["n"] or 0), now)
            c.execute("UPDATE subscription_uploads SET status='approved',failure_reason='' WHERE id=? AND status='pending'", (upload_id,))
            c.commit()
            return {"ok": True, "message": "Payment confirmed; subscription activated"}
        reason=str(rejection_reason or "").strip()[:700]
        if not reason:
            raise HTTPException(422, "Admin rejection reason is required")
        c.execute("UPDATE subscription_uploads SET status='rejected',failure_reason=? WHERE id=? AND status='pending'", (reason,upload_id))
        c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
            VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
            (row["user_id"],"subscription_rejected","Subscription Review Update",reason,now,f"admin-subscription-rejected:{upload_id}"))
        c.commit()
        return {"ok": True, "message": "Payment rejected"}
    finally:
        c.close()


def create_router(db, require_user, require_admin, public_uid_map=None):
    router = APIRouter()

    def resolve_admin_user_id(value):
        raw = str(value or '').strip()
        if len(raw) == 6 and raw.isdigit() and public_uid_map is not None:
            connection = db()
            try:
                mapping = public_uid_map(connection)
                return next((user_id for user_id, public_uid in mapping.items() if str(public_uid) == raw), None)
            finally:
                connection.close()
        return raw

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
        now = time.time()
        active = bool(row and float(row["expires_at"] or 0) > now)
        plan_id = str(row["plan_id"] or "") if row else ""
        pro_active = bool(active and plan_id.startswith("pro_")
                          and float(row["started_at"] or 0) <= now)
        return {"ok": True, "active": active, "subscription": dict(row) if row else None,
                "pro_active": pro_active,
                "tier": "pro" if pro_active else ("normal" if active else "free"),
                "pro_expires_at": float(row["expires_at"]) if pro_active else None}

    @router.post("/api/subscription/upload/{user_id}")
    async def subscription_upload(user_id: str, request: Request,
            screenshot: UploadFile = File(...), ocr_text: str = Form(""), plan_id: str = Form("")):
        # Legacy endpoint trusted client-supplied OCR text and could bypass receipt verification.
        require_user(request, user_id)
        raise HTTPException(410, "নিরাপদ Screenshot Verification ব্যবহার করুন")

    @router.post("/api/subscription/process-receipt/{user_id}")
    async def subscription_process_receipt(user_id: str, request: Request,
            screenshot: UploadFile = File(...), plan_id: str = Form("")):
        """Store, OCR-verify and activate in one server request so navigation after upload cannot interrupt the verification step."""
        require_user(request, user_id)
        plan = next((p for p in PLANS if p["id"] == plan_id), None)
        if not plan:
            raise HTTPException(400, "নির্বাচিত Subscription Plan পাওয়া যায়নি")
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
            # Payment verification is based only on MAYABANDHAN recipient name and exact selected-plan amount.
            used = c.execute("SELECT 1 FROM subscription_payments WHERE screenshot_hash=? LIMIT 1", (digest,)).fetchone()
            pending = c.execute("SELECT id,status,user_id,telegram_notified_at FROM subscription_uploads WHERE screenshot_hash=?", (digest,)).fetchone()
            if used:
                raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            if pending:
                if pending["status"] == "pending" and pending["user_id"] == user_id:
                    if pending["telegram_notified_at"]:
                        raise HTTPException(409, "এই পেমেন্ট প্রমাণ অ্যাডমিন রিভিউয়ের অপেক্ষায় আছে। সিদ্ধান্ত না আসা পর্যন্ত অপেক্ষা করুন।")
                    upload_id = pending["id"]
                else:
                    raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            else:
                upload_id = secrets.token_hex(16)
                c.execute("""INSERT INTO subscription_uploads
                    (id,user_id,screenshot_hash,screenshot_data,content_type,created,delete_after,status,failure_reason)
                    VALUES(?,?,?,?,?,?,?,'pending','')""",
                    (upload_id,user_id,digest,raw,mime,now,now+RETENTION))
                c.commit()
            c.execute("UPDATE subscription_uploads SET requested_plan_id=? WHERE id=? AND status='pending'", (plan_id,upload_id))
            upload = c.execute("SELECT * FROM subscription_uploads WHERE id=? AND user_id=?", (upload_id,user_id)).fetchone()
            text, ocr_engine = await asyncio.to_thread(_ocr_screenshot, upload["screenshot_data"])
            if len(text) > 12000:
                raise HTTPException(422, "স্ক্রিনশটের তথ্য পড়া যায়নি")
            if _norm("MAYABANDHAN") not in _norm(text):
                raise HTTPException(422, "প্রাপকের নাম মেলেনি")
            parsed_amount = extract_payment_amount(text)
            if parsed_amount is None:
                raise HTTPException(422, "স্ক্রিনশট থেকে Amount পড়া যায়নি")
            amount_value = float(parsed_amount)
            if round(amount_value,2) != float(plan["amount"]):
                raise HTTPException(422, "পেমেন্টের Amount নির্বাচিত Plan-এর Amount-এর সঙ্গে মেলেনি")
            amount = int(round(amount_value))
            payment_ref = "SCREENSHOT-" + str(upload["screenshot_hash"])[:40]
            payment_hash = str(upload["screenshot_hash"])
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
                grant_referral_rewards(c, referral["referrer_id"], count, now)
            c.execute("UPDATE subscription_uploads SET status='verified',failure_reason='' WHERE id=?", (upload_id,))
            c.commit()
            print(f"[SUBSCRIPTION_PROCESS] verified upload_id={upload_id} user_id={user_id} plan={plan['id']} amount={amount}")
            return {"ok":True,"uploaded":True,"status":"verified","plan":plan,"expires_at":expiry,"message":"Subscription চালু হয়েছে","ocr_engine":ocr_engine,"ocr_text":text[:4000]}
        except HTTPException as exc:
            try:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE user_id=? AND screenshot_hash=? AND status='pending'", (str(exc.detail)[:300],user_id,digest))
                alert = c.execute("""SELECT p.id,p.user_id,p.requested_plan_id,p.screenshot_data,p.content_type,u.name
                    FROM subscription_uploads p LEFT JOIN users u ON u.id=p.user_id
                    WHERE p.user_id=? AND p.screenshot_hash=? AND p.status='pending'""", (user_id,digest)).fetchone()
                claimed = False
                if alert:
                    claim = c.execute("UPDATE subscription_uploads SET telegram_notified_at=? WHERE id=? AND telegram_notified_at IS NULL", (time.time(),alert["id"]))
                    claimed = claim.rowcount == 1
                c.commit()
                if alert and claimed:
                    from .telegram_payments import send_payment_alert
                    sent = await asyncio.to_thread(send_payment_alert, alert["id"], user_id, alert["name"], alert["requested_plan_id"], locals().get("amount_value"), str(exc.detail), alert["screenshot_data"], alert["content_type"])
                    if not sent:
                        c.execute("UPDATE subscription_uploads SET telegram_notified_at=NULL WHERE id=? AND status='pending'", (alert["id"],))
                        c.commit()
            except Exception as notify_error:
                print(f"[TELEGRAM_PAYMENT_ALERT] failed: {type(notify_error).__name__}: {notify_error}")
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
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (user_id,"payment_submitted","Payment Request Submitted","",now,f"payment-submitted:{upload_id}"))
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
            if upload["telegram_notified_at"]:
                raise HTTPException(409, "এই পেমেন্ট প্রমাণ অ্যাডমিন রিভিউয়ের অপেক্ষায় আছে। সিদ্ধান্ত না আসা পর্যন্ত অপেক্ষা করুন।")
            plan = next((p for p in PLANS if p["id"] == plan_id), None)
            if not plan: raise HTTPException(400, "নির্বাচিত Subscription Plan পাওয়া যায়নি")
            # Payment verification is based only on MAYABANDHAN recipient name and exact selected-plan amount.

            # OCR runs on the server from the stored original image; client text is ignored.
            text, ocr_engine = await asyncio.to_thread(_ocr_screenshot, upload["screenshot_data"])
            if len(text)>12000:
                raise HTTPException(422, "স্ক্রিনশটের তথ্য পড়া যায়নি")
            if _norm("MAYABANDHAN") not in _norm(text):
                raise HTTPException(422, "প্রাপকের নাম মেলেনি")
            parsed_amount = extract_payment_amount(text)
            if parsed_amount is None:
                raise HTTPException(422, "স্ক্রিনশট থেকে Amount পড়া যায়নি")
            amount_value = float(parsed_amount)
            if round(amount_value,2) != float(plan["amount"]):
                raise HTTPException(422, "পেমেন্টের Amount নির্বাচিত Plan-এর Amount-এর সঙ্গে মেলেনি")
            amount = int(round(amount_value))
            # As requested: receipt OCR validation uses only the exact plan amount
            # and MAYABANDHAN payee name. Success/Pending labels, "Others by",
            # and OCR-read UTR text are deliberately ignored.
            # The original screenshot hash remains the duplicate-use guard.
            payment_ref = "SCREENSHOT-" + str(upload["screenshot_hash"])[:40]
            payment_hash = str(upload["screenshot_hash"])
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
                grant_referral_rewards(c, referral["referrer_id"], count, now)
            c.execute("UPDATE subscription_uploads SET status='verified',failure_reason='' WHERE id=?", (upload_id,))
            c.commit()
            print(f"[SUBSCRIPTION_VERIFY] amount_matched upload_id={upload_id} user_id={user_id} plan={plan['id']} amount={amount}")
            return {"ok":True,"uploaded":True,"status":"verified","plan":plan,"expires_at":expiry,"message":"Subscription চালু হয়েছে","ocr_engine":ocr_engine,"ocr_text":text[:4000]}
        finally:
            c.close()


    @router.get("/health/keepalive")
    def telegram_keepalive():
        """Lightweight inbound endpoint called by the external 10-minute GitHub schedule."""
        from .telegram_payments import send_alive
        sent = send_alive()
        return {"ok": True, "telegram_notified": bool(sent)}

    @router.post("/api/telegram/payment-webhook")
    async def telegram_payment_webhook(request: Request):
        from .telegram_payments import webhook_secret, answer_callback, edit_review_message, ensure_webhook
        expected = webhook_secret()
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not expected or not hmac.compare_digest(expected, supplied):
            raise HTTPException(403, "Forbidden")
        ensure_webhook()
        try:
            update = await request.json()
        except Exception:
            return {"ok": True}
        allowed_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        incoming = update.get("message") if isinstance(update, dict) else None
        if incoming:
            incoming_chat = incoming.get("chat") or {}
            if str(incoming_chat.get("id", "")) != allowed_chat:
                return {"ok": True}
            reply = incoming.get("reply_to_message") or {}
            prompt_id = reply.get("message_id")
            reason = str(incoming.get("text") or "").strip()
            if prompt_id and reason:
                c = db()
                try:
                    pending = c.execute("SELECT upload_id FROM telegram_payment_rejection_prompts WHERE chat_id=? AND prompt_message_id=?",
                                        (allowed_chat, str(prompt_id))).fetchone()
                    if pending:
                        result = _telegram_review_upload(db, pending["upload_id"], "reject", reason)
                        c.execute("DELETE FROM telegram_payment_rejection_prompts WHERE upload_id=?", (pending["upload_id"],))
                        c.commit()
                        from .telegram_payments import send_review_notice
                        send_review_notice("❌ Payment rejected. The exact reason was saved and sent to the user.", prompt_id)
                finally:
                    c.close()
            return {"ok": True}
        callback = update.get("callback_query") if isinstance(update, dict) else None
        if not callback:
            return {"ok": True}
        message = callback.get("message") or {}
        chat = message.get("chat") or {}
        if str(chat.get("id", "")) != allowed_chat:
            answer_callback(callback.get("id", ""), "Not authorized", True)
            return {"ok": True}
        parts = str(callback.get("data") or "").split(":")
        if len(parts) != 3 or parts[0] != "maya_pay" or parts[1] not in ("approve", "reject"):
            answer_callback(callback.get("id", ""), "Invalid action", True)
            return {"ok": True}
        try:
            if parts[1] == "reject":
                from .telegram_payments import send_rejection_reason_prompt
                prompt_id = send_rejection_reason_prompt(parts[2])
                if not prompt_id:
                    answer_callback(callback.get("id", ""), "Could not request a rejection reason", True)
                    return {"ok": True}
                c = db()
                try:
                    c.execute("""INSERT INTO telegram_payment_rejection_prompts(upload_id,chat_id,prompt_message_id,created)
                        VALUES(?,?,?,?) ON CONFLICT(upload_id) DO UPDATE SET
                        chat_id=excluded.chat_id,prompt_message_id=excluded.prompt_message_id,created=excluded.created""",
                        (parts[2], allowed_chat, str(prompt_id), time.time()))
                    c.commit()
                finally:
                    c.close()
                answer_callback(callback.get("id", ""), "Reply with the rejection reason", False)
                old_caption = str(message.get("caption") or "").split("\\nStatus:")[0]
                edit_review_message(chat.get("id"), message.get("message_id"), old_caption + "\\nStatus: ⏳ WAITING FOR ADMIN REJECTION REASON", False)
                return {"ok": True}
            result = _telegram_review_upload(db, parts[2], "approve")
            answer_callback(callback.get("id", ""), result["message"], not result["ok"])
            if result["ok"]:
                old_caption = str(message.get("caption") or "").split("\\nStatus:")[0]
                edit_review_message(chat.get("id"), message.get("message_id"), old_caption + "\\nStatus: ✅ APPROVED — subscription activated", True)
        except HTTPException as exc:
            answer_callback(callback.get("id", ""), str(exc.detail), True)
        except Exception as exc:
            print(f"[TELEGRAM_PAYMENT_REVIEW] {type(exc).__name__}: {exc}")
            answer_callback(callback.get("id", ""), "Review failed. Please use Admin Panel.", True)
        return {"ok": True}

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
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (row["user_id"],"subscription","Subscription Approved","",now,f"admin-subscription-approved:{upload_id}"))
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (row["user_id"],)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != row["user_id"]:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,row["user_id"]))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                count = int(paid["n"] or 0)
                grant_referral_rewards(c, referral["referrer_id"], count, now)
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
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (row["user_id"],"subscription_rejected","Subscription Review Update","আপনার পেমেন্ট রিভিউ অনুমোদিত হয়নি। Help & Support-এ যোগাযোগ করুন।",time.time(),f"admin-subscription-rejected:{upload_id}"))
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

    @router.get("/api/admin/subscriptions/user/{user_id}")
    def admin_subscription_user_lookup(user_id: str, request: Request):
        require_admin(request)
        c = db()
        try:
            resolved_user_id = resolve_admin_user_id(user_id)
            if not resolved_user_id:
                raise HTTPException(404, "এই UID-এর কোনো অ্যাকাউন্ট পাওয়া যায়নি")
            row = c.execute("""SELECT u.id,u.name,s.plan_id,s.started_at,s.expires_at,s.source
                FROM users u LEFT JOIN subscriptions s ON s.user_id=u.id
                WHERE u.id=?""", (resolved_user_id,)).fetchone()
            if not row:
                raise HTTPException(404, "এই UID-এর কোনো অ্যাকাউন্ট পাওয়া যায়নি")
            data = dict(row)
            subscription = None
            if data.get("plan_id") is not None:
                subscription = {
                    "plan_id": data["plan_id"],
                    "started_at": data["started_at"],
                    "expires_at": data["expires_at"],
                    "source": data["source"],
                }
            return {
                "ok": True,
                "user": {"id": data["id"], "name": data["name"]},
                "subscription": subscription,
                "active": bool(subscription and float(data["expires_at"] or 0) > time.time()),
            }
        finally:
            c.close()

    @router.post("/api/admin/subscriptions/grant/{user_id}")
    def admin_grant_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        resolved_user_id = resolve_admin_user_id(user_id)
        exists = c.execute("SELECT id FROM users WHERE id=?", (resolved_user_id,)).fetchone() if resolved_user_id else None
        if not exists:
            c.close()
            raise HTTPException(404, "UID পাওয়া যায়নি")
        plan_id = str(request.query_params.get("plan_id") or "monthly")
        plan = next((item for item in PLANS if item["id"] == plan_id), None)
        if not plan:
            c.close()
            raise HTTPException(422, "Invalid subscription plan")
        grant_id=secrets.token_hex(12)
        expiry = _activate(c, resolved_user_id, plan["id"], plan["days"], "admin", grant_id)
        c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
            VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
            (resolved_user_id,"subscription","Subscription Activated","Admin has added a subscription to your account.",time.time(),f"admin-subscription-grant:{grant_id}"))
        c.commit()
        c.close()
        return {"ok": True, "plan_id": plan["id"], "expires_at": expiry}

    @router.delete("/api/admin/subscriptions/pro/{user_id}")
    def admin_cancel_pro_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        resolved_user_id = resolve_admin_user_id(user_id)
        if not resolved_user_id or not _cancel_pro_subscription(c, resolved_user_id):
            c.close()
            raise HTTPException(404, "Active Pro subscription পাওয়া যায়নি")
        now = time.time()
        c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
            VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
            (resolved_user_id,"subscription_cancelled","Pro Subscription Cancelled","আপনার Pro Subscription Admin থেকে বাতিল করা হয়েছে।",now,f"admin-pro-cancel:{secrets.token_hex(8)}"))
        c.commit()
        c.close()
        return {"ok": True}

    @router.delete("/api/admin/subscriptions/{user_id}")
    def admin_cancel_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        resolved_user_id = resolve_admin_user_id(user_id)
        if not resolved_user_id:
            c.close()
            raise HTTPException(404, "UID পাওয়া যায়নি")
        cur = c.execute("DELETE FROM subscriptions WHERE user_id=?", (resolved_user_id,))
        if cur.rowcount:
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (resolved_user_id,"subscription_cancelled","Subscription Cancelled","আপনার Subscription Admin থেকে বাতিল করা হয়েছে।",time.time(),f"admin-subscription-cancel:{int(time.time())}"))
        c.commit()
        c.close()
        if not cur.rowcount:
            raise HTTPException(404, "Active subscription পাওয়া যায়নি")
        return {"ok": True}

    return router
