"""MAYABANDHAN no-gateway subscription flow.

This module performs heuristic OCR-text matching for user-uploaded payment receipts.
It is intentionally explicit that receipt text matching is not bank-side settlement proof.
"""
import os, re, time, secrets, asyncio, hashlib, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import Response
from app.database import postgres_enabled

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

def _norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())

def _match_payee_name(text):
    """Accept only MAYABANDHAN, wherever OCR finds it, regardless of spacing or script."""
    raw = str(text or "").lower()
    variants = (
        "mayabandhan", "maya bandhan", "maya-bandhan", "maya_bandhan",
        "মায়াবন্ধন", "মায়াবন্ধন", "মায়া বন্ধন", "মায়া বন্ধন",
        "मायाबंधन", "मायाबन्धन", "माया बंधन", "माया बन्धन",
        "مایابندھن", "مایا بندھن",
    )
    table = str.maketrans({"0":"o","1":"i","|":"i","!":"i","5":"s","$":"s","8":"b","6":"g"})
    def compact(value):
        value = str(value or "").lower().translate(table)
        return re.sub(r"[^a-z0-9\u0980-\u09ff\u0900-\u097f\u0600-\u06ff]", "", value)
    normalized = compact(raw)
    for variant in variants:
        target = compact(variant)
        if target and target in normalized:
            return "MAYABANDHAN"
    # OCR can insert spaces, punctuation and line breaks inside the Latin brand.
    latin = re.sub(r"[^a-z0-9]", "", raw.translate(table))
    target = "mayabandhan"
    for size in range(len(target)-2, len(target)+3):
        for pos in range(max(0, len(latin)-size+1)):
            if SequenceMatcher(None, target, latin[pos:pos+size]).ratio() >= 0.88:
                return "MAYABANDHAN"
    return None

def _extract_payment_amount(text):
    """Match the exact configured plan price across UPI currency styles and numeral scripts."""
    raw_text = "".join(str(unicodedata.digit(ch)) if ch.isdecimal() else ch for ch in str(text or ""))
    # Normalize OCR's common O/I/S/B substitutions only when adjacent to digits.
    raw_text = re.sub(r"(?<=\d)[oO](?=\d)", "0", raw_text)
    raw_text = re.sub(r"(?<=\d)[lI|](?=\d)", "1", raw_text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw_text.splitlines() if line.strip()]
    valid = {int(plan["amount"]) for plan in PLANS}
    candidates = []
    amount_label = re.compile(
        r"\b(amount|paid|you paid|payment|transaction amount|total paid|sent|transferred|debit|राशि|भुगतान|कुल|जमा|পরিমাণ|টাকা|পেমেন্ট|মোট|রুপি|রকম)\b",
        re.I)
    currency = re.compile(
        r"(?:₹|rs\.?|inr|rupees?|rupee|रु\.?|रुपये|रुपया|৳|টাকা)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)|"
        r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:inr|rs\.?|rupees?|rupee|रु\.?|रुपये|रुपया|৳|টাকা)",
        re.I)
    numeric = re.compile(r"(?<![A-Za-z0-9])([0-9][0-9,]*(?:\.[0-9]{1,2})?)(?![A-Za-z0-9])")
    for i, line in enumerate(lines):
        # Currency-tagged values anywhere in a receipt have highest priority.
        for match in currency.finditer(line):
            candidates.append((0, match.group(1) or match.group(2), True))
        if amount_label.search(line):
            section = " ".join(lines[max(0, i-1):min(len(lines), i+3)])
            for match in numeric.finditer(section):
                candidates.append((1, match.group(1), True))
        # Standalone price rows such as ₹179, Rs 179, 179/-, 179.00, or just 179.
        bare = re.fullmatch(
            r"\s*(?:₹|rs\.?|inr|rupees?|रु\.?|रुपये|৳)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:/-|inr|rs\.?|rupees?|रु\.?|रुपये|৳)?\s*",
            line, re.I)
        if bare:
            candidates.append((2, bare.group(1), True))
        # OCR sometimes mistakes the rupee glyph for ?, *, or a leading 2.
        damaged = re.search(r"(?:^|\s)(?:₹|rs\.?|inr|[?*2])\s*([0-9]{2,3})(?:\.00)?(?:\s|$)", line, re.I)
        if damaged:
            candidates.append((2, damaged.group(1), True))
    for _, value, _ in sorted(candidates, key=lambda item: item[0]):
        try:
            amount_value = int(round(float(value.replace(",", ""))))
        except (ValueError, TypeError):
            continue
        if amount_value in valid:
            return amount_value
    # Recover common receipt OCR confusions on lines likely to contain a price.
    confusables = str.maketrans({"O":"0","o":"0","I":"1","l":"1","|":"1","!":"1","S":"5","s":"5","B":"8","b":"8"})
    for i, line in enumerate(lines):
        relevant = bool(amount_label.search(line)) or bool(re.search(r"(?:₹|rs\\.?|inr|৳|টাকা)", line, re.I)) or bool(re.fullmatch(r"[0-9OolI|!SsBb,.$₹/-]+", line))
        if not relevant:
            continue
        section = " ".join(lines[max(0, i-1):min(len(lines), i+3)])
        for match in re.finditer(r"(?<![A-Za-z])([0-9OolI|!SsBb,]{2,5})(?![A-Za-z])", section):
            token = match.group(1).replace(",", "").translate(confusables)
            try:
                recovered = int(token)
            except ValueError:
                continue
            if recovered in valid:
                return recovered
    return None

