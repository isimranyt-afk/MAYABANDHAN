"""MAYABANDHAN no-gateway subscription flow.

This module performs heuristic OCR-text matching for user-uploaded payment receipts.
It is intentionally explicit that receipt text matching is not bank-side settlement proof.
"""
import os, re, time, secrets, asyncio, hashlib
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form

PLANS = [
    {"id":"monthly","label":"1 Month","days":30,"amount":99},
    {"id":"two_months","label":"2 Months","days":60,"amount":179},
    {"id":"three_months","label":"3 Months","days":90,"amount":249},
    {"id":"six_months","label":"6 Months","days":180,"amount":399},
    {"id":"yearly","label":"1 Year","days":365,"amount":499},
]
PAYEE_NAMES = ("MAYABANDHAN", "IMRAN SHOP", "IMRAN SEKH")
MAX_UPLOAD = 8 * 1024 * 1024
RETENTION = 24 * 60 * 60
WINDOW = 2 * 60 * 60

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

    @router.post("/api/subscription/upload-pending/{user_id}")
    async def subscription_upload_pending(user_id: str, request: Request,
            screenshot: UploadFile = File(...)):
        """Persist the selected receipt before browser OCR starts."""
        require_user(request, user_id)
        raw = await screenshot.read(MAX_UPLOAD + 1)
        if not raw or len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "ছবির সাইজ ৮ MB-এর মধ্যে রাখুন")
        image_signatures = (
            raw.startswith(b"\\xff\\xd8\\xff"),
            raw.startswith(b"\\x89PNG\\r\\n\\x1a\\n"),
            raw.startswith(b"RIFF") and raw[8:12] == b"WEBP",
            raw.startswith((b"GIF87a", b"GIF89a")),
            raw.startswith(b"BM"),
        )
        if not any(image_signatures):
            raise HTTPException(400, "শুধু JPG, PNG, WEBP বা GIF পেমেন্টের ছবি আপলোড করুন")
        c = db()
        now = time.time()
        try:
            _cleanup(c, None)
            session = c.execute("SELECT last_activity FROM subscription_sessions WHERE user_id=?", (user_id,)).fetchone()
            if not session or now - float(session["last_activity"]) > WINDOW:
                raise HTTPException(410, "Subscription পেজের ২ ঘণ্টার সময় শেষ হয়েছে")
            screenshot_hash = hashlib.sha256(raw).hexdigest()
            existing = c.execute(
                "SELECT id,user_id,status FROM subscription_payments WHERE screenshot_hash=?",
                (screenshot_hash,)
            ).fetchone()
            if existing:
                if existing["user_id"] == user_id and existing["status"] == "pending":
                    return {"ok": True, "payment_id": existing["id"], "status": "pending", "already_uploaded": True}
                raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            folder = Path(os.getenv("DATA_DIR", "/tmp")) / "subscription-payments"
            folder.mkdir(parents=True, exist_ok=True)
            payment_id = secrets.token_hex(16)
            file_path = folder / (secrets.token_hex(20) + ".img")
            file_path.write_bytes(raw)
            try:
                c.execute("""INSERT INTO subscription_payments
                    (id,user_id,utr,amount,recipient,status,screenshot_hash,screenshot_path,created,delete_after)
                    VALUES(?,?,?,0,'','pending',?,?,?,?)""",
                    (payment_id, user_id, "PENDING:" + screenshot_hash, screenshot_hash,
                     str(file_path), now, now + RETENTION))
                c.commit()
            except Exception:
                c.rollback()
                file_path.unlink(missing_ok=True)
                raise
            print(f"[SUBSCRIPTION_UPLOAD] screenshot saved pending payment_id={payment_id} bytes={len(raw)}")
            return {"ok": True, "payment_id": payment_id, "status": "pending", "uploaded": True}
        finally:
            c.close()

    @router.post("/api/subscription/upload/{user_id}")
    async def subscription_upload(user_id: str, request: Request,
            screenshot: UploadFile = File(...), ocr_text: str = Form("")):
        require_user(request, user_id)
        # Android document providers sometimes omit or mislabel the MIME type.
        # Validate the actual file signature instead of rejecting a valid Gallery image.
        raw = await screenshot.read(MAX_UPLOAD + 1)
        if not raw or len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "ছবির সাইজ ৮ MB-এর মধ্যে রাখুন")
        image_signatures = (
            raw.startswith(b"\xff\xd8\xff"),                         # JPEG
            raw.startswith(b"\x89PNG\r\n\x1a\n"),             # PNG
            raw.startswith(b"RIFF") and raw[8:12] == b"WEBP",       # WebP
            raw.startswith((b"GIF87a", b"GIF89a")),                 # GIF
            raw.startswith(b"BM"),                                  # BMP
        )
        if not any(image_signatures):
            raise HTTPException(400, "শুধু JPG, PNG, WEBP বা GIF পেমেন্টের ছবি আপলোড করুন")
        text = (ocr_text or "").strip()
        if len(text) > 12000:
            raise HTTPException(400, "পেমেন্টের তথ্য পড়া যায়নি")
        norm_text = _norm(text)
        matched_name = next((n for n in PAYEE_NAMES if _norm(n) in norm_text), None)
        if not matched_name:
            raise HTTPException(422, "প্রাপকের নাম মেলেনি")
        # Accept common UPI receipt success labels, but never infer success from amount/name alone.
        if not re.search(r"\b(success(?:ful)?|completed|paid)\b", text, re.I):
            raise HTTPException(422, "পেমেন্ট SUCCESS দেখাচ্ছে না")
        amount_match = re.search(r"(?:₹|rs\.?|inr)\s*([0-9,]+(?:\.\d{1,2})?)|\b([0-9,]+(?:\.\d{1,2})?)\s*(?:inr|rs\.?|rupees?)\b", text, re.I)
        if not amount_match:
            amount_match = re.search(r"(?:amount|paid|total)\s*[:#-]?\s*(?:₹|rs\.?|inr)?\s*([0-9,]+(?:\.\d{1,2})?)", text, re.I)
        if not amount_match:
            raise HTTPException(422, "পেমেন্টের Amount পড়া যায়নি")
        amount = int(float((amount_match.group(1) or amount_match.group(2)).replace(",", "")))
        plan = next((p for p in PLANS if p["amount"] == amount), None)
        if not plan:
            raise HTTPException(422, "Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি")
        utr_match = re.search(r"(?:UTR(?:\s*No\.?)?|UPI\s*Ref(?:erence)?(?:\s*No\.?)?|Transaction\s*ID|Txn\s*ID)\s*[:#-]?\s*([A-Z0-9]{10,24})", text, re.I)
        if not utr_match:
            raise HTTPException(422, "UTR Number পড়া যায়নি")
        utr = utr_match.group(1).upper()
        c = db()
        now = time.time()
        try:
            _cleanup(c, None)
            session = c.execute("SELECT last_activity FROM subscription_sessions WHERE user_id=?", (user_id,)).fetchone()
            if not session or now - float(session["last_activity"]) > WINDOW:
                raise HTTPException(410, "Subscription পেজের ২ ঘণ্টার সময় শেষ হয়েছে")
            screenshot_hash = hashlib.sha256(raw).hexdigest()
            existing_hash = c.execute(
                "SELECT id,user_id,status,screenshot_path FROM subscription_payments WHERE screenshot_hash=?",
                (screenshot_hash,)
            ).fetchone()
            if existing_hash:
                if existing_hash["user_id"] == user_id and existing_hash["status"] == "pending":
                    try:
                        if existing_hash["screenshot_path"]:
                            Path(existing_hash["screenshot_path"]).unlink(missing_ok=True)
                    except Exception:
                        pass
                    c.execute("DELETE FROM subscription_payments WHERE id=?", (existing_hash["id"],))
                else:
                    raise HTTPException(409, "এই UTR বা Screenshot আগে ব্যবহার করা হয়েছে")
            existing_utr = c.execute("SELECT id FROM subscription_payments WHERE utr=?", (utr,)).fetchone()
            if existing_utr:
                raise HTTPException(409, "এই UTR বা Screenshot আগে ব্যবহার করা হয়েছে")
            folder = Path(os.getenv("DATA_DIR", "/tmp")) / "subscription-payments"
            folder.mkdir(parents=True, exist_ok=True)
            file_name = secrets.token_hex(20) + ".img"
            file_path = folder / file_name
            file_path.write_bytes(raw)
            try:
                c.execute("""INSERT INTO subscription_payments(id,user_id,utr,amount,recipient,status,screenshot_hash,screenshot_path,created,delete_after)
                    VALUES(?,?,?,?,?,'matched',?,?,?,?)""",
                    (secrets.token_hex(16), user_id, utr, amount, matched_name, screenshot_hash, str(file_path), now, now + RETENTION))
                expiry = _activate(c, user_id, plan["id"], plan["days"], "payment", utr)
                # A successful paid plan counts once for its original referrer.
                referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (user_id,)).fetchone()
                if referral and referral["referrer_id"] and referral["referrer_id"] != user_id:
                    c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now, user_id))
                    paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                    count = int(paid["n"] or 0)
                    for milestone, months in ((3,1),(6,2),(9,3)):
                        if count >= milestone:
                            cur = c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                                VALUES(?,?,?,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                                (referral["referrer_id"], milestone, months, now))
                            if cur.rowcount:
                                _activate(c, referral["referrer_id"], f"referral_{milestone}", months*30,
                                          "referral", f"{milestone}:{referral['referrer_id']}")
                c.commit()
            except Exception:
                c.rollback()
                try: file_path.unlink(missing_ok=True)
                except Exception: pass
                raise
            return {"ok": True, "status": "Done", "plan": plan, "expires_at": expiry,
                    "message": "Subscription চালু হয়েছে"}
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