def _extract_utr(text):
    pattern=r"\b(?:UTR(?:\s*(?:No\.?|Number|ID))?|UPI\s*(?:Ref(?:erence)?|Transaction)\s*(?:No\.?|Number|ID)?|Bank\s*(?:Ref(?:erence)?\s*(?:No\.?|Number|ID)?|RRN)|RRN|Transaction\s*ID|Txn\s*ID|Reference\s*(?:No\.?|Number|ID))\s*[:#-]?\s*([A-Z0-9]{8,24})\b"
    m=re.search(pattern,text,re.I)
    if not m:return None
    value=re.sub(r"[^A-Z0-9]","",m.group(1).upper())
    return value if len(value)>=8 else None


def _has_success_status(text):
    """Recognize success wording across UPI languages, while rejecting pending/failure."""
    value = str(text or "").lower()
    if re.search(r"\b(pending|processing|failed|failure|declined|cancelled|canceled|incomplete)\b|लंबित|प्रक्रिया में|विफल|असफल|ব্যর্থ|অপেক্ষমাণ|প্রক্রিয়াধীন|ناکام|معلق", value, re.I):
        return False
    return bool(re.search(
        r"\b(success(?:ful(?:ly)?)?|completed|paid(?:\s+successfully)?|payment\s+done|sent\s+successfully|transaction\s+successful|done)\b|सफल|सफलतापूर्वक|भुगतान हो गया|भुगतान सफल|সম্পন্ন|সফল|সফলভাবে|পেমেন্ট সম্পন্ন|পেমেন্ট সফল|টাকা পাঠানো হয়েছে|کامیاب|کامیابی سے|مکمل|ادائیگی ہوگئی",
        value, re.I))

def _receipt_payment_timestamp(text):
    """Parse common UPI receipt date/time formats as India Standard Time."""
    from datetime import datetime, timezone, timedelta
    ist=timezone(timedelta(hours=5,minutes=30)); today=datetime.now(ist)
    value=re.sub(r"\s+"," ",str(text or "").replace("\u00a0"," "))
    patterns=[
      (r"\b(\d{1,2}\s+[A-Za-z]{3,9},?\s+\d{4})[,|·• ]+(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?\s*[AP]M)\b",["%d %b %Y %I:%M %p","%d %B %Y %I:%M %p","%d %b %Y %I:%M:%S %p","%d %B %Y %I:%M:%S %p"]),
      (r"\b([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})[,|·• ]+(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?\s*[AP]M)\b",["%b %d %Y %I:%M %p","%B %d %Y %I:%M %p","%b %d, %Y %I:%M %p","%B %d, %Y %I:%M %p","%b %d %Y %I:%M:%S %p","%B %d %Y %I:%M:%S %p"]),
      (r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})[,| T]+(\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?)\b",["%d/%m/%Y %H:%M","%d-%m-%Y %H:%M","%d/%m/%Y %I:%M %p","%d-%m-%Y %I:%M %p","%d/%m/%y %H:%M","%d-%m-%y %H:%M","%d/%m/%y %I:%M %p","%d-%m-%y %I:%M %p","%d/%m/%Y %H:%M:%S","%d-%m-%Y %H:%M:%S"]),
      (r"\b(\d{4}-\d{2}-\d{2})[ T]+(\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM)?)\b",["%Y-%m-%d %H:%M","%Y-%m-%d %I:%M %p","%Y-%m-%d %H:%M:%S"])]
    for pattern,formats in patterns:
      for m in re.finditer(pattern,value,re.I):
        raw=re.sub(r"\s+"," ",(m.group(1)+" "+m.group(2)).replace(","," ")).strip()
        # OCR often joins the clock time and meridiem (e.g. 6:12pm).
        raw=re.sub(r"(?i)(\d)(AM|PM)$",r"\1 \2",raw)
        for fmt in formats:
          try:return datetime.strptime(raw,fmt).replace(tzinfo=ist).timestamp()
          except ValueError:pass
    relative=re.search(r"\b(today|yesterday)\b[,: ]+(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?\s*[AP]M)\b",value,re.I)
    if relative:
      day=today.date()-(timedelta(days=1) if relative.group(1).lower()=="yesterday" else timedelta())
      for fmt in ("%I:%M %p","%I:%M:%S %p"):
        try:return datetime.combine(day,datetime.strptime(relative.group(2).upper(),fmt).time(),tzinfo=ist).timestamp()
        except ValueError:pass
    short=re.search(r"\b(\d{1,2}\s+[A-Za-z]{3,9})[,|·• ]+(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?\s*[AP]M)\b",value,re.I)
    if short:
      raw=f"{short.group(1)} {today.year} {short.group(2)}"
      for fmt in ("%d %b %Y %I:%M %p","%d %B %Y %I:%M %p","%d %b %Y %I:%M:%S %p","%d %B %Y %I:%M:%S %p"):
        try:return datetime.strptime(raw,fmt).replace(tzinfo=ist).timestamp()
        except ValueError:pass
    return None

def _receipt_fingerprint(text, recipient, amount):
    """Stable fingerprint for the same receipt even if the image is re-saved/cropped."""
    paid_at = _receipt_payment_timestamp(text)
    # Use the receipt time when available; otherwise fingerprint the normalized OCR payload.
    payload = re.sub(r"[^a-z0-9]", "", str(text or "").lower())
    time_key = str(int(paid_at // 60)) if paid_at is not None else hashlib.sha256(payload.encode("utf-8")).hexdigest()
    canonical = f"{_norm(recipient)}|{int(amount)}|{time_key}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _payment_time_is_valid(receipt_text, session_started, now):
    paid_at = _receipt_payment_timestamp(receipt_text)
    tolerance = 90  # minute-rounded receipt OCR
    if paid_at is None:
        # Some UPI providers omit date/time; require the upload session to be current.
        return float(session_started) <= now <= float(session_started) + WINDOW
    return (paid_at >= float(session_started) - tolerance
            and paid_at <= float(session_started) + WINDOW
            and paid_at <= now + tolerance)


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
    if postgres_enabled():
        c.execute("ALTER TABLE subscription_payments ADD COLUMN IF NOT EXISTS receipt_fingerprint TEXT")
    else:
        payment_columns = [row[1] for row in c.execute("PRAGMA table_info(subscription_payments)").fetchall()]
        if "receipt_fingerprint" not in payment_columns:
            c.execute("ALTER TABLE subscription_payments ADD COLUMN receipt_fingerprint TEXT")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_subscription_payments_fingerprint ON subscription_payments(receipt_fingerprint) WHERE receipt_fingerprint IS NOT NULL")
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
        return {"ok": True, "plans": PLANS, "payee_names": ["MAYABANDHAN"],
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
        if not _has_success_status(text):
            raise HTTPException(422, "পেমেন্ট SUCCESS দেখাচ্ছে না")
        matched_name = _match_payee_name(text)
        if not matched_name:
            raise HTTPException(422, "প্রাপকের নাম মেলেনি")
        amount = _extract_payment_amount(text)
        if amount is None:
            raise HTTPException(422, "পেমেন্টের Amount পড়া যায়নি")
        plan = next((p for p in PLANS if p["amount"] == amount), None)
        if not plan:
            raise HTTPException(422, "Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি")
        screenshot_hash = hashlib.sha256(raw).hexdigest()
        receipt_fingerprint = _receipt_fingerprint(text, matched_name, amount)
        if not receipt_fingerprint:
            raise HTTPException(422, "পেমেন্টের তারিখ ও সময় পড়া যায়নি")
        # UTR is not part of verification; keep a synthetic reference only for
        # the legacy NOT NULL/UNIQUE database column.
        receipt_ref = "RECEIPT-" + screenshot_hash
        c = db()
        now = time.time()
        try:
            _cleanup(c, None)
            session = c.execute("SELECT last_activity FROM subscription_sessions WHERE user_id=?", (user_id,)).fetchone()
            if not session or not _payment_time_is_valid(text, session["last_activity"], now):
                raise HTTPException(422, "পেমেন্টের সময় ২ ঘণ্টার যাচাই সীমার মধ্যে নেই")
            existing = c.execute("SELECT 1 FROM subscription_payments WHERE screenshot_hash=? OR utr=? OR receipt_fingerprint=? LIMIT 1",
                                  (screenshot_hash, receipt_ref, receipt_fingerprint)).fetchone()
            if existing:
                raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            folder = Path(os.getenv("DATA_DIR", "/tmp")) / "subscription-payments"
            folder.mkdir(parents=True, exist_ok=True)
            file_name = secrets.token_hex(20) + ".img"
            file_path = folder / file_name
            file_path.write_bytes(raw)
            try:
                c.execute("""INSERT INTO subscription_payments(id,user_id,utr,amount,recipient,status,screenshot_hash,receipt_fingerprint,screenshot_path,created,delete_after)
                    VALUES(?,?,?,?,?,'matched',?,?,?,?,?)""",
                    (secrets.token_hex(16), user_id, receipt_ref, amount, matched_name, screenshot_hash, receipt_fingerprint, str(file_path), now, now + RETENTION))
                expiry = _activate(c, user_id, plan["id"], plan["days"], "payment", receipt_ref)
                c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                    VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                    (user_id,"subscription","Subscription Successful","অভিনন্দন! আপনার Subscription সফলভাবে চালু হয়েছে।",now,f"subscription:{receipt_fingerprint}"))
                # A successful paid plan counts once for its original referrer.
                referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (user_id,)).fetchone()
                if referral and referral["referrer_id"] and referral["referrer_id"] != user_id:
                    c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now, user_id))
                    paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                    count = int(paid["n"] or 0)
                    for milestone, months in ((3,1),(6,2),(9,3),(12,4),(15,5),(18,6)):
                        if count >= milestone:
                            cur = c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                                VALUES(?,?,?,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                                (referral["referrer_id"], milestone, months, now))
                            if cur.rowcount:
                                _activate(c, referral["referrer_id"], f"referral_{milestone}", months*30,
                                          "referral", f"{milestone}:{referral['referrer_id']}")
                                c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                                    VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                                    (referral["referrer_id"],"referral_reward","Referral Reward Unlocked",
                                     f"অভিনন্দন! {milestone} জন Paid Referral পূর্ণ হয়েছে। {months} মাসের ফ্রি Subscription যোগ হয়েছে।",
                                     now,f"referral-reward:{milestone}"))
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
    async def subscription_verify_upload(user_id: str, upload_id: str, request: Request, ocr_text: str = Form("")):
        require_user(request, user_id)
        text = (ocr_text or "").strip()
        c = db()
        try:
            now = time.time()
            _cleanup(c, None)
            upload = c.execute("SELECT * FROM subscription_uploads WHERE id=? AND user_id=?", (upload_id,user_id)).fetchone()
            if not upload: raise HTTPException(404, "আপলোড করা স্ক্রিনশট পাওয়া যায়নি")
            if upload["status"] != "pending": raise HTTPException(409, "এই স্ক্রিনশটের যাচাই ইতিমধ্যে সম্পন্ন হয়েছে")
            if not text or len(text)>12000:
                raise HTTPException(422, "স্ক্রিনশট আপলোড হয়েছে, কিন্তু লেখা পড়া যায়নি। অ্যাডমিন যাচাই করবেন।")
            if not _has_success_status(text):
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("পেমেন্ট SUCCESS দেখাচ্ছে না",upload_id)); c.commit()
                raise HTTPException(422, "পেমেন্ট SUCCESS দেখাচ্ছে না")
            session = c.execute("SELECT last_activity FROM subscription_sessions WHERE user_id=?", (user_id,)).fetchone()
            if not session or not _payment_time_is_valid(text, session["last_activity"], now):
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("পেমেন্টের সময় ২ ঘণ্টার যাচাই সীমার মধ্যে নেই",upload_id)); c.commit()
                raise HTTPException(422, "পেমেন্টের সময় ২ ঘণ্টার যাচাই সীমার মধ্যে নেই")
            matched_name = _match_payee_name(text)
            if not matched_name:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("প্রাপকের নাম মেলেনি",upload_id)); c.commit()
                raise HTTPException(422, "প্রাপকের নাম মেলেনি")
            amount = _extract_payment_amount(text)
            if amount is None:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("পেমেন্টের Amount পড়া যায়নি",upload_id)); c.commit()
                raise HTTPException(422, "পেমেন্টের Amount পড়া যায়নি")
            plan = next((p for p in PLANS if p["amount"]==amount), None)
            if not plan:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি",upload_id)); c.commit()
                raise HTTPException(422, "Amount কোনো Subscription Plan-এর সঙ্গে মেলেনি")
            # UTR is not checked; this synthetic value satisfies the legacy unique DB column.
            utr = "RECEIPT-" + upload["screenshot_hash"]
            receipt_fingerprint = _receipt_fingerprint(text, matched_name, amount)
            if not receipt_fingerprint:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("পেমেন্টের তারিখ ও সময় পড়া যায়নি",upload_id)); c.commit()
                raise HTTPException(422, "পেমেন্টের তারিখ ও সময় পড়া যায়নি")
            duplicate = c.execute("SELECT 1 FROM subscription_payments WHERE utr=? OR screenshot_hash=? OR receipt_fingerprint=?",
                                  (utr,upload["screenshot_hash"],receipt_fingerprint)).fetchone()
            if duplicate:
                c.execute("UPDATE subscription_uploads SET failure_reason=? WHERE id=?", ("এই Screenshot আগে ব্যবহার করা হয়েছে",upload_id)); c.commit()
                raise HTTPException(409, "এই Screenshot আগে ব্যবহার করা হয়েছে")
            c.execute("""INSERT INTO subscription_payments
                (id,user_id,utr,amount,recipient,status,screenshot_hash,receipt_fingerprint,screenshot_path,created,delete_after)
                VALUES(?,?,?,?,?,'matched',?,?, '',?,?)""",
                (secrets.token_hex(16),user_id,utr,amount,matched_name,upload["screenshot_hash"],receipt_fingerprint,now,now+RETENTION))
            expiry = _activate(c,user_id,plan["id"],plan["days"],"payment",utr)
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (user_id,"subscription","Subscription Successful","অভিনন্দন! আপনার Subscription সফলভাবে চালু হয়েছে।",now,f"subscription:{receipt_fingerprint}"))
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (user_id,)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != user_id:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,user_id))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                count = int(paid["n"] or 0)
                for milestone,months in ((3,1),(6,2),(9,3),(12,4),(15,5),(18,6)):
                    if count>=milestone:
                        cur = c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                            VALUES(?,?,?,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                            (referral["referrer_id"],milestone,months,now))
                        if cur.rowcount:
                            _activate(c,referral["referrer_id"],f"referral_{milestone}",months*30,"referral",f"{milestone}:{referral['referrer_id']}")
                            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                                (referral["referrer_id"],"referral_reward","Referral Reward Unlocked",
                                 f"অভিনন্দন! {milestone} জন Paid Referral পূর্ণ হয়েছে। {months} মাসের ফ্রি Subscription যোগ হয়েছে।",
                                 now,f"referral-reward:{milestone}"))

            c.execute("UPDATE subscription_uploads SET status='verified',failure_reason='' WHERE id=?", (upload_id,))
            c.commit()
            print(f"[SUBSCRIPTION_VERIFY] verified upload_id={upload_id} user_id={user_id} plan={plan['id']}")
            return {"ok":True,"uploaded":True,"status":"verified","plan":plan,"expires_at":expiry,"message":"Subscription চালু হয়েছে"}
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
            c.execute("""INSERT INTO notifications(user_id,kind,title,body,created,read_at,unique_key)
                VALUES(?,?,?,?,?,NULL,?) ON CONFLICT(user_id,unique_key) DO NOTHING""",
                (row["user_id"],"subscription","Subscription Successful","অভিনন্দন! আপনার Subscription সফলভাবে চালু হয়েছে।",now,f"subscription-admin:{upload_id}"))
            referral = c.execute("SELECT referrer_id FROM referrals WHERE referred_id=?", (row["user_id"],)).fetchone()
            if referral and referral["referrer_id"] and referral["referrer_id"] != row["user_id"]:
                c.execute("UPDATE referrals SET status='paid',paid_at=? WHERE referred_id=? AND status!='paid'", (now,row["user_id"]))
                paid = c.execute("SELECT COUNT(*) AS n FROM referrals WHERE referrer_id=? AND status='paid' AND paid_at IS NOT NULL", (referral["referrer_id"],)).fetchone()
                count = int(paid["n"] or 0)
                for milestone,months in ((3,1),(6,2),(9,3),(12,4),(15,5),(18,6)):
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
        uid_rows = c.execute("SELECT id FROM users WHERE id IN (SELECT user_id FROM auth_accounts) ORDER BY id").fetchall()
        used = set()
        public_uids = {}
        for user in uid_rows:
            uid = str(user["id"])
            candidate = 100000 + (int(hashlib.sha256(("maya-public-uid:" + uid).encode()).hexdigest()[:12], 16) % 900000)
            start = candidate
            while candidate in used:
                candidate = 100000 + ((candidate - 99999) % 900000)
                if candidate == start:
                    raise RuntimeError("Six-digit UID space exhausted")
            used.add(candidate)
            public_uids[uid] = f"{candidate:06d}"
        subscriptions = []
        for row in rows:
            item = dict(row)
            item["uid"] = public_uids.get(str(row["user_id"]), "")
            subscriptions.append(item)
        c.close()
        return {"ok": True, "total": len(rows), "active": active,
                "subscriptions": subscriptions}

    def _admin_resolve_subscription_user(c, identifier):
        value = str(identifier or "").strip()
        if re.fullmatch(r"\d{6}", value):
            rows = c.execute("SELECT id FROM users WHERE id IN (SELECT user_id FROM auth_accounts) ORDER BY id").fetchall()
            used = set()
            for row in rows:
                uid = str(row["id"])
                candidate = 100000 + (int(hashlib.sha256(("maya-public-uid:" + uid).encode()).hexdigest()[:12], 16) % 900000)
                start = candidate
                while candidate in used:
                    candidate = 100000 + ((candidate - 99999) % 900000)
                    if candidate == start:
                        raise RuntimeError("Six-digit UID space exhausted")
                used.add(candidate)
                if f"{candidate:06d}" == value:
                    return uid, value
            return None, value
        row = c.execute("SELECT id FROM users WHERE id=?", (value,)).fetchone()
        return (str(row["id"]), "") if row else (None, "")

    @router.get("/api/admin/subscriptions/search")
    def admin_subscription_user_search(request: Request, uid: str):
        require_admin(request)
        public_uid = "".join(ch for ch in str(uid) if ch.isdigit())
        if len(public_uid) != 6:
            raise HTTPException(400, "৬ সংখ্যার UID লিখুন")
        c = db()
        try:
            user_id, _ = _admin_resolve_subscription_user(c, public_uid)
            if not user_id:
                raise HTTPException(404, "এই UID-তে কোনো সদস্য পাওয়া যায়নি")
            row = c.execute("""SELECT u.id,u.name,s.plan_id,s.started_at,s.expires_at
                FROM users u LEFT JOIN subscriptions s ON s.user_id=u.id WHERE u.id=?""", (user_id,)).fetchone()
            if not row:
                raise HTTPException(404, "সদস্য পাওয়া যায়নি")
            active = bool(row["expires_at"] and float(row["expires_at"]) > time.time())
            return {"ok": True, "user_id": user_id, "uid": public_uid,
                    "name": row["name"] or "বন্ধু", "has_active_subscription": active,
                    "plan_id": row["plan_id"], "expires_at": row["expires_at"]}
        finally:
            c.close()

    @router.post("/api/admin/subscriptions/grant/{user_id}")
    def admin_grant_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        try:
            resolved_id, public_uid = _admin_resolve_subscription_user(c, user_id)
            if not resolved_id:
                raise HTTPException(404, "এই UID-তে কোনো সদস্য পাওয়া যায়নি")
            expiry = _activate(c, resolved_id, "admin_free_month", 30, "admin", secrets.token_hex(12))
            c.commit()
            return {"ok": True, "user_id": resolved_id, "uid": public_uid, "expires_at": expiry}
        finally:
            c.close()

    @router.delete("/api/admin/subscriptions/{user_id}")
    def admin_cancel_subscription(user_id: str, request: Request):
        require_admin(request)
        c = db()
        try:
            resolved_id, public_uid = _admin_resolve_subscription_user(c, user_id)
            if not resolved_id:
                raise HTTPException(404, "এই UID-তে কোনো সদস্য পাওয়া যায়নি")
            cur = c.execute("DELETE FROM subscriptions WHERE user_id=?", (resolved_id,))
            c.commit()
            if not cur.rowcount:
                raise HTTPException(404, "এই সদস্যের Active Subscription পাওয়া যায়নি")
            return {"ok": True, "user_id": resolved_id, "uid": public_uid}
        finally:
            c.close()

    return router
