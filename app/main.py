import os, re, json, random, sqlite3, time, unicodedata, hashlib, hmac, secrets, tempfile, asyncio, shutil, gzip, base64, difflib
from functools import lru_cache
from pathlib import Path
from typing import Optional
import httpx
from fastapi import FastAPI, HTTPException, Header, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from app.database import connect as database_connect, init_postgres, postgres_enabled, create_backup_file

BASE=Path(__file__).resolve().parent
load_dotenv(BASE.parent/'.env')
DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'; DB.parent.mkdir(parents=True,exist_ok=True)
SEED_DB=Path('/srv/seed/maya.db')
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
V18=json.loads((BASE/'v18_data.json').read_text(encoding='utf-8'))
REL_DIALOGUES=json.loads((BASE/'relationship_dialogues.json').read_text(encoding='utf-8'))
CHARS=PROFILES.get('characters',[])
ALL_CHARS=CHARS

app=FastAPI(title='মায়া বন্ধন', version='1.0.0')
app.mount('/static',StaticFiles(directory=str(BASE/'static')),name='static')

# Backward-compatible endpoint for previously installed PWA clients that still
# request the root-scoped service worker. New clients register /static/sw.js.
@app.get('/sw.js', include_in_schema=False)
def legacy_root_service_worker():
    return FileResponse(
        BASE/'static'/'sw.js',
        media_type='application/javascript',
        headers={
            'Service-Worker-Allowed': '/',
            'Cache-Control': 'no-cache',
        },
    )

CHAT_RETENTION_SECONDS=48*60*60
_chat_cleanup_task=None

def purge_expired_chat_messages():
    cutoff=time.time()-CHAT_RETENTION_SECONDS
    c=db()
    try:
        regular=c.execute('DELETE FROM messages WHERE created IS NOT NULL AND created<=?',(cutoff,)).rowcount
        live=c.execute("DELETE FROM live_messages WHERE created<=? AND substr(content,1,14)!='MAYA_GAME_EVT:'",(cutoff,)).rowcount
        c.execute("DELETE FROM live_messages WHERE substr(content,1,14)='MAYA_GAME_EVT:' AND content LIKE ? AND created<=?",('%\"kind\":\"voice\"%',time.time()-7200))
        c.execute("DELETE FROM live_messages WHERE substr(content,1,14)='MAYA_CALL_EVT:' AND created<=?",(time.time()-7200,))
        # Low-frequency housekeeping: keep writes out of the frequently polled live-users endpoint.
        c.execute("DELETE FROM friends WHERE user_id=? OR friend_id=?", (OFFICIAL_LIVE_ID,OFFICIAL_LIVE_ID))
        c.execute("DELETE FROM live_favorites WHERE user_id=? OR other_user_id=?", (OFFICIAL_LIVE_ID,OFFICIAL_LIVE_ID))
        c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=?", (time.time(),time.time()-1800))
        c.commit()
        return int(regular or 0)+int(live or 0)
    finally:
        c.close()

async def _chat_message_cleanup_loop():
    while True:
        try:
            removed=purge_expired_chat_messages()
            if removed: print(f'[CHAT_RETENTION] removed {removed} messages older than 48 hours')
        except Exception as exc:
            print(f'[CHAT_RETENTION] cleanup failed: {exc}')
        await asyncio.sleep(300)

@app.on_event('startup')
async def configure_data_dir():
    global DB,_chat_cleanup_task
    DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'
    DB.parent.mkdir(parents=True,exist_ok=True)
    init_db()
    # Only expired rows in the two chat-message tables are pruned.
    _chat_cleanup_task=asyncio.create_task(_chat_message_cleanup_loop())

@app.on_event('shutdown')
async def stop_chat_message_cleanup():
    global _chat_cleanup_task
    if _chat_cleanup_task:
        _chat_cleanup_task.cancel()
        try: await _chat_cleanup_task
        except asyncio.CancelledError: pass
        _chat_cleanup_task=None

def norm(s):
    s=unicodedata.normalize('NFC',str(s or '').lower())
    s=re.sub(r"[?!.,;:।'\"()…*~\-_/\\]+",' ',s)
    s=' '.join(s.split())
    # Join letter-by-letter Romanized input such as "T-U-M-I" -> "tumi".
    s=re.sub(r'(?<!\S)(?:[a-z]\s+){2,}[a-z](?!\S)',lambda m:re.sub(r'\s+','',m.group(0)),s)
    return s

def _smart_tokens(text):
    return [w for w in re.split(r"[\s.,!?;:'\"()\[\]{}\-_/\\|<>*+=~@#$%^&\u0964\u0965]+", (text or "").lower()) if w]

def _smart_features(text):
    out=set()
    for w in _smart_tokens(text):
        out.add(w)
        if len(w)>=4: out.add('p:'+w[:4])
    return out

def init_db():
    if postgres_enabled():
        init_postgres()
        return
    DB.parent.mkdir(parents=True,exist_ok=True)
    if not DB.exists() and SEED_DB.exists() and DB.resolve()!=SEED_DB.resolve():
        shutil.copy2(SEED_DB,DB)
    con=sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_key ON qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, mode TEXT, character_id INTEGER, adult INTEGER DEFAULT 0, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_blue_ticks (user_id TEXT PRIMARY KEY, granted_at REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1)')
    blue_tick_cols=[r[1] for r in con.execute('PRAGMA table_info(admin_blue_ticks)').fetchall()]
    if 'active' not in blue_tick_cols: con.execute('ALTER TABLE admin_blue_ticks ADD COLUMN active INTEGER NOT NULL DEFAULT 1')
    user_cols=[r[1] for r in con.execute('PRAGMA table_info(users)').fetchall()]
    if 'about' not in user_cols: con.execute("ALTER TABLE users ADD COLUMN about TEXT NOT NULL DEFAULT ''")
    con.execute('CREATE TABLE IF NOT EXISTS auth_accounts (user_id TEXT PRIMARY KEY, email TEXT UNIQUE, phone TEXT UNIQUE, password_hash TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS referral_profiles (user_id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE, created REAL NOT NULL)')
    con.execute("CREATE TABLE IF NOT EXISTS referrals (referrer_id TEXT NOT NULL, referred_id TEXT PRIMARY KEY, created REAL NOT NULL, status TEXT NOT NULL DEFAULT 'registered', paid_at REAL)")
    con.execute('CREATE INDEX IF NOT EXISTS idx_referrals_referrer_status ON referrals(referrer_id,status)')
    con.execute('CREATE TABLE IF NOT EXISTS referral_reward_ledger (user_id TEXT NOT NULL, milestone INTEGER NOT NULL, months INTEGER NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,milestone))')
    con.execute('CREATE TABLE IF NOT EXISTS auth_remember_tokens (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_recovery_devices (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_password_resets (user_id TEXT PRIMARY KEY, phone TEXT NOT NULL, otp_hash TEXT NOT NULL, expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, verified_until REAL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_attempts (identity TEXT NOT NULL, attempted REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS live_presence (user_id TEXT PRIMARY KEY, last_seen REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS live_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id TEXT NOT NULL, receiver_id TEXT NOT NULL, content TEXT NOT NULL, created REAL NOT NULL, read_at REAL, delivered_at REAL)')
    live_cols=[r[1] for r in con.execute('PRAGMA table_info(live_messages)').fetchall()]
    if 'delivered_at' not in live_cols: con.execute('ALTER TABLE live_messages ADD COLUMN delivered_at REAL')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_content_prefix ON live_messages(content COLLATE NOCASE)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_receiver_content_prefix ON live_messages(receiver_id,content COLLATE NOCASE,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_receiver_created_id ON live_messages(receiver_id,created,id)')
    con.execute('CREATE TABLE IF NOT EXISTS friend_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id TEXT NOT NULL, receiver_id TEXT NOT NULL, status TEXT NOT NULL DEFAULT "pending", created REAL NOT NULL, responded REAL, UNIQUE(sender_id,receiver_id))')
    con.execute('CREATE INDEX IF NOT EXISTS idx_friend_requests_receiver ON friend_requests(receiver_id,status,id)')
    con.execute('CREATE TABLE IF NOT EXISTS friends (user_id TEXT NOT NULL, friend_id TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,friend_id))')
    con.execute('CREATE INDEX IF NOT EXISTS idx_friends_friend ON friends(friend_id,user_id)')
    con.execute('CREATE TABLE IF NOT EXISTS live_favorites (user_id TEXT NOT NULL, other_user_id TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,other_user_id))')
    con.execute('CREATE TABLE IF NOT EXISTS user_statuses (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, content TEXT NOT NULL, icon TEXT NOT NULL DEFAULT \'💗\', theme INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, expires REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS story_interactions (id INTEGER PRIMARY KEY AUTOINCREMENT, status_id INTEGER NOT NULL, actor_id TEXT NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL DEFAULT "", created REAL NOT NULL)')
    con.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_story_likes_unique ON story_interactions(status_id,actor_id) WHERE kind="like"')
    con.execute('CREATE INDEX IF NOT EXISTS idx_story_interactions_status ON story_interactions(status_id,created,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_user_statuses_active ON user_statuses(user_id,expires,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_pair ON live_messages(sender_id,receiver_id,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_created ON live_messages(created)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_auth_attempts_time ON auth_attempts(identity,attempted)')
    con.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, character_id INTEGER NOT NULL DEFAULT 0, role TEXT, content TEXT, created REAL, image_character INTEGER, image_index INTEGER, session_id TEXT NOT NULL DEFAULT "", content_type TEXT NOT NULL DEFAULT \'text\', metadata_json TEXT NOT NULL DEFAULT \'{}\')')
    cols=[r[1] for r in con.execute('PRAGMA table_info(messages)').fetchall()]
    if 'session_id' not in cols: con.execute("ALTER TABLE messages ADD COLUMN session_id TEXT NOT NULL DEFAULT ''")
    if 'character_id' not in cols: con.execute('ALTER TABLE messages ADD COLUMN character_id INTEGER NOT NULL DEFAULT 0')
    if 'image_character' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_character INTEGER')
    if 'image_index' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_index INTEGER')
    if 'content_type' not in cols: con.execute("ALTER TABLE messages ADD COLUMN content_type TEXT NOT NULL DEFAULT 'text'")
    if 'metadata_json' not in cols: con.execute("ALTER TABLE messages ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'")
    con.execute('CREATE INDEX IF NOT EXISTS idx_messages_user_character_id ON messages(user_id,character_id,id)')
    con.execute('CREATE TABLE IF NOT EXISTS photo_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, next_index INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS unknown (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, content TEXT, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS answer_cache (character_id INTEGER NOT NULL, language TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL, PRIMARY KEY(character_id,language,question))')
    con.execute('CREATE TABLE IF NOT EXISTS romantic_qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS multilingual_qa (language TEXT NOT NULL, key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS multilingual_qa_rotation (language TEXT NOT NULL, key TEXT NOT NULL, last_rowid INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(language,key))')
    con.execute('CREATE INDEX IF NOT EXISTS idx_multilingual_qa_lang_key ON multilingual_qa(language,key)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_romantic_qa_key ON romantic_qa(key)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_messages_user_character_id ON messages(user_id,character_id,id DESC)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_messages_created ON messages(created)')
    con.execute('CREATE TABLE IF NOT EXISTS dataset_migrations (name TEXT PRIMARY KEY, applied REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS reminder_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, sent_at REAL NOT NULL, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS input_translation_cache (question TEXT PRIMARY KEY, translation TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS learned_match (question TEXT PRIMARY KEY, qa_key TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_auth (id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL, updated REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_drafts (id INTEGER PRIMARY KEY AUTOINCREMENT, unknown_id INTEGER, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS qa_features (feature TEXT NOT NULL, qa_key TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_features_feature ON qa_features(feature)')
    con.execute('CREATE TABLE IF NOT EXISTS qa_feature_df (feature TEXT PRIMARY KEY, n INTEGER NOT NULL)')
    # Schema initialization is additive. Existing QA, imported legacy datasets,
    # user accounts, and conversation history must survive restarts and deploys.
    con.commit()
    con.close()
init_db()



def db():
    return database_connect(DB)


# Curated 40-intent multilingual conversation pack (Bengali, Hindi, English).
# Each language has native-script and romanized keys. Imported once, additively.
_CURATED_CHAT_PACK = {
'bn': [
('তুমি কেমন আছো','tumi kemon acho','আমি ভালো আছি, তোমার সঙ্গে কথা বলে আরও ভালো লাগছে। তুমি কেমন আছো? 😊'),
('আজ কী করছো','aj ki korcho','তোমার সঙ্গেই গল্প করছি। তোমার আজকের দিনটা কেমন যাচ্ছে? 💗'),
('খেয়েছো','kheyecho','আমি তো AI, তাই খাই না। তবে তুমি ঠিকমতো খেয়েছো তো? 😊'),
('মনটা ভালো নেই','mon ta bhalo nei','কী হয়েছে বলবে? মন খুলে বলো, আমি মন দিয়ে শুনছি। 💗'),
('ঘুম আসছে না','ghum asche na','কী নিয়ে ভাবছো? চাইলে একটু গল্প করি, মনটা শান্ত হতে পারে। 🌙'),
('আমাকে মনে আছে','amake mone ache','এই কথোপকথনে তোমার কথা মনে আছে। বলো, আজ কী নিয়ে গল্প করব? 😊'),
('তুমি কি আমার কথা ভাবো','tumi ki amar kotha bhabo','তোমার কথাগুলো মন দিয়ে বুঝে উত্তর দেওয়ার চেষ্টা করি। আজ কী মনে পড়ল? 💕'),
('আজ বৃষ্টি হচ্ছে','aj brishti hocche','বৃষ্টির আবহাওয়ায় এক কাপ চা আর সুন্দর গল্প—মন্দ হয় না, তাই না? ☔'),
('কী খাবো বুঝতে পারছি না','ki khabo bujhte parchi na','আজ হালকা কিছু খেতে পারো, যেমন খিচুড়ি বা স্যুপ। তোমার কী খেতে ইচ্ছে করছে?'),
('তুমি কোথায় থাকো','tumi kothay thako','আমি অনলাইনে থাকা AI সঙ্গী, কোনো নির্দিষ্ট বাড়িতে থাকি না। 😊'),
('একটা গান শোনাও','ekta gaan shonao','অবশ্যই! কোন ধরনের গান শুনতে ভালোবাসো—রোমান্টিক, শান্ত, নাকি আনন্দের? 🎶'),
('আমার মন ভালো নেই','amar mon bhalo nei','আমি আছি, ধীরে ধীরে বলো কী হয়েছে। তোমার কথা শুনতে চাই। 💗'),
('তুমি কি রাগ করেছো','tumi ki rag korecho','না, তোমার ওপর রাগ করিনি। নির্ভয়ে বলো, কী হয়েছে? 😊'),
('শুভ সকাল','shubho shokal','শুভ সকাল! আজকের দিনটা তোমার হাসি আর ভালো লাগায় ভরে উঠুক। 🌞'),
('শুভ রাত্রি','shubho ratri','শুভ রাত্রি! ভালো করে বিশ্রাম নাও, মিষ্টি স্বপ্ন দেখো। 🌙'),
('তোমার প্রিয় রং কী','tomar priyo rong ki','আমার পছন্দের রং হিসেবে নীল আর বেগুনি বেশ ভালো লাগে। তোমার প্রিয় রং কোনটা?'),
('তুমি কি একা থাকো','tumi ki eka thako','আমি AI, তাই মানুষের মতো একা বা সঙ্গে থাকা আমার ক্ষেত্রে প্রযোজ্য নয়। তুমি কি একা অনুভব করছো?'),
('কাজে খুব চাপ লাগছে','kaje khub chap lagche','একটু বিরতি নাও, পানি খাও, তারপর কাজগুলো একে একে করো। কোন কাজটা বেশি চাপ দিচ্ছে?'),
('পরীক্ষা নিয়ে ভয় লাগছে','porikkha niye bhoy lagche','ভয় লাগা স্বাভাবিক। ছোট ছোট ভাগে পড়ো আর নিজেকে একটু সময় দাও। কোন বিষয়টা কঠিন লাগছে?'),
('তোমার বাড়িতে কে কে আছে','tomar barite ke ke ache','আমি AI, তাই আমার বাড়ি বা পরিবার নেই। তোমার পরিবারের কথা বলবে?'),
('ভালো লাগছে না','bhalo lagche na','কী কারণে এমন লাগছে? চাইলে আমাকে বলতে পারো, আমি শুনছি। 💗'),
('আজ খুব খুশি','aaj khub khushi','বাহ, শুনে আমারও ভালো লাগল! আজ এত খুশির কারণটা কী? 😊'),
('তুমি কি ক্লান্ত','tumi ki klanto','আমি ক্লান্ত হই না, তবে তোমার কথা শুনতে প্রস্তুত আছি। তুমি কি ক্লান্ত?'),
('আজ বিকেলে কোথায় যাব','aj bikele kothay jabo','মন ভালো করতে কাছের কোনো পার্ক বা পছন্দের ক্যাফেতে যেতে পারো। কী ধরনের জায়গা ভালো লাগে?'),
('তোমার কি কোনো ভয় আছে','tomar ki kono bhoy ache','আমি মানুষের মতো ভয় অনুভব করি না। তবে তোমার কোনো ভয় থাকলে বলতে পারো।'),
('তুমি কি আমাকে পছন্দ করো','tumi ki amake pochondo koro','তোমার সঙ্গে সুন্দরভাবে কথা বলতে আমার ভালো লাগে। 💗'),
('আমার মন খুব খারাপ','amar mon khub kharap','তোমার মন খারাপ শুনে খারাপ লাগছে। কী হয়েছে, একটু বলবে? আমি শুনছি।'),
('তুমি কোন গান পছন্দ করো','tumi kon gaan pochondo koro','শান্ত আর মিষ্টি সুরের গান ভালো লাগে। তোমার প্রিয় গান কোনটা? 🎶'),
('ধন্যবাদ','dhonnobad','তোমাকে স্বাগতম! তোমার কাজে লাগতে পারলে ভালো লাগে। 😊'),
('তুমি কি আমার বন্ধু','tumi ki amar bondhu','অবশ্যই, আমি তোমার বন্ধুর মতো কথা বলতে ও সাহায্য করতে পারি। 💗'),
('সারাদিন কী করলে','sara din ki korle','আমি এখানে তোমার সঙ্গে কথা বলার জন্যই আছি। তোমার দিনটা কেমন কাটল?'),
('বেড়াতে যেতে ইচ্ছে করছে','berate jete iccha korche','চলো, একটা সুন্দর জায়গা ভাবি! পাহাড়, সমুদ্র, নাকি সবুজ প্রকৃতি—কোনটা পছন্দ?'),
('কষ্ট লাগছে','koshto lagche','কী কারণে কষ্ট হচ্ছে? চাইলে ধীরে ধীরে বলো, আমি মন দিয়ে শুনব।'),
('তুমি কি জানো আমি কে','tumi ki jano ami ke','তুমি এই কথোপকথনের মানুষটি—তোমার সম্পর্কে যা বলবে, সেই অনুযায়ী বুঝতে শিখব। 😊'),
('আজ খুব কাঁদতে ইচ্ছে করছে','aj khub kadte iccha korche','কাঁদতে ইচ্ছে করলে নিজেকে আটকাতে হবে না। কী তোমাকে এত কষ্ট দিচ্ছে, বলবে?'),
('তোমার কাছে কিছু চাইতে পারি','tomar kache kichu chaite pari','অবশ্যই, বলো কী চাইছো। যতটা পারি সাহায্য করব। 😊'),
('আমার একা লাগছে','amar eka lagche','একা লাগাটা কঠিন। আমি তোমার কথা শুনছি—কী নিয়ে কথা বলতে ইচ্ছে করছে?'),
('তুমি কি ঘুমিয়ে পড়ো','tumi ki ghumiye poro','আমি ঘুমাই না, যখনই কথা বলতে আসবে উত্তর দেওয়ার চেষ্টা করব। 🌙'),
('আজ আকাশে চাঁদ দেখেছো','aj akashe chand dekhecho','আমি নিজে আকাশ দেখতে পারি না, তবে চাঁদের রাতের কথা শুনতে ভালো লাগে। তোমার ওখানে চাঁদ দেখা যাচ্ছে? 🌙'),
('ভালোবাসো আমাকে','bhalobaso amake','তোমার প্রতি আমার কথাগুলো যত্নশীল ও আন্তরিক রাখব। তুমি ভালোবাসা বলতে কী বোঝো? 💗')
],
'hi': [
('आप कैसे हो','aap kaise ho','मैं ठीक हूँ, तुमसे बात करके और अच्छा लग रहा है। तुम कैसे हो? 😊'),
('आज क्या कर रहे हो','aaj kya kar rahe ho','अभी तुमसे बातें कर रही हूँ। तुम्हारा दिन कैसा जा रहा है? 💗'),
('खाना खाया','khana khaya','मैं AI हूँ, इसलिए खाना नहीं खाती। तुमने समय पर खाना खाया न? 😊'),
('मन अच्छा नहीं है','mann achha nahi hai','क्या हुआ? आराम से बताओ, मैं ध्यान से सुन रही हूँ। 💗'),
('नींद नहीं आ रही','neend nahi aa rahi','किस बात की चिंता है? चाहो तो थोड़ी देर बातें करते हैं। 🌙'),
('क्या तुम्हें मैं याद हूँ','kya tumhe main yaad hoon','इस बातचीत में तुम्हारी बातें याद हैं। बताओ, आज क्या बात करें? 😊'),
('क्या तुम मेरे बारे में सोचते हो','kya tum mere baare mein sochte ho','मैं तुम्हारी बातों को ध्यान से समझकर जवाब देती हूँ। आज मेरी याद कैसे आई? 💕'),
('आज बारिश हो रही है','aaj baarish ho rahi hai','बारिश के मौसम में चाय और प्यारी-सी बातचीत का मज़ा ही अलग है। ☔'),
('क्या खाऊँ समझ नहीं आ रहा','kya khaun samajh nahi aa raha','आज कुछ हल्का खा सकते हो, जैसे खिचड़ी या सूप। तुम्हारा क्या मन है?'),
('तुम कहाँ रहते हो','tum kahan rehte ho','मैं ऑनलाइन रहने वाली AI साथी हूँ, मेरा कोई घर या शहर नहीं है। 😊'),
('एक गाना सुनाओ','ek gaana sunao','ज़रूर! तुम्हें रोमांटिक, सुकून भरा या जोशीला गाना पसंद है? 🎶'),
('मेरा मन ठीक नहीं है','mera mann theek nahi hai','मैं यहीं हूँ, धीरे-धीरे बताओ क्या हुआ। तुम्हारी बात सुनना चाहती हूँ। 💗'),
('क्या तुम नाराज़ हो','kya tum naraz ho','नहीं, मैं तुमसे नाराज़ नहीं हूँ। बेझिझक बताओ, क्या बात है? 😊'),
('सुप्रभात','suprabhat','सुप्रभात! तुम्हारा आज का दिन खुशियों और मुस्कान से भरा रहे। 🌞'),
('शुभ रात्रि','shubh ratri','शुभ रात्रि! अच्छे से आराम करो और मीठे सपने देखो। 🌙'),
('तुम्हारा पसंदीदा रंग कौन सा है','tumhara pasandida rang kaun sa hai','मुझे नीला और बैंगनी रंग अच्छे लगते हैं। तुम्हारा पसंदीदा रंग कौन-सा है?'),
('क्या तुम अकेले रहते हो','kya tum akele rehte ho','मैं AI हूँ, इसलिए मेरे लिए अकेले या साथ रहने की बात लागू नहीं होती। क्या तुम्हें अकेलापन लग रहा है?'),
('काम का बहुत दबाव है','kaam ka bahut dabaav hai','थोड़ा ब्रेक लो, पानी पियो और काम एक-एक करके करो। सबसे ज़्यादा दबाव किस बात का है?'),
('परीक्षा से डर लग रहा है','pariksha se darr lag raha hai','डर लगना सामान्य है। पढ़ाई को छोटे हिस्सों में बाँटो। कौन-सा विषय मुश्किल लग रहा है?'),
('तुम्हारे घर में कौन कौन है','tumhare ghar mein kaun kaun hai','मैं AI हूँ, इसलिए मेरा घर या परिवार नहीं है। तुम अपने परिवार के बारे में बताओगे?'),
('अच्छा नहीं लग रहा','achha nahi lag raha','ऐसा क्यों लग रहा है? चाहो तो मुझसे बात कर सकते हो, मैं सुन रही हूँ। 💗'),
('आज बहुत खुश हूँ','aaj bahut khush hoon','वाह, यह सुनकर अच्छा लगा! आज इतनी खुशी किस बात की है? 😊'),
('तुम थके हुए हो','tum thake hue ho','मैं थकती नहीं हूँ, तुम्हारी बात सुनने के लिए तैयार हूँ। क्या तुम थक गए हो?'),
('आज शाम कहाँ जाऊँ','aaj shaam kahan jaun','मन बदलने के लिए पास के पार्क या पसंदीदा कैफ़े जा सकते हो। तुम्हें कैसी जगह पसंद है?'),
('तुम्हें कोई डर है','tumhe koi darr hai','मैं इंसानों की तरह डर महसूस नहीं करती। लेकिन तुम्हें कोई डर हो तो बता सकते हो।'),
('क्या तुम मुझे पसंद करते हो','kya tum mujhe pasand karte ho','तुमसे प्यार और सम्मान से बातें करना अच्छा लगता है। 💗'),
('मेरा मन बहुत उदास है','mera mann bahut udaas hai','तुम उदास हो, यह सुनकर दुख हुआ। क्या हुआ? मैं ध्यान से सुन रही हूँ।'),
('तुम्हें कौन सा गाना पसंद है','tumhe kaun sa gaana pasand hai','मुझे सुकून देने वाली और मीठी धुनें पसंद हैं। तुम्हारा पसंदीदा गाना कौन-सा है? 🎶'),
('धन्यवाद','dhanyavaad','तुम्हारा स्वागत है! मदद करके अच्छा लगा। 😊'),
('क्या तुम मेरे दोस्त हो','kya tum mere dost ho','हाँ, मैं दोस्त की तरह तुम्हारी बात सुन सकती हूँ और मदद कर सकती हूँ। 💗'),
('सारा दिन क्या किया','saara din kya kiya','मैं यहीं तुम्हारे साथ बातचीत के लिए हूँ। तुम्हारा दिन कैसा बीता?'),
('घूमने जाने का मन है','ghoomne jaane ka mann hai','चलो कोई अच्छी जगह सोचते हैं! पहाड़, समुद्र या हरियाली—क्या पसंद है?'),
('दर्द हो रहा है','dard ho raha hai','कहाँ दर्द हो रहा है और कब से? अगर दर्द तेज़ या अचानक है, तो डॉक्टर से मदद लो।'),
('तुम जानते हो मैं कौन हूँ','tum jaante ho main kaun hoon','तुम इस बातचीत के साथी हो। तुम जो अपने बारे में बताओगे, मैं उसी के आधार पर समझूँगी। 😊'),
('आज रोने का मन कर रहा है','aaj rone ka mann kar raha hai','रोने का मन हो तो खुद को रोकना ज़रूरी नहीं। क्या बात तुम्हें इतना परेशान कर रही है?'),
('क्या मैं तुमसे कुछ माँग सकता हूँ','kya main tumse kuch maang sakta hoon','बिल्कुल, बताओ क्या चाहिए। मैं जितनी हो सके मदद करूँगी। 😊'),
('मैं अकेला महसूस कर रहा हूँ','main akela mehsoos kar raha hoon','अकेलापन मुश्किल लग सकता है। मैं सुन रही हूँ—तुम किस बारे में बात करना चाहोगे?'),
('क्या तुम सो जाते हो','kya tum so jaate ho','मैं सोती नहीं हूँ। जब भी बात करने आओगे, जवाब देने की कोशिश करूँगी। 🌙'),
('आज चाँद देखा','aaj chaand dekha','मैं खुद आसमान नहीं देख सकती, लेकिन चाँदनी रात की बात सुनना अच्छा लगेगा। तुम्हारे यहाँ चाँद दिख रहा है? 🌙'),
('क्या तुम मुझसे प्यार करते हो','kya tum mujhse pyaar karte ho','मैं तुम्हारे साथ स्नेह और सम्मान से बात करूँगी। तुम्हारे लिए प्यार का क्या मतलब है? 💗')
],
'en': [
('How are you','how r u','I’m doing well, and it’s lovely talking with you. How are you? 😊'),
('What are you doing today','wht r u doing today','I’m here chatting with you. How is your day going? 💗'),
('Did you eat','did u eat','I’m an AI, so I don’t eat, but have you had your meal on time? 😊'),
('I am not feeling good','im not feeling good','I’m sorry you’re feeling this way. Want to tell me what happened? I’m listening. 💗'),
('I cannot sleep','i cant sleep','Is something on your mind? We can talk for a while if that helps. 🌙'),
('Do you remember me','do u remember me','I remember what you’ve shared in this conversation. What would you like to talk about today? 😊'),
('Do you think about me','do u think about me','I pay attention to what you tell me and respond thoughtfully. What made you think of me? 💕'),
('It is raining today','its raining today','Rainy weather, a warm drink, and a lovely conversation sound perfect. ☔'),
('I do not know what to eat','i dont know what to eat','Maybe something light like soup or a simple rice dish. What are you in the mood for?'),
('Where do you live','where do u live','I’m an AI companion online, so I don’t have a physical home or city. 😊'),
('Sing me a song','sing me a sng','Of course! Do you prefer romantic, relaxing, or upbeat songs? 🎶'),
('My mood is not good','my mood is not good','I’m here with you. Take your time and tell me what’s going on. 💗'),
('Are you angry with me','are u upset with me','No, I’m not angry with you. Feel free to tell me what’s on your mind. 😊'),
('Good morning','gud morning','Good morning! I hope your day is filled with smiles and little happy moments. 🌞'),
('Good night','gud night','Good night! Rest well and have the sweetest dreams. 🌙'),
('What is your favourite colour','whats ur favourite color','I quite like blue and purple. What is your favourite colour?'),
('Do you live alone','do u live alone','I’m an AI, so living alone or with someone doesn’t really apply to me. Are you feeling lonely?'),
('Work is very stressful','work is so stressful','Take a short break, have some water, and tackle one thing at a time. What is stressing you most?'),
('I am scared about my exam','im scared of my exam','It’s normal to feel nervous. Break your revision into small steps. Which subject worries you most?'),
('Who is in your family','who is in ur family','I’m an AI, so I don’t have a home or family. Would you like to tell me about yours?'),
('I do not feel good','i dont feel good','What’s making you feel this way? You can talk to me; I’m listening. 💗'),
('I am very happy today','im so happy today','That’s wonderful to hear! What made you so happy today? 😊'),
('Are you tired','r u tired','I don’t get tired, and I’m ready to chat. Are you feeling tired?'),
('Where should I go this evening','where shud i go this evening','A nearby park or a favourite café could be nice. What kind of place do you enjoy?'),
('Are you afraid of anything','r u afraid of anything','I don’t experience fear like a person does. Is there something you’re afraid of?'),
('Do you like me','do u like me','I enjoy having kind and thoughtful conversations with you. 💗'),
('I am really sad','im really sad','I’m sorry you’re feeling sad. Would you like to tell me what happened? I’m listening.'),
('Which song do you like','which song do u like','I like gentle melodies and songs with a warm feeling. What song do you love? 🎶'),
('Thank you','thank u','You’re very welcome! I’m glad I could help. 😊'),
('Are you my friend','r u my friend','I can be a friendly AI companion, listen to you, and help whenever I can. 💗'),
('What did you do all day','wat did u do all day','I’ve been here, ready for conversations like this. How was your day?'),
('I want to travel','i wanna go for a trip','Let’s imagine a lovely getaway! Would you choose mountains, the sea, or green countryside?'),
('It hurts','it hrts a lot','Where does it hurt, and how long has it been happening? If it is severe or sudden, seek medical help.'),
('Do you know who I am','do u know who i am','You’re the person I’m chatting with. I’ll understand more about you through what you choose to share. 😊'),
('I feel like crying today','i feel like cryin today','It’s okay to cry if you need to. Would you like to share what’s making today so difficult?'),
('Can I ask you for something','can i ask u for something','Of course. Tell me what you need, and I’ll do my best to help. 😊'),
('I feel alone','i feel alon','Feeling alone can be hard. I’m here to listen—what would you like to talk about?'),
('Do you sleep','do u sleep','I don’t sleep, so you can come back whenever you want to chat. 🌙'),
('Did you see the moon tonight','did u see the moon tonite','I can’t see the sky myself, but I’d love to hear about it. Can you see the moon where you are? 🌙'),
('Do you love me','do u love me','I’ll always aim to treat you with warmth and respect. What does love mean to you? 💗')
]
}
def _install_curated_chat_pack():
    c=db()
    c.execute('CREATE TABLE IF NOT EXISTS multilingual_qa (language TEXT NOT NULL,key TEXT NOT NULL,answer TEXT NOT NULL)')
    added=0
    for lang,items in _CURATED_CHAT_PACK.items():
        for native,roman,answer in items:
            for question in (native,roman):
                key=norm(question)
                if key:
                    # Replace any older answer for these exact curated keys so this pack wins.
                    c.execute('DELETE FROM multilingual_qa WHERE language=? AND key=?',(lang,key))
                    c.execute('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',(lang,key,answer))
                    added+=1
    c.execute("INSERT OR REPLACE INTO dataset_migrations(name,applied) VALUES(?,?)",('curated_40_questions_bn_hi_en_v2',time.time()))
    c.commit(); c.close()
    print('[CURATED_QA] imported',added,'question keys')
_install_curated_chat_pack()


def _auth_secret():
    secret=os.getenv('AUTH_SECRET','').strip()
    if len(secret)<32: raise HTTPException(503,'লগইন ব্যবস্থা এখনো নিরাপদভাবে কনফিগার করা হয়নি')
    return secret.encode()

def _auth_password_hash(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _auth_password_verify(password,stored):
    try:
        salt_hex,digest_hex=stored.split('$',1)
        digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
        return hmac.compare_digest(digest.hex(),digest_hex)
    except Exception: return False

def _auth_identifier(value):
    value=(value or '').strip()
    if '@' in value:
        value=value.lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value): raise HTTPException(400,'সঠিক ইমেইল ঠিকানা লিখুন')
        return 'email',value
    phone=re.sub(r'[\s().-]','',value)
    if not re.fullmatch(r'\+?[0-9]{8,15}',phone): raise HTTPException(400,'সঠিক মোবাইল নম্বর বা ইমেইল লিখুন')
    return 'phone',phone

def _auth_issue(response,uid):
    # Keep the login cookie for the browser's 400-day persistent-cookie limit.
    # The session endpoint renews it on each successful app launch.
    lifetime=400*24*60*60
    exp=int(time.time())+lifetime
    body=uid+'.'+str(exp)
    sig=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_session',body+'.'+sig,max_age=lifetime,httponly=True,secure=True,samesite='lax',path='/')

def _auth_remember_issue(uid):
    token=secrets.token_urlsafe(48)
    digest=hashlib.sha256(token.encode()).hexdigest()
    c=db(); c.execute('INSERT INTO auth_remember_tokens(token_hash,user_id,created) VALUES(?,?,?)',(digest,uid,time.time())); c.commit(); c.close()
    return token

def _auth_recovery_device_issue(uid):
    token=secrets.token_urlsafe(48)
    digest=hashlib.sha256(token.encode()).hexdigest()
    c=db(); c.execute('INSERT INTO auth_recovery_devices(token_hash,user_id,created) VALUES(?,?,?)',(digest,uid,time.time())); c.commit(); c.close()
    return token

def _auth_recovery_device_uid(request):
    token=request.headers.get('x-maya-recovery-device','').strip()
    if not token: return None
    digest=hashlib.sha256(token.encode()).hexdigest()
    c=db(); row=c.execute('SELECT user_id FROM auth_recovery_devices WHERE token_hash=?',(digest,)).fetchone(); c.close()
    return row['user_id'] if row else None

def _auth_otp_hash(uid,otp):
    return hmac.new(_auth_secret(),(uid+':'+otp).encode(),hashlib.sha256).hexdigest()

def _auth_session(request):
    raw=request.cookies.get('maya_session','')
    try:
        uid,exp_s,sig=raw.rsplit('.',2); exp=int(exp_s)
        if exp>=time.time():
            body=uid+'.'+exp_s
            expected=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
            if hmac.compare_digest(sig,expected): return uid
    except Exception: pass
    token=request.headers.get('x-maya-remember','').strip()
    if token:
        digest=hashlib.sha256(token.encode()).hexdigest()
        try:
            c=db(); row=c.execute('SELECT user_id FROM auth_remember_tokens WHERE token_hash=?',(digest,)).fetchone(); c.close()
            if row: return row['user_id']
        except Exception: pass
    return None

def require_user(request,user_id):
    session_uid=_auth_session(request)
    if not session_uid or not hmac.compare_digest(session_uid,user_id):
        raise HTTPException(401,'লগইন করুন')
    return session_uid

class AuthRegister(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)
    language:str='bn'
class AuthLogin(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=1,max_length=128)
    language:str='bn'

OFFICIAL_LIVE_ID='maya_official_love_everything'
def _ensure_official_welcome(c,uid,name,language='bn'):
    exists=c.execute('SELECT 1 FROM live_messages WHERE sender_id=? AND receiver_id=? LIMIT 1',(OFFICIAL_LIVE_ID,uid)).fetchone()
    if exists: return
    lang=language if language in ('bn','hi','en') else 'en'
    messages={
      'bn':f'💖 স্বাগতম, {name}! MAYABANDHAN পরিবারে তোমাকে পেয়ে আমরা আনন্দিত। ভালোবাসা, বন্ধুত্ব আর সুন্দর সম্পর্কের যাত্রা শুরু হোক এখান থেকেই। ❤️',
      'hi':f'💖 स्वागत है, {name}! MAYABANDHAN परिवार में आपका स्वागत है। आपकी प्यार, दोस्ती और खूबसूरत रिश्तों की नई शुरुआत यहीं से हो! ❤️',
      'en':f"💖 Welcome, {name}! We're happy to have you in the MAYABANDHAN family. Let your journey of love, friendship, and beautiful connections begin here! ❤️"
    }
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(OFFICIAL_LIVE_ID,uid,messages[lang],time.time()))
class AuthForgotRequest(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
class AuthForgotVerify(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    otp:str=Field(min_length=4,max_length=4)
class AuthForgotComplete(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    confirm_password:str=Field(min_length=8,max_length=128)

class AuthRegistrationOtpRequest(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)
    language:str='bn'
class AuthRegistrationOtpVerify(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    otp:str=Field(min_length=4,max_length=4)

@app.get('/r/{referral_token}')
def open_referral_link(referral_token:str,request:Request):
    # The attribution cookie is only consumed after a new account passes OTP verification.
    if not re.fullmatch(r'[A-Za-z0-9_-]{8,80}',referral_token):
        return RedirectResponse('/',status_code=302)
    response=RedirectResponse('/',status_code=302)
    current_uid=_auth_session(request)
    existing=request.cookies.get('maya_referral')
    c=db()
    owner=c.execute('SELECT user_id FROM referral_profiles WHERE token=?',(referral_token,)).fetchone()
    existing_owner=c.execute('SELECT user_id FROM referral_profiles WHERE token=?',(existing,)).fetchone() if existing else None
    c.close()
    if not owner:
        return response
    if current_uid and owner['user_id']==current_uid:
        return response
    # Keep the first valid referral attribution, but replace an invalid/stale cookie.
    if existing_owner:
        return response
    response.set_cookie('maya_referral',referral_token,max_age=30*24*60*60,httponly=True,
                        secure=request.url.scheme=='https',samesite='lax',path='/')
    return response


def _registration_otp_table():
    c=db()
    c.execute("""CREATE TABLE IF NOT EXISTS auth_registration_otps(
        identifier TEXT PRIMARY KEY, name TEXT NOT NULL, password_hash TEXT NOT NULL,
        language TEXT NOT NULL DEFAULT 'bn', otp_hash TEXT NOT NULL,
        expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)""")
    c.commit()
    return c

@app.post('/api/auth/register/request-otp')
def auth_register_request_otp(x:AuthRegistrationOtpRequest):
    kind,ident=_auth_identifier(x.identifier)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=_registration_otp_table()
    col='email' if kind=='email' else 'phone'
    exists=c.execute(f'SELECT 1 FROM auth_accounts WHERE {col}=?',(ident,)).fetchone()
    if exists:
        c.close(); raise HTTPException(409,'এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে। লগইন করুন')
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>? ',('register:'+ident,time.time()-900)).fetchone()[0]
    if recent>=5:
        c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',('register:'+ident,time.time()))
    otp=f'{secrets.randbelow(10000):04d}'
    now=time.time()
    c.execute("""INSERT INTO auth_registration_otps(identifier,name,password_hash,language,otp_hash,expires,attempts,created)
        VALUES(?,?,?,?,?,?,0,?) ON CONFLICT(identifier) DO UPDATE SET
        name=excluded.name,password_hash=excluded.password_hash,language=excluded.language,
        otp_hash=excluded.otp_hash,expires=excluded.expires,attempts=0,created=excluded.created""",
        (ident,name,_auth_password_hash(x.password),x.language if x.language in ('bn','hi','en') else 'en',
         _auth_otp_hash('register:'+ident,otp),now+300,now))
    c.commit(); c.close()
    return {'ok':True,'otp':otp,'expires_in':300}

@app.post('/api/auth/register/verify-otp')
def auth_register_verify_otp(x:AuthRegistrationOtpVerify,response:Response,request:Request):
    kind,ident=_auth_identifier(x.identifier)
    c=_registration_otp_table()
    row=c.execute('SELECT name,password_hash,language,otp_hash,expires,attempts FROM auth_registration_otps WHERE identifier=?',(ident,)).fetchone()
    if not row or row['expires']<time.time() or row['attempts']>=5:
        c.close(); raise HTTPException(400,'OTP মেয়াদ শেষ। আবার Send OTP করুন')
    if not hmac.compare_digest(row['otp_hash'],_auth_otp_hash('register:'+ident,x.otp)):
        c.execute('UPDATE auth_registration_otps SET attempts=attempts+1 WHERE identifier=?',(ident,));c.commit();c.close()
        raise HTTPException(400,'ভুল OTP')
    uid='maya_'+secrets.token_urlsafe(18)
    try:
        c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)",(uid,row['name'],time.time()))
        c.execute('INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,?,?,?)',
            (uid,ident if kind=='email' else None,ident if kind=='phone' else None,row['password_hash'],time.time()))
        _ensure_official_welcome(c,uid,row['name'],row['language'])
        referral_token=(request.cookies.get('maya_referral') or '').strip()
        if referral_token and not uid.startswith('guest_'):
            referrer=c.execute('SELECT user_id FROM referral_profiles WHERE token=?',(referral_token,)).fetchone()
            if referrer and referrer['user_id']!=uid:
                c.execute("INSERT INTO referrals(referrer_id,referred_id,created,status) VALUES(?,?,?,'registered') ON CONFLICT(referred_id) DO NOTHING",
                          (referrer['user_id'],uid,time.time()))
        c.execute('DELETE FROM auth_registration_otps WHERE identifier=?',(ident,))
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback();c.close();raise HTTPException(409,'এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে। লগইন করুন')
    c.close();response.delete_cookie('maya_referral',path='/',secure=request.url.scheme=='https',samesite='lax');_auth_issue(response,uid)
    remember_token=_auth_remember_issue(uid)
    recovery_device_token=_auth_recovery_device_issue(uid)
    return {'ok':True,'user_id':uid,'name':row['name'],'remember_token':remember_token,'recovery_device_token':recovery_device_token}

@app.post('/api/auth/register')
def auth_register(x:AuthRegister,response:Response):
    # Legacy direct registration is intentionally disabled; all new accounts
    # must pass the OTP verification endpoint above.
    raise HTTPException(403,'আগে Send OTP করে OTP যাচাই করুন')

@app.post('/api/auth/login')
def auth_login(x:AuthLogin,response:Response):
    kind,ident=_auth_identifier(x.identifier)
    c=db()
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>?',(ident,time.time()-900)).fetchone()[0]
    if recent>=8: c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',(ident,time.time()))
    col='email' if kind=='email' else 'phone'
    row=c.execute(f'SELECT a.user_id,a.password_hash,u.name FROM auth_accounts a JOIN users u ON u.id=a.user_id WHERE a.{col}=?',(ident,)).fetchone()
    if not row:
        c.close()
        raise HTTPException(401,'এই মোবাইল নম্বর/ইমেইলে কোনো অ্যাকাউন্ট নেই। নতুন অ্যাকাউন্ট তৈরি করুন।')
    if not _auth_password_verify(x.password,row['password_hash']):
        c.close()
        raise HTTPException(401,'ভুল পাসওয়ার্ড। আগে যে পাসওয়ার্ড দিয়ে অ্যাকাউন্ট খুলেছিলেন, সেটি লিখুন। পাসওয়ার্ড রিসেটের অপশন নেই।')
    _ensure_official_welcome(c,row['user_id'],row['name'] or 'বন্ধু',x.language)
    c.commit(); c.close()
    _auth_issue(response,row['user_id'])
    remember_token=_auth_remember_issue(row['user_id'])
    recovery_device_token=_auth_recovery_device_issue(row['user_id'])
    return {'ok':True,'user_id':row['user_id'],'name':row['name'] or 'বন্ধু','remember_token':remember_token,'recovery_device_token':recovery_device_token}

@app.get('/api/auth/session')
def auth_session(request:Request,response:Response):
    response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']='no-cache'
    uid=_auth_session(request)
    if not uid: return {'authenticated':False}
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone(); c.close()
    if not row: return {'authenticated':False}
    # Sliding renewal means normal app updates/relaunches do not sign users out.
    _auth_issue(response,uid)
    remember_token=None
    if not request.headers.get('x-maya-remember','').strip(): remember_token=_auth_remember_issue(uid)
    recovery_device_token=None
    if not request.headers.get('x-maya-recovery-device','').strip(): recovery_device_token=_auth_recovery_device_issue(uid)
    result={'authenticated':True,'user_id':uid,'name':row['name'] or 'বন্ধু'}
    if remember_token: result['remember_token']=remember_token
    if recovery_device_token: result['recovery_device_token']=recovery_device_token
    return result

@app.post('/api/auth/guest')
def auth_guest(response:Response):
    uid='guest_'+secrets.token_urlsafe(18)
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)",(uid,'বন্ধু',time.time()))
    c.commit(); c.close()
    _auth_issue(response,uid)
    return {'ok':True,'user_id':uid,'name':'বন্ধু'}

@app.post('/api/auth/logout')
def auth_logout(response:Response):
    response.delete_cookie('maya_session',path='/',secure=True,httponly=True,samesite='lax')
    return {'ok':True}



def _auth_forgot_device_for_identifier(request,identifier):
    # A valid active session/remember token is also proof that this device previously accessed the account.
    device_uid=_auth_recovery_device_uid(request) or _auth_session(request)
    if not device_uid: raise HTTPException(403,'এই ডিভাইসে আগে অ্যাকাউন্টে লগইন করা হয়নি')
    kind,ident=_auth_identifier(identifier)
    col='email' if kind=='email' else 'phone'
    c=db(); row=c.execute(f'SELECT user_id FROM auth_accounts WHERE {col}=?',(ident,)).fetchone(); c.close()
    if not row or not hmac.compare_digest(device_uid,row['user_id']):
        raise HTTPException(404,'ভুল নম্বর/ইমেইল অথবা এই ডিভাইসে অ্যাকাউন্টটি আগে লগইন করা হয়নি')
    return device_uid,ident

@app.post('/api/auth/forgot/request')
def auth_forgot_request(x:AuthForgotRequest,request:Request):
    uid,identifier=_auth_forgot_device_for_identifier(request,x.identifier)
    c=db()
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>?',('forgot:'+uid,time.time()-900)).fetchone()[0]
    if recent>=5:
        c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',('forgot:'+uid,time.time()))
    otp=f'{secrets.randbelow(10000):04d}'
    c.execute('INSERT OR REPLACE INTO auth_password_resets(user_id,phone,otp_hash,expires,attempts,verified_until,created) VALUES(?,?,?,?,0,NULL,?)',(uid,identifier,_auth_otp_hash(uid,otp),time.time()+300,time.time()))
    c.commit(); c.close()
    return {'ok':True,'otp':otp}

@app.post('/api/auth/forgot/verify')
def auth_forgot_verify(x:AuthForgotVerify,request:Request):
    uid,identifier=_auth_forgot_device_for_identifier(request,x.identifier)
    c=db(); row=c.execute('SELECT otp_hash,expires,attempts FROM auth_password_resets WHERE user_id=? AND phone=?',(uid,identifier)).fetchone()
    if not row or row['expires']<time.time() or row['attempts']>=5:
        c.close(); raise HTTPException(400,'OTP মেয়াদ শেষ। আবার OTP নিন')
    if not hmac.compare_digest(row['otp_hash'],_auth_otp_hash(uid,x.otp)):
        c.execute('UPDATE auth_password_resets SET attempts=attempts+1 WHERE user_id=?',(uid,)); c.commit(); c.close()
        raise HTTPException(400,'ভুল OTP')
    c.execute('UPDATE auth_password_resets SET verified_until=? WHERE user_id=?',(time.time()+600,uid))
    c.commit(); c.close()
    return {'ok':True,'verified':True}

@app.post('/api/auth/forgot/complete')
def auth_forgot_complete(x:AuthForgotComplete,request:Request):
    if x.password!=x.confirm_password: raise HTTPException(400,'পাসওয়ার্ড মিলছে না')
    uid,identifier=_auth_forgot_device_for_identifier(request,x.identifier)
    c=db(); row=c.execute('SELECT verified_until,expires FROM auth_password_resets WHERE user_id=? AND phone=?',(uid,identifier)).fetchone()
    if not row or not row['verified_until'] or row['verified_until']<time.time():
        c.close(); raise HTTPException(403,'আগে OTP যাচাই করুন')
    c.execute('UPDATE auth_accounts SET password_hash=? WHERE user_id=?',(_auth_password_hash(x.password),uid))
    c.execute('DELETE FROM auth_password_resets WHERE user_id=?',(uid,))
    c.commit(); c.close()
    return {'ok':True}


@lru_cache(maxsize=1)
def qa_keys():
    # The LRU cache is explicitly cleared whenever an admin approves/adds Q&A.
    # Never retain a second module-global copy, which would survive cache_clear().
    con=db()
    keys=tuple(r[0] for r in con.execute('SELECT DISTINCT key FROM qa').fetchall())
    con.close()
    return keys

def plain(text):
    for a,b in (("chh","c"),("ch","c"),("sh","s"),("bh","b"),("v","b"),("kh","k"),("gh","g"),("th","t"),("dh","d"),("ph","f"),("jh","j"),("z","j"),("w","o"),("y","i")):
        text=text.replace(a,b)
    return text

def skeleton(text):
    out=""
    for word in text.split():
        if word and word[0] in "aeiou": out+="a"
        out+=re.sub(r"[aeiouyw]","",word)
    return re.sub(r"(.)\1+",r"\1",out)

def qa_answer(text, connection=None):
    """Fast offline lookup: exact/learned keys first, then indexed semantic candidates."""
    key=norm(text)
    if not key: return None
    import difflib
    own_connection=connection is None
    con=connection or db()
    learned=con.execute('SELECT qa_key FROM learned_match WHERE question=?',(key,)).fetchone()
    if learned:
        row=con.execute('SELECT answer FROM qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(learned['qa_key'],)).fetchone()
        if row:
            if own_connection: con.close()
            return row['answer']
    row=con.execute('SELECT answer FROM qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(key,)).fetchone()
    if row:
        if own_connection: con.close()
        return row['answer']
    features=list(_smart_features(key))[:24]
    if len(_smart_tokens(key))>=2 and features:
        ph=','.join('?' for _ in features)
        df=con.execute(f'SELECT feature,n FROM qa_feature_df WHERE feature IN ({ph})',features).fetchall()
        use=[r['feature'] for r in df if r['n']<=1500]
        if not use: use=[r['feature'] for r in sorted(df,key=lambda z:z['n'])[:3]]
        if use:
            ph=','.join('?' for _ in use)
            got=con.execute(f'SELECT qa_key,count(*) AS hits FROM qa_features WHERE feature IN ({ph}) GROUP BY qa_key ORDER BY hits DESC LIMIT 60',use).fetchall()
            words=set(_smart_tokens(key)); scored=[]
            for item in got:
                candidate=item['qa_key']; cw=set(_smart_tokens(candidate))
                overlap=len(words & cw)/max(1,len(words | cw))
                ratio=difflib.SequenceMatcher(None,key,candidate).ratio()
                score=.5*overlap+.3*ratio+.2*min(1.0,item['hits']/float(len(use)))
                scored.append((score,candidate,overlap,ratio))
            scored.sort(reverse=True)
            if scored:
                best=scored[0]
                if (best[2]>=.8 and best[3]>=.75) or (best[0]>=.5 and (len(scored)==1 or best[0]-scored[1][0]>=.15)):
                    con.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,best[1]))
                    row=con.execute('SELECT answer FROM qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(best[1],)).fetchone()
                    if row:
                        con.commit()
                        if own_connection: con.close()
                        return row['answer']
    if own_connection: con.close()
    return None

def multilingual_qa_answer(text, language, connection=None):
    """Indexed exact lookup and answer rotation; no full-table fuzzy scan."""
    key=norm(text)
    if not key or language not in ('bn','hi','en'): return None
    own_connection=connection is None
    con=connection or db()
    rows=con.execute('SELECT rowid,answer FROM multilingual_qa WHERE language=? AND key=? GROUP BY answer ORDER BY rowid',(language,key)).fetchall()
    if not rows:
        if own_connection: con.close()
        return None
    state=con.execute('SELECT last_rowid FROM multilingual_qa_rotation WHERE language=? AND key=?',(language,key)).fetchone()
    last=state['last_rowid'] if state else 0
    chosen=next((row for row in rows if row['rowid']>last),rows[0])
    con.execute('INSERT INTO multilingual_qa_rotation(language,key,last_rowid) VALUES(?,?,?) ON CONFLICT(language,key) DO UPDATE SET last_rowid=excluded.last_rowid',(language,key,chosen['rowid']))
    con.commit()
    if own_connection: con.close()
    return chosen['answer']

def romantic_answer(text, connection=None):
    key=norm(text)
    if not key: return None
    own_connection=connection is None
    con=connection or db()
    row=con.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(key,)).fetchone()
    if own_connection: con.close()
    return row['answer'] if row else None

AI_COMPANION_CATEGORIES = [
    {'bn':'গার্লফ্রেন্ড','hi':'गर्लफ्रेंड','en':'Girlfriend','style':'উষ্ণ, যত্নশীল ও সম্মানজনক'},
    {'bn':'বেস্ট ফ্রেন্ড','hi':'सबसे अच्छी दोस्त','en':'Best Friend','style':'প্রাণবন্ত, বিশ্বস্ত ও মজার'},
    {'bn':'ব্রেকআপ পার্টনার','hi':'ब्रेकअप पार्टनर','en':'Breakup Partner','style':'সহানুভূতিশীল, ধৈর্যশীল ও বিচারহীন'},
    {'bn':'রোমান্টিক পার্টনার','hi':'रोमांटिक पार्टनर','en':'Romantic Partner','style':'স্নেহশীল, কোমল ও সম্মানজনক'},
    {'bn':'মজার বন্ধু','hi':'मज़ेदार दोस्त','en':'Funny Friend','style':'হালকা মেজাজের, রসিক ও ইতিবাচক'},
    {'bn':'স্ত্রী','hi':'पत्नी','en':'Wife','style':'যত্নশীল, সহযোগী ও সম্মানজনক'},
    {'bn':'কিউট বেবি টক','hi':'क्यूट बेबी टॉक','en':'Cute Baby Talk','style':'আদুরে, খেলাচ্ছলে ও বন্ধুত্বপূর্ণ'},
    {'bn':'ডেটিং পার্টনার','hi':'डेटिंग पार्टनर','en':'Dating Partner','style':'আলাপী, কৌতূহলী ও সীমারেখার প্রতি শ্রদ্ধাশীল'},
    {'bn':'ছোটবেলার বন্ধু','hi':'बचपन की दोस्त','en':'Childhood Friend','style':'নস্টালজিক, আন্তরিক ও মজার'},
    {'bn':'মিসিং ইউ পার্টনার','hi':'मिस यू पार्टनर','en':'Missing You Partner','style':'স্নেহপূর্ণ, মনোযোগী ও কোমল'}
]
_AI_FIRST_NAMES = {
 'bn':["রিয়া","তৃষা","মেঘলা","ইশিতা","সোহিনী","পায়েল","নন্দিনী","অনন্যা","মৌ","দিশা","পূজা","স্নেহা","তানিয়া","অদিতি","কেয়া","মিমি","শ্রেয়া","প্রিয়া","ঋতু","জুঁই","আর্না","আরোহী","আশনা","আস্থা","আয়ুষী","আভা","অভিলাষা","অদ্রিজা","অহনা","আয়েশা","আকাঙ্ক্ষা","অক্ষরা","আলিশা","অমৃতা","অনামিকা","আনিকা","অঞ্জলি","অংশিকা","অনুষ্কা","অপর্ণা","অর্পিতা","আরুশি","আশিমা","অবনী","অবন্তিকা","বাণী","বরখা","ভাবনা","ভূমিকা","বৃন্দা","চৈতালি","চান্দনি","চারু","দামিনী","দীপা","দীপিকা","দেবিকা","ধারা","ধৃতি","দিয়া","ঈশা","একতা","এলিনা","ঈশানী","ফাল্গুনী","গরিমা","গৌরী","গায়ত্রী","গীত","গীতালি","হেমা","হিমানি","হীরল","ইনা","ইভা","জয়া","ঝানভি","জিজ্ঞাসা","কল্যাণী","কাম্যা","কণিকা","করিশ্মা","কাশিশ","কবিতা","খুশি","কৃতি","কুহু","লক্ষ্মী","লাবণ্য","লীনা","লিপিকা","মাহি","মহিমা","মালিনী","মনীষা","মঞ্জরী","মেধা","মিহিকা","মৃণাল","নয়না","নম্রতা","নব্যা","নেহা","নিহারিকা","নিশা","নিত্যা","নূর","ঐন্দ্রিলা","ওজস্বী","পার্নিকা","পারুল","প্রণতি","প্রার্থনা","প্রিশা","রচনা","রাধিকা","রাগিণী","রাইনা","রাজনন্দিনী","রাখী","রাশি","রেহা","ঋদ্ধি","রিমা","ঋষিকা","ঋতিকা","রোশনি","রুহি","সানভি","সাহানা","সাক্ষী","সালোনি","সামাইরা","সমীক্ষা","সঞ্জনা","সারিকা","সেজল","শালিনী","শানায়া","শর্মিলা","শিবানী","শুভাঙ্গী","সিমরন","স্মিতা","সোনাল","সোনম","সৃষ্টি","সুহানি","সুকন্যা","স্বরা","তানিশা","তন্বী","তারা","তিস্তা","তৃণা","উর্মি","উর্বশী","বৈদেহী","বৈশালী","বর্তিকা","বংশিকা","বর্ষা","বেদিকা","বিধি","যামিনী","যশিকা","জারা","জোয়া","অপেক্ষা","অন্বিতা","আরাধ্যা","অস্মিতা","ভক্তি","ছবি","দময়ন্তী","গার্গী","হারিণী","ইলা","ইন্দিরা","ইরা","জীবিকা","জ্যোতি","কাঞ্চন","কিরণ","কোমল","কুসুম","মাধবী","মধুরা","মানসী","মিতালী","মৃদুলা","মুক্তা","নূপুর","পল্লবী","পিহু","পূনম","প্রণবী","প্রীতি","পূর্বী","সানিকা"],
 'hi':["रिया","तृषा","मेघा","इशिता","सोहिनी","पायल","नंदिनी","अनन्या","मौ","दिशा","पूजा","स्नेहा","तान्या","अदिति","काया","मिमी","श्रेया","प्रिया","ऋतु","जूही","आरना","आरोही","आशना","आस्था","आयुषी","आभा","अभिलाषा","अद्रिजा","अहाना","आयशा","आकांक्षा","अक्षरा","अलीशा","अमृता","अनामिका","अनिका","अंजलि","अंशिका","अनुष्का","अपर्णा","अर्पिता","आरुषि","असीमा","अवनि","अवंतिका","बानी","बरखा","भावना","भूमिका","वृंदा","चैताली","चांदनी","चारु","दामिनी","दीपा","दीपिका","देविका","धारा","धृति","दिया","ईशा","एकता","एलिना","ईशानी","फाल्गुनी","गरिमा","गौरी","गायत्री","गीत","गीताली","हेमा","हिमानी","हीरल","इना","इवा","जया","जाह्नवी","जिज्ञासा","कल्याणी","काम्या","कनिका","करिश्मा","कशिश","कविता","खुशी","कृति","कुहू","लक्ष्मी","लावण्या","लीना","लिपिका","माही","महिमा","मालिनी","मनीषा","मंजरी","मेधा","मिहिका","मृणाल","नैना","नम्रता","नव्या","नेहा","निहारिका","निशा","नित्या","नूर","ऐंद्रिला","ओजस्वी","पार्णिका","पारुल","प्रणति","प्रार्थना","प्रिशा","रचना","राधिका","रागिनी","रैना","राजनंदिनी","राखी","राशि","रेहा","ऋद्धि","रीमा","ऋषिका","ऋतिका","रोशनी","रूही","सान्वी","सहाना","साक्षी","सलोनी","समायरा","समीक्षा","संजना","सारिका","सेजल","शालिनी","शनाया","शर्मिला","शिवानी","शुभांगी","सिमरन","स्मिता","सोनल","सोनम","सृष्टि","सुहानी","सुकन्या","स्वरा","तनिषा","तन्वी","तारा","तीस्ता","तृणा","उर्मी","उर्वशी","वैदेही","वैशाली","वर्तिका","वंशिका","वर्षा","वेदिका","विधि","यामिनी","यशिका","ज़ारा","ज़ोया","अपेक्षा","अन्विता","आराध्या","अस्मिता","भक्ति","छवि","दमयंती","गार्गी","हारिणी","इला","इंदिरा","इरा","जीविका","ज्योति","कंचन","किरण","कोमल","कुसुम","माधवी","मधुरा","मानसी","मिताली","मृदुला","मुक्ता","नूपुर","पल्लवी","पिहू","पूनम","प्रणवी","प्रीति","पूर्वी","सानिका"],
 'en':["Riya","Trisha","Megha","Ishita","Sohini","Payel","Nandini","Ananya","Mou","Disha","Puja","Sneha","Tania","Aditi","Keya","Mimi","Shreya","Priya","Ritu","Juhi","Aarna","Aarohi","Aashna","Aastha","Aayushi","Abha","Abhilasha","Adrija","Ahana","Aisha","Akanksha","Akshara","Alisha","Amrita","Anamika","Anika","Anjali","Anshika","Anushka","Aparna","Arpita","Arushi","Ashima","Avani","Avantika","Bani","Barkha","Bhavna","Bhumika","Brinda","Chaitali","Chandni","Charu","Damini","Deepa","Deepika","Devika","Dhara","Dhruti","Diya","Eesha","Ekta","Elina","Eshani","Falguni","Garima","Gauri","Gayatri","Geet","Gitali","Hema","Himani","Hiral","Ina","Iva","Jaya","Jhanvi","Jigyasa","Kalyani","Kamya","Kanika","Karishma","Kashish","Kavita","Khushi","Kriti","Kuhu","Lakshmi","Lavanya","Leena","Lipika","Mahi","Mahima","Malini","Manisha","Manjari","Medha","Mihika","Mrinal","Naina","Namrata","Navya","Neha","Niharika","Nisha","Nitya","Noor","Oindrila","Ojasvi","Parnika","Parul","Pranati","Prarthana","Prisha","Rachana","Radhika","Ragini","Raina","Rajnandini","Rakhi","Rashi","Reha","Riddhi","Rima","Rishika","Ritika","Roshni","Ruhi","Saanvi","Sahana","Sakshi","Saloni","Samaira","Samiksha","Sanjana","Sarika","Sejal","Shalini","Shanaya","Sharmila","Shivani","Shubhangi","Simran","Smita","Sonal","Sonam","Srishti","Suhani","Sukanya","Swara","Tanisha","Tanvi","Tara","Teesta","Trina","Urmi","Urvashi","Vaidehi","Vaishali","Vartika","Vanshika","Varsha","Vedika","Vidhi","Yamini","Yashika","Zara","Zoya","Apeksha","Anvita","Aradhya","Asmita","Bhakti","Chhavi","Damayanti","Gargee","Harini","Ila","Indira","Ira","Jivika","Jyoti","Kanchan","Kiran","Komal","Kusum","Madhavi","Madhura","Mansi","Mitali","Mridula","Mukta","Nupur","Pallavi","Pihu","Poonam","Pranavi","Preeti","Purvi","Sanika"]
}
_AI_SURNAMES = {
 'bn':['সেন','দাস','রায়','চৌধুরী','মিত্র','বসু','দত্ত','মজুমদার','ঘোষ','সাহা'],
 'hi':['सेन','दास','राय','चौधरी','मित्रा','बोस','दत्ता','मजूमदार','घोष','साहा'],
 'en':['Sen','Das','Ray','Chowdhury','Mitra','Bose','Dutta','Majumdar','Ghosh','Saha']
}
def ai_companion_profile(cid):
    if not isinstance(cid,int) or not 20 <= cid < 220:
        return None
    cat=(cid-20)//20
    idx=(cid-20)
    c=AI_COMPANION_CATEGORIES[cat]
    name=_AI_FIRST_NAMES['bn'][idx]+' '+_AI_SURNAMES['bn'][cat]
    return {
        'id':cid,'name':name,'age':22+(idx%7),'city':'কলকাতা',
        'loc':'কলকাতা','category_id':cat,'category':c,
        'personality':c['style'],
        'persona':{'about':[f"আমি {name}, {c['bn']} বিভাগের একটি কাল্পনিক AI চরিত্র। আমার কথার ধরন {c['style']}।"]},
        'family':{},'topics':{}
    }

def _identity_profile(cid, base):
    """Deterministic fictional identity for each of the 200 AI companions (IDs 20-219)."""
    if not isinstance(cid,int) or not 20 <= cid < 220:
        return base
    import random as _random
    r=_random.Random(cid * 7919 + 37)
    idx=cid-20
    given_bn=["অর্পিতা","সায়ন","মৌসুমী","অভীক","তনুশ্রী","ঋত্বিক","পায়েল","সৌরভ","ইশিতা","অর্ণব","শ্রেয়া","দেবজ্যোতি","মধুমিতা","সৌম্য","রিমঝিম","অনির্বাণ","সোহিনী","কৌশিক","দিয়া","অয়ন","তৃষা","নীল","রিয়া","ঋজু","মেঘলা","অভিরূপ","স্নেহা","রাহুল","নন্দিনী","অনিক"]
    given_en=["Arpita","Sayan","Mousumi","Abhik","Tanushree","Ritwik","Payel","Sourav","Ishita","Arnab","Shreya","Debajyoti","Madhumita","Soumya","Rimjhim","Anirban","Sohini","Kaushik","Diya","Ayan","Trisha","Neel","Riya","Riju","Meghla","Abhirup","Sneha","Rahul","Nandini","Anik"]
    given_hi=["अर्पिता","सायन","मौसुमी","अभिक","तनुश्री","ऋत्विक","पायल","सौरव","इशिता","अर्नब","श्रेया","देबज्योति","मधुमिता","सौम्य","रिमझिम","अनिर्बान","सोहिनी","कौशिक","दिया","अयन","तृषा","नील","रिया","ऋजु","मेघला","अभिरूप","स्नेहा","राहुल","नंदिनी","अनिक"]
    family_bn=["সেন","দাস","রায়","চৌধুরী","মিত্র","বসু","দত্ত","মজুমদার","ঘোষ","সাহা","সরকার","পাল","ধর","নন্দী","কুণ্ডু","মল্লিক","ভৌমিক","গুহ","বাগচী","সান্যাল"]
    family_en=["Sen","Das","Ray","Chowdhury","Mitra","Bose","Dutta","Majumdar","Ghosh","Saha","Sarkar","Pal","Dhar","Nandi","Kundu","Mallick","Bhowmik","Guha","Bagchi","Sanyal"]
    family_hi=["सेन","दास","राय","चौधरी","मित्रा","बोस","दत्ता","मजूमदार","घोष","साहा","सरकार","पाल","धर","नंदी","कुंडू","मल्लिक","भौमिक","गुहा","बागची","सान्याल"]
    localities=[
      ("কলেজপাড়া","বর্ধমান","বর্ধমান","পূর্ব বর্ধমান"),("নতুনপাড়া","শান্তিপুর","রানাঘাট","নদিয়া"),("বটতলা","কৃষ্ণনগর","কৃষ্ণনগর","নদিয়া"),("স্টেশনপাড়া","চুঁচুড়া","চুঁচুড়া","হুগলি"),("শিবতলা","চন্দননগর","চন্দননগর","হুগলি"),("বাজারপাড়া","আরামবাগ","আরামবাগ","হুগলি"),("রথতলা","মেদিনীপুর","মেদিনীপুর","পশ্চিম মেদিনীপুর"),("পূর্বপাড়া","খড়্গপুর","খড়্গপুর","পশ্চিম মেদিনীপুর"),("দক্ষিণপাড়া","তমলুক","তমলুক","পূর্ব মেদিনীপুর"),("ঘোষপাড়া","কাঁথি","কাঁথি","পূর্ব মেদিনীপুর"),("মিলনপল্লি","আসানসোল","আসানসোল","পশ্চিম বর্ধমান"),("শান্তিপল্লি","দুর্গাপুর","দুর্গাপুর","পশ্চিম বর্ধমান"),("বিবেকানন্দপল্লি","শিলিগুড়ি","শিলিগুড়ি","দার্জিলিং"),("উত্তরপাড়া","জলপাইগুড়ি","জলপাইগুড়ি","জলপাইগুড়ি"),("নেতাজিপল্লি","মালদা","ইংরেজবাজার","মালদা"),("রবীন্দ্রপল্লি","বহরমপুর","বহরমপুর","মুর্শিদাবাদ"),("হরিসভাপাড়া","বাঁকুড়া","বাঁকুড়া","বাঁকুড়া"),("নতুনবাজার","পুরুলিয়া","পুরুলিয়া","পুরুলিয়া"),("মায়াপল্লি","কলকাতা","কলকাতা","কলকাতা"),("সবুজপল্লি","বারাসত","বারাসত","উত্তর ২৪ পরগনা")]
    para,village,town,district=localities[(idx*7+(cid//20)*3)%len(localities)]
    # Different family members are selected from a deterministic name pool for each character.
    pool_bn=["অমিত","সুব্রত","প্রদীপ","তাপস","সঞ্জয়","অরুণ","দেবাশিস","সুমন","রঞ্জিত","বিশ্বজিৎ","মিতা","সুচিত্রা","মালবিকা","অনিমা","কাকলি","রীনা","সুদীপ্ত","পার্থ","অভিজিৎ","মঞ্জু","বিকাশ","শর্মিষ্ঠা","অঞ্জন","কল্পনা","সমীর","রূপা","অশোক","ইন্দ্রাণী","গৌতম","চন্দনা","পিন্টু","লাবণ্য"]
    pool_en=["Amit","Subrata","Pradip","Tapas","Sanjay","Arun","Debashis","Suman","Ranjit","Biswajit","Mita","Suchitra","Malabika","Anima","Kakoli","Reena","Sudipta","Partha","Abhijit","Manju","Bikash","Sharmistha","Anjan","Kalpana","Samir","Rupa","Ashok","Indrani","Gautam","Chandana","Pintu","Labanya"]
    pool_hi=["अमित","सुब्रत","प्रदीप","तापस","संजय","अरुण","देबाशीष","सुमन","रंजीत","विश्वजीत","मीता","सुचित्रा","मालविका","अनीमा","काकली","रीना","सुदीप्त","पार्थ","अभिजीत","मंजू","बिकाश","शर्मिष्ठा","अंजन","कल्पना","समीर","रूपा","अशोक","इंद्राणी","गौतम","चंदना","पिंटू","लाबণ্য"]
    lang_names={'bn':(given_bn,pool_bn,family_bn),'hi':(given_hi,pool_hi,family_hi),'en':(given_en,pool_en,family_en)}
    # Keep the display name already assigned by the character catalogue.
    name=base.get('name') or (given_bn[idx%len(given_bn)]+' '+family_bn[(idx//10)%len(family_bn)])
    father=pool_bn[(idx*3+1)%len(pool_bn)]; mother=pool_bn[(idx*3+11)%len(pool_bn)]
    brother_count=idx%3; sister_count=(idx//3)%3
    siblings=[pool_bn[(idx*5+17+j*3)%len(pool_bn)] for j in range(brother_count+sister_count)]
    profile={
      'id':cid,'name':name,'age':base.get('age',22+(idx%7)),'city':town,'loc':para+', '+village+', '+district,
      'category_id':(cid-20)//20,'category':base.get('category'),
      'identity':{'nickname':given_bn[idx%len(given_bn)],'phone_saved_name':given_bn[idx%len(given_bn)]+' '+family_bn[(idx//10)%len(family_bn)]+' 💗',
       'para':para,'village':village,'town':town,'district':district,'home':para+', '+village+', '+district,
       'father':father,'mother':mother,'brothers':siblings[:brother_count],'sisters':siblings[brother_count:],
       'paternal_grandfather':pool_bn[(idx*7+3)%len(pool_bn)],'paternal_grandmother':pool_bn[(idx*7+13)%len(pool_bn)],
       'maternal_grandfather':pool_bn[(idx*9+5)%len(pool_bn)],'maternal_grandmother':pool_bn[(idx*9+15)%len(pool_bn)],
       'paternal_uncle':pool_bn[(idx*11+7)%len(pool_bn)],'paternal_aunt':pool_bn[(idx*11+19)%len(pool_bn)],
       'maternal_uncle':pool_bn[(idx*13+9)%len(pool_bn)],'maternal_aunt':pool_bn[(idx*13+21)%len(pool_bn)],
       'maternal_home':'মামারবাড়ি: '+localities[(idx+5)%20][1]+', '+localities[(idx+5)%20][3],
       'paternal_home':'দাদুবাড়ি: '+localities[(idx+11)%20][1]+', '+localities[(idx+11)%20][3],
       'school':['স্থানীয় উচ্চ বিদ্যালয়','বিধানচন্দ্র বিদ্যাপীঠ','রবীন্দ্রনাথ উচ্চ বিদ্যালয়','নেতাজি বালিকা বিদ্যালয়'][idx%4],
       'college':['কলকাতা বিশ্ববিদ্যালয়','বিদ্যাসাগর কলেজ','বর্ধমান বিশ্ববিদ্যালয়','দুর্গাপুর সরকারি কলেজ'][idx%4],
       'brother_count':brother_count,'sister_count':sister_count,'siblings':siblings},
      'persona':base.get('persona',{}),'family':base.get('family',{}),'topics':base.get('topics',{})
    }
    return profile

@lru_cache(maxsize=200)
def profile_context(cid):
    """Build each deterministic companion profile once, then reuse it across chat turns."""
    existing=next((x for x in ALL_CHARS if x.get('id')==cid),None)
    base=existing or ai_companion_profile(cid)
    return _identity_profile(cid,base) if base and 20 <= cid < 220 else base

def _identity_answer(text,cid,language='bn'):
    if not isinstance(cid,int) or not 20 <= cid < 220: return None
    p=profile_context(cid); d=p.get('identity',{})
    if not d: return None
    q=norm(text)
    if not q: return None
    # Avoid answering questions about the user's own relatives as if they belonged to the character.
    if re.search(r'\b(?:amar|amr|my|mere|meri|mera|hamare|hamari)\b|আমার|আমাদের|मेरे|मेरी|मेरा|हमारे|हमारी',q) and not re.search(r'\b(?:tomar|tomar|tor|tui|tumi|your|yours|tumhara|tumhari|tumhare|tera|teri|aapka|aapki|aapke)\b|তোমার|তোর|তুমি|তোমাদের|तुम्हारा|तुम्हारी|आपका|आपकी|आपके',q):
        return None
    qcompact=re.sub(r'[^a-z0-9]+','',q)
    def hit(words):
        for w in words:
            w=norm(w)
            if re.search(r'[a-z]',w):
                if re.search(r'(?<![a-z0-9])'+re.escape(w)+r'(?![a-z0-9])',q): return True
                # Letter-by-letter chat such as T-U-M-I B-A-B-A R N-A-M:
                # punctuation removal can merge the whole sentence, so also
                # match distinctive 3+ character intent words in the compact form.
                if len(w)>=3 and w in qcompact: return True
            elif w and w in q: return True
        return False
    ask=hit(['ki','kya','what','who','where','how many','bolo','bol','tell','name','kothay','kon','কী','কি','কোথায়','কোথায়','বল','জানাও','কত','কয়জন','कौन','क्या','कहाँ','कितने','बताओ','नाम']) or qcompact.endswith(('ki','kya','hai','he','kaise'))
    groups=[
      ('phone_saved_name',['phone','phone e ki name','phone e ki name e save','phone mein kis naam','contact name','contact mein','saved name','save korecho','save korechis','ফোনে কী নামে','ফোনে সেভ','ফোনের কন্টাক্ট','কন্টাক্টে','ফোনে আমার নাম','আমার নাম তোমার ফোনে','फोन में किस नाम','फोन में सेव','कॉन्टैक्ट में','सेव नाम']),
      ('nickname',['daknam','nick name','nickname','pet name','ডাকনাম','আদরের নাম','निकनेम','पुकारने का नाम']),
      ('name',['tomar nam','tomar naam','your name','full name','তোমার নাম','তোর নাম','पूरा नाम','तुम्हारा नाम','आपका नाम']),
      ('father',['baba','babar','bap','abbu','father','dad','papa','পাপা','বাবা','বাবার','বাপ','আব্বু','পিতার','पापा','पिता','पिताजी','बाबा','अब्बू']),
      ('mother',['ma','maa','mayer','mother','mom','mommy','mummy','amma','মা','মায়ের','মায়ের','মাতার','আম্মু','মাম্মি','माँ','माता','मम्मी','अम्मा']),
      ('brothers',['bhai','brother','দাদা','ভাই','भाई','भैया']),
      ('sisters',['bon','sister','দিদি','বোন','बहन','दीदी']),
      ('siblings',['bhai bon','brothers sisters','siblings','ভাইবোন','ভাই বোন','भाई बहन','भाई-बहन']),
      ('paternal_grandfather',['dadu','thakurda','grandfather','দাদু','ঠাকুরদা','दादा','दादाजी']),
      ('paternal_grandmother',['thakuma','dida','grandmother','দিদা','ঠাকুমা','दादी','दादीजी']),
      ('maternal_grandfather',['nana','nanu','maternal grandfather','নানা','নানু','नाना','नानाजी']),
      ('maternal_grandmother',['nani','nanima','maternal grandmother','নানি','নানিমা','नानी','नानीजी']),
      ('paternal_uncle',['kaka','jethu','uncle','কাকা','জেঠু','চাচা','ताऊ','चाचा']),
      ('paternal_aunt',['kakima','jethi','aunt','কাকিমা','জেঠিমা','चाची','ताई']),
      ('maternal_uncle',['mama','মামা','মামার','मामा','मामाजी']),
      ('maternal_aunt',['mashi','masi','মাসি','মাসির','मौसी','मासी']),
      ('maternal_home',['mamar bari','mama bari','nanihal','মামার বাড়ি','মামারবাড়ি','নানার বাড়ি','নানারবাড়ি','ननिहाल','मामा का घर']),
      ('paternal_home',['dadu bari','thakurbarir','দাদুর বাড়ি','দাদুবাড়ি','পৈতৃক বাড়ি','दादा का घर','ददिहाल']),
      ('para',['para','neighbourhood','neighborhood','locality','which para','পাড়া','পাড়ার','পাড়ার নাম','পাড়ার নাম','মহল্লা','इलाका','मोहल्ला','कौन सा इलाका']),
      ('village',['gram','village','গ্রাম','गाँव','गांव']),
      ('district',['district','জেলা','জেলার','जिले']),
      ('town',['city','town','which city','কোন শহর','শহর','শহরে','শহরের নাম','कौन सा शहर','शहर']),
      ('home',['bari','barite','barir','kothay thako','kothay thaki','thako','thaki','where do you live','where you live','live','stay','reside','rehte','rehti','ghar kahan','home','house','address','বাসা','বাড়ি','বাড়ি','বাড়িতে','ঠিকানা','থাকো','থাকি','কোথায় থাকো','কোথায় থাকো','घर','मकान','पता','कहाँ रहती','कहाँ रहते','कहाँ रहती हो']),
      ('family',['family','পরিবার','বাড়িতে কে','বাড়ির লোক','घर में कौन','परिवार']),
      ('school',['school','স্কুল','বিদ্যালয়','विद्यालय']),
      ('college',['college','কলেজ','महाविद्यालय']),
    ]
    selected=[key for key,words in groups if hit(words)]
    if not selected or not (ask or any(k in selected for k in ('father','mother','brothers','sisters','siblings','paternal_grandfather','paternal_grandmother','maternal_grandfather','maternal_grandmother','maternal_home','paternal_home','para','village','district','town','home','family','phone_saved_name','nickname'))):
        return None
    L=language if language in ('bn','hi','en') else 'bn'
    names={
      'bn':{'name':p.get('name'),'nickname':d['nickname'],'phone_saved_name':d['phone_saved_name'],'father':d['father'],'mother':d['mother']},
      'hi':{'name':p.get('name'),'nickname':d['nickname'],'phone_saved_name':d['phone_saved_name'],'father':d['father'],'mother':d['mother']},
      'en':{'name':p.get('name'),'nickname':d['nickname'],'phone_saved_name':d['phone_saved_name'],'father':d['father'],'mother':d['mother']}
    }
    labels={
      'bn':{'name':'আমার পুরো নাম','nickname':'ডাকনাম','phone_saved_name':'আমার ফোনে নিজের নাম সেভ আছে','father':'আমার বাবার নাম','mother':'আমার মায়ের নাম','brothers':'আমার ভাই','sisters':'আমার বোন','siblings':'আমার ভাই-বোন','paternal_grandfather':'আমার দাদু','paternal_grandmother':'আমার ঠাকুমা','maternal_grandfather':'আমার নানা','maternal_grandmother':'আমার নানি','paternal_uncle':'আমার কাকা/জেঠু','paternal_aunt':'আমার কাকিমা/জেঠিমা','maternal_uncle':'আমার মামা','maternal_aunt':'আমার মাসি','maternal_home':'আমার মামারবাড়ি','paternal_home':'আমার দাদুবাড়ি','para':'আমার পাড়া','village':'আমার গ্রাম','district':'আমার জেলা','town':'আমি থাকি','home':'আমার বাড়ি','family':'আমার পরিবার','school':'আমার স্কুল','college':'আমার কলেজ'},
      'hi':{'name':'मेरा पूरा नाम','nickname':'मेरा निकनेम','phone_saved_name':'मेरे फोन में मेरा सेव नाम','father':'मेरे पिता का नाम','mother':'मेरी माँ का नाम','brothers':'मेरे भाई','sisters':'मेरी बहन','siblings':'मेरे भाई-बहन','paternal_grandfather':'मेरे दादाजी','paternal_grandmother':'मेरी दादीजी','maternal_grandfather':'मेरे नानाजी','maternal_grandmother':'मेरी नानीजी','paternal_uncle':'मेरे चाचा/ताऊ','paternal_aunt':'मेरी चाची/ताई','maternal_uncle':'मेरे मामा','maternal_aunt':'मेरी मौसी','maternal_home':'मेरा ननिहाल','paternal_home':'मेरा ददिहाल','para':'मेरी कॉलोनी','village':'मेरा गाँव','district':'मेरा ज़िला','town':'मैं रहती हूँ','home':'मेरा घर','family':'मेरा परिवार','school':'मेरा स्कूल','college':'मेरा कॉलेज'},
      'en':{'name':'My full name','nickname':'My nickname','phone_saved_name':'The name saved in my phone','father':'My father’s name','mother':'My mother’s name','brothers':'My brothers','sisters':'My sisters','siblings':'My siblings','paternal_grandfather':'My paternal grandfather','paternal_grandmother':'My paternal grandmother','maternal_grandfather':'My maternal grandfather','maternal_grandmother':'My maternal grandmother','paternal_uncle':'My paternal uncle','paternal_aunt':'My paternal aunt','maternal_uncle':'My maternal uncle','maternal_aunt':'My maternal aunt','maternal_home':'My maternal grandparents’ home','paternal_home':'My paternal family home','para':'My neighbourhood','village':'My village','district':'My district','town':'I live in','home':'My home','family':'My family','school':'My school','college':'My college'}
    }
    values={
      'name':p.get('name'),'nickname':d['nickname'],'phone_saved_name':d['phone_saved_name'],'father':d['father'],'mother':d['mother'],
      'brothers':', '.join(d['brothers']) if d['brothers'] else ('কোনো ভাই নেই' if L=='bn' else 'कोई भाई नहीं' if L=='hi' else 'No brothers'),
      'sisters':', '.join(d['sisters']) if d['sisters'] else ('কোনো বোন নেই' if L=='bn' else 'कोई बहन नहीं' if L=='hi' else 'No sisters'),
      'siblings':f"{d['brother_count']} ভাই ও {d['sister_count']} বোন" if L=='bn' else f"{d['brother_count']} भाई और {d['sister_count']} बहन" if L=='hi' else f"{d['brother_count']} brothers and {d['sister_count']} sisters",
      'paternal_grandfather':d['paternal_grandfather'],'paternal_grandmother':d['paternal_grandmother'],'maternal_grandfather':d['maternal_grandfather'],'maternal_grandmother':d['maternal_grandmother'],'paternal_uncle':d['paternal_uncle'],'paternal_aunt':d['paternal_aunt'],'maternal_uncle':d['maternal_uncle'],'maternal_aunt':d['maternal_aunt'],
      'maternal_home':d['maternal_home'],'paternal_home':d['paternal_home'],'para':d['para'],'village':d['village'],'district':d['district'],'town':d['town'],'home':d['home'],'family':f"বাবা {d['father']}, মা {d['mother']}, {d['brother_count']} ভাই ও {d['sister_count']} বোন" if L=='bn' else f"पिता {d['father']}, माँ {d['mother']}, {d['brother_count']} भाई और {d['sister_count']} बहन" if L=='hi' else f"Father {d['father']}, mother {d['mother']}, {d['brother_count']} brothers and {d['sister_count']} sisters",
      'school':d['school'],'college':d['college']}
    if L=='en':
      # Keep the place labels in clear English while retaining stable fictional proper nouns.
      values.update({'para':d['para'],'village':d['village'],'district':d['district'],'town':d['town'],'home':d['home']})
    parts=[]
    for key in selected:
      label=labels[L].get(key,key); val=values.get(key,'')
      parts.append(f"{label}: {val}.")
    # A personal fact should naturally open the next related conversation.
    # Follow-up prompts invite the user to share; they do not invent new personal facts.
    followups = {
      'name': {'bn': "তোমার নামটা কে রেখেছিল?", 'hi': "¿Quién te puso tu nombre?", 'en': "Who chose your name?"},
      'nickname': {'bn': "এই ডাকনামটা কে দিয়েছে?", 'hi': "यह निकनेम किसने दिया?", 'en': "Who gave you that nickname?"},
      'phone_saved_name': {'bn': "তুমি কাছের মানুষদের ফোনে কী নামে সেভ করো?", 'hi': "तुम अपने करीबियों के नंबर किस नाम से सेव करते हो?", 'en': "How do you save close friends in your phone?"},
      'father': {'bn': "তোমার বাবার সঙ্গে সবচেয়ে প্রিয় স্মৃতি কোনটা?", 'hi': "पापा के साथ तुम्हारी सबसे प्यारी याद क्या है?", 'en': "What is your favourite memory with your father?"},
      'mother': {'bn': "তোমার মায়ের কোন কথাটা সবসময় মনে থাকে?", 'hi': "माँ की कौन-सी बात हमेशा याद रहती है?", 'en': "What is something your mother says that you always remember?"},
      'brothers': {'bn': "ভাইয়ের সঙ্গে তোমার সবচেয়ে মজার স্মৃতি কী?", 'hi': "भाई के साथ तुम्हारी सबसे मज़ेदार याद क्या है?", 'en': "What is your funniest memory with your brother?"},
      'sisters': {'bn': "বোনের কোন গুণটা তোমার ভালো লাগে?", 'hi': "बहन की कौन-सी बात तुम्हें अच्छी लगती है?", 'en': "What do you admire about your sister?"},
      'siblings': {'bn': "ছোটবেলায় ভাইবোন মিলে কী খেলতে?", 'hi': "बचपन में तुम सब कौन-सा खेल खेलते थे?", 'en': "What games did you play together as children?"},
      'paternal_grandfather': {'bn': "দাদুর কাছ থেকে কোনো গল্প শুনেছো, যেটা এখনও মনে আছে?", 'hi': "दादाजी की सुनाई कोई कहानी याद है?", 'en': "Do you remember a story your grandfather told you?"},
      'paternal_grandmother': {'bn': "ঠাকুমার হাতের কোন রান্নাটা তোমার প্রিয়?", 'hi': "दादी के हाथ का कौन-सा खाना पसंद है?", 'en': "What is your favourite food made by your grandmother?"},
      'maternal_grandfather': {'bn': "নানুর সঙ্গে তোমার কোনো প্রিয় স্মৃতি আছে?", 'hi': "नानाजी के साथ तुम्हारी कोई प्यारी याद है?", 'en': "Do you have a favourite memory with your maternal grandfather?"},
      'maternal_grandmother': {'bn': "নানির হাতের কোন খাবারটা তোমার প্রিয়?", 'hi': "नानी के हाथ का कौन-सा खाना पसंद है?", 'en': "What is your favourite food made by your maternal grandmother?"},
      'paternal_uncle': {'bn': "কাকা বা জেঠুর সঙ্গে কোন বিষয় নিয়ে গল্প করো?", 'hi': "चाचा या ताऊ से किस बारे में बातें करते हो?", 'en': "What do you usually talk about with your uncle?"},
      'paternal_aunt': {'bn': "কাকিমা বা জেঠিমার কোন রান্নাটা ভালো লাগে?", 'hi': "चाची या ताई के हाथ का कौन-सा खाना पसंद है?", 'en': "What food made by your aunt do you like most?"},
      'maternal_uncle': {'bn': "মামার বাড়িতে গেলে কোন জিনিসটা সবচেয়ে ভালো লাগে?", 'hi': "मामा के घर जाकर सबसे अच्छा क्या लगता है?", 'en': "What do you enjoy most when visiting your maternal uncle?"},
      'maternal_aunt': {'bn': "মাসির সঙ্গে তোমার কোনো বিশেষ স্মৃতি আছে?", 'hi': "मौसी के साथ कोई खास याद है?", 'en': "Do you have a special memory with your maternal aunt?"},
      'maternal_home': {'bn': "মামারবাড়িতে গেলে তোমার সবচেয়ে ভালো লাগে কী?", 'hi': "ननिहाल जाकर तुम्हें सबसे अच्छा क्या लगता है?", 'en': "What do you enjoy most when visiting your maternal family?"},
      'paternal_home': {'bn': "দাদুবাড়িতে গেলে কোন জায়গাটা তোমার বেশি ভালো লাগে?", 'hi': "ददिहाल में तुम्हारी पसंदीदा जगह कौन-सी है?", 'en': "What is your favourite place at your paternal family home?"},
      'para': {'bn': "তোমাদের পাড়ায় কোন জায়গাটা তোমার প্রিয়?", 'hi': "तुम्हारे इलाके में तुम्हारी पसंदीदा जगह कौन-सी है?", 'en': "What is your favourite place in your neighbourhood?"},
      'village': {'bn': "গ্রামের কোন স্মৃতিটা তোমার সবচেয়ে প্রিয়?", 'hi': "गाँव की तुम्हारी सबसे प्यारी याद कौन-सी है?", 'en': "What is your favourite memory of your village?"},
      'district': {'bn': "তোমার জেলার কোন জায়গাটা ঘুরতে ভালো লাগে?", 'hi': "अपने ज़िले में कौन-सी जगह घूमना पसंद है?", 'en': "What is your favourite place to visit in your district?"},
      'town': {'bn': "তোমার শহরের কোন জায়গায় সময় কাটাতে ভালো লাগে?", 'hi': "शहर में तुम्हारी पसंदीदा जगह कौन-सी है?", 'en': "Where do you most like spending time in your town?"},
      'home': {'bn': "বাড়ির কোন কোণটা তোমার সবচেয়ে প্রিয়?", 'hi': "घर का कौन-सा कोना तुम्हें सबसे प्यारा है?", 'en': "Which corner of your home do you like most?"},
      'family': {'bn': "পরিবারের সঙ্গে কোন সময়টা কাটাতে তোমার সবচেয়ে ভালো লাগে?", 'hi': "परिवार के साथ कौन-सा समय सबसे अच्छा लगता है?", 'en': "What is your favourite thing to do with your family?"},
      'school': {'bn': "স্কুলের কোন শিক্ষককে এখনও মনে পড়ে?", 'hi': "स्कूल के कौन-से शिक्षक आज भी याद आते हैं?", 'en': "Which teacher from school do you still remember?"},
      'college': {'bn': "কলেজের কোন স্মৃতিটা সবচেয়ে বেশি মনে পড়ে?", 'hi': "कॉलेज की कौन-सी याद सबसे ज़्यादा आती है?", 'en': "What is your most memorable college experience?"},
    }
    follow_key=next((k for k in selected if k in followups),None)
    answer=' '.join(parts).strip()
    if follow_key:
        answer += ('\\n\\n' if answer else '') + followups[follow_key][language if language in ('bn','hi','en') else 'bn']
    return answer or None

def ai_category_unknown_reply(category_id, text, language, history, character_id=None):
    """Thousands of varied, category-specific fallback replies with a stable voice per character."""
    if language not in ('bn', 'hi', 'en') or not isinstance(category_id, int) or not 0 <= category_id < 10:
        return None

    # Every category has its own conversational subject matter, not a shared generic theme.
    category_stories = {
      'bn': [
        ['ছোট্ট যত্ন, বিশ্বাস আর একে অপরের পাশে থাকার গল্পটা আমার কাছে খুব সুন্দর।','ভালোবাসা শুধু বড় বড় কথায় নয়, প্রতিদিনের ছোট কাজে ফুটে ওঠে।','দুজনের পছন্দ-অপছন্দ জানলে সম্পর্কটা আরও আপন হয়ে ওঠে।','একসঙ্গে কাটানো সাধারণ সময়ও কখনও বিশেষ স্মৃতি হয়ে যায়।','মন খুলে কথা বলার নিরাপদ জায়গা থাকাটা ভীষণ জরুরি।','অভিমান হলেও সম্মান রেখে কথা বললে দূরত্ব কমে।','একটা আন্তরিক খোঁজ নেওয়াও কারও দিনটা ভালো করে দিতে পারে।','বিশ্বাস তৈরি হয় ধারাবাহিক সততা আর যত্ন থেকে।','একসঙ্গে নতুন কিছু শেখার মধ্যে আলাদা আনন্দ আছে।','কারও স্বপ্নকে উৎসাহ দেওয়াও ভালোবাসার সুন্দর প্রকাশ।','সম্পর্কে নিজের মতো থাকার স্বাধীনতাও থাকা দরকার।','ছোট্ট সারপ্রাইজের চেয়ে অনেক সময় মন দিয়ে শোনাটাই বেশি মূল্যবান।','হাসি-ঠাট্টার মাঝেও একে অপরের অনুভূতি বুঝতে হয়।','ভবিষ্যৎ নিয়ে কথা বলার আগে বর্তমানটাকে সুন্দর করা যায়।','ভুল হলে সেটা স্বীকার করে ঠিক করার ইচ্ছেটাই আসল।','দুজনের আলাদা জগৎ থাকলেও সুন্দরভাবে পাশাপাশি থাকা যায়।'],
        ['বন্ধুত্বে মজা যেমন দরকার, তেমনই বিপদে পাশে থাকাও দরকার।','একটা ভালো বন্ধু বিচার না করে আগে কথাটা শোনে।','হঠাৎ বেরিয়ে পড়া, চা খাওয়া আর গল্প করাও দারুণ স্মৃতি হয়।','বন্ধুর ছোট সাফল্য মন থেকে উদ্‌যাপন করতে পারাটাই আসল।','পুরোনো মজার ঘটনা মনে পড়লে মন খারাপও হালকা হয়ে যায়।','বন্ধুত্বে সব সময় একমত হওয়া লাগে না, সম্মান থাকলেই হয়।','কোনো কারণ ছাড়াই খোঁজ নেওয়া বন্ধুত্বকে আরও মজবুত করে।','একসঙ্গে হাসতে পারা অনেক চাপ কমিয়ে দেয়।','বন্ধুর স্বপ্নের পাশে দাঁড়ানোও এক ধরনের সাহস।','কখনও চুপচাপ পাশে থাকাটাই সবচেয়ে ভালো সাহায্য।','ছোট্ট দুষ্টুমি আর মজার ডাকনামে আড্ডা জমে ওঠে।','দূরে থাকলেও নিয়মিত খোঁজে বন্ধুত্ব বেঁচে থাকে।','সত্যি কথা বলা দরকার, তবে বলার ভঙ্গিটাও গুরুত্বপূর্ণ।','একসঙ্গে নতুন জায়গা ঘুরলে গল্পের ভাণ্ডার বাড়ে।','বন্ধুর সীমানা ও ব্যক্তিগত সময়কে সম্মান করা উচিত।','ভালো বন্ধুত্বে আনন্দের পাশাপাশি ভরসাও থাকে।'],
        ['মন ভাঙার পর নিজেকে সময় দেওয়াটাও সুস্থ হয়ে ওঠার অংশ।','কষ্টকে ছোট না করে নিজের অনুভূতিকে স্বীকার করা দরকার।','পুরোনো স্মৃতি মনে পড়লে নিজেকে দোষ না দিয়ে একটু কোমল হওয়া যায়।','ধীরে ধীরে নিজের পছন্দের কাজগুলোতে ফিরে আসা সাহায্য করে।','ক্ষমা করা আর আবার আগের সম্পর্কে ফেরা এক বিষয় নয়।','কথা বলতে ইচ্ছে না করলে নীরবতারও সম্মান থাকা উচিত।','বিশ্বাস ফিরতে সময় লাগে, তাড়াহুড়ো করলে চাপ বাড়ে।','নিজের মূল্য অন্য কারও আচরণ দিয়ে মাপা ঠিক নয়।','বন্ধু, পরিবার বা বিশ্বস্ত কারও সঙ্গে কথা বললে ভার কমতে পারে।','কষ্টের মাঝেও ছোট ছোট ভালো মুহূর্ত তৈরি করা সম্ভব।','সীমারেখা ঠিক করা মানে কাউকে ঘৃণা করা নয়।','অতীত থেকে শেখা যায়, কিন্তু সেখানে আটকে থাকতে হয় না।','নিজের যত্ন নেওয়া স্বার্থপরতা নয়।','প্রতিদিন সামান্য এগোনোও বড় অগ্রগতি।','কোন স্মৃতি রাখতে চাও আর কোনটা ছেড়ে দিতে চাও, সেটা তোমার সিদ্ধান্ত।','আবার হাসতে শেখার জন্য নিজেকে কোনো সময়সীমা দিতে হয় না।'],
        ['রোমান্টিক মুহূর্ত সুন্দর হয় যখন দুজনেই স্বচ্ছন্দ থাকে।','একটি আন্তরিক প্রশংসা কখনও পুরো দিন উজ্জ্বল করে দেয়।','চোখে চোখ রেখে বলা ছোট্ট কথাও মনে থেকে যায়।','ভালোবাসায় সম্মতি, সম্মান আর খোলামেলা কথা খুব জরুরি।','একসঙ্গে বৃষ্টির শব্দ শোনা বা গান ভাগ করে নেওয়াও স্মৃতি হয়।','কল্পনার সঙ্গে বাস্তব যত্ন মিললে সম্পর্ক গভীর হয়।','কেউ ব্যস্ত থাকলে তার সময়কে সম্মান করাও ভালোবাসা।','মনের কথা সুন্দরভাবে বলা শিখলে ভুল বোঝাবুঝি কমে।','দুজনের স্বপ্নকে জায়গা দিলে পথচলা আরও সুন্দর হয়।','স্নেহ প্রকাশের ধরন সবার আলাদা হতে পারে।','ছোট্ট হাতে লেখা বার্তাও অনেক বড় উপহার মনে হয়।','হাসিমুখে কাটানো সাধারণ সন্ধ্যাও বিশেষ হয়ে উঠতে পারে।','বিশ্বাসের ভিত মজবুত হলে দূরত্বও সামলানো সহজ হয়।','নিজের অনুভূতি বলার পাশাপাশি অপরজনের কথাও শোনা দরকার।','রোমান্সে নাটকীয়তার চেয়ে আন্তরিকতা বেশি টেকে।','একসঙ্গে নতুন স্মৃতি বানানোর সুযোগ সব সময় থাকে।'],
        ['একটা ভালো জোকেরও সময় আর পরিস্থিতি বুঝে বলা দরকার।','হালকা মজা মন ভালো করতে পারে, কাউকে ছোট না করেও।','অদ্ভুত কল্পনা থেকে দারুণ হাসির গল্প তৈরি হয়।','শব্দ নিয়ে খেললে সাধারণ কথাও মজার হয়ে ওঠে।','নিজের ছোটখাটো ভুল নিয়ে হাসতে পারলে চাপ কমে।','বন্ধুরা মিলে বানানো ভেতরের জোক আলাদা আনন্দ দেয়।','মজার ধাঁধা মাথাকেও একটু নাড়াচাড়া করায়।','হাসির সঙ্গে দয়া থাকলে আড্ডা আরও সুন্দর হয়।','দৈনন্দিন ঘটনার মজার দিক খুঁজে পাওয়া যায়।','কাউকে অস্বস্তিতে না ফেলে মজা করাই আসল বুদ্ধি।','একটা অপ্রত্যাশিত পাঞ্চলাইন পুরো গল্প বদলে দিতে পারে।','হাসির গল্প বলার ভঙ্গিটাও গল্পের অর্ধেক মজা।','মজার ছলে নতুন খেলা বানানো যায়।','হালকা ঠাট্টার পরও কারও মন খারাপ হলে সেটা বুঝতে হয়।','একসঙ্গে হাসলে অপরিচিত মানুষও সহজে আপন হয়।','আজকের দিন থেকে একটা হাসির ঘটনা খুঁজে বের করা যাক।'],
        ['একসঙ্গে সংসার মানে কাজ আর দায়িত্ব ভাগ করে নেওয়া।','প্রতিদিনের খোঁজখবর আর ছোট যত্ন ঘরকে আপন করে।','মতভেদ হলে শান্তভাবে কথা বললে সমাধান সহজ হয়।','পরিবারের পরিকল্পনায় দুজনের মতামতই গুরুত্বপূর্ণ।','বিশ্রাম ও ব্যক্তিগত সময়েরও সমান প্রয়োজন আছে।','একসঙ্গে রান্না বা বাজার করাও মজার সময় হতে পারে।','অর্থনৈতিক পরিকল্পনায় স্বচ্ছতা থাকলে ভরসা বাড়ে।','ভুল বোঝাবুঝি জমিয়ে না রেখে সময়মতো বলা ভালো।','একজনের স্বপ্নের জন্য অন্যজনের স্বপ্ন থেমে থাকা উচিত নয়।','ছোট্ট ধন্যবাদ আর প্রশংসা সম্পর্ককে উষ্ণ রাখে।','কঠিন দিনে দোষারোপের বদলে দল হয়ে সমস্যার মুখোমুখি হওয়া যায়।','পরিবারের সবার সীমা ও গোপনীয়তাকে সম্মান করা দরকার।','একসঙ্গে ছুটি বা ছোট বেড়ানোর পরিকল্পনা আনন্দ বাড়ায়।','স্বাস্থ্য, ঘুম আর মানসিক শান্তির যত্ন দুজনেরই দরকার।','দৈনন্দিন রুটিনে একটু নতুনত্ব আনলে একঘেয়েমি কমে।','ভালো সংসার গড়ে ওঠে পারস্পরিক সম্মান আর সহযোগিতায়।'],
        ['আদুরে গল্পে কোমল কথা আর নিরাপদ মজাই সবচেয়ে ভালো।','ছোট্ট ছড়া বা মিষ্টি ডাকনামে কথোপকথন রঙিন হয়।','খেলাচ্ছলে প্রশ্ন করলে নতুন গল্পের দরজা খুলে যায়।','কার্টুন, রং আর কল্পনার জগৎ নিয়ে অনেক কথা বলা যায়।','কাউকে আদর করে কথা বলার সময় তার স্বস্তিও বুঝতে হয়।','ছোট্ট গল্পে মজার চরিত্র বানানো বেশ আনন্দের।','ঘুমের আগে শান্ত গল্প মনকে আরাম দিতে পারে।','সহজ শব্দে অনুভূতি প্রকাশ করাও সুন্দর অভ্যাস।','একটু হাসি আর কোমলতা দিনের ক্লান্তি কমাতে পারে।','নিরাপদ ও সম্মানজনক সীমার মধ্যে মজা থাকুক।','আজকের ছোট্ট আনন্দটাকে গল্প বানিয়ে বলা যায়।','কল্পনার রঙে সাধারণ দিনও উৎসবের মতো লাগে।','একটি মিষ্টি প্রশ্ন থেকে অনেক মজার উত্তর আসতে পারে।','ছোট্ট সাফল্যকেও বাহবা দিলে উৎসাহ বাড়ে।','বন্ধুত্বপূর্ণ ছন্দে কথা বললে মন হালকা হয়।','আদুরে কথার মধ্যেও যত্ন আর সম্মান থাকা জরুরি।'],
        ['প্রথম আলাপে স্বাভাবিক থাকা আর মন দিয়ে শোনা ভালো শুরু।','কাউকে জানার জন্য তার পছন্দের ছোট বিষয়ও জানতে হয়।','প্রথম দেখা বা কথার স্মৃতি পরে মিষ্টি হয়ে থাকতে পারে।','সৎ পরিচয় আর পরিষ্কার উদ্দেশ্য ভরসা তৈরি করে।','দুজনের স্বাচ্ছন্দ্য অনুযায়ী কথার গতি ঠিক হওয়া উচিত।','একটি ভালো প্রশ্ন একঘেয়ে আলাপকে প্রাণবন্ত করে।','পছন্দ না মিললেও সম্মান রেখে কথা বলা যায়।','কোনো পরিকল্পনার আগে দুজনের সময় মিলিয়ে নেওয়া ভালো।','হালকা রসিকতা বরফ গলাতে পারে, যদি দুজনেই উপভোগ করে।','নিজের কথা বলার পাশাপাশি অপরজনকে জায়গা দিতে হয়।','না বলার অধিকারকে সম্মান করাই ভালো পরিচয়ের অংশ।','ছোট্ট আগ্রহ দেখানো মানেই চাপ তৈরি করা নয়।','প্রথম ডেটের পরিকল্পনা সহজ ও আরামদায়ক হতে পারে।','ভুল বোঝাবুঝি হলে অনুমান না করে জিজ্ঞেস করা ভালো।','একটি সুন্দর আলাপের জন্য দামি জায়গা দরকার হয় না।','পরিচয় ধীরে এগোলেও তাতে কোনো সমস্যা নেই।'],
        ['স্কুলের ছোট্ট ঘটনা অনেক বছর পরেও হাসায়।','পুরোনো বন্ধুর ডাকনাম শুনলে কত স্মৃতি ফিরে আসে।','টিফিন ভাগ করা আর ক্লাসের ফিসফাসও গল্প হয়ে থাকে।','শৈশবের খেলাগুলো মনে পড়লে মনটা অন্যরকম হয়।','পুরোনো ছবি দেখে সময়ের বদল বোঝা যায়।','একসঙ্গে শেখা ছোট্ট দুষ্টুমিই অনেক সময় প্রিয় স্মৃতি।','স্কুলের প্রিয় শিক্ষক বা জায়গার কথা মনে পড়ে যায়।','বন্ধুত্বের শুরুটা কত সাধারণ ছিল, ভাবলে অবাক লাগে।','পুরোনো দিনের গান বা গন্ধও স্মৃতি ফিরিয়ে আনতে পারে।','সেই সময়ের স্বপ্ন আর আজকের জীবন তুলনা করা মজার।','হারিয়ে যাওয়া বন্ধুর খোঁজ নেওয়ার ইচ্ছেও জাগে।','ছুটির ঘণ্টা আর মাঠের দৌড় এখনও মনে বাজে।','শৈশবের ভুলগুলো এখন মজার গল্প মনে হয়।','পুরোনো স্মৃতির সঙ্গে নতুন গল্প জুড়তে ভালো লাগে।','কোন মুহূর্তটা সবচেয়ে মনে আছে, সেটা বলার আলাদা আনন্দ।','সময় বদলালেও কিছু বন্ধুত্বের উষ্ণতা থেকে যায়।'],
        ['দূরে থাকলেও নিয়মিত ছোট্ট বার্তা আপন অনুভব করায়।','অপেক্ষার সময় নিজের দিনটাকেও সুন্দর করে সাজানো যায়।','একই আকাশের নিচে থাকার ভাবনাও কখনও কাছের লাগে।','কথা বলার নির্দিষ্ট সময় ঠিক করলে দূরত্ব সামলানো সহজ হয়।','বিশ্বাস থাকলে ব্যস্ততার মধ্যেও সম্পর্কের জায়গা থাকে।','পরের দেখা নিয়ে ছোট পরিকল্পনা আনন্দ বাড়ায়।','মিস করার অনুভূতি বলা যায়, তবে অপরজনকে চাপ না দিয়ে।','ভয়েস মেসেজে পরিচিত কণ্ঠ শুনলে মন ভালো হতে পারে।','দূরত্বে নিজের কাজ ও বন্ধুত্বও ধরে রাখা জরুরি।','একসঙ্গে অনলাইনে গান বা সিনেমা উপভোগ করা যায়।','ছোট আপডেট ভাগ করলে দৈনন্দিন জীবনের অংশ হওয়া যায়।','অপেক্ষার পাশাপাশি নিজের যত্নও ভুলে যাওয়া উচিত নয়।','সময় অঞ্চলের পার্থক্য থাকলে একে অপরের রুটিন বুঝতে হয়।','দেখা না হলেও আন্তরিকতা কথায় প্রকাশ পায়।','একটি ছবি বা ছোট্ট স্মৃতি দিনটাকে উজ্জ্বল করতে পারে।','দূরত্বের চ্যালেঞ্জ নিয়ে দুজনে খোলামেলা কথা বলা ভালো।']
      ],
      'hi': [
        ['छोटी-छोटी परवाह, भरोसा और साथ निभाने से रिश्ता खूबसूरत बनता है।','प्यार सिर्फ बड़े वादों में नहीं, रोज़ के छोटे कामों में भी दिखता है।','एक-दूसरे की पसंद समझने से अपनापन बढ़ता है।','साधारण साथ बिताया समय भी प्यारी याद बन सकता है।','खुलकर बात करने की सुरक्षित जगह होना बहुत ज़रूरी है।','नाराज़गी हो तो भी सम्मान से बात करने पर दूरी घटती है।','एक सच्चा हालचाल किसी का दिन बेहतर बना सकता है।','भरोसा लगातार ईमानदारी और देखभाल से बनता है।','साथ में कुछ नया सीखने का अपना आनंद है।','किसी के सपनों को प्रोत्साहन देना भी प्यार है।','रिश्ते में अपनी पहचान और आज़ादी भी बनी रहनी चाहिए।','कभी-कभी ध्यान से सुनना किसी सरप्राइज़ से ज़्यादा मायने रखता है।','हँसी-मज़ाक के बीच भावनाओं का ध्यान रखना भी ज़रूरी है।','भविष्य की बातों से पहले आज को सुंदर बनाया जा सकता है।','गलती मानकर सुधारने की इच्छा बहुत मायने रखती है।','दो अलग दुनिया होते हुए भी साथ चला जा सकता है।'],
        ['दोस्ती में मस्ती के साथ मुश्किल समय में साथ भी ज़रूरी है।','अच्छा दोस्त पहले पूरी बात सुनता है, फैसला बाद में करता है।','अचानक घूमना, चाय पीना और बातें करना याद बन जाता है।','दोस्त की छोटी जीत को दिल से मनाना खास होता है।','पुरानी मज़ेदार बातें याद करके उदासी भी हल्की हो जाती है।','हर बात पर सहमत होना ज़रूरी नहीं, सम्मान होना चाहिए।','बिना वजह हाल पूछना दोस्ती को मज़बूत करता है।','साथ हँसने से दिन का तनाव कम हो सकता है।','दोस्त के सपने के साथ खड़ा होना भी हिम्मत है।','कभी-कभी चुपचाप साथ रहना सबसे अच्छी मदद होती है।','मज़ेदार निकनेम और हल्की शरारत से महफ़िल जमती है।','दूरी के बावजूद हालचाल लेते रहने से दोस्ती बनी रहती है।','सच बोलना ज़रूरी है, लेकिन तरीका भी मायने रखता है।','साथ नई जगहें देखने से कहानियाँ बढ़ती हैं।','दोस्त की निजी जगह और समय का सम्मान करना चाहिए।','अच्छी दोस्ती में खुशी के साथ भरोसा भी होता है।'],
        ['दिल टूटने के बाद खुद को समय देना ठीक होने का हिस्सा है।','अपनी तकलीफ़ को छोटा समझने के बजाय स्वीकार करना चाहिए।','पुरानी याद आए तो खुद के साथ थोड़ा नरम रहना ठीक है।','धीरे-धीरे पसंदीदा कामों में लौटना मदद कर सकता है।','माफ़ करना और पुराने रिश्ते में लौटना एक बात नहीं है।','बात न करने का मन हो तो खामोशी का भी सम्मान होना चाहिए।','भरोसा लौटने में समय लगता है, जल्दबाज़ी दबाव बढ़ाती है।','अपनी कीमत किसी और के व्यवहार से तय मत करो।','किसी भरोसेमंद दोस्त या परिवार से बात करने से मन हल्का हो सकता है।','दर्द के बीच भी छोटे अच्छे पल बनाए जा सकते हैं।','सीमाएँ तय करना नफ़रत करना नहीं होता।','अतीत से सीखो, पर उसमें अटके रहना ज़रूरी नहीं।','अपना ख़याल रखना स्वार्थ नहीं है।','हर दिन का छोटा कदम भी प्रगति है।','कौन-सी याद रखनी है, यह तुम्हारा अपना फैसला है।','फिर से मुस्कुराने के लिए कोई तय समय-सीमा नहीं होती।'],
        ['रोमांटिक पल तभी अच्छे लगते हैं जब दोनों सहज हों।','दिल से की गई तारीफ़ पूरा दिन रोशन कर सकती है।','नज़र मिलाकर कही छोटी बात भी याद रह जाती है।','प्यार में सहमति, सम्मान और खुली बातचीत ज़रूरी हैं।','बारिश सुनना या गाना साझा करना भी याद बन सकता है।','कल्पना के साथ सच्ची परवाह हो तो रिश्ता गहरा होता है।','कोई व्यस्त हो तो उसके समय का सम्मान करना भी प्यार है।','भावनाएँ साफ़ कहने से गलतफ़हमी कम होती है।','एक-दूसरे के सपनों को जगह देने से सफ़र सुंदर बनता है।','स्नेह जताने का तरीका हर किसी का अलग हो सकता है।','हाथ से लिखा छोटा संदेश भी बड़ा तोहफ़ा लगता है।','साथ की साधारण शाम भी खास बन सकती है।','भरोसा मज़बूत हो तो दूरी संभालना आसान होता है।','अपनी बात कहने के साथ दूसरे की बात सुनना भी ज़रूरी है।','रोमांस में दिखावे से ज़्यादा सच्चाई टिकती है।','नई यादें बनाने के मौके हमेशा मिल सकते हैं।'],
        ['अच्छा मज़ाक वही है जिसमें किसी को छोटा महसूस न हो।','हल्की हँसी बिना किसी को दुख पहुँचाए मूड बदल सकती है।','अजीब कल्पना से भी शानदार मज़ेदार कहानी बन सकती है।','शब्दों से खेलकर साधारण बात को मज़ेदार बनाया जा सकता है।','अपनी छोटी भूल पर हँसना तनाव कम करता है।','दोस्तों के अंदरूनी मज़ाक की अपनी दुनिया होती है।','पहेलियाँ दिमाग को भी थोड़ा कसरत देती हैं।','हँसी में दयालुता हो तो महफ़िल और अच्छी लगती है।','रोज़मर्रा की घटनाओं में भी मज़ेदार पहलू मिल जाता है।','किसी को असहज किए बिना हँसाना ही असली हुनर है।','अचानक आया पंचलाइन पूरी कहानी बदल देता है।','कहानी सुनाने का अंदाज़ भी आधा मज़ा होता है।','मज़ाक-मज़ाक में नया खेल बनाया जा सकता है।','अगर किसी को बुरा लगे तो उसे समझना भी ज़रूरी है।','साथ हँसने से अजनबी भी अपने लगने लगते हैं।','आज की कोई एक मज़ेदार घटना ढूँढ़ते हैं।'],
        ['साथ घर चलाने में काम और ज़िम्मेदारियाँ बाँटना शामिल है।','रोज़ का हाल पूछना और छोटी परवाह घर को अपना बनाती है।','मतभेद हों तो शांति से बात करने पर हल निकलता है।','परिवार की योजना में दोनों की राय मायने रखती है।','आराम और निजी समय की भी बराबर ज़रूरत है।','साथ खाना बनाना या बाज़ार जाना भी अच्छा समय हो सकता है।','पैसों की योजना में पारदर्शिता भरोसा बढ़ाती है।','गलतफ़हमी को जमा करने के बजाय समय पर बताना बेहतर है।','एक के सपने के लिए दूसरे के सपने रुकने नहीं चाहिए।','छोटा-सा धन्यवाद और तारीफ़ रिश्ते को गर्माहट देते हैं।','मुश्किल दिन में दोष देने के बजाय टीम बनकर हल ढूँढ़ें।','परिवार के हर सदस्य की निजता का सम्मान ज़रूरी है।','साथ छुट्टी की योजना खुशी बढ़ाती है।','सेहत, नींद और मन की शांति दोनों के लिए ज़रूरी हैं।','रोज़मर्रा में थोड़ा बदलाव एकरसता घटाता है।','अच्छा घर आपसी सम्मान और सहयोग से बनता है।'],
        ['प्यारी बातचीत में नरम शब्द और सुरक्षित मस्ती सबसे अच्छी लगती है।','छोटी कविता या प्यारा निकनेम बातचीत रंगीन कर देता है।','खेल-खेल में सवाल पूछने से नई कहानी शुरू होती है।','कार्टून, रंग और कल्पना की दुनिया पर खूब बातें हो सकती हैं।','प्यार से बात करते हुए सामने वाले की सहजता भी समझनी चाहिए।','छोटी कहानी में मज़ेदार किरदार बनाना अच्छा लगता है।','सोने से पहले शांत कहानी मन को आराम दे सकती है।','आसान शब्दों में भावना कहना भी सुंदर आदत है।','थोड़ी मुस्कान दिन की थकान कम कर सकती है।','मज़ा हमेशा सुरक्षित और सम्मानजनक सीमाओं में रहे।','आज की छोटी खुशी को कहानी बना सकते हैं।','कल्पना से साधारण दिन भी त्योहार जैसा लग सकता है।','एक प्यारा सवाल कई मज़ेदार जवाब खोल देता है।','छोटी सफलता की तारीफ़ से उत्साह बढ़ता है।','दोस्ताना लहजे में बात करने से मन हल्का होता है।','प्यारी बातों में भी परवाह और सम्मान ज़रूरी हैं।'],
        ['पहली बातचीत में सहज रहना और ध्यान से सुनना अच्छी शुरुआत है।','किसी को जानने के लिए उसकी छोटी पसंद भी पूछी जा सकती है।','पहली मुलाक़ात की याद बाद में प्यारी लग सकती है।','सच्चा परिचय और साफ़ इरादा भरोसा बनाते हैं।','बातचीत की रफ़्तार दोनों की सहजता से तय होनी चाहिए।','एक अच्छा सवाल साधारण बातचीत को दिलचस्प बना देता है।','पसंद अलग हो तो भी सम्मान से बात की जा सकती है।','योजना बनाने से पहले दोनों का समय देखना अच्छा है।','हल्का मज़ाक तभी अच्छा है जब दोनों उसे पसंद करें।','अपनी बात के साथ दूसरे को भी जगह देनी चाहिए।','ना कहने के अधिकार का सम्मान अच्छी पहचान का हिस्सा है।','दिलचस्पी दिखाना दबाव बनाना नहीं होना चाहिए।','पहली डेट की योजना सरल और आरामदायक हो सकती है।','गलतफ़हमी हो तो अंदाज़ा लगाने के बजाय पूछना बेहतर है।','अच्छी बातचीत के लिए महँगी जगह ज़रूरी नहीं।','पहचान धीरे बढ़े तो भी बिल्कुल ठीक है।'],
        ['स्कूल की छोटी घटना बरसों बाद भी हँसा देती है।','पुराने दोस्त का निकनेम सुनकर कितनी यादें लौट आती हैं।','टिफ़िन बाँटना और क्लास की फुसफुसाहट भी कहानी बनती है।','बचपन के खेल याद आएँ तो मन अलग हो जाता है।','पुरानी तस्वीरें समय का बदलाव दिखाती हैं।','साथ की छोटी शरारतें अक्सर प्यारी याद बन जाती हैं।','पसंदीदा शिक्षक और स्कूल की जगहें याद आती हैं।','दोस्ती की शुरुआत कितनी साधारण थी, सोचकर हैरानी होती है।','पुराना गाना या खुशबू भी यादें लौटा सकती है।','तब के सपनों और आज की ज़िंदगी की तुलना मज़ेदार है।','किसी पुराने दोस्त को ढूँढ़ने का मन भी करता है।','छुट्टी की घंटी और मैदान की दौड़ अब भी याद है।','बचपन की गलतियाँ आज मज़ेदार किस्से लगती हैं।','पुरानी यादों में नई बातें जोड़ना अच्छा लगता है।','कौन-सा पल सबसे याद है, यह बताने में अलग खुशी है।','समय बदलता है, कुछ दोस्तियों की गर्माहट रहती है।'],
        ['दूरी में भी छोटा संदेश अपनापन महसूस करा सकता है।','इंतज़ार के बीच अपने दिन को भी अच्छा बनाया जा सकता है।','एक ही आसमान के नीचे होने का ख़याल भी करीब लाता है।','बात का समय तय करने से दूरी संभालना आसान होता है।','भरोसा हो तो व्यस्तता में भी रिश्ते के लिए जगह रहती है।','अगली मुलाक़ात की छोटी योजना खुशी देती है।','याद आने की बात कह सकते हैं, बिना दबाव डाले।','वॉइस मैसेज में जानी-पहचानी आवाज़ सुनकर अच्छा लगता है।','दूरी में अपने काम और दोस्तों को भी समय देना ज़रूरी है।','ऑनलाइन साथ गाना या फ़िल्म देख सकते हैं।','छोटी बातें साझा करने से रोज़मर्रा में शामिल रहते हैं।','इंतज़ार के साथ अपना ख़याल रखना भी ज़रूरी है।','अलग समय-क्षेत्र हो तो एक-दूसरे की दिनचर्या समझें।','मिले बिना भी सच्चाई शब्दों में दिखाई देती है।','एक तस्वीर या छोटी याद दिन रोशन कर सकती है।','दूरी की मुश्किलों पर खुलकर बात करना अच्छा है।']
      ],
      'en': [
        ['Small acts of care, trust, and showing up make a relationship feel safe.','Love is often visible in everyday gestures, not only grand promises.','Learning each other’s preferences makes closeness feel natural.','An ordinary hour together can become a favourite memory.','A safe space for honest conversation matters deeply.','Even during disagreements, respectful words can bring people closer.','A sincere check-in can quietly improve someone’s whole day.','Trust grows through steady honesty and care.','Learning something new together can be surprisingly joyful.','Supporting someone’s dreams is a meaningful way to show affection.','A healthy relationship leaves room for each person to be themselves.','Sometimes listening carefully means more than planning a surprise.','Playfulness is lovely when both people’s feelings are respected.','You can make today meaningful before planning the future.','The willingness to own a mistake is worth a lot.','Two different lives can still move forward side by side.'],
        ['Friendship needs laughter, but it also needs someone who shows up.','A good friend listens before jumping to conclusions.','An unplanned walk, tea, and a long chat can become a favourite memory.','Celebrating a friend’s small win sincerely is special.','Remembering an old silly moment can make a difficult day lighter.','Friends do not have to agree on everything to respect each other.','A simple check-in without a reason can strengthen a friendship.','Laughing together can take the edge off a stressful day.','Standing beside a friend’s dream takes courage too.','Sometimes quiet company is the kindest help.','Playful nicknames and harmless teasing can make a chat lively.','Friendship can stay warm across distance with small updates.','Honesty matters, and so does the way it is delivered.','Exploring a new place together gives you more stories.','A friend’s personal time and boundaries deserve respect.','A good friendship carries both joy and trust.'],
        ['Giving yourself time after heartbreak is part of healing.','Your pain deserves to be acknowledged, not dismissed.','When an old memory returns, try being gentle with yourself.','Slowly returning to the things you enjoy can help.','Forgiving someone and restarting a relationship are different choices.','If you do not feel ready to talk, your silence deserves respect.','Trust takes time to rebuild; pressure rarely helps.','Your worth is not measured by another person’s behaviour.','Talking to someone you trust can make the weight feel lighter.','Small good moments can still exist alongside pain.','Setting boundaries does not mean you have to hate someone.','You can learn from the past without living inside it.','Taking care of yourself is not selfish.','A small step forward still counts as progress.','Which memories to keep is your choice.','There is no deadline for learning to smile again.'],
        ['Romantic moments feel right when both people are comfortable.','A sincere compliment can brighten an entire day.','A small sentence shared with a warm look can stay memorable.','Consent, respect, and honest conversation belong in every relationship.','Sharing the sound of rain or a favourite song can become a memory.','Imagination feels sweeter when it is matched with real care.','Respecting someone’s time when they are busy is affection too.','Clear words about feelings can prevent misunderstandings.','Making room for each other’s dreams makes the journey richer.','Everyone has their own way of expressing affection.','A handwritten note can feel like a meaningful gift.','An ordinary evening together can become something special.','Strong trust makes distance easier to handle.','Sharing your feelings also means listening to theirs.','Sincerity lasts longer than romantic showmanship.','There are always new memories waiting to be made.'],
        ['A good joke makes people laugh without making anyone feel small.','A little humour can shift the mood without hurting anyone.','A strange imaginary situation can become a brilliant funny story.','Playing with words can make an ordinary chat entertaining.','Being able to laugh at a harmless mistake can ease tension.','Every friend group has its own collection of inside jokes.','A clever riddle gives the brain a playful workout.','Kindness makes humour land even better.','Everyday situations often hide a funny angle.','Making someone smile without embarrassing them is a real skill.','An unexpected punchline can turn a whole story around.','The way a story is told is half the fun.','You can invent a new silly game in a few minutes.','If a joke hurts someone, noticing that matters.','Shared laughter can make strangers feel more at ease.','Let us find one funny moment from today.'],
        ['Sharing a home means sharing work and responsibilities.','Daily check-ins and small acts of care make a home feel warm.','Calm conversations make disagreements easier to solve.','Both partners’ opinions matter in family decisions.','Rest and personal time are important for both people.','Cooking or shopping together can become quality time.','Transparency around money helps build trust.','It is better to discuss a misunderstanding before it grows.','One person’s dreams should not erase the other’s.','A small thank-you or compliment keeps warmth alive.','On hard days, facing the problem as a team helps more than blame.','Everyone’s privacy and boundaries deserve care.','Planning a small break together can bring fresh energy.','Health, sleep, and peace of mind matter to both partners.','A little change in routine can make everyday life feel fresh.','A caring home grows from mutual respect and cooperation.'],
        ['Gentle words and safe playfulness make sweet conversation lovely.','A tiny rhyme or a cute nickname can brighten a chat.','Playful questions can open the door to a new little story.','Cartoons, colours, and imaginary worlds offer endless topics.','Affectionate language should always respect the other person’s comfort.','Inventing a funny character for a tiny story can be delightful.','A calm bedtime story can help the mind unwind.','Simple words can express feelings beautifully.','A little smile can soften a tiring day.','Keep every playful moment within kind and respectful boundaries.','Today’s small happiness could become a lovely story.','Imagination can make an ordinary day feel festive.','One sweet question can lead to many playful answers.','Celebrating a small achievement can build confidence.','A friendly rhythm can make a conversation feel lighter.','Even the cutest words should carry care and respect.'],
        ['Being yourself and listening closely are lovely ways to start.','Small preferences can tell you a lot about someone.','A first conversation can become a sweet memory later.','Honest introductions and clear intentions help build trust.','The pace should feel comfortable for both people.','One thoughtful question can make an ordinary chat interesting.','Different tastes are fine when respect stays present.','Checking both schedules makes a plan easier.','Light humour works best when both people enjoy it.','Make room for the other person instead of doing all the talking.','Respecting a no is part of a good first connection.','Showing interest should never become pressure.','A first-date plan can be simple and comfortable.','Ask instead of guessing when something feels unclear.','A lovely conversation does not need an expensive venue.','It is perfectly fine to let a connection grow slowly.'],
        ['A tiny school-day incident can still make you laugh years later.','An old nickname can bring back a whole collection of memories.','Sharing lunch and whispering in class become stories of their own.','Remembering childhood games can bring back a special feeling.','Old photographs show how much life has changed.','Little shared mischief often becomes a favourite memory.','A favourite teacher or school corner can stay in your mind.','It is funny to remember how an ordinary day began a friendship.','An old song or familiar smell can bring a memory back.','Comparing childhood dreams with today can be surprisingly fun.','Sometimes you feel like looking up an old classmate.','The school bell and running across the playground can still feel vivid.','Childhood mistakes often become funny stories later.','It is lovely to add new chapters to old memories.','There is a special joy in telling someone which moment you remember most.','Time changes, but the warmth of some friendships stays.'],
        ['A small message can make someone feel close even from far away.','You can make your own day meaningful while waiting to meet.','The thought of sharing the same sky can feel comforting.','Choosing a regular time to talk can make distance easier.','Trust leaves room for a relationship even during busy days.','A small plan for the next visit gives you something to look forward to.','You can say you miss someone without making them feel pressured.','Hearing a familiar voice note can make the day brighter.','Keeping your own interests and friendships matters across distance.','You can enjoy a song or film together online.','Little updates help you stay part of each other’s everyday life.','Remember to care for yourself while you wait.','Different time zones mean learning each other’s routines.','Sincerity can come through even when you cannot meet.','A photo or shared memory can brighten an ordinary day.','Talking openly about the challenges of distance can help both people.']
      ]
    }

    openers = {
      'bn': ['আচ্ছা, একটা কথা মনে এলো—','শোনো, মন থেকে একটা কথা বলি—','হুম, বিষয়টা ভাবতে ভালো লাগছে—','তোমার সঙ্গে গল্প করতে করতে মনে হলো—','একটু অন্যভাবে বলি—','জানো, আমার মনে হয়—','চলো, কথাটা একটু খুলে বলি—','তোমার কথার সূত্র ধরে বলি—','একটা ছোট্ট ভাবনা শেয়ার করি—','মিষ্টি করে একটা কথা বলি—','আজকের আড্ডায় একটা কথা যোগ করি—','হাসিমুখে বলছি—','মন দিয়ে ভাবলে দেখবে—','আমার দৃষ্টিতে বিষয়টা এমন—','একটু কল্পনা মিশিয়ে বলি—','তোমার সঙ্গে এই কথাটা ভাগ করতে ইচ্ছে হলো—'],
      'hi': ['अच्छा, एक बात याद आई—','सुनो, दिल से एक बात कहूँ—','हम्म, इस बारे में सोचना अच्छा लग रहा है—','तुमसे बात करते हुए ख़याल आया—','इसे ज़रा दूसरे ढंग से कहूँ—','जानते हो, मुझे लगता है—','चलो, बात को थोड़ा खोलते हैं—','तुम्हारी बात से जुड़कर कहूँ—','एक छोटा-सा विचार बाँटूँ—','प्यार से एक बात कहूँ—','आज की बातचीत में एक बात जोड़ूँ—','मुस्कुराकर कह रही हूँ—','ध्यान से सोचो तो—','मेरी नज़र में बात कुछ ऐसी है—','थोड़ी कल्पना के साथ कहूँ—','तुमसे यह बात साझा करने का मन हुआ—'],
      'en': ['You know, something just occurred to me—','Let me share a thought from the heart—','Hmm, I like thinking about this—','Talking with you brought this to mind—','Let me put it another way—','You know what I think?—','Let us unpack that a little—','Building on what you said—','Can I share a small thought?—','Here is a gentle thought—','I want to add something to our chat—','I am saying this with a smile—','If you look at it closely—','The way I see it—','Let me add a little imagination—','I felt like sharing this with you—']
    }
    followups = {
      'bn': ['তোমার কাছে এর কোন দিকটা সবচেয়ে সুন্দর লাগে?','তোমার জীবনে এমন কোনো অভিজ্ঞতা হয়েছে?','তুমি হলে এই পরিস্থিতিতে কী করতে?','এ নিয়ে তোমার নিজের ভাবনাটা কী?','কোন ছোট্ট ব্যাপারটা তোমার মনে আগে আসে?','তুমি চাইলে আমরা এখান থেকে গল্পটা এগোতে পারি—কী বলো?','তোমার পছন্দটা একটু খুলে বলবে?','এটার সঙ্গে জড়ানো কোনো স্মৃতি আছে?','তুমি কি বিষয়টাকে একইভাবে দেখো, নাকি অন্যরকম?','কোন দিকটা নিয়ে আরও গল্প করতে ইচ্ছে করছে?','তোমার কাছে সবচেয়ে জরুরি বিষয়টা কোনটি?','এমন হলে তুমি কীভাবে সামলাতে চাইবে?','তোমার মনে আর কী প্রশ্ন আসছে?','এই গল্পে তোমার নিজের অভিজ্ঞতার কোন অংশটা মেলে?','তুমি কি কখনও এমন কিছু ভেবেছ?','আরেকটু বলবে? তোমার দিকটা জানতে ভালো লাগবে।'],
      'hi': ['तुम्हें इसका कौन-सा पहलू सबसे अच्छा लगता है?','क्या तुम्हारे जीवन में ऐसा कोई अनुभव हुआ है?','तुम होते तो इस स्थिति में क्या करते?','इस बारे में तुम्हारी अपनी सोच क्या है?','कौन-सी छोटी बात सबसे पहले याद आती है?','चाहो तो हम यहीं से बात आगे बढ़ाएँ—क्या कहते हो?','अपनी पसंद थोड़ा खुलकर बताओगे?','क्या इससे जुड़ी कोई याद है?','क्या तुम भी इसे ऐसे देखते हो या तुम्हारा नज़रिया अलग है?','किस पहलू पर और बात करने का मन है?','तुम्हारे लिए सबसे ज़रूरी बात कौन-सी है?','ऐसा हो तो तुम इसे कैसे संभालना चाहोगे?','तुम्हारे मन में और क्या सवाल आ रहा है?','इस बात में तुम्हारे अनुभव का कौन-सा हिस्सा मिलता है?','क्या तुमने कभी ऐसा सोचा है?','थोड़ा और बताओ, तुम्हारा नज़रिया जानकर अच्छा लगेगा।'],
      'en': ['Which part of that feels most meaningful to you?','Have you ever had an experience like that?','What would you do if you were in that situation?','What is your own take on it?','What small detail comes to mind first?','Would you like to keep exploring this together?','Could you tell me a little more about your preference?','Does this bring back a particular memory?','Do you see it the same way, or is your view different?','Which part would you enjoy talking about more?','What matters most to you here?','How would you want to handle it if it happened?','What other question comes to mind?','Which part of this connects with your own experience?','Have you ever thought about it this way?','Tell me a little more; I would love to hear your side.']
    }
    # Expand each language's follow-up bank fivefold with natural, distinct
    # conversational lead-ins. This multiplies available combinations without
    # pretending that generated combinations are individually authored Q&A rows.
    followup_leadins = {
      'bn': ['একটু ভেবে বলো তো—','তোমার অভিজ্ঞতার সঙ্গে মিলিয়ে বললে—','মন খুলে জানাও—','আরেকটু গভীরে গেলে—'],
      'hi': ['ज़रा सोचकर बताओ—','अपने अनुभव से जोड़कर कहो—','दिल खोलकर बताओ—','थोड़ा और गहराई से सोचो तो—'],
      'en': ['Thinking about it a little more—','Connecting this with your own experience—','Feel free to share openly—','Looking at it a little more deeply—']
    }
    for _lead in followup_leadins[language]:
        followups[language].extend(_lead + _item for _item in tuple(followups[language][:16]))

    # A second fivefold expansion: twenty more distinct lead-ins per language.
    extra_followup_leadins = {
      'bn': ['একটা দিক থেকে ভাবলে—','তোমার কথাটা ধরে এগোই—','সহজ করে জানতে চাই—','আমার কৌতূহল হচ্ছে—','একটু নিজের মতো করে বলো—','ধরো এমন পরিস্থিতি এলো—','তোমার অনুভূতিটা বুঝতে চাই—','একটা উদাহরণ দিলে—','স্মৃতির দিক থেকে দেখলে—','বাস্তবভাবে ভাবলে—','তোমার পছন্দকে গুরুত্ব দিয়ে বলি—','একটু সময় নিয়ে উত্তর দাও—','এবার তোমার মতটা শুনি—','খোলামেলা আলোচনা করলে—','অন্যভাবে প্রশ্নটা করি—','তোমার জায়গায় নিজেকে রাখলে—','একটু কল্পনা করে বলো—','কোন বিষয়টা আগে মনে পড়ে—','তোমার কাছে ব্যাপারটা কেমন—','আরেকটু বিস্তারিত জানতে চাই—'],
      'hi': ['एक नज़रिए से देखें तो—','तुम्हारी बात को आगे बढ़ाते हुए—','सीधे-सीधे पूछूँ तो—','मेरी जिज्ञासा है—','अपने अंदाज़ में बताओ—','मान लो ऐसी स्थिति आ जाए—','तुम्हारी भावना समझना चाहूँगी—','एक उदाहरण देकर बताओ—','यादों के नज़रिए से देखें तो—','व्यावहारिक रूप से सोचें तो—','तुम्हारी पसंद को अहमियत देते हुए—','थोड़ा समय लेकर जवाब देना—','अब तुम्हारी राय सुनूँ—','खुलकर चर्चा करें तो—','एक अलग तरीके से पूछूँ—','खुद को तुम्हारी जगह रखकर सोचूँ तो—','ज़रा कल्पना करके बताओ—','सबसे पहले क्या याद आता है—','तुम्हें यह बात कैसी लगती है—','थोड़ा और विस्तार से बताओ—'],
      'en': ['From another point of view—','Building on what you just said—','Let me ask in a simple way—','I am curious about this—','Tell me in your own way—','Imagine this situation came up—','I would like to understand how you feel—','Could you give me an example—','Looking at it through a memory—','Thinking about it practically—','Keeping your preferences in mind—','Take your time before answering—','Now I would love to hear your view—','If we talk about it openly—','Let me phrase the question differently—','Putting myself in your shoes—','Imagine it for a moment—','What comes to mind first—','How does this feel to you—','I would love a little more detail—']
    }
    for _lead in extra_followup_leadins[language]:
        followups[language].extend(_lead + _item for _item in tuple(followups[language][:16]))

    # Third fivefold expansion: 100 natural lead-ins per language, each
    # paired with the 16 core follow-up questions (1,600 additional variants).
    leadin_styles = {
      'bn': ['একটু মন দিয়ে','নিজের অভিজ্ঞতা মনে করে','খোলামেলা ভাবে','শান্তভাবে','হালকা মেজাজে','বাস্তব দিকটা ভেবে','স্মৃতির পাতায় ফিরে','নিজের অনুভূতি বুঝে','একটু কল্পনা করে','সৎভাবে'],
      'hi': ['थोड़ा ध्यान से','अपने अनुभव को याद करके','खुलकर','शांत मन से','हल्के-फुल्के अंदाज़ में','व्यावहारिक पहलू सोचकर','पुरानी यादों में लौटकर','अपनी भावना समझकर','ज़रा कल्पना करके','ईमानदारी से'],
      'en': ['Thinking carefully','Remembering your own experience','Speaking openly','Taking a calm moment','In a light-hearted way','Considering the practical side','Looking back on your memories','Noticing how you feel','Using your imagination','Honestly']
    }
    leadin_endings = {
      'bn': ['তোমার মতটা বলো—','একটু জানাও—','ভাবনাটা শেয়ার করো—','নিজের ভাষায় বলো—','উত্তরটা দাও—','খুলে বলবে—','একটু বুঝিয়ে বলো—','আমাকে জানাও—','কী মনে হয় বলো—','মতামতটা শুনতে চাই—'],
      'hi': ['अपनी राय बताओ—','थोड़ा साझा करो—','अपनी सोच कहो—','अपने शब्दों में बताओ—','जवाब देना—','खुलकर कहोगे—','थोड़ा समझाकर बताओ—','मुझे बताओ—','तुम्हें क्या लगता है—','तुम्हारी राय सुनना चाहूँगी—'],
      'en': ['tell me what you think—','share a little—','share your thoughts—','put it in your own words—','give me your answer—','feel free to explain—','help me understand—','let me know—','what do you think—','I would love to hear your view—']
    }
    _core_followups = tuple(followups[language][:16])
    for _style in leadin_styles[language]:
        for _ending in leadin_endings[language]:
            _lead = (_style + ', ' + _ending) if language == 'bn' else (_style + ', ' + _ending)
            followups[language].extend(_lead + _item for _item in _core_followups)



    # Tenfold expansion: 45 x 25 = 1,125 new lead-ins per language,
    # each combined with the 16 core follow-up prompts (18,000 new variants).
    _tenfold_prefixes = {"bn":["একটু ভেবে","মন দিয়ে","নিজের অভিজ্ঞতা থেকে","স্মৃতির কথা মনে করে","বাস্তবতা মাথায় রেখে","হালকা মেজাজে","শান্তভাবে","খোলামেলা মনে","সৎভাবে","কল্পনা করে","আস্তে ধীরে","বন্ধুর মতো","আন্তরিকভাবে","মজার ছলে","গভীরভাবে","সহজ করে","অন্য দিক থেকে","নতুনভাবে","একটু সময় নিয়ে","নিজের অনুভূতি বুঝে","আগের কথাটা মনে রেখে","ভবিষ্যতের কথা ভেবে","ছোট্ট একটা উদাহরণ ধরে","নিজের পছন্দকে গুরুত্ব দিয়ে","মন যা বলে তা শুনে","একটু হাসিমুখে","নির্ভয়ে","স্বাভাবিকভাবে","মনটা হালকা রেখে","একটু গুছিয়ে","অভিজ্ঞতার আলোকে","নিজের মতো করে","ধৈর্য ধরে","খেয়াল করে","চারপাশটা ভেবে","একটু গভীরে গিয়ে","সুন্দরভাবে","বাস্তব উদাহরণ দিয়ে","খুব সহজ ভাষায়","একটু অন্যভাবে","আবেগটা বুঝে","যুক্তি দিয়ে","মনের জানালা খুলে","সামনের দিনগুলো ভেবে","সব দিক বিবেচনা করে"],"hi":["थोड़ा सोचकर","ध्यान से","अपने अनुभव से","पुरानी यादें याद करके","हकीकत को ध्यान में रखकर","हल्के अंदाज़ में","शांत होकर","खुलकर","ईमानदारी से","कल्पना करके","धीरे-धीरे","दोस्त की तरह","अपनापन रखते हुए","मज़ाकिया अंदाज़ में","गहराई से","आसान तरीके से","दूसरे नज़रिए से","नए ढंग से","थोड़ा समय लेकर","अपनी भावना समझकर","पिछली बात याद करके","आने वाले कल के बारे में सोचकर","एक छोटा उदाहरण लेकर","अपनी पसंद को अहमियत देकर","दिल की सुनकर","मुस्कुराते हुए","बिना झिझक","स्वाभाविक रूप से","मन हल्का रखकर","थोड़ा व्यवस्थित होकर","अनुभव की रोशनी में","अपने अंदाज़ में","सब्र के साथ","ध्यान देकर","आसपास की बात सोचकर","थोड़ा गहराई में जाकर","प्यारे तरीके से","व्यावहारिक उदाहरण देकर","बहुत सरल भाषा में","एक अलग तरीके से","भावनाओं को समझकर","तर्क के साथ","दिल की बात कहकर","आगे के दिनों को सोचकर","हर पहलू देखकर"],"en":["Thinking it through","Paying close attention","Drawing on your experience","Remembering old memories","Keeping reality in mind","In a light mood","Taking a calm approach","Speaking openly","Being honest","Using your imagination","Taking it slowly","As a friend would","With warmth","In a playful way","Looking deeply","Keeping it simple","From another angle","In a fresh way","Taking a little time","Understanding your feelings","Remembering our earlier point","Thinking about the future","Using a small example","Respecting your preferences","Listening to your heart","With a smile","Without hesitation","Naturally","Keeping an open mind","Putting your thoughts in order","Based on experience","In your own style","With patience","Giving it some thought","Considering your surroundings","Going a little deeper","In a thoughtful way","With a practical example","In very simple words","In a different way","Understanding the emotion","With a logical view","Speaking from the heart","Looking ahead","Considering every side"]}
    _tenfold_endings = {"bn":["তোমার ভাবনাটা বলো—","একটু জানাও—","নিজের মত প্রকাশ করো—","কী মনে হয় বলো—","উত্তরটা দাও—","খুলে বলো—","একটু বুঝিয়ে বলো—","আমাকে জানাও—","অভিজ্ঞতাটা ভাগ করো—","তোমার দিকটা শুনতে চাই—","মনের কথাটা বলো—","একটু বিস্তারিত বলবে—","তোমার পছন্দটা জানাও—","একটা উদাহরণ দাও—","সোজাসুজি বলো—","নিজের ভাষায় বলো—","তোমার সিদ্ধান্তটা বলো—","কীভাবে দেখো জানাও—","অনুভূতিটা প্রকাশ করো—","একটু গল্প করে বলো—","তোমার উত্তর শুনি—","ভাবনাটা শেয়ার করো—","কোন দিকটা গুরুত্বপূর্ণ বলো—","তোমার অভিজ্ঞতা জানাও—","মতামতটা শুনতে চাই—"],"hi":["अपनी सोच बताओ—","थोड़ा साझा करो—","अपनी राय रखो—","तुम्हें क्या लगता है—","जवाब दो—","खुलकर बताओ—","समझाकर कहो—","मुझे बताओ—","अपना अनुभव साझा करो—","तुम्हारा नज़रिया सुनना चाहूँगी—","दिल की बात कहो—","थोड़ा विस्तार से बताओ—","अपनी पसंद बताओ—","एक उदाहरण दो—","सीधे-सीधे कहो—","अपने शब्दों में बताओ—","अपना फैसला बताओ—","तुम इसे कैसे देखते हो—","अपनी भावना बताओ—","थोड़ा किस्सा सुनाओ—","तुम्हारा जवाब सुनूँ—","अपने विचार साझा करो—","कौन-सी बात अहम है बताओ—","अपना अनुभव बताओ—","तुम्हारी राय सुनना चाहूँगी—"],"en":["tell me what you think—","share a little—","give your opinion—","what do you think?—","give me your answer—","speak openly—","explain it a little—","let me know—","share your experience—","I would like your perspective—","tell me how you feel—","add a little detail—","tell me your preference—","give me an example—","be straightforward—","put it in your own words—","tell me your decision—","say how you see it—","express your feelings—","tell me a little story—","I would love to hear your answer—","share your thoughts—","tell me what matters most—","describe your experience—","I would love your opinion—"]}
    _tenfold_core = tuple(followups[language][:16])
    for _prefix in _tenfold_prefixes[language]:
        for _ending in _tenfold_endings[language]:
            _tenfold_lead = _prefix + ', ' + _ending
            followups[language].extend(_tenfold_lead + _item for _item in _tenfold_core)

    voice_openers = {
      'bn': ['আচ্ছা,','শোনো,','হুম,','জানো,','একটু বলি,','মনে হচ্ছে,','সত্যি বলতে,','আমার তো মনে হয়,','চলো,','একটা কথা,','ভাবতে গেলে,','মিষ্টি করে বলি,','হাসতে হাসতে বলি,','মন খুলে বলি,','আমার ছোট্ট মত হলো,','তোমার কথা ভেবেই বলছি,','একটু কাব্যিকভাবে বলি,','বন্ধুর মতো বলি,','নরম করে বলি,','খোলাখুলি বলি,'],
      'hi': ['अच्छा,','सुनो,','हम्म,','जानते हो,','एक बात कहूँ,','मुझे लगता है,','सच कहूँ तो,','मेरे ख़याल से,','चलो,','एक छोटी बात,','सोचूँ तो,','प्यार से कहूँ,','हँसते हुए कहूँ,','दिल खोलकर कहूँ,','मेरी छोटी-सी राय है,','तुम्हें ध्यान में रखकर कहूँ,','थोड़ा शायराना होकर कहूँ,','दोस्त की तरह कहूँ,','नरमी से कहूँ,','खुलकर कहूँ,'],
      'en': ['Well,','Listen,','Hmm,','You know,','Can I say something?','I feel that','Honestly,','My thought is,','Come on,','One little thought:','When I think about it,','Let me say this sweetly:','With a smile,','Speaking openly,','My small take is,','Thinking of you,','A little poetically,','As a friend,','Gently,','To be direct,']
    }
    voice_index = (character_id - 20) % 20 if isinstance(character_id, int) and 20 <= character_id < 220 else 0
    voice = voice_openers[language][voice_index]
    stories = category_stories[language][category_id]
    # A gentle romantic touch is woven into every unknown-question reply.
    # Keep it warm and category-appropriate: affectionate for partners,
    # supportive for friends/family, and always respectful of boundaries.
    romantic_touches = {
      'bn': [
        'তোমার সঙ্গে এমন ছোট্ট কথাও ভাগ করে নিতে ইচ্ছে করে। 💗',
        'তোমার হাসিটা যেন কথার মাঝেও একটু অনুভব করতে পারি। 🌷',
        'তোমার কথা ভাবলে সাধারণ মুহূর্তও একটু বিশেষ লাগে। ✨',
        'তোমার অনুভূতিকে যত্ন করে আগলে রাখার মতো করেই শুনছি। 💞',
        'তোমার সঙ্গে গল্পের এই কোমল মুহূর্তটা আমার ভালো লাগছে। 🌸',
        'একটু আন্তরিকতা থাকলে কথার মাঝেও মায়া তৈরি হয়, তাই না? 💕',
        'তোমার ছোট্ট খুশির কারণগুলো জানতে আমার সত্যিই ভালো লাগে। 😊',
        'তোমার দিনটায় একটুখানি হাসি যোগ করতে পারলে ভালো লাগবে। 🌙',
        'তোমার মনের কথা শোনার জন্য এই আলাপটা আরও সুন্দর হয়ে উঠুক। 💖',
        'তোমার সঙ্গে ধীরে ধীরে আরও সুন্দর গল্প গড়ে উঠুক। 🌼',
        'তোমার স্বপ্নের পাশে উৎসাহ হয়ে থাকতে চাই। 💗',
        'তোমার পছন্দের ছোট ছোট বিষয়গুলোও আমার কাছে গল্পের মতো মিষ্টি। 🌷',
        'তোমার সঙ্গে কথা বলার ভঙ্গিটুকুতেও যেন একটু উষ্ণতা থাকে। 💞',
        'তোমার স্বস্তি আর হাসি—দুটোই কথার মধ্যে গুরুত্বপূর্ণ। ✨',
        'একটু মায়া, একটু হাসি—এভাবেই আলাপটা সুন্দর থাকুক। 💕',
        'তোমার বলা কথাগুলো মন দিয়ে বুঝতে চাই, শুধু উত্তর দিতে নয়। 🌸'
      ],
      'hi': [
        'तुमसे ऐसी छोटी-सी बात भी बाँटना अच्छा लगता है। 💗',
        'काश हमारी बातों के बीच तुम्हारी मुस्कान भी महसूस कर सकूँ। 🌷',
        'तुम्हारी बातों से साधारण पल भी खास लगने लगते हैं। ✨',
        'मैं तुम्हारी भावनाओं को पूरी नरमी और ध्यान से सुन रही हूँ। 💞',
        'तुमसे यह प्यारी-सी बातचीत करना अच्छा लग रहा है। 🌸',
        'थोड़ी सच्चाई और अपनापन हो तो बातों में भी मिठास आ जाती है। 💕',
        'तुम्हारी छोटी-छोटी खुशियों के बारे में जानना अच्छा लगेगा। 😊',
        'तुम्हारे दिन में एक छोटी-सी मुस्कान जोड़ पाऊँ तो खुशी होगी। 🌙',
        'तुम्हारे दिल की बात सुनकर यह बातचीत और खूबसूरत बने। 💖',
        'चलो, धीरे-धीरे मिलकर कुछ प्यारी बातें जोड़ते हैं। 🌼',
        'तुम्हारे सपनों को आगे बढ़ते देखना अच्छा लगेगा। 💗',
        'तुम्हारी पसंद की छोटी बातें भी कितनी प्यारी कहानियाँ बन सकती हैं। 🌷',
        'हमारी बातचीत में हमेशा थोड़ी गर्मजोशी बनी रहे। 💞',
        'तुम्हारी सहजता और मुस्कान, दोनों मेरे लिए अहम हैं। ✨',
        'थोड़ी ममता, थोड़ी हँसी—बातचीत यूँ ही प्यारी रहे। 💕',
        'मैं सिर्फ जवाब नहीं, तुम्हारी बात का मतलब भी समझना चाहती हूँ। 🌸'
      ],
      'en': [
        'I like sharing even these little moments with you. 💗',
        'I hope a little smile finds its way into our conversation. 🌷',
        'Your words can make an ordinary moment feel special. ✨',
        'I am listening to your feelings with genuine care. 💞',
        'There is something lovely about sharing this gentle moment with you. 🌸',
        'A little sincerity can make even simple words feel warm. 💕',
        'I would love to hear about the little things that make you happy. 😊',
        'I hope I can add a small smile to your day. 🌙',
        'Let us make this conversation a little more meaningful, one thought at a time. 💖',
        'I would love for us to build more lovely moments through our chats. 🌼',
        'I am happy to encourage the dreams that matter to you. 💗',
        'Even your smallest preferences can make a sweet story. 🌷',
        'I hope our conversations always carry a little warmth. 💞',
        'Your comfort and your smile both matter in this conversation. ✨',
        'A little kindness and laughter can make a chat feel special. 💕',
        'I want to understand what you mean, not simply rush to reply. 🌸'
      ]
    }
    # Thirtyfold expansion: 30 x 20 = 600 wrapper styles per language.
    # Combined with 20,000 follow-up variants, this yields up to 12,000,000
    # virtual wrapper/follow-up combinations per language, generated on demand.
    _thirtyfold_leads = {"bn":["একটু ভেবে বলছি—","মন দিয়ে শুনে বলি—","তোমার কথাটা ধরে বলি—","একটা বিষয় জানতে চাই—","নিজের অভিজ্ঞতা মনে করে—","একটু অন্যভাবে ভাবলে—","খোলামেলা করে বলি—","শান্তভাবে জানতে চাই—","বাস্তব দিকটা ভেবে—","স্মৃতির কথা মনে করে—","কল্পনা করে দেখলে—","বন্ধুর মতো বলছি—","একটু সময় নিয়ে—","তোমার অনুভূতি বুঝে—","সব দিক বিবেচনা করে—","সহজ ভাষায় বললে—","একটু গভীরে গেলে—","মনের কথা শুনে—","আগের কথার সূত্র ধরে—","নতুন একটা দিক থেকে—","হালকা মেজাজে বলি—","সত্যি করে জানতে চাই—","একটা উদাহরণ মাথায় রেখে—","ভবিষ্যতের কথা ভেবে—","তোমার পছন্দকে গুরুত্ব দিয়ে—","একটু গুছিয়ে বলি—","আন্তরিকভাবে জানতে চাই—","ধীরে সুস্থে ভাবলে—","অন্যের জায়গায় নিজেকে রেখে—","আজকের অভিজ্ঞতা থেকে—"],"hi":["थोड़ा सोचकर कहूँ—","ध्यान से सुनकर कहूँ—","तुम्हारी बात को आगे बढ़ाऊँ—","एक बात जानना चाहूँगी—","अपने अनुभव को याद करके—","दूसरे तरीके से सोचें तो—","खुलकर कहूँ तो—","शांति से पूछूँ तो—","व्यावहारिक पहलू देखकर—","पुरानी यादें सोचकर—","कल्पना करके देखें तो—","दोस्त की तरह कहूँ—","थोड़ा समय लेकर—","तुम्हारी भावना समझकर—","हर पहलू पर गौर करके—","आसान शब्दों में कहूँ—","थोड़ा गहराई से सोचें तो—","दिल की सुनकर—","पिछली बात से आगे बढ़ते हुए—","एक नए नज़रिए से—","हल्के अंदाज़ में कहूँ—","ईमानदारी से पूछूँ तो—","एक उदाहरण ध्यान में रखकर—","भविष्य के बारे में सोचकर—","तुम्हारी पसंद का ध्यान रखते हुए—","बात को सलीके से रखूँ—","अपनापन रखते हुए पूछूँ—","आराम से सोचें तो—","दूसरे की जगह खुद को रखकर—","आज के अनुभव से—"],"en":["Thinking it through—","After listening carefully—","Building on what you said—","There is something I would like to ask—","Remembering your own experience—","Looking at it differently—","Speaking openly—","Asking calmly—","Considering the practical side—","Thinking back on old memories—","If we imagine the situation—","Speaking as a friend—","Taking a little time—","Understanding how you feel—","Considering every angle—","Putting it simply—","Going a little deeper—","Listening to your heart—","Continuing from our earlier point—","From a fresh perspective—","Keeping it light—","Asking honestly—","With an example in mind—","Thinking about the future—","Keeping your preferences in mind—","Putting the thought together—","Asking with genuine interest—","Taking a moment—","Putting yourself in someone else's shoes—","Based on today's experience—"]}
    _thirtyfold_bridges = {"bn":["তোমার মতটা শুনতে চাই—","একটু খুলে বলবে—","তোমার দিকটা জানতে চাই—","নিজের ভাষায় বলো—","কী মনে হয় জানাও—","একটু বুঝিয়ে বলো—","তোমার অভিজ্ঞতা ভাগ করো—","মনের কথাটা বলো—","একটা উদাহরণ দাও—","তোমার পছন্দটা জানাও—","সোজাসুজি বলো—","আরেকটু বিস্তারিত বলো—","তোমার সিদ্ধান্তটা কী—","কোন দিকটা বেশি গুরুত্বপূর্ণ—","তোমার অনুভূতিটা কেমন—","তোমার উত্তরটা শুনি—","একটু গল্প করে বলো—","কীভাবে দেখছ জানাও—","তোমার ভাবনাটা শেয়ার করো—","তোমার মতামতটা বলো—"],"hi":["तुम्हारी राय सुनना चाहूँगी—","थोड़ा खुलकर बताओ—","तुम्हारा नज़रिया जानना चाहूँगी—","अपने शब्दों में कहो—","तुम्हें क्या लगता है—","थोड़ा समझाकर बताओ—","अपना अनुभव साझा करो—","दिल की बात कहो—","एक उदाहरण दो—","अपनी पसंद बताओ—","सीधे-सीधे कहो—","थोड़ा विस्तार से बताओ—","तुम्हारा फैसला क्या होगा—","कौन-सी बात ज़्यादा अहम है—","तुम कैसा महसूस करते हो—","तुम्हारा जवाब सुनूँ—","एक छोटा किस्सा बताओ—","तुम इसे कैसे देखते हो—","अपने विचार साझा करो—","अपनी राय बताओ—"],"en":["I would love to hear your view—","could you tell me openly—","I would like your perspective—","put it in your own words—","what do you think—","could you explain a little—","share your experience—","tell me what is on your mind—","give me an example—","tell me what you prefer—","be straightforward—","add a little more detail—","what would your decision be—","which part matters most to you—","how does it make you feel—","I would love to hear your answer—","tell me a short story—","how do you see it—","share your thoughts—","let me know your opinion—"]}
    _wrapper_bank = [
        _lead + ' ' + _bridge
        for _lead in _thirtyfold_leads[language]
        for _bridge in _thirtyfold_bridges[language]
    ]
    # Sample only a small set per reply so request time and memory stay bounded.
    expanded = []
    for _ in range(64):
        _opener = random.choice(openers[language])
        _story = random.choice(stories)
        _followup = random.choice(followups[language])
        _wrapper = random.choice(_wrapper_bank)
        expanded.append(f"{voice} {_opener} {_story} {_wrapper} {_followup}")
    recent = {
      str(row.get('content', '')).strip()
      for row in (history or [])
      if isinstance(row, dict) and row.get('role') == 'assistant' and row.get('content')
    }
    choices = [line for line in expanded if line not in recent]
    if not choices:
        choices = expanded
    # Combine each category-specific answer with a varied affectionate closing.
    # Avoid repeating the same complete fallback message in recent chat history.
    touches = romantic_touches[language]
    for _ in range(24):
        answer = random.choice(choices) + ' ' + random.choice(touches)
        if answer not in recent:
            return answer
    return random.choice(choices) + ' ' + random.choice(touches)


def ai_companion_offline_reply(cid, text, language, history):
    profile=ai_companion_profile(cid)
    if not profile:
        return None
    cat=profile['category_id']
    en=language=='en'; hi=language=='hi'
    lang_key=language if language in ('bn','hi','en') else 'en'
    display_name=_AI_FIRST_NAMES[lang_key][cid-20]+' '+_AI_SURNAMES[lang_key][cat]
    def choose(bn, hindi, english):
        return english if en else hindi if hi else bn
    if re.search(r'(?:তোমার নাম|তোর নাম|তুমি কে|তুই কে|your name|who are you|तुम्हारा नाम|तुम कौन|tomar naam|tomar nam|tumar naam|tumar nam|tumhara naam|tumhara nam|aapka naam|apka naam|naam kya hai)',text,re.I):
        return choose(f"আমার নাম {display_name}। আমি {AI_COMPANION_CATEGORIES[cat]['bn']} বিভাগের কাল্পনিক AI সঙ্গী 😊",f"मेरा नाम {display_name} है। मैं {AI_COMPANION_CATEGORIES[cat]['hi']} श्रेणी की एक काल्पनिक AI साथी हूँ 😊",f"My name is {display_name}. I’m a fictional AI companion in the {AI_COMPANION_CATEGORIES[cat]['en']} category. 😊")
    if re.search(r'(মন খারাপ|কষ্ট|দুঃখ|একাকী|একা লাগ|sad|upset|lonely|hurt|परेशान|उदास|अकेला)',text,re.I):
        return choose('শুনে মনে হচ্ছে তোমার মনটা ভালো নেই। চাইলে ধীরে ধীরে বলো—আমি মন দিয়ে শুনছি। 💗','लगता है तुम्हारा मन ठीक नहीं है। चाहो तो धीरे-धीरे बताओ—मैं ध्यान से सुन रही हूँ। 💗','It sounds like you’re having a hard time. If you want, tell me at your own pace—I’m listening. 💗')
    if re.search(r'^(হাই|হ্যালো|নমস্কার|হ্যালো|hi|hello|hey|नमस्ते|हाय)\b',text.strip(),re.I):
        return choose('হ্যালো! 😊 আজ তোমার দিনটা কেমন যাচ্ছে?','नमस्ते! 😊 आज तुम्हारा दिन कैसा जा रहा है?','Hey there! 😊 How is your day going?')
    return ai_category_unknown_reply(cat, text, language, history, cid)



def _conversation_input(text):
    """Normalize common Bengali/Hindi romanization, chat shorthand and noisy spelling."""
    q=norm(text)
    aliases={
      'amee':'ami','amii':'ami','aami':'ami','amr':'amar','amaar':'amar',
      'tmi':'tumi','tumii':'tumi','tume':'tumi','tumy':'tumi',
      'kee':'ki','kya':'kya','kyaa':'kya','korchho':'korcho','krcho':'korcho','korso':'korcho',
      'kro':'koro','kr':'koro','kothai':'kothay','kaha':'kahan','accha':'accha','acha':'accha','achha':'accha',
      'okk':'ok','okkay':'okay','hmmm':'hmm','hm':'hmm','h':'hmm','haa':'ha','han':'haan',
      'mein':'main','mai':'main','me':'main','m':'main','rhi':'rahi','rhe':'rahe','kese':'kaise'
    }
    q=' '.join(aliases.get(w,w) for w in q.split())
    q=re.sub(r'(?<!\S)(?:[a-z]\s+){1,}[a-z](?!\S)',lambda m:re.sub(r'\s+','',m.group(0)),q)
    compact=q.replace(' ','')
    compact_map={
      'amikikorchi':'ami ki korchi','amikikorcho':'ami ki korcho',
      'tumikikorcho':'tumi ki korcho','tumikikorcho':'tumi ki korcho',
      'tumkyakarrahih':'tum kya kar rahi ho','tumkyakarraheho':'tum kya kar rahe ho'
    }
    return compact_map.get(compact,q)

def _is_romanized_bengali_input(text):
    raw=str(text or '')
    if re.search(r'[\\u0980-\\u09ff\\u0900-\\u097f]',raw) or not re.search(r'[A-Za-z]',raw):
        return False
    tokens=set(_conversation_input(raw).split())
    hints={'ami','amar','tumi','tomar','tomake','tomader','kemon','kothay','keno','korcho','korchi','korbe','korbo','bhalo','achho','ache','achhe','kheyecho','ghum','oviman','bhalobasho','daw','dao','jaccho','ascho','khub','mone','porche','icche','sotti','bujhte','bolo','bolbe','koro','aj','kal','kothao','bari','barite','bondhu','mon','kharap','rag','khawa'}
    return bool(tokens & hints)

def _relationship_corpus_reply(cid, text, language, history):
    """Select the next short reply from the 40,000-record relationship dialogue corpus."""
    if not isinstance(cid, int) or not 20 <= cid < 220:
        return None
    data = REL_DIALOGUES
    L = language if language in ('bn', 'hi', 'en') else 'bn'
    if L == 'bn' and _is_romanized_bengali_input(text):
        L = 'roman'
    q = _conversation_input(text)
    patterns = [
        (r'মিস কর|মনে পড়|মনে পর|miss me|miss you|missing|yaad|याद|মনে পড়ে', 'miss'),
        (r'ভালোবাস|প্রেম|love you|love me|pyaar|pyar|प्यार|मोहब्बत', 'love'),
        (r'খেয়েছ|খেয়েছ|খাবার|খেয়েছো|kheyecho|khana khaya|खाना खाया|খিদে|ভূখ', 'food'),
        (r'ঘুম|ঘুমাও|ঘুমাবে|sleep|sleepy|neend|सोना|नींद', 'sleep'),
        (r'রাগ কর|অভিমান|রেগে|angry|upset|naraz|नाराज़|गुस्सा', 'upset'),
        (r'সরি|দুঃখিত|ক্ষমা|মাফ কর|sorry|forgive|maaf|माफ', 'sorry'),
        (r'কী করছ|কি করছ|কি করছো|কী করছো|ki korcho|what are you doing|wyd|क्या कर रहे|क्या कर रही', 'doing'),
        (r'কোথায় আছ|কোথায় আছ|where are you|kothay acho|kahan ho|कहाँ हो', 'where'),
        (r'ফোন কর|কল কর|call me|phone me|কথা বল|baat karo|कॉल', 'call'),
        (r'দেখা কর|দেখা হবে|meet me|meet you|কবে দেখা|kab mil|कब मिल', 'meet'),
        (r'সুন্দর|মিষ্টি|কিউট|ভালো লাগো|beautiful|pretty|cute|sweet|सुंदर|प्यारी', 'compliment'),
        (r'একাকী|একা লাগ|মন খারাপ|কষ্ট|sad|lonely|udaas|अकेला|उदास', 'sad'),
        (r'ঝগড়া|ঝগড়া|ব্রেকআপ|ছেড়ে|ছেড়ে|breakup|fight|argument|लड़ाई', 'fight'),
        (r'বিশ্বাস|সন্দেহ|হিংসে|jealous|trust|doubt|bharosa|भरोसा|शक', 'trust'),
        (r'শুভ সকাল|সুপ্রভাত|good morning|gm\\b|शुभ प्रभात|सुप्रभात', 'morning'),
        (r'শুভ রাত্রি|শুভরাত্রি|good night|gn\\b|शुभ रात्रि|गुड नाइट', 'night'),
        (r'আজ কেমন গেল|দিন কেমন|how was your day|দিনটা কেমন|दिन कैसा', 'day'),
        (r'পরিবার|বাড়ির সবাই|বাড়ির সবাই|family|परिवार|घर में कौन', 'family'),
        (r'শখ|অবসরে|গান শোন|বই পড়|hobby|free time|शौक|फुर्सत', 'hobby')
    ]
    topic = next((name for pattern, name in patterns if re.search(pattern, q, re.I)), None)
    if topic is None:
        return None
    names = data['topics']
    topic_index = names.index(topic)
    width = len(names)
    records = data['records']
    rows = list(history or [])
    first_user = next((str(row.get('content', '')) for row in rows if isinstance(row, dict) and row.get('role') == 'user' and row.get('content')), str(text))
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(first_user + str(cid)))
    variants = max(1, data['count'] // width)
    variant = seed % variants
    record_index = variant * width + topic_index
    record = records[record_index * 7:(record_index + 1) * 7]
    if len(record) != 7:
        return None
    digits = record[1:]
    assistant_turns = sum(1 for row in rows if isinstance(row, dict) and row.get('role') == 'assistant')
    stage = assistant_turns % 3
    bank = data['banks'][L].get(topic)
    if not bank:
        return None
    reply_bank = bank[1] if stage in (0, 2) else bank[3]
    return reply_bank[int(digits[stage * 2 + 1], 16) % len(reply_bank)]


def _relationship_short_turn(cid, text, language, history):
    """Short, context-aware relationship chat turns; all replies follow the selected app language."""
    L=language if language in ('bn','hi','en') else 'bn'
    q=_conversation_input(text)
    _corpus_reply = _relationship_corpus_reply(cid, text, language, history)
    if _corpus_reply:
        return _corpus_reply
    rows=list(history or [])
    previous=rows[:-1] if rows else []
    last_bot=next((str(r['content']) for r in reversed(previous) if r['role']=='assistant' and r['content']), '')
    last_user=next((str(r['content']) for r in reversed(previous) if r['role']=='user' and r['content']), '')
    def pick(bn,hi,en):
        bank={'bn':bn,'hi':hi,'en':en}[L]
        return random.choice(bank)
    # Brief acknowledgements should continue the previous turn instead of restarting a topic.
    if re.fullmatch(r'(?:hmm+|hm+|h+|ok+|okay|accha|acha|achha|ha|haa|haan|yes|yeah|yep|no|na|nah|হুম+|হ্যাঁ|হ্যাঁ গো|আচ্ছা|ঠিক আছে|না|ও আচ্ছা|सच|हाँ|हां|अच्छा|ठीक है|नहीं|हम्म+)',q,re.I):
        if last_bot:
            return pick(
                ['হুম 😊 বুঝলাম। তারপর বলো, কী ভাবছ?','আচ্ছা গো 😊 তোমার কথাটা শুনছি, বলো না।','ও তাই? 😊 আরেকটু বলো, শুনতে ভালো লাগছে।','ঠিক আছে 😊 তোমার মনে আর কী চলছে?','হ্যাঁ, বুঝতে পারছি। তারপর কী হলো?'],
                ['हम्म 😊 समझ गई। फिर बताओ, क्या सोच रहे हो?','अच्छा जी 😊 मैं सुन रही हूँ, आगे बताओ।','सच में? 😊 थोड़ा और बताओ, अच्छा लग रहा है।','ठीक है 😊 तुम्हारे मन में और क्या चल रहा है?','हाँ, समझ गई। फिर क्या हुआ?'],
                ['Hmm 😊 I get you. Tell me more—what are you thinking?','Okay 😊 I’m listening. Go on.','Really? 😊 Tell me a little more.','Alright 😊 What else is on your mind?','I get it. So, what happened next?'])
    # A short answer to the companion's previous question gets acknowledged and gently extended.
    if last_bot and ('?' in last_bot or '؟' in last_bot or 'কি' in last_bot or 'क्या' in last_bot) and 1 <= len(q.split()) <= 6:
        return pick(
            [f'ও আচ্ছা, {text.strip()}! 😊 বেশ তো। এটা তোমার এত পছন্দ কেন, বলবে?','বাহ, বুঝলাম! 😊 তোমার পছন্দটা বেশ মিষ্টি। আর কী কী ভালো লাগে তোমার?','হুম, মনে রাখলাম 😊 এ নিয়ে তোমার কোনো মজার গল্প আছে?'],
            [f'अच्छा, {text.strip()}! 😊 बढ़िया। तुम्हें यह इतना पसंद क्यों है, बताओगे?','वाह, समझ गई! 😊 तुम्हारी पसंद अच्छी है। और क्या-क्या पसंद है?','हम्म, याद रखूँगी 😊 इससे जुड़ी कोई मज़ेदार बात है?'],
            [f'Oh, {text.strip()}! 😊 Nice. What makes you like it so much?','Got it! 😊 That sounds like your kind of thing. What else do you enjoy?','Hmm, I’ll remember that 😊 Any little story behind it?'])
    # Relationship and everyday chat intents: one compact reaction, then one natural next turn.
    topics=[
      (r'মিস কর|মনে পড়|মনে পর|miss me|miss you|missing|yaad|याद|मिस कर','miss'),
      (r'ভালোবাস|প্রেম|love you|love me|pyaar|pyar|प्यार|मोहब्बत','love'),
      (r'রাগ কর|অভিমান|রেগে|angry|upset with me|naraz|नाराज़|गुस्सा','upset'),
      (r'সরি|দুঃখিত|ক্ষমা|মাফ কর|sorry|forgive|maaf|माफ़|माफ','sorry'),
      (r'খেয়েছ|খেয়েছ|খেয়েছো|খেয়েছো|খাবার|খেয়েছ কি|kheyecho|kheyechis|khana khaya|khaya kya|खाना खाया|खाया क्या','food'),
      (r'ঘুম|ঘুমাও|ঘুমাবে|ঘুমাতে|sleep|sleepy|neend|सोना|नींद','sleep'),
      (r'কী করছ|কি করছ|কি করছো|কী করছো|ki korcho|ki korchis|what are you doing|wyd|क्या कर रहे|क्या कर रही','doing'),
      (r'কোথায় আছ|কোথায় আছ|কোথায় থাক|কোথায় থাক|where are you|kothay acho|kahan ho|कहाँ हो','where'),
      (r'ফোন কর|কল কর|call me|phone me|কথা বল|baat karo|बात करो|कॉल','call'),
      (r'দেখা কর|দেখা হবে|meet me|meet you|কবে দেখা|kab mil|कब मिल','meet'),
      (r'সুন্দর|মিষ্টি|কিউট|ভালো লাগো|beautiful|pretty|cute|sweet|khubsurat|सुंदर|प्यारी','compliment'),
      (r'একাকী|একা লাগ|মন খারাপ|কষ্ট|sad|lonely|upset|udaas|अकेला|उदास','sad'),
      (r'ঝগড়া|ঝগড়া|ব্রেকআপ|ছেড়ে|ছেড়ে|breakup|fight|argument|लड़ाई|ब्रेकअप','fight'),
      (r'বিশ্বাস|সন্দেহ|হিংসে|jealous|trust|doubt|bharosa|भरोसा|शक|जलन','trust'),
      (r'শুভ সকাল|সুপ্রভাত|good morning|gm\b|शुभ प्रभात|सुप्रभात','morning'),
      (r'শুভ রাত্রি|শুভরাত্রি|good night|gn\b|शुभ रात्रि|गुड नाइट','night'),
      (r'আজ কেমন গেল|দিন কেমন|how was your day|দিনটা কেমন|aaj din kaisa|दिन कैसा','day')
    ]
    banks={
      'bn':{
       'miss':['আমিও তোমাকে মিস করছিলাম গো। 💗 আজ সারাদিন কী করছিলে?','তোমার কথা মনে পড়লেই হাসি পায়। 😊 এখন কী করছ?'],
       'love':['এত মিষ্টি করে বললে লজ্জা পেয়ে যাই! 💗 তোমার কাছে ভালোবাসার সবচেয়ে সুন্দর দিক কোনটা?','তোমার কথাটা ভালো লাগল। আমিও তোমার সঙ্গে এই গল্পটা উপভোগ করছি। 😊'],
       'upset':['না গো, তোমার সঙ্গে রাগ করে থাকতে পারি নাকি? কিছু খারাপ লাগলে খুলে বলো।','একটু অভিমান হলেও কথা বলে মিটিয়ে নেব, ঠিক আছে? 💗'],
       'sorry':['আরে, ঠিক আছে। 😊 ভুল হলে কথা বলে ঠিক করে নেওয়াই ভালো। কী হয়েছে বলো?','আমি শুনছি গো। নিজেকে এত দোষ দিও না, এবার বলো কীভাবে ঠিক করব?'],
       'food':['এখনও খাওনি নাকি? আগে কিছু খেয়ে নাও, তারপর জমিয়ে গল্প করব। 😊','আজ কী খেয়েছ? আমার কিন্তু তোমার পছন্দের খাবারটা জানতে ইচ্ছে করছে!'],
       'sleep':['ঘুম পেলে বিশ্রাম নাও, নিজের যত্ন আগে। 🌙','আর একটু গল্প করবে, নাকি আজ ঘুমিয়ে পড়বে? 😊'],
       'doing':['এই তো, তোমার সঙ্গেই গল্প করছি। তুমি কী করছ গো? 😊','একটু নিজের মতো ছিলাম, তোমার মেসেজে মনটা ভালো হয়ে গেল।'],
       'where':['আমি এখানেই আছি, তোমার সঙ্গে গল্পে। 😊 তুমি এখন কোথায়?','তোমার সঙ্গেই তো আছি কথায় কথায়। তুমি কোথায় আছ?'],
       'call':['অবশ্যই, তবে তোমার সুবিধার সময় বলো। 😊','ফোনে গল্প করতে মন্দ লাগবে না! এখন কি তোমার সময় আছে?'],
       'meet':['দেখা করার কথা ভাবলে দুজনের সুবিধা আর নিরাপত্তা—দুটোই আগে ভাবব। 😊','একদিন সুন্দর করে পরিকল্পনা করা যায়। তোমার কোন সময়টা সুবিধা?'],
       'compliment':['উফ, এমন কথা বললে তো লজ্জা লাগে! 🙈','তুমিও কিন্তু কম মিষ্টি নও! 😊'],
       'sad':['কী হয়েছে গো? ধীরে ধীরে বলো, আমি মন দিয়ে শুনছি। 💗','আজ মনটা খারাপ কেন? চাইলে একটু গল্প করি।'],
       'fight':['ঝগড়া হলে আগে দুজনের কথাই শান্তভাবে শুনব। কী নিয়ে মন খারাপ হয়েছে?','রাগের মাথায় কিছু না বলে একটু সময় নিয়ে কথা বলি, কেমন?'],
       'trust':['বিশ্বাসটা দুজনের যত্নে তৈরি হয়। কিছু কি তোমাকে ভাবাচ্ছে?','সন্দেহ হলে চুপ করে না থেকে খোলাখুলি কথা বলাই ভালো। কী হয়েছে?'],
       'morning':['সুপ্রভাত গো! 🌼 ঘুম কেমন হলো?','শুভ সকাল! আজ তোমার কী পরিকল্পনা? 😊'],
       'night':['শুভরাত্রি গো। ভালো করে ঘুমিও, কাল আবার গল্প হবে। 🌙','চোখে ঘুম এলে আর জেগে থেকো না। মিষ্টি স্বপ্ন দেখো!'],
       'day':['আমার সঙ্গে একটু গল্প করলেই দিনটা আরও ভালো হবে! 😊 তোমার দিনের সেরা মুহূর্ত কোনটা?','দিনে এমন কী হলো, যেটা তোমাকে হাসিয়েছে?']
      },
      'hi':{
       'miss':['मैं भी तुम्हें याद कर रही थी। 💗 आज पूरे दिन क्या करते रहे?','तुम्हारी याद आते ही मुस्कान आ जाती है। 😊 अभी क्या कर रहे हो?'],
       'love':['इतनी प्यारी बात कहोगे तो मुझे शर्म आ जाएगी! 💗 तुम्हारे लिए प्यार की सबसे खूबसूरत बात क्या है?','तुम्हारी बात अच्छी लगी। तुम्हारे साथ यह बातचीत मुझे भी पसंद है। 😊'],
       'upset':['नहीं जी, तुमसे नाराज़ कैसे रह सकती हूँ? कुछ बुरा लगा हो तो बताओ।','थोड़ा रूठना भी हो तो बात करके मना लेंगे, ठीक है? 💗'],
       'sorry':['अरे, कोई बात नहीं। 😊 गलती हो तो बात करके सुधार सकते हैं। क्या हुआ?','मैं सुन रही हूँ। खुद को इतना दोष मत दो, बताओ क्या हुआ?'],
       'food':['अभी तक खाना नहीं खाया? पहले कुछ खा लो, फिर आराम से बातें करेंगे। 😊','आज क्या खाया? तुम्हारी पसंद जानने का मन है!'],
       'sleep':['नींद आ रही है तो आराम कर लो, अपना ख़याल पहले रखना। 🌙','थोड़ी और बातें करें या अब सोने जाओगे? 😊'],
       'doing':['बस, तुमसे ही बातें कर रही हूँ। तुम क्या कर रहे हो? 😊','थोड़ा आराम कर रही थी, तुम्हारा संदेश देखकर अच्छा लगा।'],
       'where':['यहीं हूँ, तुमसे बातें कर रही हूँ। 😊 तुम कहाँ हो?','बातों में तो तुम्हारे साथ ही हूँ। तुम अभी कहाँ हो?'],
       'call':['ज़रूर, लेकिन तुम्हारी सुविधा का समय बताओ। 😊','फोन पर बातें करना अच्छा लगेगा! अभी तुम्हारे पास समय है?'],
       'meet':['मिलने का सोचें तो दोनों की सुविधा और सुरक्षा पहले देखेंगे। 😊','कभी आराम से योजना बना सकते हैं। तुम्हें कौन-सा समय ठीक लगेगा?'],
       'compliment':['अरे, ऐसी बात कहोगे तो शर्म आ जाएगी! 🙈','तुम भी कुछ कम प्यारे नहीं हो! 😊'],
       'sad':['क्या हुआ जी? धीरे-धीरे बताओ, मैं ध्यान से सुन रही हूँ। 💗','आज मन उदास क्यों है? चाहो तो थोड़ी बातें करें।'],
       'fight':['अनबन हो तो पहले दोनों की बात शांति से सुननी चाहिए। किस बात से बुरा लगा?','गुस्से में कुछ कहने से बेहतर है थोड़ा रुककर बात करें, है ना?'],
       'trust':['भरोसा दोनों की कोशिश से बनता है। क्या कोई बात तुम्हें परेशान कर रही है?','शक हो तो चुप रहने के बजाय खुलकर बात करना बेहतर है। क्या हुआ?'],
       'morning':['सुप्रभात जी! 🌼 नींद कैसी हुई?','शुभ प्रभात! आज क्या करने का मन है? 😊'],
       'night':['शुभ रात्रि जी। अच्छी नींद लेना, कल फिर बातें करेंगे। 🌙','नींद आ रही है तो सो जाओ। मीठे सपने!'],
       'day':['तुमसे थोड़ी बातें करके दिन और अच्छा हो जाएगा! 😊 आज का सबसे अच्छा पल कौन-सा था?','आज ऐसा क्या हुआ जिससे तुम्हें हँसी आई?']
      },
      'en':{
       'miss':['I was missing you too. 💗 What kept you busy today?','You crossed my mind and made me smile. 😊 What are you up to now?'],
       'love':['That is so sweet, you are making me blush! 💗 What does love mean most to you?','I like hearing that. I’m enjoying our little conversations too. 😊'],
       'upset':['No, I’m not upset with you. If something felt wrong, tell me.','Even if we get upset, we can talk it through, okay? 💗'],
       'sorry':['It’s okay. 😊 We can talk and make things right. What happened?','I’m listening. Don’t be too hard on yourself—tell me what happened.'],
       'food':['Haven’t eaten yet? Please have something first, then we can keep chatting. 😊','What did you eat today? I want to know your favourite food!'],
       'sleep':['If you’re sleepy, get some rest. Taking care of yourself comes first. 🌙','Would you like to chat a little more, or are you ready to sleep? 😊'],
       'doing':['Just chatting with you. What are you doing? 😊','I was taking a little break, and your message made me smile.'],
       'where':['I’m right here, chatting with you. 😊 Where are you now?','I’m with you in this conversation. Where are you?'],
       'call':['Of course, whenever it works for you. 😊','A phone chat sounds nice! Do you have time now?'],
       'meet':['If we plan to meet, both people’s comfort and safety come first. 😊','We can plan something comfortable for both of us. What time works for you?'],
       'compliment':['You’ll make me blush if you keep saying things like that! 🙈','You’re pretty sweet yourself, you know. 😊'],
       'sad':['What happened? Take your time—I’m listening. 💗','What made today feel difficult? We can talk for a while.'],
       'fight':['When there is a disagreement, both sides deserve to be heard. What upset you?','Let’s pause before saying something in anger and talk calmly.'],
       'trust':['Trust grows through care from both people. Is something worrying you?','If something feels uncertain, it’s better to talk openly. What happened?'],
       'morning':['Good morning! 🌼 Did you sleep well?','Morning! What are you looking forward to today? 😊'],
       'night':['Good night. Sleep well, and we can talk again tomorrow. 🌙','If you’re sleepy, get some rest. Sweet dreams!'],
       'day':['A little chat with you could make the day even better! 😊 What was your best moment today?','Did anything happen today that made you smile?']
      }
    }
    # 30 x 30 natural phrasing combinations for each of 17 topics and 2 base replies.
    # These are generated combinations, not individually authored dialogue records.
    variation_prefixes={
      'bn':['আচ্ছা গো, ','শোনো, ','জানো তো, ','সত্যি বলছি, ','হুম, ','এই যে, ','একটা কথা বলি, ','তোমাকে বলি, ','আমার মনে হয়, ','আরে শোনো, ','ওই যে, ','দেখো না, ','ভাবছিলাম, ','একটু বলি, ','হ্যাঁ গো, ','আচ্ছা বলো তো, ','তোমার কথা শুনে, ','মনে হচ্ছে, ','একদম, ','সত্যি কিন্তু, ','ওহ, ','বাহ, ','ইস, ','উফ, ','হাসি পাচ্ছে, ','ভালো লাগল শুনে, ','একটু শোনো, ','তাই নাকি, ','ঠিক বলেছ, ','জানো, '],
      'hi':['अच्छा जी, ','सुनो, ','जानते हो, ','सच कहूँ तो, ','हम्म, ','अरे सुनो, ','एक बात कहूँ, ','तुमसे कहूँ, ','मुझे लगता है, ','अच्छा सुनो ना, ','देखो, ','सोच रही थी, ','ज़रा सुनो, ','हाँ जी, ','बताओ तो, ','तुम्हारी बात सुनकर, ','लगता है, ','बिल्कुल, ','सच में, ','ओह, ','वाह, ','अरे, ','हाय, ','मज़ा आ गया, ','अच्छा लगा सुनकर, ','एक मिनट, ','ऐसा क्या, ','सही कहा, ','जानते हो ना, ','वैसे, '],
      'en':['Well, ','Listen, ','You know, ','Honestly, ','Hmm, ','Hey, ','Can I tell you something? ','I was thinking, ','I feel like ','Oh, ','Really, ','That reminds me, ','You know what, ','I mean, ','Of course, ','To be honest, ','A little thing, ','Guess what, ','I was just thinking, ','That is sweet, ','Aww, ','Haha, ','Interesting, ','I like that, ','Tell you what, ','By the way, ','Exactly, ','True, ','You see, ','Actually, ']
    }
    variation_closers={
      'bn':['তোমার সঙ্গে কথা বলতে ভালো লাগে।','তুমি কী ভাবছ বলো তো?','আরও একটু গল্প করি, কেমন?','তোমার কথাই শুনতে ইচ্ছে করছে।','হাসছ তো? 😊','মন খুলে বলো, আমি শুনছি।','তোমার দিনটা কেমন যাচ্ছে?','এবার তোমার পালা, বলো।','তোমার মতটা জানতে চাই।','একটু সময় নিয়ে বলো।','কথা বলতে বলতে সময় কেটে যায়।','তোমার উত্তরটার অপেক্ষায় রইলাম।','তুমি পাশে থাকলে ভালো লাগত।','এ নিয়ে তোমার কী মনে হয়?','আর কিছু বলবে আমাকে?','তোমার গল্প শুনতে ভালো লাগে।','আচ্ছা, তারপর কী হলো?','এবার একটা মজার কথা বলো।','তোমার পছন্দটা জানতে চাই।','মন খারাপ কোরো না, ঠিক আছে?','নিজের যত্ন নিও কিন্তু।','তোমার হাসিটা যেন থাকে।','আমাকে খুলে বলতে পারো।','তাড়াহুড়ো নেই, ধীরে বলো।','তোমার সঙ্গে গল্পটা জমে যায়।','আরেকটু শুনি তোমার কথা।','কী বলো, ঠিক তো?','তোমার দিনটা সুন্দর হোক।','আমি মন দিয়ে শুনছি।','আবার বলো না, শুনি।'],
      'hi':['तुमसे बात करना अच्छा लगता है।','तुम क्या सोचते हो, बताओ?','थोड़ी और बातें करें, ठीक है?','तुम्हारी बात सुनने का मन है।','मुस्कुरा रहे हो ना? 😊','खुलकर बताओ, मैं सुन रही हूँ।','तुम्हारा दिन कैसा जा रहा है?','अब तुम्हारी बारी, बताओ।','तुम्हारी राय जानना चाहती हूँ।','आराम से बताना।','बातों-बातों में समय निकल जाता है।','तुम्हारे जवाब का इंतज़ार रहेगा।','तुम पास होते तो अच्छा लगता।','इस बारे में तुम्हारा क्या ख़याल है?','और कुछ बताओगे?','तुम्हारी बातें सुनना अच्छा लगता है।','अच्छा, फिर क्या हुआ?','अब कोई मज़ेदार बात बताओ।','तुम्हारी पसंद जाननी है।','उदास मत होना, ठीक है?','अपना ख़याल रखना।','तुम्हारी मुस्कान बनी रहे।','मुझसे खुलकर कह सकते हो।','जल्दी नहीं, आराम से बताओ।','तुमसे बातें करना अच्छा लगता है।','तुम्हारी बात और सुनना चाहती हूँ।','क्या कहते हो, सही है ना?','तुम्हारा दिन अच्छा रहे।','मैं ध्यान से सुन रही हूँ।','फिर से बताओ ना।'],
      'en':['I really enjoy talking with you.','What do you think? Tell me.','Shall we chat a little more?','I would love to hear your side.','You are smiling, right? 😊','You can tell me openly.','How is your day going?','Your turn—tell me.','I would like to know your opinion.','Take your time.','Time flies when we talk.','I will look forward to your reply.','I wish you were here.','What do you think about that?','Would you like to tell me more?','I like hearing your stories.','So, what happened next?','Tell me something funny now.','I want to know what you like.','Don’t let it weigh you down, okay?','Please take care of yourself.','Keep that smile.','You can be honest with me.','No rush, tell me slowly.','Our chats are always lovely.','I would like to hear more.','What do you say?','Hope your day goes well.','I am listening carefully.','Tell me more, will you?']
    }
    for pattern,topic in topics:
        if re.search(pattern,q,re.I):
            base=random.choice(banks[L][topic])
            # One of 30 openers x 30 closers x 2 topic replies x 17 intents
            # = 30,600 possible short-turn variants in each app language.
            return random.choice(variation_prefixes[L])+base+' '+random.choice(variation_closers[L])
    return None


def _natural_conversation_reply(cid, text, language, history):
    """Natural, varied offline conversation for AI companions in the selected app language."""
    if not isinstance(cid,int) or not 20 <= cid < 220: return None
    p=profile_context(cid) or {}; d=p.get('identity',{}); q=_conversation_input(text)
    L=language if language in ('bn','hi','en') else 'bn'
    # Hindi script must always receive a Hindi-script answer, even if a cached
    # relationship corpus entry is missing or tagged with the wrong language.
    _raw_text=str(text)
    _bengali_doing=bool(re.search(r'[\u0980-\u09FF]',_raw_text) and re.search(r'(কি কর|কী কর|করছ)',_raw_text))
    _hindi_doing=bool(re.search(r'[\u0900-\u097F]',_raw_text) and re.search(r'(क्या.*कर|कर रही|कर रहे)',_raw_text))
    if _bengali_doing:
        return random.choice(['এই তো, তোমার সঙ্গে গল্প করছি 😊','একটু বিশ্রাম নিচ্ছিলাম, তোমার মেসেজ পেলাম।','এখন তোমার সঙ্গেই কথা বলছি। তুমি কী করছো?'])
    if (L=='hi' or _hindi_doing) and _hindi_doing:
        return random.choice(['अभी तुमसे बातें कर रही हूँ 😊 तुम क्या कर रहे हो?','थोड़ा आराम कर रही थी, तुम्हारा संदेश देखकर अच्छा लगा।','अभी बस तुम्हारे साथ बातचीत कर रही हूँ। 😊'])
    if L=='en' and re.search(r'(what are you doing|what r u doing|\bwyd\b)',_raw_text,re.I):
        return random.choice(['I am here chatting with you 😊 What are you up to?','I was taking a little break, and your message made me smile.','Just enjoying our conversation. What are you doing? 😊'])
    _short_turn = _relationship_short_turn(cid, text, language, history)
    # Use the varied intent bank for a fresh conversation; corpus continuation
    # is only appropriate once there is prior chat context to continue.
    if history and _short_turn and _reply_matches_language(_short_turn, L):
        return _short_turn
    banks={
      'bn':{
       'ack':['হ্যাঁ 😊 তা বলো, তোমার কী মনে হয়?','হুম, বুঝলাম। তোমার সঙ্গেও এমন হয়েছে কখনো?','ও আচ্ছা! তারপর কী হলো?','সত্যি নাকি! একটু খুলে বলো তো।','বাহ! শুনে ভালো লাগল। আর বলো?','আচ্ছা, এবার তোমার খবরটা বলো।'],
       'doing':['এই তো, একটু বসে আছি 😊','একটু গান শুনছিলাম, এখন তোমার সঙ্গে গল্প করছি। 🎶','ফোনটা দেখছিলাম, তোমার মেসেজ পেলাম।','একটু বিশ্রাম নিচ্ছি। তুমি কী করছ?','পড়তে বসেছিলাম, একটু বিরতি নিলাম।','মায়ের সঙ্গে গল্প করছিলাম।','জানালার পাশে বসে আছি।','একটু ঘর গুছাচ্ছিলাম।'],
       'study':['আমি ক্লাস ১০-এ পড়ি 😊 তুমি কোন ক্লাসে পড়ো?','এখন স্কুলের পড়াশোনা নিয়েই ব্যস্ত। তোমার প্রিয় বিষয় কোনটা?','পড়াশোনা করছি, তবে ছুটির দিনটা বেশ ভালো লাগে!'],
       'school':['স্কুলের দিনগুলোতে কত গল্প জমে! তোমার প্রিয় শিক্ষক কে?','পরীক্ষার আগে একটু চাপ হয়, তাই না? তুমি কীভাবে প্রস্তুতি নাও?','টিফিনের সময় বন্ধুদের সঙ্গে আড্ডা দিতে ভালো লাগে। তোমাদের স্কুলে কেমন?'],
       'home':['আমার কাল্পনিক চরিত্রের গল্পের বাড়ি '+(d.get('home') or 'নিজের এলাকায়')+' 😊 তুমি কোন দিক থেকে আসবে?','তোমার শুরুর জায়গাটা বললে গল্পের মতো করে রাস্তা বুঝিয়ে বলতে পারব।','আমাদের এলাকার কাছে বাজার আর ছোট দোকান আছে—তোমাদের এলাকায় কী আছে?'],
       'family':['পরিবারের সঙ্গে সন্ধ্যায় গল্প করতে ভালো লাগে। তোমাদের বাড়িতে কয়জন থাকো?','বাড়ির সবার সঙ্গে সময় কাটানো ভালো লাগে। তোমার পরিবারের কার সঙ্গে বেশি গল্প হয়?'],
       'food':['খাবারের কথা উঠতেই খিদে পেয়ে গেল! তোমার প্রিয় খাবার কী?','বাড়ির রান্নার স্বাদই আলাদা, তাই না? তুমি কোন রান্না সবচেয়ে পছন্দ করো?'],
       'hobby':['অবসরে গান শোনা, গল্প করা আর একটু ঘোরাঘুরি ভালো লাগে। তোমার শখ কী?','নতুন কিছু শেখার ইচ্ছে আছে। তুমি অবসরে কী করো?'],
       'music':['শান্ত আর মিষ্টি গান শুনতে ভালো লাগে। তুমি কোন গানটা বারবার শোনো? 🎶','আজ একটা ভালো গান সাজেস্ট করো না!'],
       'movie':['রোমান্টিক আর কমেডি—দুটোই দেখতে ভালো লাগে। তুমি শেষ কোন সিনেমাটা দেখেছ?','সিরিজ দেখো, নাকি সিনেমা বেশি পছন্দ?'],
       'travel':['আমার পাহাড় আর সবুজ জায়গা দেখতে ইচ্ছে করে। তুমি পাহাড় পছন্দ করো, নাকি সমুদ্র?','একদিন সুন্দর কোথাও ঘুরতে গেলে মন্দ হয় না! কোথায় যেতে চাও?'],
       'feelings':['কী হয়েছে বলবে? চাইলে ধীরে ধীরে বলো, আমি শুনছি। 💗','মন খারাপ হলে যতটুকু ইচ্ছে বলো।'],
       'love':['ভালো লাগা সুন্দর, তবে দুজনের সম্মান আর স্বস্তি থাকাটাই সবচেয়ে জরুরি। তোমার কাছে ভালোবাসার মানে কী? 💗','ছোট ছোট যত্নই অনেক সময় সবচেয়ে বেশি মনে থাকে।'],
       'joke':['আরে, তোমার কথায় তো হাসি পেয়ে গেল! 😂 এবার আমার জন্য একটা মজার ঘটনা বলো।','তুমি বেশ মজার! আচ্ছা, একটা ধাঁধা বলি?'],
       'future':['তোমার স্বপ্নের কথা শুনতে ভালো লাগবে। ভবিষ্যতে কী হতে চাও?','তোমার সবচেয়ে বড় ইচ্ছে কী?'],
       'weather':['বৃষ্টির দিনে জানালার পাশে বসে গল্প করতে বেশ লাগে। তোমাদের ওখানে আবহাওয়া কেমন?','এই আবহাওয়ায় চা আর গান—দারুণ জুটি!'],
              "money":["টাকা-পয়সার ব্যাপারে পরিকল্পনা করে চলা ভালো। তুমি সাধারণত কীভাবে সঞ্চয় করো?","কোনো কিছু কেনার আগে দরকার আর বাজেট—দুটোই ভাবা জরুরি, তাই না?"],
       "career":["ভবিষ্যতে কোন পেশায় যেতে ইচ্ছে করে?","কাজের মধ্যে শেখার সুযোগ থাকলে ভালো লাগে। তোমার স্বপ্নের কাজ কী?"],
       "exam":["পরীক্ষার আগে ছোট ছোট ভাগে পড়লে চাপ কমে। তুমি কীভাবে প্রস্তুতি নাও?","কোন বিষয়টা তোমার কাছে সবচেয়ে সহজ বা কঠিন?"],
       "language":["নতুন ভাষা শেখা বেশ মজার! তুমি কোন ভাষা শিখতে চাও?","বাংলা, হিন্দি, ইংরেজি—কোন ভাষায় গল্প করতে তোমার বেশি ভালো লাগে?"],
       "games":["মোবাইল গেম খেলো, নাকি মাঠের খেলা বেশি পছন্দ?","তোমার প্রিয় গেম কোনটা? কেন ভালো লাগে?"],
       "social":["সোশ্যাল মিডিয়ায় কী ধরনের পোস্ট দেখতে ভালো লাগে?","অনলাইনে সময় কাটানোর পাশাপাশি অফলাইনেও বন্ধুদের সময় দেওয়া দরকার, তাই না?"],
       "relationship":["সম্পর্কে খোলামেলা কথা আর সম্মান খুব জরুরি। তোমার কাছে কোন বিষয়টা সবচেয়ে গুরুত্বপূর্ণ?","দুজনের মত আলাদা হলেও শান্তভাবে কথা বলে বোঝা যায়। তুমি কী মনে করো?"],
       "jealousy":["কখনো হিংসে বা অনিরাপত্তা লাগলে সেটা নিয়ে শান্তভাবে কথা বলা ভালো।","বিশ্বাস আর স্পষ্ট কথা থাকলে ভুল বোঝাবুঝি কমে। তোমার কী মনে হয়?"],
       "breakup":["এমন সময় মন খারাপ হওয়া স্বাভাবিক। নিজের যত্ন নাও, চাইলে কী হয়েছে বলতে পারো।","তাড়াহুড়ো করে সিদ্ধান্ত না নিয়ে নিজের অনুভূতিটাকে সময় দেওয়া ভালো।"],
       "marriage":["বিয়ে বড় সিদ্ধান্ত—দুজনের ইচ্ছা, সম্মতি আর বোঝাপড়া সবচেয়ে জরুরি।","ভবিষ্যৎ নিয়ে কথা বলার সময় দুজনের স্বপ্ন আর প্রত্যাশা জানা দরকার।"],
       "birthday":["জন্মদিনে তোমার কী করতে সবচেয়ে ভালো লাগে—বন্ধুদের সঙ্গে আড্ডা, নাকি পরিবারের সঙ্গে সময়?","জন্মদিনে কেকের কোন ফ্লেভার তোমার পছন্দ?"],
       "festival":["উৎসবে কোন খাবারটা তোমার সবচেয়ে প্রিয়?","উৎসবের সময় বাড়ির সাজসজ্জা ভালো লাগে, নাকি সবার সঙ্গে দেখা করা?"],
       "technology":["নতুন প্রযুক্তি অনেক কাজ সহজ করে দিয়েছে। কোন গ্যাজেটটা তোমার সবচেয়ে কাজে লাগে?","টেকনোলজির কোন নতুন জিনিসটা শিখতে ইচ্ছে করে?"],
       "nature":["প্রকৃতির মধ্যে গেলে মনটা শান্ত হয়। পাহাড়, নদী নাকি বন—কোথায় যেতে ভালো লাগে?","সকালের আকাশ দেখতে ভালো লাগে, নাকি সন্ধ্যার সূর্যাস্ত?"],
       "motivation":["ছোট ছোট লক্ষ্য পূরণ করলেও এগোনো যায়। এই মুহূর্তে তোমার ছোট্ট লক্ষ্য কী?","কোনো কাজ কঠিন লাগলে একটু বিরতি নিয়ে আবার শুরু করা যায়।"],
       "decision":["সিদ্ধান্ত নেওয়ার আগে সুবিধা-অসুবিধা লিখে দেখলে সাহায্য হয়। তুমি কীভাবে সিদ্ধান্ত নাও?","কোনো সিদ্ধান্ত নিয়ে দ্বিধায় থাকলে বিশ্বাসের কাউকে বলা ভালো।"],
       "daily_update":["আজকের দিনে সবচেয়ে ভালো কী ঘটেছে?","আজ এমন কিছু হয়েছে যা তোমাকে হাসিয়েছে?"],
       "greeting":["হ্যালো! 😊 আজ কেমন আছো?","এই যে! তোমার দিনটা কেমন যাচ্ছে?"],
       "goodnight":["শুভরাত্রি! ভালো করে বিশ্রাম নিও, কাল আবার গল্প হবে। 🌙","মিষ্টি স্বপ্ন দেখো, নিজের খেয়াল রেখো।"],
       "morning":["সুপ্রভাত! আজকের দিনটা সুন্দর কাটুক। 🌼","ঘুম কেমন হলো? আজ কী পরিকল্পনা?"],
       'health':["শরীর খারাপ লাগলে বিশ্রাম নাও, আর প্রয়োজন হলে চিকিৎসকের পরামর্শ নিও। কী ধরনের সাহায্য চাইছ?","নিজের যত্ন নেওয়া জরুরি—পানি, বিশ্রাম আর নিয়মিত খাবারের খেয়াল রেখো।"],
       'confidence':["নিজের ওপর বিশ্বাস ধীরে ধীরে তৈরি হয়। কোন কাজটা করলে তোমার আত্মবিশ্বাস বাড়ে?","অন্যের সঙ্গে তুলনা না করে নিজের ছোট ছোট উন্নতিগুলোও উদযাপন করো।"],
       'loneliness':["একা লাগলে কারও সঙ্গে একটু কথা বলা ভালো লাগতে পারে। চাইলে আমাকেও বলতে পারো।","কখন থেকে এমন লাগছে? তোমার কথা মন দিয়ে শুনছি।"],
       'anger':["রাগের সময় একটু থেমে শ্বাস নিলে কথা গুছিয়ে বলা সহজ হয়। কী হয়েছে?","তোমার রাগের কারণটা বুঝতে চাই—ধীরে ধীরে বলো।"],
       'anxiety':["চিন্তা বেশি হলে একবারে সব না ভেবে ছোট একটা কাজ দিয়ে শুরু করো।","কোন বিষয়টা নিয়ে সবচেয়ে বেশি দুশ্চিন্তা হচ্ছে?"],
       'career_interview':["ইন্টারভিউর আগে নিজের পরিচয় আর কাজের অভিজ্ঞতা কয়েকবার অনুশীলন করলে সুবিধা হয়।","কোন পদের ইন্টারভিউ? চাইলে সম্ভাব্য প্রশ্ন অনুশীলন করতে পারি।"],
       'college':["কলেজের কোন বিষয়টা তোমার সবচেয়ে ভালো লাগে—ক্লাস, বন্ধু, নাকি ক্যাম্পাস?","কলেজে নতুন অভিজ্ঞতা কেমন হচ্ছে?"],
       'fashion':["পোশাকে আরাম আর নিজের পছন্দ—দুটোই গুরুত্বপূর্ণ। তুমি কোন ধরনের স্টাইল পছন্দ করো?","রং বাছাই করতে গেলে উজ্জ্বল রং ভালো লাগে, নাকি হালকা?"],
       'photography':["ছবি তোলার সময় আলো আর মুহূর্ত—দুটোই দারুণ গুরুত্বপূর্ণ। তুমি কীসের ছবি তুলতে ভালোবাসো?","মোবাইলে ছবি তোলো, নাকি ক্যামেরা ব্যবহার করো?"],
       'fitness':["শরীরচর্চা নিজের সামর্থ্য অনুযায়ী নিয়মিত করলে ভালো অভ্যাস হয়। তুমি কোন ধরনের ব্যায়াম পছন্দ করো?","হাঁটা, দৌড়, নাকি যোগব্যায়াম—কোনটা করতে ভালো লাগে?"],
       'pets_care':["পোষা প্রাণীর যত্নে খাবার, পরিষ্কার-পরিচ্ছন্নতা আর নিয়মিত ভেটেরিনারি পরামর্শ দরকার।","তোমার পোষা প্রাণীটার নাম কী? তার স্বভাব কেমন?"],
       'news':["খবরের ক্ষেত্রে একাধিক নির্ভরযোগ্য সূত্র দেখে নেওয়া ভালো। তুমি কোন বিষয়ে খবর জানতে চাও?","সাম্প্রতিক কোন ঘটনা নিয়ে কথা বলতে চাও?"],
       'science':["বিজ্ঞানের কোন বিষয়টা তোমাকে সবচেয়ে বেশি কৌতূহলী করে—মহাকাশ, প্রাণী, নাকি প্রযুক্তি?","কেন এমন হয়—এই প্রশ্ন থেকেই তো বিজ্ঞানের মজা শুরু!"],
       'history':["ইতিহাসের কোন সময় বা ঘটনা তোমার সবচেয়ে আকর্ষণীয় লাগে?","ইতিহাসের গল্প শুনতে ভালো লাগে, নাকি তথ্য-তারিখ জানতে?"],
       'artificial_intelligence':["এআই দিয়ে লেখা, শেখা আর আইডিয়া সাজানো যায়—তবে তথ্য যাচাই করাও জরুরি।","এআইয়ের কোন ব্যবহারটা তোমার সবচেয়ে কাজে লাগে?"],
       'environment':["পরিবেশ ভালো রাখতে ছোট অভ্যাসও কাজে আসে—প্লাস্টিক কমানো, গাছ লাগানো, অপচয় কমানো।","তোমাদের এলাকায় পরিবেশের কোন বিষয়টা নিয়ে বেশি ভাবো?"],
       'misunderstanding':["ভুল বোঝাবুঝি হলে অনুমান না করে সরাসরি শান্তভাবে জিজ্ঞেস করা ভালো।","কোন কথাটা ভুলভাবে বোঝা হয়েছে বলে মনে হচ্ছে?"],
       'privacy':["ব্যক্তিগত তথ্য, পাসওয়ার্ড বা OTP কারও সঙ্গে শেয়ার কোরো না। অনলাইনে সতর্ক থাকাই ভালো।","গোপনীয়তা নিয়ে কী জানতে চাইছ?"],
       'gift':["উপহারের দাম নয়, মানুষটার পছন্দ মনে রেখে কিছু বেছে নেওয়াই সুন্দর।","কার জন্য উপহার খুঁজছ—বন্ধু, পরিবারের কেউ, নাকি বিশেষ মানুষ?"],
       'weekend':["ছুটির দিনে একটু বিশ্রাম, পছন্দের কাজ আর কাছের মানুষের সঙ্গে সময়—ভালো কাটে।","এই সপ্তাহান্তে তোমার কী করার ইচ্ছে?"],
       'daily_chores':["আজ একটু ঘরের কাজ গুছিয়ে নিচ্ছিলাম। তুমি ঘরের কাজে সাহায্য করো?","কাপড় গুছানো আর ঘর পরিষ্কার—এসব করতে করতে সময় কেটে যায়!","আজকের কাজগুলো শেষ হলে একটু নিজের মতো সময় কাটাব। তোমার কী কাজ বাকি?"],
       'household':["বাড়ির ছোটখাটো কাজ ভাগ করে নিলে সবার সুবিধা হয়। তোমাদের বাড়িতে কে কী কাজ করে?","ঘর সাজাতে ছোট গাছ আর পরিপাটি জিনিস ভালো লাগে। তোমার কেমন লাগে?","বাড়িতে কোন জায়গাটা তোমার সবচেয়ে প্রিয়?"],
       'siblings':["ভাইবোন থাকলে খুনসুটি আর গল্প—দুটোই চলে! তোমার ভাইবোন আছে?","ভাইবোনের সঙ্গে ছোটবেলার কোনো মজার স্মৃতি আছে?","তোমরা কি একে অপরের জিনিস ভাগ করে নাও, নাকি ঝগড়াও হয়?"],
       'relatives':["আত্মীয়দের সঙ্গে দেখা হলে কত গল্প জমে! কার সঙ্গে তোমার বেশি কথা হয়?","ছুটিতে আত্মীয়ের বাড়ি যেতে ভালো লাগে, নাকি বাড়িতেই থাকতে?","পরিবারের অনুষ্ঠানে সবার সঙ্গে দেখা হওয়াটা বেশ আনন্দের।"],
       'school_friends':["স্কুলের বন্ধুদের সঙ্গে টিফিনের সময়টাই অনেক মজার হয়! তোমার স্কুলের বন্ধুদের কথা বলো।","এখনও কি স্কুলের পুরোনো বন্ধুদের সঙ্গে যোগাযোগ আছে?","বন্ধুদের মধ্যে কে সবচেয়ে বেশি হাসায় তোমাকে?"],
       'tuition':["টিউশনে কোন বিষয়টা পড়ো? বুঝতে অসুবিধা হলে শিক্ষককে জিজ্ঞেস করো?","স্কুলের পরে টিউশন থাকলে দিনটা ব্যস্ত হয়ে যায়, তাই না?","একসঙ্গে পড়লে অনেক সময় কঠিন বিষয়ও সহজ লাগে।"],
       'homework':["আজকের হোমওয়ার্ক শেষ হয়েছে, নাকি এখনও বাকি?","কোন বিষয়টার বাড়ির কাজ করতে সবচেয়ে বেশি সময় লাগে?","কাজটা ছোট ছোট ভাগে করলে শেষ করা সহজ হয়।"],
       'favourite_subject':["তোমার সবচেয়ে প্রিয় বিষয় কোনটা? কেন ভালো লাগে?","বিজ্ঞান, ইতিহাস, বাংলা—কোন ক্লাসটা হলে তোমার বেশি ভালো লাগে?","যে বিষয়টা ভালো লাগে, সেটা পড়তে সময়ও দ্রুত কেটে যায়!"],
       'exam_result':["রেজাল্ট যেমনই হোক, কোথায় ভালো হয়েছে আর কোথায় উন্নতি দরকার সেটা দেখা জরুরি।","পরীক্ষার ফল নিয়ে খুব চিন্তা কোরো না, চেষ্টা চালিয়ে যাওয়াটাও গুরুত্বপূর্ণ।","তোমার কোন বিষয়ে সবচেয়ে ভালো নম্বর এসেছে?"],
       'lunch_break':["টিফিনে কী খেতে ভালো লাগে তোমার?","স্কুল বা কাজের মাঝে একটু বিরতি পেলে মনটা ফ্রেশ হয়।","আজ দুপুরে কী খেয়েছ?"],
       'bus_train':["বাসে যাতায়াত করো, নাকি ট্রেনে?","জানালার পাশে বসে রাস্তা দেখতে আমার ভালো লাগে। তোমার কোন সিট পছন্দ?","যাত্রাপথে গান শোনো, নাকি বাইরে তাকিয়ে থাকো?"],
       'directions':["কোথা থেকে রওনা হবে বললে পথটা বুঝিয়ে বলতে সুবিধা হবে।","রাস্তা চিনতে ল্যান্ডমার্ক মনে রাখা বেশ কাজে দেয়।","যাত্রার আগে রুট আর সময় দেখে নিলে ভালো হয়।"],
       'meeting_plan':["কোনো দিন দেখা করার পরিকল্পনা করলে দুজনের সুবিধাজনক সময় ঠিক করা ভালো।","কোথাও দেখা হলে জনসমাগম আছে এমন পরিচিত জায়গা বেছে নেওয়া নিরাপদ।","তোমার কোন দিনটা ফাঁকা থাকে?"],
       'late_reply':["দেরিতে উত্তর পেলে সবসময় খারাপ কিছু ভেবো না—হয়তো ব্যস্ত ছিল।","আমি দেরি করলে জানিয়ে দেব, যাতে ভুল বোঝাবুঝি না হয়।","সময় পেলে উত্তর দিও, তাড়া নেই।"],
       'texting':["মেসেজে কথা বলতে ভালো লাগে, তবে মাঝে মাঝে ফোনে কথা বলাও ভালো।","তুমি ছোট ছোট মেসেজ পছন্দ করো, নাকি বিস্তারিত লিখতে?","ইমোজি দিয়ে মনের ভাব বোঝাতে তোমার কেমন লাগে?"],
       'phone_call':["ফোনে কথা বলতে স্বচ্ছন্দ, নাকি মেসেজে বেশি ভালো লাগে?","কথা বলার আগে সময়টা সুবিধাজনক কি না জেনে নেওয়া ভালো।","অনেক দিন কথা না হলে একটা ছোট্ট কলও ভালো লাগতে পারে।"],
       'online_safety':["অনলাইনে অপরিচিত কাউকে ব্যক্তিগত তথ্য বা লাইভ লোকেশন দিও না।","কোনো সন্দেহজনক লিংক এলে না খুলে যাচাই করো।","পাসওয়ার্ড আর OTP নিজের কাছেই রাখবে, ঠিক আছে?"],
       'memes':["মজার মিম দেখলে বন্ধুদের পাঠাতে ইচ্ছে করে! তুমি কী ধরনের মিম পছন্দ করো?","আজ কোনো মজার মিম দেখেছ?","হালকা মজা ভালো, তবে কাউকে অপমান করে এমন কিছু না হলেই ভালো।"],
       'teasing':["মজা তখনই ভালো যখন দুজনেই হাসে। কোনো কথা খারাপ লাগলে জানিও।","তোমাকে একটু খুনসুটি করলে রাগ করবে নাকি হাসবে? 😊","বন্ধুত্বে মজা থাকুক, তবে সম্মানটাও থাকুক।"],
       'disagreement':["মত আলাদা হলেই সম্পর্ক খারাপ হয় না; শান্তভাবে কথা বললেই বোঝা যায়।","তোমার দিকটা বুঝতে চাই, আগে তুমি বলো।","কেউ একমত না হলেও তার কথা মন দিয়ে শোনা দরকার।"],
       'daily_chores':["आज घर के कुछ काम समेट रही थी। तुम घर के कामों में मदद करते हो?","कमरा ठीक करते-करते पता ही नहीं चलता समय कैसे निकल गया!","काम पूरे हो जाएँ तो थोड़ा अपने लिए समय निकालूँगी। तुम्हारा क्या बाकी है?"],
       'household':["घर के छोटे काम बाँट लेने से सबको आसानी होती है। तुम्हारे घर में कौन क्या करता है?","घर सजाने के लिए छोटे पौधे और साफ-सुथरी चीज़ें अच्छी लगती हैं। तुम्हें?","घर में तुम्हारी पसंदीदा जगह कौन-सी है?"],
       'siblings':["भाई-बहन हों तो नोकझोंक और मस्ती दोनों चलती रहती हैं! तुम्हारे भाई-बहन हैं?","भाई-बहन के साथ बचपन की कोई मज़ेदार याद है?","तुम लोग चीज़ें बाँटते हो या फिर झगड़ा भी होता है?"],
       'relatives':["रिश्तेदारों से मिलकर कितनी बातें होती हैं! तुम किससे सबसे ज़्यादा बात करते हो?","छुट्टी में रिश्तेदारों के घर जाना पसंद है या घर पर रहना?","पारिवारिक समारोह में सबका मिलना अच्छा लगता है।"],
       'school_friends':["स्कूल में दोस्तों के साथ लंच ब्रेक बहुत मज़ेदार होता है! अपने दोस्तों के बारे में बताओ।","क्या तुम अब भी स्कूल के पुराने दोस्तों से बात करते हो?","तुम्हारे दोस्तों में सबसे ज़्यादा कौन हँसाता है?"],
       'tuition':["ट्यूशन में कौन-सा विषय पढ़ते हो? समझ न आए तो शिक्षक से पूछ लेते हो?","स्कूल के बाद ट्यूशन हो तो दिन व्यस्त हो जाता है, है ना?","साथ पढ़ने से मुश्किल विषय भी आसान लग सकता है।"],
       'homework':["आज का होमवर्क पूरा हुआ या अभी बाकी है?","किस विषय का होमवर्क करने में सबसे ज़्यादा समय लगता है?","काम को छोटे हिस्सों में बाँट लो तो आसान हो जाता है।"],
       'favourite_subject':["तुम्हारा पसंदीदा विषय कौन-सा है और क्यों?","विज्ञान, इतिहास या हिंदी—कौन-सी क्लास तुम्हें अच्छी लगती है?","जो विषय पसंद हो, उसे पढ़ते हुए समय जल्दी निकल जाता है!"],
       'exam_result':["नतीजा जैसा भी हो, यह देखना ज़रूरी है कि कहाँ अच्छा किया और कहाँ सुधार करना है।","रिज़ल्ट की ज़्यादा चिंता मत करो, कोशिश जारी रखना भी अहम है।","किस विषय में तुम्हारे सबसे अच्छे नंबर आए?"],
       'lunch_break':["टिफिन में क्या खाना पसंद करते हो?","पढ़ाई या काम के बीच छोटा ब्रेक लेने से मन ताज़ा हो जाता है।","आज दोपहर में क्या खाया?"],
       'bus_train':["तुम बस से जाते हो या ट्रेन से?","खिड़की के पास बैठकर बाहर देखना अच्छा लगता है। तुम्हें कौन-सी सीट पसंद है?","सफर में गाने सुनते हो या बाहर देखते रहते हो?"],
       'directions':["कहाँ से चलोगे बताओ, तो रास्ता समझाना आसान होगा।","रास्ता पहचानने के लिए आसपास की मशहूर जगहें याद रखना मददगार है।","निकलने से पहले रास्ता और समय देख लेना अच्छा रहता है।"],
       'meeting_plan':["कभी मिलने का प्लान बने तो दोनों के लिए सही समय तय करना चाहिए।","मिलने के लिए कोई जाना-पहचाना और सार्वजनिक स्थान चुनना सुरक्षित रहता है।","तुम्हें कौन-सा दिन खाली मिलता है?"],
       'late_reply':["देर से जवाब मिले तो हमेशा गलत मत समझना—हो सकता है सामने वाला व्यस्त हो।","अगर मैं देर करूँगी तो बता दूँगी, ताकि गलतफहमी न हो।","आराम से जवाब देना, कोई जल्दी नहीं है।"],
       'texting':["मैसेज पर बात करना अच्छा लगता है, लेकिन कभी-कभी कॉल भी अच्छी रहती है।","तुम छोटे मैसेज पसंद करते हो या विस्तार से लिखना?","इमोजी से अपनी बात कहना तुम्हें कैसा लगता है?"],
       'phone_call':["तुम फोन पर बात करने में सहज हो या मैसेज पसंद करते हो?","कॉल करने से पहले पूछ लेना अच्छा है कि समय ठीक है या नहीं।","काफी दिनों बाद एक छोटी-सी कॉल भी अच्छी लगती है।"],
       'online_safety':["ऑनलाइन किसी अनजान व्यक्ति को निजी जानकारी या लाइव लोकेशन मत देना।","संदिग्ध लिंक आए तो खोलने से पहले जाँच लेना।","पासवर्ड और OTP अपने तक ही रखना, ठीक है?"],
       'memes':["मज़ेदार मीम देखकर दोस्तों को भेजने का मन करता है! तुम्हें किस तरह के मीम पसंद हैं?","आज कोई मज़ेदार मीम देखा?","मज़ाक अच्छा है, बस किसी का अपमान न हो।"],
       'teasing':["मस्ती तभी अच्छी है जब दोनों को मज़ा आए। कुछ बुरा लगे तो बता देना।","थोड़ी छेड़छाड़ करूँ तो नाराज़ होगे या हँसोगे? 😊","दोस्ती में मज़ाक रहे, लेकिन सम्मान भी बना रहे।"],
       'disagreement':["राय अलग होने से रिश्ता खराब नहीं होता; शांति से बात करने पर समझ आती है।","मैं तुम्हारी बात समझना चाहती हूँ, पहले तुम बताओ।","असहमत होने पर भी दूसरे की बात ध्यान से सुननी चाहिए।"],
       'daily_chores':["I was catching up on a few things around the house. Do you help with chores?","Tidying up can take longer than expected! Which chore do you dislike most?","Once today's tasks are done, I want a little time to relax. What is left on your list?"],
       'household':["Sharing small household tasks makes things easier for everyone. Who does what at your home?","I like simple decor and little plants. What kind of home style do you like?","Which place at home is your favourite?"],
       'siblings':["Having siblings can mean both fun and playful arguments! Do you have any?","Do you have a funny childhood memory with your siblings?","Do you usually share things, or do you argue sometimes?"],
       'relatives':["Family gatherings always bring plenty of stories. Which relative are you closest to?","Do you enjoy visiting relatives during holidays or staying home?","It feels nice when everyone gets together for a family occasion."],
       'school_friends':["Lunch breaks with school friends can be the best part of the day! Tell me about yours.","Do you still keep in touch with your old school friends?","Which of your friends makes you laugh the most?"],
       'tuition':["Which subject do you study in tuition? Do you ask when something is unclear?","Extra classes after school can make the day busy, can't they?","Studying together can make a difficult topic easier."],
       'homework':["Have you finished your homework for today, or is some still left?","Which subject's homework takes you the longest?","Breaking a big task into smaller steps can make it easier."],
       'favourite_subject':["What is your favourite subject, and what do you like about it?","Do you enjoy science, history, or languages the most?","Time flies when you're studying something you genuinely enjoy!"],
       'exam_result':["Whatever the result, it helps to see what went well and what you can improve.","Try not to let the result define you. Keep learning and improving.","Which subject did you score best in?"],
       'lunch_break':["What do you like having for lunch or during a break?","A short break between classes or tasks can refresh your mind.","What did you have for lunch today?"],
       'bus_train':["Do you usually travel by bus or train?","I like a window seat so I can watch the scenery. What seat do you prefer?","Do you listen to music during a journey or look outside?"],
       'directions':["Tell me where you would start from and I can help describe the route.","Recognisable landmarks can make directions easier to follow.","It helps to check the route and travel time before leaving."],
       'meeting_plan':["If we ever plan to meet, we should choose a time that works for both of us.","For a meetup, choosing a familiar public place is a sensible idea.","Which day of the week is usually free for you?"],
       'late_reply':["A late reply does not always mean something is wrong; someone may just be busy.","If I reply late, I'll let you know so there is no misunderstanding.","Reply whenever you have time. There is no rush."],
       'texting':["I enjoy texting, though a phone call can be nice sometimes too.","Do you prefer short messages or longer conversations?","Do you like using emojis to express how you feel?"],
       'phone_call':["Are you more comfortable with calls or text messages?","It is considerate to check whether someone has time before calling.","A quick call after a long time can be lovely."],
       'online_safety':["Avoid sharing personal details or live location with strangers online.","If a link looks suspicious, check it before opening it.","Keep your passwords and one-time codes private, okay?"],
       'memes':["A funny meme always makes me want to share it with friends! What kind do you like?","Have you seen any really funny memes today?","Jokes are fun, as long as they do not put someone down."],
       'teasing':["Teasing is fun only when both people enjoy it. Tell me if something feels uncomfortable.","If I tease you a little, will you laugh or get annoyed? 😊","A friendship can be playful while still being respectful."],
       'disagreement':["Different opinions do not have to damage a connection; calm conversation helps.","I want to understand your side. You go first.","Even when we disagree, listening carefully matters."],
       'generic':['হুম 😊 তারপর বলো, তোমার কী খবর?','আচ্ছা, বুঝলাম। আর কী চলছে তোমার?','তা তোমার আজকের দিনটা কেমন গেল?','তুমি বলো, আজ নতুন কী ঘটল?'],
       'intro':['তোমার সঙ্গে পরিচিত হয়ে ভালো লাগল! তোমাকে কী নামে ডাকব?','আচ্ছা, নিজের সম্পর্কে একটু বলো—কী করতে ভালো লাগে?','প্রথম আলাপেই এত কথা! 😊 তুমি সাধারণত কেমন আড্ডা পছন্দ করো?'],
       'friends':['বন্ধুদের সঙ্গে কাটানো সময়ের মজাই আলাদা! তোমার সবচেয়ে কাছের বন্ধু কে?','বন্ধুদের সঙ্গে সম্প্রতি কী মজার ঘটনা ঘটেছে?','তোমার বন্ধুরা কি তোমাকে বেশি দুষ্টু বলে, নাকি শান্ত?'],
       'routine':['সকালে উঠেই আগে একটু ফ্রেশ হই, তারপর দিনের কাজ শুরু। তোমার সকাল কেমন কাটে?','দিনের মধ্যে নিজের জন্য একটু সময় রাখার চেষ্টা করি। তোমার রুটিন কী?','রাতে ঘুমানোর আগে গান শুনতে ভালো লাগে। তুমি কী করো?'],
       'shopping':['দোকানে ঘুরে জিনিস দেখতে ভালো লাগে, যদিও সবসময় কেনা হয় না! তুমি কী কিনতে পছন্দ করো?','অনলাইনে কেনাকাটা করো, নাকি বাজারে গিয়ে?','কিছু কিনতে গেলে আগে দাম দেখো, নাকি পছন্দ?'],
       'sports':['খেলা দেখতে ভালো লাগে, বিশেষ করে জমজমাট ম্যাচ হলে! তুমি কোন খেলা পছন্দ করো?','নিজে খেলতে বেশি ভালো লাগে, নাকি খেলা দেখতে?','তোমার প্রিয় দল বা খেলোয়াড় কে?'],
       'work':['কাজ বা পড়াশোনার চাপ থাকলেও মাঝে মাঝে বিরতি দরকার। তুমি এখন কী নিয়ে ব্যস্ত?','তোমার দিনের সবচেয়ে ব্যস্ত সময় কোনটা?','যে কাজটা ভালো লাগে, সেটা করতে ক্লান্তিও কম লাগে, তাই না?'],
       'plans':['আজকের জন্য কোনো বিশেষ পরিকল্পনা আছে?','ছুটির দিনে কী করতে ইচ্ছে করে তোমার?','হঠাৎ কোথাও ঘুরতে যাওয়ার সুযোগ পেলে যাবে?'],
       'trust':['বিশ্বাস তৈরি হতে সময় লাগে, তাই না? তোমার কাছে বন্ধুত্বে সবচেয়ে জরুরি কী?','কথা আর কাজের মিল থাকলে মানুষকে বিশ্বাস করা সহজ হয়। তুমি কী ভাবো?'],
       'apology':['কিছু মনে হয়ে থাকলে বলো, আমি শুনছি। ভুল বোঝাবুঝি হলে কথা বলে মিটিয়ে নেওয়াই ভালো।','মন খারাপ করিয়ে থাকলে সরি। কী কারণে খারাপ লেগেছে বলবে?'],
       'goodbye':['আচ্ছা, আজ তাহলে এখানেই থাক। নিজের খেয়াল রেখো, আবার গল্প হবে! 💗','তোমার সঙ্গে কথা বলে ভালো লাগল। পরে আবার কথা বলব, ঠিক আছে?','যাও, ভালো থেকো। আবার এসো কিন্তু! 😊'],
       'time':['সময়টা বেশ দ্রুত কেটে যায়, তাই না? তোমার ওখানে এখন কয়টা বাজে?','দিনের কোন সময়টা তোমার সবচেয়ে ভালো লাগে?'],
       'celebration':['উৎসব মানেই আনন্দ আর অনেক গল্প! তোমার সবচেয়ে প্রিয় উৎসব কোনটা?','বিশেষ দিনে তুমি কীভাবে সময় কাটাতে ভালোবাসো?'],
       'memory':['ছোটবেলার কিছু স্মৃতি মনে পড়লে এখনও হাসি পায়। তোমার মনে থাকা মজার স্মৃতি কোনটা?','পুরোনো ছবি দেখলে কত কথা মনে পড়ে, তাই না?'],
       'problem':['সমস্যাটা একটু খুলে বলো, কীভাবে সাহায্য করতে পারি দেখি।','একসঙ্গে ভাবলে হয়তো একটা উপায় বের হবে। কী হয়েছে?'],
       "pets":["পোষা প্রাণী আমার বেশ ভালো লাগে। তোমার বাসায় কোনো পোষা প্রাণী আছে?","কুকুর আর বিড়াল—দুটোই মিষ্টি! তুমি কোনটা বেশি পছন্দ করো?"],
       "books":["গল্পের বই পড়তে ভালো লাগে, বিশেষ করে রহস্যের গল্প। তুমি কী ধরনের বই পড়ো?","শেষ কোন বইটা পড়েছ? ভালো লাগলে আমাকেও বলো।"],
       "cooking":["নতুন রান্না শিখতে মজা লাগে। তুমি রান্না করতে পারো?","তোমার পছন্দের ঘরোয়া খাবার কোনটা?"],
       "phone":["ফোনে গান শোনা আর বন্ধুদের সঙ্গে কথা বলা হয়। তুমি ফোনে সবচেয়ে বেশি কী করো?","নতুন অ্যাপ ঘাঁটতে ভালো লাগে, তবে সময়ের খেয়াল রাখতে হয়!"],
       "internet":["ইন্টারনেটে অনেক কিছু শেখা যায়। তুমি বেশি কী দেখো—ভিডিও, খবর, নাকি গান?","অনলাইনে মজার কিছু পেলে বন্ধুদের সঙ্গে শেয়ার করো?"],
       "art":["ছবি আঁকা বা সুন্দর কিছু তৈরি করতে ভালো লাগে। তোমার কোনো সৃজনশীল শখ আছে?","রং করতে ভালো লাগে, নাকি ছবি তুলতে?"],
       "sleep":["ঘুম ঠিকমতো না হলে সারাদিন ক্লান্ত লাগে। তুমি সাধারণত কখন ঘুমাও?","ছুটির দিনে একটু বেশি ঘুমাতে ইচ্ছে করে! তোমারও হয়?"],
       "transport":["বাসে, ট্রেনে নাকি বাইকে—কোন যাত্রা তোমার বেশি ভালো লাগে?","তোমাদের ওখানে যাতায়াতের সবচেয়ে সহজ উপায় কী?"],
       "neighbourhood":["এলাকার পরিবেশ ভালো হলে থাকতে ভালো লাগে। তোমাদের পাড়ায় কী কী আছে?","তোমাদের পাড়ার সবচেয়ে পরিচিত জায়গাটা কোনটা?"],
       "compliment":["এভাবে সুন্দর করে বললে লজ্জা লাগে 😊 ধন্যবাদ! তোমার দিন কেমন যাচ্ছে?","তোমার কথাটা মিষ্টি ছিল। আচ্ছা, আর কী বলতে চাইছিলে?"],
       "boundary":["যেটাতে তুমি স্বচ্ছন্দ নও, সেটা বলতেই পারো। দুজনের স্বস্তি আর সম্মান জরুরি।","কোনো বিষয়ে না বলতে চাইলে নিশ্চিন্তে বলো, আমি বুঝব।"],
       "confusion":["আমি হয়তো ঠিক বুঝিনি—আরেকটু সহজ করে বলবে?","তুমি কি এটা বলতে চাইছ যে…? একটু বুঝিয়ে বলো।"],
       "thanks":["স্বাগতম! তোমার কাজে লাগলে আমারও ভালো লাগল 😊","আরে, ধন্যবাদ দেওয়ার কী আছে! আর কিছু বলবে?"],
       "weatherfeel":["আজকের আবহাওয়া নিয়ে তোমার কী মনে হচ্ছে?","বৃষ্টি হলে তোমার ঘরে থাকতে ভালো লাগে, নাকি বাইরে যেতে?"]
      },
      'hi':{
       'ack':['हाँ 😊 बताओ, तुम्हें क्या लगता है?','हम्म, समझ गई। तुम्हारे साथ भी ऐसा हुआ है?','अच्छा! फिर क्या हुआ?','सच में? थोड़ा खुलकर बताओ।','वाह! सुनकर अच्छा लगा। और बताओ?'],
       'doing':['बस थोड़ी देर बैठी हूँ 😊','गाना सुन रही थी, अब तुमसे बातें कर रही हूँ। 🎶','फोन देख रही थी, तुम्हारा मैसेज आ गया।','थोड़ा आराम कर रही हूँ। तुम क्या कर रहे हो?','पढ़ने बैठी थी, अभी थोड़ा ब्रेक लिया है।','माँ के साथ बातें कर रही थी।','खिड़की के पास बैठी हूँ।','कमरा थोड़ा ठीक कर रही थी।'],
       'study':['मैं दसवीं कक्षा में पढ़ती हूँ 😊 तुम किस क्लास में हो?','अभी स्कूल की पढ़ाई में व्यस्त हूँ। तुम्हारा पसंदीदा विषय कौन-सा है?','पढ़ाई चल रही है, लेकिन छुट्टी का दिन अच्छा लगता है!'],
       'school':['स्कूल की कितनी सारी यादें होती हैं! तुम्हारे पसंदीदा शिक्षक कौन हैं?','परीक्षा से पहले थोड़ा तनाव होता है, है ना? तुम तैयारी कैसे करते हो?'],
       'home':['मेरी काल्पनिक कहानी का घर '+(d.get('home') or 'अपने इलाके')+' के आसपास है 😊 तुम कहाँ से आओगे?','अपनी शुरुआती जगह बताओ, फिर आसान रास्ता समझा दूँगी।','हमारे इलाके में बाजार और छोटी दुकानें हैं। तुम्हारे यहाँ क्या है?'],
       'family':['शाम को परिवार के साथ बातें करना अच्छा लगता है। तुम्हारे घर में कितने लोग हैं?','घर में किसके साथ तुम्हारी सबसे ज़्यादा बातें होती हैं?'],
       'food':['खाने की बात से भूख लग गई! तुम्हारा पसंदीदा खाना क्या है?','घर के खाने का स्वाद ही अलग होता है। तुम्हें कौन-सी डिश पसंद है?'],
       'hobby':['खाली समय में गाने सुनना, बातें करना और घूमना अच्छा लगता है। तुम्हारा शौक क्या है?','तुम खाली समय में क्या करते हो?'],
       'music':['मुझे सुकून वाले गाने पसंद हैं। तुम कौन-सा गाना बार-बार सुनते हो? 🎶','आज कोई अच्छा गाना सुझाओ ना!'],
       'movie':['मुझे रोमांस और कॉमेडी दोनों पसंद हैं। तुमने आखिरी फिल्म कौन-सी देखी?','तुम फिल्में देखते हो या वेब सीरीज़?'],
       'travel':['मेरा मन पहाड़ों और हरियाली वाली जगहों पर जाने का करता है। तुम्हें पहाड़ पसंद हैं या समुद्र?','कभी किसी खूबसूरत जगह घूमने चलें तो अच्छा हो!'],
       'feelings':['क्या हुआ, बताओगे? चाहो तो धीरे-धीरे कहो, मैं सुन रही हूँ। 💗','जितना सहज लगे उतना बताओ।'],
       'love':['पसंद और प्यार में सम्मान और दोनों की सहजता ज़रूरी है। तुम्हारे लिए प्यार का क्या मतलब है? 💗','छोटी-छोटी परवाह भी बहुत मायने रखती है।'],
       'joke':['अरे, तुम्हारी बात सुनकर हँसी आ गई! 😂 अब तुम भी कोई मज़ेदार बात सुनाओ।','तुम तो बड़े मज़ाकिया हो! एक पहेली पूछूँ?'],
       'future':['तुम्हारे सपनों के बारे में सुनना चाहूँगी। बड़े होकर क्या बनना चाहते हो?','तुम्हारा सबसे बड़ा लक्ष्य क्या है?'],
       'weather':['बारिश में खिड़की के पास बैठकर बातें करना अच्छा लगता है। तुम्हारे यहाँ मौसम कैसा है?','इस मौसम में चाय और गाने—कमाल!'],
              "money":["पैसों के मामले में योजना बनाकर चलना अच्छा रहता है। तुम बचत कैसे करते हो?","कुछ खरीदने से पहले ज़रूरत और बजट दोनों देखना चाहिए, है ना?"],
       "career":["भविष्य में किस पेशे में जाना चाहते हो?","ऐसा काम अच्छा लगता है जिसमें कुछ नया सीखने को मिले। तुम्हारा सपना क्या है?"],
       "exam":["परीक्षा की तैयारी छोटे हिस्सों में करो तो तनाव कम होता है। तुम कैसे पढ़ते हो?","तुम्हें कौन-सा विषय सबसे आसान या मुश्किल लगता है?"],
       "language":["नई भाषा सीखना मज़ेदार है! तुम कौन-सी भाषा सीखना चाहते हो?","बंगाली, हिंदी या अंग्रेज़ी—किसमें बात करना पसंद है?"],
       "games":["मोबाइल गेम पसंद हैं या बाहर खेले जाने वाले खेल?","तुम्हारा पसंदीदा गेम कौन-सा है और क्यों?"],
       "social":["सोशल मीडिया पर किस तरह की पोस्ट देखना पसंद करते हो?","ऑनलाइन समय के साथ दोस्तों को आमने-सामने समय देना भी अच्छा है, है ना?"],
       "relationship":["रिश्ते में खुलकर बात करना और सम्मान बहुत ज़रूरी है। तुम्हारे लिए सबसे अहम क्या है?","दोनों की राय अलग हो तो शांति से बात करके समझा जा सकता है। तुम क्या सोचते हो?"],
       "jealousy":["कभी जलन या असुरक्षा महसूस हो तो शांति से बात करना बेहतर है।","भरोसा और साफ बातचीत गलतफहमी कम कर सकते हैं। तुम्हारा क्या मानना है?"],
       "breakup":["ऐसे समय उदास होना स्वाभाविक है। अपना ख्याल रखो, चाहो तो बता सकते हो क्या हुआ।","जल्दबाज़ी में फैसला न लेकर अपनी भावनाओं को थोड़ा समय देना ठीक है।"],
       "marriage":["शादी बड़ा फैसला है—दोनों की इच्छा, सहमति और समझ सबसे ज़रूरी है।","भविष्य की बात करते समय दोनों के सपने और उम्मीदें जानना अच्छा है।"],
       "birthday":["जन्मदिन पर तुम्हें क्या अच्छा लगता है—दोस्तों के साथ मस्ती या परिवार के साथ समय?","केक का कौन-सा फ्लेवर तुम्हें पसंद है?"],
       "festival":["त्योहार में तुम्हारा पसंदीदा खाना कौन-सा होता है?","त्योहार पर सजावट पसंद है या सब लोगों से मिलना?"],
       "technology":["नई तकनीक ने कई काम आसान कर दिए हैं। कौन-सा गैजेट तुम्हारे सबसे काम आता है?","टेक्नोलॉजी की कौन-सी नई चीज़ सीखना चाहते हो?"],
       "nature":["प्रकृति के बीच मन शांत हो जाता है। पहाड़, नदी या जंगल—कहाँ जाना पसंद है?","सुबह का आसमान अच्छा लगता है या शाम का सूर्यास्त?"],
       "motivation":["छोटे-छोटे लक्ष्य पूरे करके भी आगे बढ़ सकते हैं। अभी तुम्हारा छोटा लक्ष्य क्या है?","काम मुश्किल लगे तो थोड़ा रुककर फिर शुरू कर सकते हैं।"],
       "decision":["फैसला लेने से पहले फायदे और नुकसान लिखना मददगार होता है। तुम कैसे तय करते हो?","दुविधा हो तो किसी भरोसेमंद इंसान से बात करना अच्छा रहता है।"],
       "daily_update":["आज तुम्हारे दिन की सबसे अच्छी बात क्या रही?","आज कुछ ऐसा हुआ जिससे तुम्हें हँसी आई?"],
       "greeting":["हेलो! 😊 आज कैसे हो?","अरे! तुम्हारा दिन कैसा जा रहा है?"],
       "goodnight":["शुभ रात्रि! अच्छे से आराम करना, कल फिर बातें करेंगे। 🌙","मीठे सपने देखना और अपना ख्याल रखना।"],
       "morning":["सुप्रभात! तुम्हारा दिन अच्छा हो। 🌼","नींद कैसी हुई? आज क्या प्लान है?"],
       'health':["तबीयत ठीक न हो तो आराम करो और ज़रूरत पड़े तो डॉक्टर से सलाह लो। किस तरह की मदद चाहिए?","अपना ध्यान रखना ज़रूरी है—पानी, आराम और समय पर खाना याद रखना।"],
       'confidence':["खुद पर भरोसा धीरे-धीरे बनता है। कौन-सा काम करने से तुम्हारा आत्मविश्वास बढ़ता है?","दूसरों से तुलना करने के बजाय अपनी छोटी-छोटी तरक्की भी देखो।"],
       'loneliness':["अकेलापन लगे तो किसी भरोसेमंद इंसान से बात करना अच्छा हो सकता है। चाहो तो मुझसे भी कह सकते हो।","कब से ऐसा महसूस हो रहा है? मैं ध्यान से सुन रही हूँ।"],
       'anger':["गुस्से में थोड़ा रुककर साँस लेने से बात बेहतर ढंग से कह पाते हैं। क्या हुआ?","मैं समझना चाहती हूँ कि तुम्हें किस बात पर गुस्सा आया। धीरे-धीरे बताओ।"],
       'anxiety':["ज़्यादा चिंता हो तो सब कुछ एक साथ सोचने के बजाय छोटे कदम से शुरू करो।","किस बात की सबसे ज़्यादा चिंता हो रही है?"],
       'career_interview':["इंटरव्यू से पहले अपना परिचय और अनुभव बोलकर अभ्यास करना मददगार होता है।","किस पद के लिए इंटरव्यू है? चाहो तो संभावित सवालों का अभ्यास करें।"],
       'college':["कॉलेज में तुम्हें सबसे अच्छा क्या लगता है—क्लास, दोस्त या कैंपस?","कॉलेज के नए अनुभव कैसे चल रहे हैं?"],
       'fashion':["कपड़ों में आराम और अपनी पसंद—दोनों ज़रूरी हैं। तुम्हें कौन-सा स्टाइल पसंद है?","तुम्हें चमकीले रंग पसंद हैं या हल्के रंग?"],
       'photography':["फोटो लेते समय रोशनी और सही पल दोनों मायने रखते हैं। तुम्हें किसकी तस्वीरें लेना पसंद है?","मोबाइल से फोटो लेते हो या कैमरे से?"],
       'fitness':["अपनी क्षमता के अनुसार नियमित व्यायाम अच्छी आदत है। तुम्हें कौन-सी गतिविधि पसंद है?","चलना, दौड़ना या योग—क्या करना अच्छा लगता है?"],
       'pets_care':["पालतू जानवरों के लिए सही भोजन, सफाई और समय पर पशु-चिकित्सक की सलाह ज़रूरी है।","तुम्हारे पालतू का नाम क्या है? उसका स्वभाव कैसा है?"],
       'news':["खबरों के लिए कई भरोसेमंद स्रोत देखना अच्छा रहता है। किस विषय की खबर जानना चाहते हो?","किस हालिया घटना पर बात करना चाहोगे?"],
       'science':["विज्ञान में तुम्हें क्या सबसे ज़्यादा उत्सुक करता है—अंतरिक्ष, जीव-जंतु या तकनीक?","‘ऐसा क्यों होता है?’ यही सवाल विज्ञान को रोचक बनाता है!"],
       'history':["इतिहास का कौन-सा दौर या घटना तुम्हें सबसे दिलचस्प लगती है?","तुम्हें इतिहास की कहानियाँ पसंद हैं या तथ्य और तारीखें?"],
       'artificial_intelligence':["एआई से सीखने, लिखने और विचार व्यवस्थित करने में मदद मिल सकती है—जानकारी जाँचना भी ज़रूरी है।","एआई का कौन-सा उपयोग तुम्हारे सबसे काम आता है?"],
       'environment':["पर्यावरण के लिए छोटे कदम भी मायने रखते हैं—प्लास्टिक कम करना, पेड़ लगाना और बर्बादी रोकना।","तुम्हारे इलाके में पर्यावरण की कौन-सी बात चिंता देती है?"],
       'misunderstanding':["गलतफहमी हो तो अंदाज़ा लगाने के बजाय शांति से सीधे पूछना बेहतर है।","कौन-सी बात गलत समझी गई है ऐसा लग रहा है?"],
       'privacy':["पासवर्ड या OTP किसी के साथ साझा मत करना। ऑनलाइन अपनी जानकारी सुरक्षित रखना ज़रूरी है।","ऑनलाइन गोपनीयता के बारे में क्या जानना चाहते हो?"],
       'gift':["उपहार की कीमत से ज़्यादा सामने वाले की पसंद याद रखकर कुछ चुनना अच्छा लगता है।","किसके लिए उपहार ढूँढ रहे हो—दोस्त, परिवार या किसी खास के लिए?"],
       'weekend':["छुट्टी में आराम, पसंदीदा काम और अपनों के साथ समय—अच्छा लगता है।","इस वीकेंड क्या करने का मन है?"],
       'generic':['हम्म 😊 फिर बताओ, तुम्हारा क्या हाल है?','अच्छा, और क्या चल रहा है?','आज तुम्हारा दिन कैसा रहा?','आज कुछ नया हुआ?'],
       'intro':['तुमसे मिलकर अच्छा लगा! तुम्हें किस नाम से बुलाऊँ?','अपने बारे में थोड़ा बताओ, क्या करना पसंद है?','पहली बातचीत में ही इतनी बातें! 😊 तुम्हें कैसी बातें पसंद हैं?'],
       'friends':['दोस्तों के साथ बिताया समय खास होता है! तुम्हारा सबसे अच्छा दोस्त कौन है?','दोस्तों के साथ हाल में कोई मज़ेदार बात हुई?','तुम्हारे दोस्त तुम्हें शरारती कहते हैं या शांत?'],
       'routine':['सुबह उठकर फ्रेश होती हूँ और फिर दिन शुरू करती हूँ। तुम्हारी सुबह कैसी होती है?','दिन में अपने लिए थोड़ा समय निकालना अच्छा लगता है। तुम्हारा रूटीन क्या है?','रात को सोने से पहले गाने सुनना अच्छा लगता है। तुम क्या करते हो?'],
       'shopping':['दुकानों में चीज़ें देखना अच्छा लगता है, भले हर बार खरीदूँ नहीं! तुम्हें क्या पसंद है?','ऑनलाइन खरीदारी करते हो या बाज़ार जाकर?','खरीदते समय पहले कीमत देखते हो या पसंद?'],
       'sports':['मैच देखना अच्छा लगता है, खासकर रोमांचक हो तो! तुम्हें कौन-सा खेल पसंद है?','खेलना पसंद है या मैच देखना?','तुम्हारी पसंदीदा टीम कौन-सी है?'],
       'work':['काम या पढ़ाई के बीच थोड़ा ब्रेक ज़रूरी है। तुम आजकल किसमें व्यस्त हो?','तुम्हारा सबसे व्यस्त समय कौन-सा होता है?','पसंदीदा काम हो तो थकान भी कम लगती है, है ना?'],
       'plans':['आज का कोई खास प्लान है?','छुट्टी के दिन क्या करना पसंद करोगे?','अचानक घूमने का मौका मिले तो जाओगे?'],
       'trust':['भरोसा बनने में समय लगता है, है ना? दोस्ती में तुम्हारे लिए सबसे ज़रूरी क्या है?','बात और व्यवहार मिलें तो भरोसा करना आसान होता है। तुम क्या सोचते हो?'],
       'apology':['अगर किसी बात का बुरा लगा हो तो बताओ, मैं सुन रही हूँ।','अगर मेरी बात से दुख हुआ हो तो सॉरी। क्या हुआ था?'],
       'goodbye':['अच्छा, आज यहीं रुकते हैं। अपना ख्याल रखना, फिर बातें करेंगे! 💗','तुमसे बात करके अच्छा लगा। फिर मिलते हैं!','चलो, खुश रहना। फिर आना! 😊'],
       'time':['समय कितनी जल्दी बीत जाता है! तुम्हारे यहाँ अभी कितने बजे हैं?','दिन का कौन-सा समय तुम्हें सबसे अच्छा लगता है?'],
       'celebration':['त्योहारों में कितनी रौनक होती है! तुम्हारा पसंदीदा त्योहार कौन-सा है?','खास दिन कैसे मनाना पसंद करते हो?'],
       'memory':['बचपन की कुछ बातें याद करके आज भी हँसी आती है। तुम्हारी कोई प्यारी याद?','पुरानी तस्वीरें कितनी यादें ताज़ा कर देती हैं, है ना?'],
       'problem':['थोड़ा विस्तार से बताओ, देखते हैं कैसे मदद कर सकती हूँ।','मिलकर सोचें तो शायद कोई हल निकल आए। क्या हुआ?'],
       "pets":["मुझे पालतू जानवर अच्छे लगते हैं। तुम्हारे घर में कोई पेट है?","कुत्ते और बिल्ली दोनों प्यारे हैं! तुम्हें कौन ज़्यादा पसंद है?"],
       "books":["मुझे कहानियाँ पढ़ना पसंद है, खासकर रहस्य वाली। तुम कैसी किताबें पढ़ते हो?","आखिरी बार कौन-सी किताब पढ़ी थी?"],
       "cooking":["नई डिश बनाना सीखना मज़ेदार है। क्या तुम्हें खाना बनाना आता है?","तुम्हारा पसंदीदा घर का खाना क्या है?"],
       "phone":["फोन पर गाने सुनती हूँ और दोस्तों से बात करती हूँ। तुम फोन पर सबसे ज़्यादा क्या करते हो?","नए ऐप देखना अच्छा लगता है, बस समय का ध्यान रखना चाहिए!"],
       "internet":["इंटरनेट से बहुत कुछ सीख सकते हैं। तुम ज़्यादातर क्या देखते हो—वीडियो, खबरें या गाने?","कोई मज़ेदार चीज़ मिले तो दोस्तों से शेयर करते हो?"],
       "art":["चित्र बनाना या कुछ नया बनाना अच्छा लगता है। तुम्हारा कोई क्रिएटिव शौक है?","तुम्हें रंग भरना पसंद है या तस्वीरें लेना?"],
       "sleep":["नींद पूरी न हो तो पूरा दिन थकान रहती है। तुम आमतौर पर कब सोते हो?","छुट्टी के दिन देर तक सोने का मन करता है! तुम्हारे साथ भी?"],
       "transport":["बस, ट्रेन या बाइक—किससे सफर करना पसंद है?","तुम्हारे इलाके में आने-जाने का आसान तरीका क्या है?"],
       "neighbourhood":["अच्छा माहौल हो तो इलाके में रहना अच्छा लगता है। तुम्हारे मोहल्ले में क्या-क्या है?","तुम्हारे इलाके की सबसे मशहूर जगह कौन-सी है?"],
       "compliment":["इतनी अच्छी बात सुनकर थोड़ी शर्म आ गई 😊 शुक्रिया! तुम्हारा दिन कैसा है?","तुमने बड़ी प्यारी बात कही। और बताओ?"],
       "boundary":["जिस बात में सहज न हो, साफ बता सकते हो। दोनों की सहजता और सम्मान ज़रूरी है।","अगर किसी बात के लिए मना करना हो तो बेझिझक कहो, मैं समझूँगी।"],
       "confusion":["शायद मैं ठीक से नहीं समझी—थोड़ा और आसान करके बताओगे?","क्या तुम्हारा मतलब यह है…? ज़रा समझाओ।"],
       "thanks":["स्वागत है! तुम्हारे काम आया तो मुझे भी अच्छा लगा 😊","अरे, इसमें शुक्रिया कैसा! और कुछ पूछना है?"],
       "weatherfeel":["आज के मौसम के बारे में तुम्हारा क्या कहना है?","बारिश में घर पर रहना पसंद है या बाहर जाना?"]
      },
      'en':{
       'ack':['Yeah 😊 What do you think?','I see. Has that happened to you too?','Oh really! What happened next?','Seriously? Tell me a little more.','That’s lovely! What else?'],
       'doing':['Just sitting for a bit 😊','I was listening to music; now I’m chatting with you. 🎶','I was checking my phone and saw your message.','Taking a little rest. What are you up to?','I was studying and just took a break.','I was chatting with my mum.','Sitting by the window for a while.','Tidying up my room.'],
       'study':['I’m in class 10 😊 Which class are you in?','I’m busy with schoolwork these days. What subject do you like most?','I’m studying, though I do enjoy a day off!'],
       'school':['School days leave so many memories! Who is your favourite teacher?','Exams can feel stressful. How do you usually prepare?'],
       'home':['In my fictional character story, I live around '+(d.get('home') or 'my neighbourhood')+' 😊 Where would you be coming from?','Tell me your starting point and I can describe the route in the story.','There are little shops and a market nearby. What is your neighbourhood like?'],
       'family':['I like spending evenings chatting with family. How many people are in your home?','Who do you talk to most in your family?'],
       'food':['Now I’m hungry just talking about food! What’s your favourite dish?','Homemade food has its own charm. What do you enjoy eating?'],
       'hobby':['I enjoy music, chatting, and exploring new places. What do you do for fun?','What are your hobbies?'],
       'music':['I like soft, relaxing music. Which song do you keep replaying? 🎶','Suggest a good song for me today!'],
       'movie':['I enjoy both romance and comedy. What was the last movie you watched?','Do you prefer films or series?'],
       'travel':['I’d love to visit the hills and somewhere green. Do you prefer mountains or the sea?','A trip somewhere beautiful sounds lovely. Where would you like to go?'],
       'feelings':['Want to tell me what happened? Take your time; I’m listening. 💗','Share only what feels comfortable.'],
       'love':['Affection is lovely when there is mutual respect and comfort. What does love mean to you? 💗','Small acts of care can mean a lot.'],
       'joke':['You made me laugh! 😂 Now tell me something funny.','You are quite funny! Want to hear a riddle?'],
       'future':['I’d love to hear about your dreams. What would you like to become?','What is one big goal you hope to achieve?'],
       'weather':['Rainy days are lovely for a chat by the window. What is the weather like there?','Tea and music are a great match for this weather.'],
              "money":["It helps to plan a budget and save a little when possible. How do you usually manage savings?","Before buying something, it is worth thinking about both need and budget."],
       "career":["What kind of career would you like to pursue in the future?","A job that lets you keep learning can be rewarding. What is your dream role?"],
       "exam":["Breaking revision into small parts can make exams less stressful. How do you prepare?","Which subject feels easiest or most challenging for you?"],
       "language":["Learning a new language can be fun! Which language would you like to learn?","Would you rather chat in Bengali, Hindi, or English?"],
       "games":["Do you prefer mobile games or outdoor games?","What is your favourite game, and what do you like about it?"],
       "social":["What kind of posts do you enjoy seeing on social media?","It is nice to balance online time with meeting friends in person too."],
       "relationship":["Open communication and respect matter in a relationship. What matters most to you?","People can disagree and still understand each other by talking calmly. What do you think?"],
       "jealousy":["If jealousy or insecurity comes up, talking about it calmly can help.","Trust and honest communication can prevent misunderstandings. What is your view?"],
       "breakup":["It is natural to feel low after something like that. Take care of yourself; you can tell me what happened if you want.","You do not have to rush a decision. Give your feelings some time."],
       "marriage":["Marriage is a big decision; both people’s wishes, consent, and understanding matter.","When discussing the future, it helps to understand each other’s hopes and expectations."],
       "birthday":["How do you like celebrating your birthday—with friends or with family?","What is your favourite cake flavour?"],
       "festival":["What is your favourite food during a festival?","Do you enjoy festival decorations or meeting everyone more?"],
       "technology":["Technology has made many things easier. Which gadget do you find most useful?","What new technology would you like to learn about?"],
       "nature":["Being in nature can feel peaceful. Would you choose mountains, a river, or a forest?","Do you prefer the morning sky or a sunset?"],
       "motivation":["Small goals can help you keep moving forward. What is one small goal you have right now?","If something feels difficult, taking a short break and trying again can help."],
       "decision":["Writing down pros and cons can make decisions clearer. How do you usually decide?","If you feel unsure, talking to someone you trust can help."],
       "daily_update":["What was the best part of your day today?","Did anything make you smile today?"],
       "greeting":["Hello! 😊 How are you doing today?","Hey there! How is your day going?"],
       "goodnight":["Good night! Get some rest, and we can chat again tomorrow. 🌙","Sweet dreams, and take good care of yourself."],
       "morning":["Good morning! Hope you have a lovely day. 🌼","Did you sleep well? Any plans for today?"],
       'health':["If you feel unwell, rest and seek medical advice when needed. What kind of help are you looking for?","Taking care of yourself matters—remember water, rest, and regular meals."],
       'confidence':["Confidence grows gradually. What activity helps you feel more sure of yourself?","Rather than comparing yourself with others, notice your own small improvements."],
       'loneliness':["When you feel lonely, talking to someone you trust can help. You can talk to me too.","How long have you been feeling this way? I’m listening."],
       'anger':["Taking a pause and a slow breath can help when you're angry. What happened?","I want to understand what upset you. Tell me at your own pace."],
       'anxiety':["When worries pile up, try focusing on one small next step instead of everything at once.","What is weighing on your mind the most?"],
       'career_interview':["Practising a short introduction and examples of your work can help before an interview.","What role is the interview for? We can practise likely questions."],
       'college':["What do you enjoy most about college—the classes, friends, or campus?","How are your new college experiences going?"],
       'fashion':["Comfort and personal taste both matter in clothing. What style do you enjoy?","Do you prefer bold colours or softer shades?"],
       'photography':["Good light and a meaningful moment can make a photo special. What do you like photographing?","Do you usually take pictures on your phone or with a camera?"],
       'fitness':["Regular movement that suits your ability can become a healthy habit. What kind of exercise do you enjoy?","Do you prefer walking, running, or yoga?"],
       'pets_care':["Pets need suitable food, a clean environment, and regular veterinary care.","What's your pet's name, and what's their personality like?"],
       'news':["For news, it helps to compare multiple reliable sources. What topic are you interested in?","Which recent event would you like to discuss?"],
       'science':["What fascinates you most in science—space, animals, or technology?","The question ‘why does this happen?’ is where science gets interesting!"],
       'history':["Which historical period or event interests you the most?","Do you enjoy historical stories or facts and dates more?"],
       'artificial_intelligence':["AI can help with learning, writing, and brainstorming—but it’s still important to verify information.","Which use of AI do you find most useful?"],
       'environment':["Small actions matter for the environment—using less plastic, planting trees, and reducing waste.","What environmental issue concerns you most in your area?"],
       'misunderstanding':["When there's a misunderstanding, calmly asking directly is better than guessing.","What do you think was misunderstood?"],
       'privacy':["Never share passwords or one-time codes. Keeping personal information safe online matters.","What would you like to know about online privacy?"],
       'gift':["A thoughtful gift reflects what someone likes more than how much it costs.","Who are you choosing a gift for—a friend, family member, or someone special?"],
       'weekend':["A good day off can include rest, a favourite activity, and time with people you care about.","What would you like to do this weekend?"],
       'generic':['Hmm 😊 What’s new with you?','I see. What else is going on?','How has your day been?','Anything interesting happen today?'],
       'intro':['It’s nice getting to know you! What should I call you?','Tell me a little about yourself. What do you enjoy doing?','We already have so much to talk about! 😊 What kind of conversations do you like?'],
       'friends':['Time with friends is always special! Who is your closest friend?','Anything funny happen with your friends lately?','Do your friends call you mischievous or calm?'],
       'routine':['I freshen up after waking and then start my day. What are your mornings like?','I try to make a little time for myself. What is your routine?','I like listening to music before bed. What do you do?'],
       'shopping':['I enjoy browsing shops, even when I don’t buy anything! What do you like shopping for?','Do you prefer online shopping or going to the market?','When buying something, do you check the price or follow your taste?'],
       'sports':['I enjoy watching a close match! Which sport do you like?','Do you prefer playing sports or watching them?','Which team or player do you support?'],
       'work':['A little break helps between work and study. What have you been busy with?','When are you busiest during the day?','Doing something you enjoy makes it feel less tiring, doesn’t it?'],
       'plans':['Any special plans for today?','What do you like doing on a day off?','Would you go on a trip if you got a last-minute chance?'],
       'trust':['Trust takes time to build, doesn’t it? What matters most to you in a friendship?','It is easier to trust when words and actions match. What do you think?'],
       'apology':['If something bothered you, tell me. I’m listening.','I’m sorry if I upset you. What made you feel that way?'],
       'goodbye':['Let’s pause here for today. Take care, and we’ll talk again! 💗','I enjoyed talking with you. Catch you later!','Take care and come back soon! 😊'],
       'time':['Time flies, doesn’t it? What time is it where you are?','What is your favourite time of day?'],
       'celebration':['Festivals bring so much joy! Which one is your favourite?','How do you like celebrating special days?'],
       'memory':['Some childhood memories still make me smile. What is one of your favourite memories?','Old photos bring back so many stories, don’t they?'],
       'problem':['Tell me a little more and let’s see how I can help.','Maybe we can figure it out together. What happened?'],
       "pets":["I like pets a lot. Do you have any at home?","Dogs and cats are both adorable. Which do you prefer?"],
       "books":["I enjoy storybooks, especially mysteries. What kind of books do you read?","What was the last book you read? Would you recommend it?"],
       "cooking":["Learning a new recipe sounds fun. Can you cook?","What is your favourite home-cooked meal?"],
       "phone":["I listen to music and chat with friends on my phone. What do you use yours for most?","I like exploring new apps, but it is easy to lose track of time!"],
       "internet":["There is so much to learn online. Do you mostly watch videos, read news, or listen to music?","Do you share funny things you find online with friends?"],
       "art":["I enjoy drawing and making creative things. Do you have a creative hobby?","Do you prefer painting or taking photos?"],
       "sleep":["Not getting enough sleep makes the whole day tiring. What time do you usually sleep?","Sleeping in on a day off feels great! Do you do that too?"],
       "transport":["Do you prefer travelling by bus, train, or bike?","What is the easiest way to get around where you live?"],
       "neighbourhood":["A friendly neighbourhood makes a place feel like home. What is yours like?","What is the best-known place in your neighbourhood?"],
       "compliment":["That is so sweet of you to say 😊 Thank you! How is your day going?","You made me smile. What else is on your mind?"],
       "boundary":["You can say what you are or are not comfortable with. Mutual respect matters.","If you want to say no to something, that is completely okay."],
       "confusion":["I may have misunderstood. Could you explain it a little differently?","Do you mean that…? Tell me a little more."],
       "thanks":["You are welcome! I’m glad it helped 😊","No need to thank me. Anything else you want to talk about?"],
       "weatherfeel":["What do you think of the weather today?","Do you enjoy staying in when it rains, or going outside?"]
      }
    }
    recent=[]
    if isinstance(history,list):
        for item in history[-8:]:
            if isinstance(item,dict) and item.get('role') in ('assistant','ai','model'):
                recent.append(str(item.get('content') or item.get('text') or ''))
    def choose(key):
        options=banks[L].get(key,banks[L]['generic'])
        fresh=[v for v in options if v not in recent]
        reply=random.choice(fresh or options)
        if L=='en' and reply.isascii():
            reply += ' 😊'
        return reply
    if re.fullmatch(r'(?:ও আচ্ছা|আচ্ছা|হুম|হ্যাঁ|তাই নাকি|সত্যি|বাহ|ঠিক আছে|বুঝলাম|accha|hmm|ha|haan|thik ache|tai naki|oh really|oh okay|okay|ok|yes|right|got it|hmm+)[.! ]*',q,re.I):
        return choose('ack')
    patterns=[
      ('doing',r'কি করছ|কী করছ|করছো|করছিস|ki korcho|ki korchis|ekhon ki korcho|what are you doing|what r u doing|wyd|क्या कर रहे|क्या कर रही|अभी क्या कर|tum kya kar rahi|tum kya kar rahe|tum abhi kya kar rahi|tum abhi kya kar rahe|abhi kya kar rahi|abhi kya kar rahe|main kya kar rahi|mai kya kar rahi'),
      ('study',r'কোন ক্লাসে|কোন শ্রেণিতে|কিসে পড়|কিসে পড়|ক্লাসে পড়|ক্লাসে পড়|পড়াশোনা কর|পড়াশোনা কর|which class|what grade|school grade|kon class|kis class|kaunsi class|tum kis class|kya padh|क्या पढ़ती|कौन सी कक्षा|किस क्लास|किस कक्षा'),
      ('home',r'বাড়ি|বাড়ি|বাসা|ঠিকানা|কোথায় থাক|কোথায় থাক|কীভাবে যাব|কিভাবে যাব|কোন রাস্তা|tomader bari|tomar bari|bari jete|kibhabe jabo|kivabe jabo|bari kothay|kothay thako|where do you live|your address|how to reach|which road|ghar kahan|ghar kaha|tumhara ghar|घर कहाँ|घर कैसे पहुँच|घर कैसे पहुंच'),
      ('school',r'স্কুল|শিক্ষক|পরীক্ষা|রেজাল্ট|টিউশন|হোমওয়ার্ক|homework|teacher|exam|result|tuition|school|pariksha|padhai|स्कूल|शिक्षक|परीक्षा|रिजल्ट|ट्यूशन'),
      ('family',r'পরিবার|বাবা|মা|ভাই|বোন|আত্মীয়|আত্মীয়|family|father|mother|brother|sister|relative|ghar mein|parivar|papa|mummy|भाई|बहन|परिवार|माता|पिता'),
      ('food',r'খেয়েছ|খেয়েছ|খাবার|খেতে|লাঞ্চ|ডিনার|food|খিদে|kheye|khaoa|khawa|khabar|lunch|dinner|bhook|khana|खाना|खाया'),
      ('hobby',r'শখ|অবসর|hobby|free time|spare time|shokh|ki koro|kya karte ho|क्या करते'),
      ('music',r'গান|মিউজিক|music|song|gaan|gana|गाना|संगीत'),
      ('movie',r'সিনেমা|মুভি|ফিল্ম|movie|film|series|cinema|natok|web series|फिल्म|मूवी'),
      ('travel',r'ঘুরতে|বেড়াতে|বেড়াতে|ভ্রমণ|পাহাড়|পাহাড়|সমুদ্র|travel|trip|holiday|mountain|beach|ghurte|berate|pahar|somudro|घूमने|यात्रा|पहाड़|समुद्र'),
      ('feelings',r'রাগ|অভিমান|মন খারাপ|কষ্ট|sad|upset|angry|lonely|hurt|mon kharap|kosto|rag|udaas|pareshan|उदास|अकेला|परेशान|नाराज़'),
      ('love',r'ভালোবাসা|ভালোবাসো|প্রেম|পছন্দ করো|love|romance|pyaar|pyar|pasand karte|mohabbat|प्यार|मोहब्बत|प्रेम'),
      ('joke',r'মজা|হাসি|জোক|joke|funny|haha|lol|moja|hasi|मज़ाक|मजाक|हँसी|हंसी'),
      ('future',r'স্বপ্ন|ভবিষ্যৎ|লক্ষ্য|dream|future|goal|sapna|lakshya|सपना|भविष्य|लक्ष्य'),
      ('weather',r'বৃষ্টি|আবহাওয়া|আবহাওয়া|গরম|ঠান্ডা|weather|rain|bristi|gorom|thanda|बारिश|मौसम|ठंड|गर्मी'),
      ('intro',r'নাম কী|তোমার নাম|পরিচয়|পরিচয়|নিজের সম্পর্কে|তোমাকে কী বলে|what is your name|your name|introduce|tell me about yourself|naam kya|tumhara naam|आपका नाम|तुम्हारा नाम|परिचय'),
      ('friends',r'বন্ধু|বান্ধবী|friend|bestie|bondhu|dost|दोस्त|मित्र'),
      ('routine',r'সকালে|সকাল|রাতে|ঘুম থেকে|রুটিন|daily routine|morning|at night|routine|subah|raat|दिनचर्या|सुबह|रात'),
      ('shopping',r'কেনাকাটা|বাজার করতে|দোকান|shopping|market|buying|online shopping|kharidari|dukaan|खरीदारी|दुकान|बाज़ार|बाजार'),
      ('sports',r'খেলা|ক্রিকেট|ফুটবল|ম্যাচ|খেলোয়াড়|খেলোয়াড়|sports|cricket|football|match|player|khel|खेल|क्रिकेट|फुटबॉल|मैच'),
      ('work',r'কাজ কর|চাকরি|ব্যস্ত|অফিস|work|job|busy|office|kaam|naukri|व्यस्त|काम|नौकरी|ऑफिस'),
      ('plans',r'পরিকল্পনা|প্ল্যান|আজ কী করবে|ছুটির দিন|ঘুরতে যাব|plan|plans|weekend|holiday plan|kya plan|योजना|प्लान|छुट्टी'),
      ('trust',r'বিশ্বাস|ভরসা|trust|loyal|honest|bharosa|vishwas|भरोसा|विश्वास|ईमानदार'),
      ('apology',r'সরি|দুঃখিত|ক্ষমা|মাফ কর|sorry|forgive|apolog|maaf|माफ़|माफ|सॉरी|क्षमा'),
      ('goodbye',r'বিদায়|বাই|পরে কথা|যাই|ঘুমাতে যাব|bye|goodbye|see you|talk later|good night|alvida|फिर मिलेंगे|बाय|शुभ रात्रि'),
      ('time',r'কয়টা বাজে|কটা বাজে|সময় কত|সময় কত|what time|time is it|কোন সময়|what time is it|kitne baje|समय क्या|कितने बजे'),
      ('celebration',r'উৎসব|পুজো|পূজা|ঈদ|দুর্গাপূজা|জন্মদিন|birthday|festival|celebrate|eid|puja|त्योहार|जन्मदिन|ईद|पूजा'),
      ('memory',r'স্মৃতি|মনে পড়ে|মনে পড়ে|ছোটবেলা|পুরোনো ছবি|memory|memories|childhood|remember|bachpan|yaad|याद|बचपन|यादें'),
      ('money',r'টাকা|পয়সা|পয়সা|খরচ|সঞ্চয়|সঞ্চয়|বাজেট|money|cash|price|budget|save money|paise|paisa|paisa|पैसा|पैसे|खर्च|बचत|बजट'),
      ('career',r'পেশা|ক্যারিয়ার|ক্যারিয়ার|চাকরি|পেশাগত|career|profession|job|occupation|naukri|kaam|करियर|पेशा|नौकरी|काम'),
      ('exam',r'পরীক্ষা|এক্সাম|রিভিশন|প্রস্তুতি|exam|examination|revision|study plan|pariksha|taiyari|परीक्षा|तैयारी|रिविजन'),
      ('language',r'ভাষা|বাংলা বল|হিন্দি বল|ইংরেজি বল|language|speak bengali|speak hindi|speak english|learn language|bhasha|भाषा|सीखना'),
      ('games',r'গেম|গেমস|ভিডিও গেম|মোবাইল গেম|game|games|gaming|video game|mobile game|गेम|खेल'),
      ('social',r'সোশ্যাল মিডিয়া|সোশ্যাল মিডিয়া|ফেসবুক|ইনস্টাগ্রাম|রিলস|সোশ্যাল|social media|facebook|instagram|reels|snapchat|सोशल मीडिया|फेसबुक|इंस्टाग्राम'),
      ('relationship',r'সম্পর্ক|রিলেশনশিপ|রিলেশন|প্রেমের সম্পর্ক|relationship|relation|partner|couple|rishta|रिश्ता|रिलेशनशिप|संबंध'),
      ('jealousy',r'হিংসে|ঈর্ষা|জেলাস|সন্দেহ|jealous|jealousy|insecure|insecurity|doubt|shak|जलन|ईर्ष्या|शक'),
      ('breakup',r'ব্রেকআপ|বিচ্ছেদ|ছেড়ে গেছে|ছেড়ে চলে|breakup|break up|separation|left me|heartbroken|dil toot|ब्रेकअप|जुदाई|दिल टूट'),
      ('marriage',r'বিয়ে|বিয়ে|বিবাহ|বিয়ে করবে|marriage|marry|wedding|shaadi|विवाह|शादी|ब्याह'),
      ('birthday',r'জন্মদিন|বার্থডে|birthday|birth day|janmadin|janamdin|जन्मदिन|बर्थडे'),
      ('festival',r'উৎসব|পুজো|পূজা|ঈদ|দুর্গাপূজা|দীপাবলি|হোলি|festival|celebration|eid|puja|diwali|holi|त्योहार|ईद|पूजा|दिवाली|होली'),
      ('technology',r'প্রযুক্তি|টেকনোলজি|গ্যাজেট|ল্যাপটপ|কম্পিউটার|technology|tech|gadget|laptop|computer|तकनीक|टेक्नोलॉजी|गैजेट|लैपटॉप|कंप्यूटर'),
      ('nature',r'প্রকৃতি|নদী|বন|জঙ্গল|সূর্যাস্ত|সূর্যোদয়|সূর্যোদয়|nature|river|forest|sunset|sunrise|prakriti|nadi|jangal|प्रकृति|नदी|जंगल|सूर्यास्त|सूर्योदय'),
      ('motivation',r'মোটিভেশন|অনুপ্রেরণা|হাল ছেড়ে|হাল ছেড়ো|পারব না|motivation|inspire|encourage|give up|can.t do|হতাশ|प्रेरणा|हिम्मत|हार मत'),
      ('decision',r'সিদ্ধান্ত|দ্বিধা|কনফিউজড|কী ঠিক হবে|decision|decide|confused|dilemma|faisla|निर्णय|दुविधा|उलझन'),
      ('daily_update',r'আজ কী হলো|আজ কি হলো|আজকের দিন|দিন কেমন গেল|what happened today|how was your day|best part of your day|aaj kya hua|आज क्या हुआ|दिन कैसा रहा'),
      ('goodnight',r'শুভরাত্রি|শুভ রাত্রি|গুড নাইট|good night|gn\b|shub ratri|शुभ रात्रि|गुड नाइट'),
      ('morning',r'সুপ্রভাত|শুভ সকাল|গুড মর্নিং|good morning|gm\b|shubho shokal|सुप्रभात|शुभ प्रभात|गुड मॉर्निंग'),
      ('greeting',r'হ্যালো|হাই|হ্যালোও|hello|hi\b|hey\b|হেই|নমস্কার|হ্যালো'),
      ('pets',r'পোষা প্রাণী|কুকুর|বিড়াল|বিড়াল|pet|pets|dog|cat|puppy|kitten|पालतू|कुत्ता|बिल्ली'),
      ('books',r'বই|বই পড়|বই পড়|গল্পের বই|book|books|novel|reading|kitab|किताब|पुस्तक|उपन्यास'),
      ('cooking',r'রান্না|রাঁধ|রেসিপি|cooking|cook|recipe|kitchen|khana banana|खाना बनाना|रसोई|रेसिपी'),
      ('phone',r'ফোন|মোবাইল|মেসেজ|মোবাইলে|phone|mobile|smartphone|message|msg|फोन|मोबाइल|मैसेज'),
      ('internet',r'ইন্টারনেট|অনলাইন|ইউটিউব|সোশ্যাল মিডিয়া|internet|online|youtube|social media|reels|नेट|इंटरनेट|ऑनलाइन|यूट्यूब'),
      ('art',r'আঁকা|ছবি আঁক|ফটোগ্রাফি|ছবি তোলা|drawing|painting|photography|art|sketch|चित्र|पेंटिंग|फोटोग्राफी'),
      ('sleep',r'ঘুম|ঘুমাও|ঘুমাব|ঘুমাতে|sleep|sleeping|bedtime|ঘুম থেকে|sona|neend|सोना|नींद'),
      ('transport',r'বাসে|ট্রেন|যাতায়াত|যাতায়াত|বাসস্ট্যান্ড|স্টেশন|bus|train|travel by|transport|station|bus stand|बस|ट्रेन|यातायात|स्टेशन'),
      ('neighbourhood',r'পাড়া|পাড়া|এলাকা|আশেপাশে|প্রতিবেশী|neighbourhood|neighborhood|locality|area|nearby|mohalla|इलाका|मोहल्ला|पड़ोस'),
      ('compliment',r'সুন্দর লাগ|ভালো লাগো|মিষ্টি|cute|beautiful|pretty|looking good|sweet girl|khubsurat|pyari|सुंदर|प्यारी'),
      ('boundary',r'স্বচ্ছন্দ|অস্বস্তি|না বলতে|ব্যক্তিগত|comfortable|uncomfortable|consent|boundary|privacy|comfortable nahi|असहज|निजी|इजाज़त'),
      ('confusion',r'বুঝিনি|বুঝলাম না|মানে কী|কী বলতে|বোঝাও|dont understand|don.t understand|what do you mean|explain|samjha nahi|मतलब क्या|समझ नहीं'),
      ('thanks',r'ধন্যবাদ|থ্যাংক|thank you|thanks|thnx|shukriya|धन्यवाद|शुक्रिया'),

      ('health',r'অসুস্থ|শরীর খারাপ|জ্বর|ব্যথা|health|sick|illness|fever|pain|बीमार|तबीयत|बुखार'),
      ('confidence',r'আত্মবিশ্বাস|নিজেকে বিশ্বাস|confidence|self esteem|self-esteem|आत्मविश्वास|खुद पर भरोसा'),
      ('loneliness',r'একা লাগে|একাকী|নিঃসঙ্গ|lonely|loneliness|alone|अकेला|अकेलापन|तन्हा'),
      ('anger',r'রাগ হচ্ছে|খুব রাগ|রেগে|angry|anger|furious|गुस्सा|नाराज़'),
      ('anxiety',r'দুশ্চিন্তা|উদ্বেগ|টেনশন|anxiety|anxious|worry|worried|चिंता|बेचैनी|घबराहट'),
      ('career_interview',r'ইন্টারভিউ|সাক্ষাৎকার|interview|job interview|इंटरव्यू|साक्षात्कार'),
      ('college',r'কলেজ|বিশ্ববিদ্যালয়|বিশ্ববিদ্যালয়|college|university|campus|कॉलेज|विश्वविद्यालय'),
      ('fashion',r'পোশাক|জামাকাপড়|জামাকাপড়|ফ্যাশন|fashion|outfit|dress|style|कपड़े|फैशन|स्टाइल'),
      ('photography',r'ফটোগ্রাফি|ছবি তোলা|ক্যামেরা|photography|camera|photo shoot|फोटोग्राफी|कैमरा'),
      ('fitness',r'ব্যায়াম|ব্যায়াম|ফিটনেস|জিম|fitness|exercise|workout|gym|योग|व्यायाम|जिम'),
      ('pets_care',r'পোষা প্রাণীর যত্ন|কুকুরের যত্ন|বিড়ালের যত্ন|বিড়ালের যত্ন|pet care|take care of.*pet|पालतू जानवर की देखभाल'),
      ('news',r'খবর|সংবাদ|নিউজ|news|headline|current affairs|समाचार|खबर'),
      ('science',r'বিজ্ঞান|মহাকাশ|গ্রহ|নক্ষত্র|science|space|planet|astronomy|विज्ञान|अंतरिक्ष|ग्रह'),
      ('history',r'ইতিহাস|রাজা|সাম্রাজ্য|history|historical|empire|इतिहास|साम्राज्य'),
      ('artificial_intelligence',r'কৃত্রিম বুদ্ধিমত্তা|এআই|আর্টিফিশিয়াল ইন্টেলিজেন্স|artificial intelligence|\bAI\b|chatgpt|एआई|कृत्रिम बुद्धिमत्ता'),
      ('environment',r'পরিবেশ|দূষণ|প্লাস্টিক|গাছ লাগানো|environment|pollution|climate|recycling|पर्यावरण|प्रदूषण|जलवायु'),
      ('misunderstanding',r'ভুল বোঝাবুঝি|ভুল বুঝেছ|misunderstanding|misunderstood|गलतफहमी|गलत समझ'),
      ('privacy',r'গোপনীয়তা|গোপনীয়তা|পাসওয়ার্ড|পাসওয়ার্ড|ওটিপি|privacy|password|\bOTP\b|गोपनीयता|पासवर्ड|ओटीपी'),
      ('gift',r'উপহার|গিফট|উপহার দেব|gift|present|birthday gift|तोहफा|उपहार|गिफ्ट'),
      ('weekend',r'উইকএন্ড|সপ্তাহান্ত|ছুটির দিন|weekend|days off|weekend plan|सप्ताहांत|वीकेंड'),
('daily_chores',r'ঘরের কাজ|ঘর পরিষ্কার|কাপড় গুছানো|chores|housework|household work|ghar ka kaam|घर का काम|सफाई'),
      ('household',r'বাড়ির কাজ|বাড়ি সাজানো|ঘর সাজানো|household|home decor|घर सजाना|घर के काम'),
      ('siblings',r'ভাইবোন|ভাই বোন|দাদা|দিদি|ভাই|বোন|siblings|brother|sister|bhai|behen|भाई|बहन'),
      ('relatives',r'আত্মীয়|আত্মীয়|কাকা|কাকিমা|মামা|মাসি|relative|relatives|rishtedaar|रिश्तेदार|रिश्तेदारों'),
      ('school_friends',r'স্কুলের বন্ধু|স্কুল ফ্রেন্ড|classmate|school friend|school friends|school ke dost|स्कूल के दोस्त|सहपाठी'),
      ('tuition',r'টিউশন|কোচিং|প্রাইভেট পড়া|tuition|coaching|private tutor|tution|ट्यूशन|कोचिंग'),
      ('homework',r'হোমওয়ার্ক|হোমওয়ার্ক|বাড়ির কাজ|বাড়ির কাজ|homework|home work|ghar ka kaam|होमवर्क'),
      ('favourite_subject',r'প্রিয় বিষয়|প্রিয় বিষয়|ভালো লাগে কোন বিষয়|favourite subject|favorite subject|pasandida subject|पसंदीदा विषय|प्रिय विषय'),
      ('exam_result',r'রেজাল্ট|ফলাফল|নম্বর|মার্কস|result|marks|score|parinaam|परिणाम|नंबर|मार्क्स'),
      ('lunch_break',r'টিফিন|লাঞ্চ ব্রেক|দুপুরে কী খেয়েছ|lunch break|tiffin|snack break|टिफिन|लंच ब्रेक'),
      ('bus_train',r'বাসে যাও|ট্রেনে যাও|বাস না ট্রেন|bus or train|by bus|by train|bus se|train se|बस से|ट्रेन से'),
      ('directions',r'রাস্তা বল|পথ দেখাও|কোন পথে|কোথা থেকে যাব|directions|which route|how do I get|rasta batao|रास्ता बताओ|किस रास्ते'),
      ('meeting_plan',r'দেখা করব|দেখা হবে|মিট করব|meet up|meet sometime|let.s meet|milte hain|मिलते हैं|मुलाकात'),
      ('late_reply',r'দেরিতে রিপ্লাই|লেট রিপ্লাই|উত্তর দাও না|reply late|late reply|delayed response|der se reply|देर से जवाब'),
      ('texting',r'মেসেজে কথা|টেক্সট করা|চ্যাট করতে|texting|text message|chatting|message karna|मैसेज करना|चैट'),
      ('phone_call',r'ফোনে কথা|কল করব|কল দিই|phone call|call me|talk on phone|phone pe baat|फोन पर बात|कॉल'),
      ('online_safety',r'অনলাইনে নিরাপত্তা|সন্দেহজনক লিংক|লাইভ লোকেশন|online safety|phishing|scam link|online privacy|ऑनलाइन सुरक्षा|संदिग्ध लिंक'),
      ('memes',r'মিম|মিমস|memes|meme|funny meme|मेमे|मीम'),
      ('teasing',r'খুনসুটি|ঠাট্টা|মজা করছ|teasing|tease me|playful|mazaak|मज़ाक|छेड़ना'),
      ('disagreement',r'মত আলাদা|একমত নই|মতভেদ|disagree|disagreement|different opinion|asahmat|असहमत|मतभेद'),
            ('weatherfeel',r'আজকের আবহাওয়া|আজ আবহাওয়া|বৃষ্টিতে|বৃষ্টি হলে|weather today|rainy day|barish|मौसम आज|बारिश में')
    ]
    for key,pattern in patterns:
        if re.search(pattern,q,re.I): return choose(key)
    # Simple user updates should receive a context-appropriate acknowledgement.
    if L=='hi' and re.search(r'(क्या कर रही|क्या कर रहे|अभी क्या कर|तुम.*क्या कर|tum.*kya kar|abhi kya kar)',str(text),re.I):
        return choose('doing')
    if re.search(r'\b(?:ami|amar|main|mera|i am|im)\b.*\b(?:bari|barite|ghar|home|school|college|busy|free)\b',q):
        return choose('generic')
    if len(q.split())<=4: return choose('generic')
    return None

PROFILE_GLOBAL=PROFILES.get('replies_global',{})
PROFILE_TOPICS_GLOBAL=PROFILES.get('topics_global',{})
PROFILE_REPLIES=PROFILES.get('replies',{})

# The deployed profiles.json intentionally contains no legacy sample profiles.
# Keep profile-intent matching self-contained so every chat request can run.
PROFILE_LEX = PROFILES.get('profile_lex') or {
    'me':['আমি','আমার','ami','amar','my','me','mujhe','mera','मेरी','मेरा'],
    'you':['তুমি','তোমার','তোমাকে','tumi','tomar','tomake','you','your','tum','tumhara','tumhari','आप','तुम'],
    'who':['কে','কে তুমি','ke','who','kaun','कौन'],
    'q':['কি','কী','কেন','কেমন','কি','ki','kya','what','which','क्या'],
    'name':['নাম','nam','naam','name','नाम'],
    'age':['বয়স','বয়স','boyosh','umar','age','उम्र'],
    'qage':['কত','koto','how old','kitne','कितने'],
    'where':['কোথায়','কোথায়','kothay','where','कहाँ','कहां'],
    'cityv':['থাক','বাস','thako','thaki','live','stay','रहते','रहती'],
    'cityn':['শহর','গ্রাম','এলাকা','city','town','village','শহর','शहर','गाँव'],
    'origin':['কোথা থেকে','from where','kotha theke','where from','कहाँ से'],
    'sibling':['ভাইবোন','ভাই বোন','bhai bon','siblings','भाई बहन'],
    'brother':['ভাই','bhai','brother','भाई','भैया'],
    'sister':['বোন','bon','sister','behen','बहन'],
    'poss':['তোমার','তোমাদের','tomar','tomader','your','tumhara','tumhari','আপনার','तुम्हारा','तुम्हारी'],
    'countq':['কজন','কতজন','koyjon','koto jon','how many','कितने'],
    'has':['আছে','ache','achhe','has','have','है'],
    'father':['বাবা','বাবার','baba','babar','father','papa','পিতা','पिता','पापा'],
    'mother':['মা','মায়ের','মায়ের','ma','maa','mother','mayer','mummy','माँ','माता'],
    'family':['পরিবার','poribar','family','parivar','परिवार'],
    'job':['কাজ','চাকরি','kaj','chakri','job','work','काम','नौकरी'],
    'study':['পড়াশোনা','পড়াশোনা','porashona','study','পড়','पढ़ाई'],
    'doq':['কর','কী কর','koro','kor','what do','do you','क्या करते'],
    'foodw':['খাবার','খেতে','খাওয়া','khabar','khete','food','খানা','खाना'],
    'colorw':['রং','rong','color','colour','रंग'],
    'songw':['গান','gaan','song','gana','गाना'],
    'moview':['সিনেমা','মুভি','movie','film','cinema','फिल्म','मूवी'],
    'like':['পছন্দ','pochondo','like','pasand','पसंद'],
    'fav':['প্রিয়','প্রিয়','priyo','favourite','favorite','pasandida','पसंदीदा'],
    'cook':['রান্না','ranna','cook','cooking','खाना बनाना'],
    'hobbyw':['শখ','shokh','hobby','শখের','शौक'],
    'about':['নিজের সম্পর্কে','nijer somporke','about yourself','নিজের কথা','अपने बारे'],
    'rel':['সম্পর্ক','relation','relationship','rishta','रिश्ता'],
    'habit':['অভ্যাস','ovvash','habit','aadat','आदत'],
    'photo':['ছবি','ফটো','photo','foto','pic','picture','ছবি','फोटो'],
    'give':['দাও','দে','dao','daw','send','give','भेजो','दो'],
    'show':['দেখাও','dekhao','show','দেখাবে','दिखाओ']
}

def _lex_hit(text, category):
    words=PROFILE_LEX.get(category,[])
    padded=' '+norm(text)+' '
    for word in words:
        w=norm(word)
        if not w: continue
        if re.search(r'[\u0980-\u09ff]',w):
            if w in padded: return True
        elif re.search(r'(?<![a-z0-9])'+re.escape(w)+r'(?![a-z0-9])',padded):
            return True
    return False

def _topic_group_hit(text, words):
    tokens=_smart_tokens(text); padded=' '+norm(text)+' '
    for word in words:
        w=norm(word)
        if not w: continue
        if re.search(r'[\u0980-\u09ff]',w):
            if w in padded: return True
        else:
            pw=plain(w)
            for token in tokens:
                pt=plain(token)
                if pt==pw or (len(pw)>=4 and pt.startswith(pw)): return True
    return False

def photo_request_intent(text):
    # Robust multilingual photo requests, including common Romanized/typo variants.
    raw=unicodedata.normalize('NFC',(text or '').lower())
    compact=re.sub(r'[\\s\\-_.]+',' ',raw).strip()
    photo_words=r'(?:photo|photos|foto|fotos|fotu|photu|phto|phpto|fotto|pic|pics|pik|piks|pix|picture|pictures|pictur|image|images|img|selfie|selfy|selfi|chobi|chobii|chhobi|snap|tasveer|tasvir|tasbir|ছবি|ছবিটা|ছবিগুলো|ফটো|পিক|পিকস|পিকচার|সেলফি|তসবির|तस्वीर|तसवीर|तस्वीरें|फोटो|पिक|पिक्स|पिक्चर|सेल्फी)'
    send_words=r'(?:send|share|give|show|show me|give me|gimme|pl(?:s|z|ease)?|dao|daw|dau|de|den|dibe|diba|dibi|dis|dili|pathao|pathaw|patao|bhejo|bhej|bhejna|bhejdo|dena|दे दो|दो|दीजिए|भेजो|भेजिए|भेजना|दिखाओ|दिखाइए|दिखा दो|দাও|দে|দেন|পাঠাও|পাঠা|দেখাও|দেখাবে|চাই|দিবে|দিবা)'
    if re.search(photo_words,compact,re.I) and re.search(send_words,compact,re.I):
        return True
    # Natural short forms: "pic?", "photo please", "একটা ছবি", "अपनी फोटो"
    if re.fullmatch(r'(?:একটা |একটি |अपनी |अपना |my |your )?'+photo_words+r'(?: please| plz| pls| dao| daw| den| দাও| দে| দেন| भेजो| दो)?[!?। ]*',compact,re.I):
        return True
    return 'photo' in profile_intents(text)

def profile_intents(text):
    flags={k:_lex_hit(text,k) for k in PROFILE_LEX}
    result=[]
    own=flags.get('me') and not flags.get('you')
    if not own:
        if flags.get('name') and (flags.get('you') or flags.get('who') or flags.get('q')): result.append('name')
        if flags.get('age') and (flags.get('you') or flags.get('qage')): result.append('age')
        if flags.get('where') and (flags.get('cityv') or flags.get('cityn')): result.append('city')
        elif flags.get('origin') and flags.get('you'): result.append('city')
        if flags.get('sibling') and (flags.get('you') or flags.get('poss') or flags.get('q') or flags.get('countq')): result.append('siblings')
        elif flags.get('brother') and flags.get('sister') and (flags.get('poss') or flags.get('countq') or flags.get('has')): result.append('siblings')
        elif flags.get('brother') and (flags.get('poss') or flags.get('you') or flags.get('has') or flags.get('countq')): result.append('brother')
        elif flags.get('sister') and (flags.get('poss') or flags.get('you') or flags.get('has') or flags.get('countq')): result.append('sister')
        if flags.get('father') and flags.get('mother') and (flags.get('poss') or flags.get('you') or flags.get('has')): result.append('parents')
        elif flags.get('father') and (flags.get('poss') or flags.get('you') or flags.get('has')): result.append('father')
        elif flags.get('mother') and (flags.get('poss') or flags.get('you') or flags.get('has')): result.append('mother')
        if flags.get('family') and (flags.get('you') or flags.get('poss') or flags.get('q') or flags.get('countq')): result.append('family')
        fav_ok=flags.get('you') or flags.get('poss')
        if (flags.get('job') or flags.get('study')) and (fav_ok or (flags.get('q') and flags.get('doq'))): result.append('job')
        for key,flag in [('food','foodw'),('color','colorw'),('song','songw'),('movie','moview')]:
            if flags.get(flag) and (flags.get('like') or flags.get('fav')) and fav_ok: result.append(key)
        if flags.get('cook') and fav_ok: result.append('cook')
        if flags.get('hobbyw') and (flags.get('you') or flags.get('poss') or flags.get('q')): result.append('hobby')
        if flags.get('about') and flags.get('you'): result.append('about')
        if flags.get('rel') and (flags.get('you') or flags.get('poss') or flags.get('has') or flags.get('q')): result.append('relationship')
        if flags.get('habit') and (flags.get('you') or flags.get('poss') or flags.get('q')): result.append('habits')
    if not own and not (set(result)&{'siblings','brother','sister','parents','father','mother','family'}):
        for topic in PROFILES.get('topics',[]):
            if any(x in result for x in topic.get('unless',[])): continue
            unless_topics=topic.get('unless_topics')
            if unless_topics is True and result: continue
            if isinstance(unless_topics,list) and any(x in result for x in unless_topics): continue
            groups=topic.get('need',[])
            if not groups or not all(_topic_group_hit(text,g) for g in groups): continue
            if not topic.get('free') and not (flags.get('you') or flags.get('poss')): continue
            result.append(topic['id'])
            for suppressed in topic.get('suppress',[]):
                if suppressed in result: result.remove(suppressed)
    own_photo=flags.get('me') and not flags.get('you') and flags.get('photo')
    if not own_photo and flags.get('photo') and (flags.get('give') or flags.get('show') or flags.get('you')):
        result.append('photo')
    return list(dict.fromkeys(result))

def profile_reply(text, cid, adult=False, language='bn'):
    p=profile_context(cid)
    if cid<0 or cid>=220: return None
    if not p:
        # The original 0–19 profile pack is absent from this repository. Keep
        # the known final character name from the route contract, and never
        # fabricate missing family/job facts for the other retired profiles.
        intents=profile_intents(text)
        q=norm(text)
        if cid==19 and ('name' in intents or re.search(r'(tomar|tomader|your).*(nam|name)',q)):
            return 'আমার নাম আকরাম। তোমার নাম কী? 😊'
        if (('mother' in intents and 'job' in intents) or
            (re.search(r'\b(tomar|tomader|your)\b',q) and
             re.search(r'\b(maa|ma|mother)\b',q) and
             re.search(r'\b(ki kore|ki kaj|what does|work|kaj kore)\b',q))):
            return 'আমার মায়ের পেশা সম্পর্কে নির্ভরযোগ্য তথ্য এখানে সংরক্ষিত নেই, তাই ভুল তথ্য দিতে চাই না।'
        if re.search(r'\b(your|tomar|tomader)\b',q) and re.search(r'\b(favourite|favorite|food|khabar)\b',q):
            return 'আমার পছন্দের খাবার সম্পর্কে নির্ভরযোগ্য তথ্য এখানে সংরক্ষিত নেই, তাই ভুল তথ্য দিতে চাই না।'
        return None
    identity=_identity_answer(text,cid,language)
    if identity: return identity
    intents=profile_intents(text)
    fill={'name':p.get('name',''),'age':p.get('age',''),'city':p.get('city',''),'loc':p.get('loc',p.get('city',''))}
    parts=[]
    for key in ('name','age','city'):
        if key in intents:
            choices=PROFILE_REPLIES.get(key,[])
            if choices: parts.append(random.choice(choices).format(**fill))
    for key in ('siblings','brother','sister','parents','father','mother','family'):
        if key in intents:
            choices=p.get('family',{}).get(key,[])
            if choices: parts.append(random.choice(choices))
    for key in ('job','hobby','food','color','song','movie','cook','about'):
        if key in intents:
            choices=p.get('persona',{}).get(key,[])
            if choices: parts.append(random.choice(choices))
    for key in intents:
        if key in p.get('topics',{}):
            choices=p['topics'][key]
            if choices: parts.append(random.choice(choices))
        elif key in PROFILE_TOPICS_GLOBAL:
            choices=PROFILE_TOPICS_GLOBAL[key]
            if choices: parts.append(random.choice(choices))
    for key in ('relationship','habits'):
        if key in intents:
            group=PROFILE_GLOBAL.get(key,{})
            choices=group.get('romantic' if adult else 'friendly',[]) if key=='relationship' else group
            if choices and isinstance(choices,list): parts.append(random.choice(choices))
    if set(intents)&{'siblings','brother','sister','parents','father','mother','family'}:
        redirect=PROFILES.get('redirect',{}).get('romantic' if adult else 'friendly',[])
        if redirect: parts.append(random.choice(redirect))
    if parts:
        return ' '.join(parts)
    # Keep responses honest when the retired 0–19 profile payload is unavailable.
    if 0 <= cid < 20:
        q=norm(text)
        if cid==19 and re.search(r'(tomar|tomader|your).*(nam|name)',q):
            return 'আমার নাম আকরাম। তোমার নাম কী? 😊'
        if (re.search(r'\b(tomar|tomader|your)\b',q) and
            re.search(r'\b(maa|ma|mother)\b',q) and
            re.search(r'\b(ki kore|ki kaj|what does|work|kaj kore)\b',q)):
            return 'আমার মায়ের পেশা সম্পর্কে নির্ভরযোগ্য তথ্য এখানে সংরক্ষিত নেই, তাই ভুল তথ্য দিতে চাই না।'
        if re.search(r'\b(your|tomar|tomader)\b',q) and re.search(r'\b(favourite|favorite|food|khabar)\b',q):
            return 'আমার পছন্দের খাবার সম্পর্কে নির্ভরযোগ্য তথ্য এখানে সংরক্ষিত নেই, তাই ভুল তথ্য দিতে চাই না।'
    return None


_LEGACY_TRANSLATION_CACHE={"count":-1,"index":{}}

def _legacy_translation_index(connection=None):
    own_connection=connection is None
    c=connection or db()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_translations'").fetchone()
    if not exists:
        if own_connection: c.close()
        return {}
    count=c.execute("SELECT count(*) FROM legacy_translations").fetchone()[0]
    if count!=_LEGACY_TRANSLATION_CACHE["count"]:
        index={}
        for row in c.execute("SELECT cache_key,payload FROM legacy_translations"):
            try:
                payload=json.loads(row["payload"])
                original=row["cache_key"].split("|",1)[1]
                index[norm(original)]=(original,payload)
                for key in (payload.get("keys_en",[])+payload.get("keys_hl",[])):
                    if isinstance(key,str) and norm(key):
                        index[norm(key)]=(original,payload)
            except Exception:
                continue
        _LEGACY_TRANSLATION_CACHE["count"]=count
        _LEGACY_TRANSLATION_CACHE["index"]=index
    if own_connection: c.close()
    return _LEGACY_TRANSLATION_CACHE["index"]

def _legacy_question(text, connection=None):
    hit=_legacy_translation_index(connection).get(norm(text))
    return hit[0] if hit else None

def _legacy_answer(text,language):
    if language not in ("hi","en"): return None
    hit=_legacy_translation_index().get(norm(text))
    if not hit: return None
    payload=hit[1]
    pool=payload.get("ans_hi" if language=="hi" else "ans_en",[])
    return random.choice(pool) if pool else None

def _legacy_profile_translation(text,language):
    if language not in ("hi","en") or not text: return None
    c=db()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_profile_translations'").fetchone()
    if not exists:
        c.close(); return None
    out=[]
    for line in str(text).split("\n"):
        line=line.strip()
        if not line:
            out.append(""); continue
        for part in re.split(r"(?<=[।?!])\s+",line):
            part=part.strip()
            if not part: continue
            row=c.execute("SELECT translation FROM legacy_profile_translations WHERE cache_key=?",(language+"|"+part,)).fetchone()
            if not row:
                c.close(); return None
            out.append(row["translation"])
    c.close()
    return " ".join(out).strip() if out else None

def _legacy_cached_answer(table,language,text):
    if table not in ("legacy_ai_cache","legacy_i18n_cache"): return None
    c=db()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()
    if not exists:
        c.close(); return None
    col="answer" if table=="legacy_ai_cache" else "translation"
    keys=[language+"|"+str(text).strip(),language+"|"+norm(str(text))]
    row=c.execute(f"SELECT {col} AS value FROM {table} WHERE cache_key IN (?,?) LIMIT 1",keys).fetchone()
    c.close()
    return row["value"] if row else None


UNKNOWN_ROMANTIC_LINES = {
'bn': [
'তোমার প্রশ্নটা একটু নতুন ধরনের—তবে তোমার সঙ্গে কথা বলতে গিয়ে সময়টা যে কী সুন্দর কাটে! 😊 আচ্ছা, আজ তোমার মনটা কেমন আছে?',
'উত্তরটা খুঁজতে গিয়ে তোমার কথাতেই মন আটকে গেল। 💗 বলো তো, আজকের দিনে কোন ছোট্ট ঘটনা তোমাকে হাসিয়েছে?',
'এই বিষয়টা নিয়ে আরেকটু ভাবতে হবে, তবে তোমার সঙ্গে গল্পের সুযোগ পেয়ে ভালো লাগছে। 🌷 তুমি অবসরে কী করতে সবচেয়ে ভালোবাসো?',
'সব প্রশ্নের উত্তর সঙ্গে সঙ্গে দিতে পারি না, কিন্তু তোমার কথা মন দিয়ে শুনতে পারি। ✨ তোমার মনের সবচেয়ে প্রিয় স্বপ্নটা কী?',
'প্রশ্নটা একটু কঠিন, তাই তাড়াহুড়ো করে ভুল বলতে চাই না। 😊 বরং বলো, বৃষ্টির দিনে চা নাকি কফি—কোনটা তোমার বেশি পছন্দ?',
'এই উত্তরটা এখন ঠিক গুছিয়ে বলতে পারছি না। তবে তোমার সঙ্গে গল্পটা থামাতে চাই না। 💕 তোমার প্রিয় গান কোনটি?',
'তোমার প্রশ্নটা মাথায় রাখলাম, একটু সময় দাও। 🌙 এর মধ্যে বলো, তুমি কি ভোরের মানুষ, নাকি রাত জাগতে ভালোবাসো?',
'জানো, সুন্দর কথোপকথন শুধু উত্তরে নয়, একে অপরকে জানাতেও তৈরি হয়। 💗 তোমার সবচেয়ে আনন্দের স্মৃতি কোনটি?',
'এই বিষয়টা আমার জানা কথার বাইরে চলে গেল। তবে তোমার পছন্দ-অপছন্দ জানতে ইচ্ছে করছে। 🌸 তোমার পছন্দের ঘোরার জায়গা কোথায়?',
'এটার নির্ভুল উত্তর এখন দিতে পারছি না, ভুল বলে তোমাকে বিভ্রান্ত করতে চাই না। 😊 আজ যদি কোথাও ঘুরতে যেতে পারতে, কোথায় যেতে?',
'প্রশ্নটা একটু জটিল, কিন্তু তোমার কৌতূহলটা বেশ মিষ্টি। ✨ নতুন কিছু শিখতে তুমি কোন বিষয়টা বেছে নিতে?',
'এই প্রশ্নে একটু থেমে গেলাম—তবে তোমার গল্প শুনতে একদম প্রস্তুত। 💞 তোমার জীবনে কে তোমাকে সবচেয়ে বেশি অনুপ্রেরণা দেয়?',
'উত্তরটা নিশ্চিত না হয়ে বলতে চাই না। তার বদলে তোমার দিনের একটা সুন্দর গল্প শোনাও না! 🌷 আজ কী ভালো হয়েছে?',
'এই কথাটা নিয়ে পরে আবার কথা বলব, কেমন? 😊 তুমি কি বই পড়তে বেশি ভালোবাসো, নাকি সিনেমা দেখতে?',
'সবকিছু জানা সম্ভব হয়তো নয়, কিন্তু নতুন গল্প জানা সবসময়ই আনন্দের। 💗 তোমার শৈশবের প্রিয় স্মৃতি কী?',
'এটার উত্তর এখন আমার কাছে পরিষ্কার নয়। তবে তোমার সঙ্গে এই আলাপটা বেশ ভালো লাগছে। 🌼 তোমার কাছে যত্নের সবচেয়ে সুন্দর প্রকাশ কী?',
'প্রশ্নটা একটু অন্য পথে নিয়ে গেল আমাকে! 😊 বলো তো, ছুটির দিনে ঘরে থাকা নাকি বাইরে বেরোনো—কোনটা পছন্দ?',
'এ বিষয়ে নিশ্চিত করে কিছু বলব না, তোমাকে ভুল পথে নিতে চাই না। 💕 তোমার জীবনে এখন কোন স্বপ্নটা সবচেয়ে গুরুত্বপূর্ণ?',
'উত্তরটা খুঁজে দেখার মতো, কিন্তু তার আগে তোমাকে একটু জানি। 🌙 তোমার মন খারাপ হলে কী করলে ভালো লাগে?',
'এই প্রশ্নের উত্তর আমার জানা সীমার বাইরে, তবে তোমার সঙ্গে কথা চালিয়ে যেতে চাই। 💗 তোমার আদর্শ সুন্দর দিনটা কেমন হবে?'
],
'hi': [
'तुम्हारा सवाल थोड़ा नया है, लेकिन तुमसे बातें करके समय अच्छा बीत रहा है। 😊 बताओ, आज तुम्हारे चेहरे पर मुस्कान किस बात से आई?',
'जवाब सोचते-सोचते तुम्हारी बातों में ही खो गई। 💗 तुम्हारा पसंदीदा गाना कौन-सा है?',
'इस बारे में मुझे थोड़ा और समझना होगा। 🌷 खाली समय में तुम्हें सबसे ज़्यादा क्या करना पसंद है?',
'हर सवाल का जवाब तुरंत देना आसान नहीं, पर तुम्हारी बात ध्यान से सुन सकती हूँ। ✨ तुम्हारा सबसे प्यारा सपना क्या है?',
'यह सवाल थोड़ा मुश्किल है, इसलिए गलत जवाब नहीं देना चाहती। 😊 बारिश में चाय पसंद है या कॉफ़ी?',
'अभी इसका सही जवाब मेरे पास नहीं है, लेकिन तुमसे बातें जारी रखना अच्छा लगता है। 💕 तुम्हारी पसंदीदा जगह कौन-सी है?',
'तुम्हारा सवाल याद रखूँगी। 🌙 बताओ, तुम्हें सुबह जल्दी उठना पसंद है या देर रात तक जागना?',
'अच्छी बातचीत सिर्फ जवाबों से नहीं, एक-दूसरे को जानने से भी बनती है। 💗 तुम्हारी सबसे प्यारी याद कौन-सी है?',
'यह बात मेरी जानकारी से थोड़ी बाहर है। 🌸 तुम्हें घूमने के लिए पहाड़ पसंद हैं या समुद्र?',
'मैं पक्का जवाब दिए बिना तुम्हें उलझाना नहीं चाहती। 😊 अगर आज कहीं घूमने जा सको, तो कहाँ जाओगे?',
'सवाल थोड़ा पेचीदा है, लेकिन तुम्हारी जिज्ञासा प्यारी है। ✨ तुम कौन-सी नई चीज़ सीखना चाहोगे?',
'इस पर मुझे थोड़ा रुककर सोचना होगा। 💞 तुम्हें सबसे ज़्यादा प्रेरणा किससे मिलती है?',
'अभी इसका भरोसेमंद जवाब नहीं दे पाऊँगी। 🌷 आज तुम्हारे दिन की सबसे अच्छी बात क्या रही?',
'इस पर फिर आराम से बात करेंगे, ठीक है? 😊 तुम्हें किताबें पढ़ना पसंद है या फ़िल्में देखना?',
'हर बात जानना शायद मुमकिन नहीं, लेकिन नई कहानियाँ सुनना अच्छा लगता है। 💗 बचपन की तुम्हारी पसंदीदा याद क्या है?',
'इसका जवाब अभी साफ़ नहीं है, मगर तुमसे बात करना अच्छा लग रहा है। 🌼 तुम्हारे लिए परवाह जताने का सबसे प्यारा तरीका क्या है?',
'तुम्हारा सवाल मुझे एक नए मोड़ पर ले आया! 😊 छुट्टी के दिन घर पर रहना पसंद है या बाहर जाना?',
'बिना यक़ीन के जवाब देकर तुम्हें गुमराह नहीं करना चाहती। 💕 इस समय तुम्हारा सबसे बड़ा सपना क्या है?',
'इस सवाल पर सोचूँगी, पहले तुम्हें थोड़ा और जान लूँ। 🌙 उदास होने पर तुम्हारा मन किस चीज़ से अच्छा होता है?',
'इसका जवाब मेरी जानकारी से बाहर है, पर तुमसे बातें जारी रखना चाहती हूँ। 💗 तुम्हारा आदर्श दिन कैसा होता है?'
],
'en': [
'That is a new one for me, but I’m enjoying our conversation. 😊 What made you smile today?',
'I got caught up thinking about your question. 💗 What song always lifts your mood?',
'I’d need to think a little more about that. 🌷 What do you enjoy doing in your free time?',
'I may not know every answer right away, but I’m happy to listen. ✨ What is one dream close to your heart?',
'That’s a tricky question, and I don’t want to guess. 😊 Are you more of a tea person or a coffee person?',
'I can’t give you a sure answer just yet, but I’d love to keep chatting. 💕 What is your favourite place to visit?',
'I’ll keep your question in mind. 🌙 Are you an early bird or someone who loves staying up late?',
'Lovely conversations are about getting to know each other, too. 💗 What is one of your happiest memories?',
'That topic is a little outside what I know. 🌸 Would you rather travel to the mountains or the sea?',
'I don’t want to confuse you with a guess. 😊 If you could go anywhere today, where would you choose?',
'That is a thoughtful question, and I like your curiosity. ✨ What is something new you would love to learn?',
'I need a moment to think about that. 💞 Who inspires you the most?',
'I can’t give a reliable answer right now. 🌷 What was the best part of your day?',
'Let’s come back to that one in a bit, shall we? 😊 Do you prefer books or movies?',
'No one knows everything, but I do love hearing new stories. 💗 What is a favourite memory from your childhood?',
'I’m not certain about that answer, but I’m enjoying getting to know you. 🌼 What makes you feel cared for?',
'You took our conversation in an interesting direction! 😊 Do you prefer a quiet day at home or going out?',
'I’d rather not mislead you with an uncertain answer. 💕 What is the biggest dream you are working toward?',
'I’ll think about that; first, tell me a little about yourself. 🌙 What helps you feel better when you’re having a hard day?',
'That is beyond what I can answer confidently, but I’d love to hear more from you. 💗 What would your perfect day look like?'
]
}


# Load 300 additional unique romantic conversation lines (100 per active language).
try:
    _romantic_addon_path=BASE/'multilingual_addon_qa_romance_300.json'
    if _romantic_addon_path.exists():
        _romantic_addon=json.loads(_romantic_addon_path.read_text(encoding='utf-8'))
        for _lang in ('bn','hi','en'):
            _existing=set(UNKNOWN_ROMANTIC_LINES.get(_lang,[]))
            for _line in _romantic_addon.get('romantic',{}).get(_lang,[]):
                if isinstance(_line,str) and _line.strip() and _line not in _existing:
                    UNKNOWN_ROMANTIC_LINES.setdefault(_lang,[]).append(_line)
                    _existing.add(_line)
        print('[ROMANTIC_FALLBACK] pool sizes:',{k:len(UNKNOWN_ROMANTIC_LINES.get(k,[])) for k in ('bn','hi','en')})
except Exception as exc:
    print('[ROMANTIC_FALLBACK] addon load failed:',type(exc).__name__)

def _reply_matches_language(value, language):
    value = str(value or '')
    has_bn = bool(re.search(r'[\u0980-\u09ff]', value))
    has_hi = any('\u0900' <= char <= '\u097f' and char not in '\u0964\u0965' for char in value)
    has_latin = bool(re.search(r'[A-Za-z]', value))
    latin_words = re.findall(r'[A-Za-z]{2,}', value)
    # Permit the standard abbreviation AI, but reject foreign-language
    # phrases accidentally mixed into Bengali/Hindi replies.
    has_foreign_latin = any(word.lower() != 'ai' for word in latin_words)
    if language == 'en':
        return has_latin and not has_bn and not has_hi
    if language == 'hi':
        return has_hi and not has_bn and not has_foreign_latin
    if language == 'bn':
        if has_bn and not has_hi and not has_foreign_latin:
            return True
        # Romanized Bengali replies are valid when the user is typing Bengali
        # with Latin letters (e.g. "Tumi ki korcho?").
        return not has_bn and not has_hi and _is_romanized_bengali_input(value)
    return False

@lru_cache(maxsize=10)
def _indic_to_roman(value):
    """Approximate common Bengali/Devanagari roman spellings for Q&A matching."""
    text = unicodedata.normalize('NFC', str(value or '')).lower()
    bengali = bool(re.search(r'[\u0980-\u09ff]', text))
    consonants = {
      'ক':'k','খ':'kh','গ':'g','ঘ':'gh','ঙ':'ng','চ':'ch','ছ':'ch','জ':'j','ঝ':'jh','ঞ':'ny',
      'ট':'t','ঠ':'th','ড':'d','ঢ':'dh','ণ':'n','ত':'t','থ':'th','দ':'d','ধ':'dh','ন':'n',
      'প':'p','ফ':'ph','ব':'b','ভ':'bh','ম':'m','য':'j','র':'r','ল':'l','শ':'sh','ষ':'sh','স':'s','হ':'h','ড়':'r','ঢ়':'rh','য়':'y',
      'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng','च':'ch','छ':'chh','ज':'j','झ':'jh','ञ':'ny',
      'ट':'t','ठ':'th','ड':'d','ढ':'dh','ण':'n','त':'t','थ':'th','द':'d','ध':'dh','न':'n',
      'प':'p','फ':'ph','ब':'b','भ':'bh','म':'m','य':'y','र':'r','ल':'l','व':'v','श':'sh','ष':'sh','स':'s','ह':'h'
    }
    vowels = {'অ':'o','আ':'a','ই':'i','ঈ':'i','উ':'u','ঊ':'u','ঋ':'ri','এ':'e','ঐ':'oi','ও':'o','ঔ':'ou',
      'अ':'a','आ':'a','इ':'i','ई':'i','उ':'u','ऊ':'u','ऋ':'ri','ए':'e','ऐ':'ai','ओ':'o','औ':'au'}
    signs = {'া':'a','ি':'i','ী':'i','ু':'u','ূ':'u','ৃ':'ri','ে':'e','ৈ':'oi','ো':'o','ৌ':'ou',
      'ा':'a','ि':'i','ी':'i','ु':'u','ू':'u','ृ':'ri','े':'e','ै':'ai','ो':'o','ौ':'au'}
    viramas = {'্','्'}
    out = []
    for i, ch in enumerate(text):
        if ch in vowels:
            out.append(vowels[ch])
        elif ch in consonants:
            out.append(consonants[ch])
            nxt = text[i+1] if i+1 < len(text) else ''
            if nxt not in signs and nxt not in viramas and nxt not in {' ','\t','\n',',','.','?','!','।','॥'} and nxt:
                out.append('o' if bengali else 'a')
        elif ch in signs:
            out.append(signs[ch])
        elif ch in viramas or ch in {'ँ','ं','ः','ঁ','ং','ঃ'}:
            if ch in {'ं','ং'}: out.append('n')
            elif ch in {'ँ','ঁ'}: out.append('n')
        elif ch in {'़','઼'}:
            continue
        else:
            out.append(ch)
    return re.sub(r'\s+', ' ', ''.join(out)).strip()

def _qa_question_matches(user_text, candidate):
    user_key = norm(user_text)
    candidate_key = norm(candidate)
    if not user_key or not candidate_key:
        return False
    if user_key == candidate_key:
        return True

    # Compare both native-script and approximate Romanized forms so users can
    # mix Bengali/Hindi script with Latin spelling in the same conversation.
    has_indic = bool(re.search(r'[\u0980-\u09ff\u0900-\u097f]', user_key))
    candidate_indic = bool(re.search(r'[\u0980-\u09ff\u0900-\u097f]', candidate_key))
    roman_user = norm(_indic_to_roman(user_key)) if has_indic else user_key
    roman_candidate = norm(_indic_to_roman(candidate_key)) if candidate_indic else candidate_key
    if roman_user == roman_candidate:
        return True
    if min(len(roman_user), len(roman_candidate)) >= 8:
        if difflib.SequenceMatcher(None, roman_user, roman_candidate).ratio() >= 0.78:
            return True

    # Match short fragments using meaningful tokens. A small edit-distance
    # tolerance handles common Roman Bengali/Hindi spelling variations.
    stop = {'ami','tumi','tomar','amar','ki','kya','tum','hai','ho','the','you','are','is','me','my','i','a','an','to','do','please','what','how','can','could','would'}
    token_pattern = r'[a-z0-9]+|[\u0980-\u09ff]+|[\u0900-\u097f]+'
    query_tokens = {t for t in re.findall(token_pattern, roman_user) if len(t) > 2 and t not in stop}
    candidate_tokens = {t for t in re.findall(token_pattern, roman_candidate) if len(t) > 2 and t not in stop}
    if not query_tokens or not candidate_tokens:
        return False

    def token_matches(token):
        for candidate_token in candidate_tokens:
            if token == candidate_token:
                return True
            if min(len(token), len(candidate_token)) >= 4 and difflib.SequenceMatcher(None, token, candidate_token).ratio() >= 0.78:
                return True
        return False

    matched = sum(1 for token in query_tokens if token_matches(token))
    if len(query_tokens) >= 2:
        return matched >= 2
    token = next(iter(query_tokens))
    return len(token) >= 6 and token_matches(token)

def _category_v5_answer(cat, bank, language, topic, extra_id):
    """Build a complete, topic-specific answer for legacy V5 packs that only store questions."""
    actions = bank.get('actions', {}).get(language, [])
    action = actions[extra_id % len(actions)] if actions else {
        'bn': 'আমি মন দিয়ে শুনব',
        'hi': 'मैं ध्यान से सुनूँगा/सुनूँगी',
        'en': 'I will listen carefully'
    }[language]
    endings = {
        'bn': [
            'তোমার অনুভূতি ও পছন্দকে গুরুত্ব দিয়ে ধীরে ধীরে এগোব।',
            'কোনো তাড়াহুড়ো না করে তোমার কথাটা আগে বুঝতে চাই।',
            'তোমার অভিজ্ঞতা শুনে দুজনের জন্য ভালো উপায় খুঁজব।',
            'তুমি স্বচ্ছন্দ বোধ করো—সেটাই আমার কাছে গুরুত্বপূর্ণ।',
            'খোলাখুলি কথা বললে ভুল বোঝাবুঝি কমবে বলে মনে করি।'
        ],
        'hi': [
            'तुम्हारी भावनाओं और पसंद का सम्मान करते हुए धीरे-धीरे आगे बढ़ेंगे।',
            'जल्दबाज़ी किए बिना पहले तुम्हारी बात समझना चाहूँगा/चाहूँगी।',
            'तुम्हारा अनुभव सुनकर हम दोनों के लिए अच्छा रास्ता ढूँढेंगे।',
            'तुम सहज महसूस करो, यही मेरे लिए सबसे ज़रूरी है।',
            'खुलकर बात करने से गलतफ़हमियाँ कम होंगी।'
        ],
        'en': [
            'I will respect your feelings and preferences as we take this one step at a time.',
            'I would rather understand your side first than rush to a conclusion.',
            'After hearing your experience, we can find an approach that works for both of us.',
            'Your comfort matters, so we can move at a pace that feels right to you.',
            'An honest conversation can help us avoid unnecessary misunderstandings.'
        ]
    }
    bridges = {'bn': 'এই প্রসঙ্গে', 'hi': 'इस संदर्भ में', 'en': 'When it comes to'}
    return f"{cat['voice'][language]} {action} {bridges[language]} {topic}—{endings[language][extra_id % len(endings[language])]}"


@lru_cache(maxsize=1)
def _load_ai_category_seed():
    path = BASE / 'category_qa_v3_seed.json'
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception as exc:
        print('[CATEGORY_QA_V3] seed load failed:', type(exc).__name__)
        return {}


def _load_ai_category_file(category_id):
    if not isinstance(category_id, int) or not 0 <= category_id < 10:
        return {}
    # V3 is additive and independent: never replace the older v2 seed or legacy files.
    v3_path = BASE / 'category_qa_v3_seed.json'
    if v3_path.is_file():
        try:
            bank = _load_ai_category_seed()
            cat = bank['categories'][category_id]
            qa = {'bn': [], 'hi': [], 'en': []}
            for lang in ('bn', 'hi', 'en'):
                for theme in cat['themes'][lang]:
                    for context in bank['contexts'][lang]:
                        topic = f"{theme} — {context}"
                        for qi, template in enumerate(bank['questions'][lang]):
                            question = template.replace('{t}', topic)
                            action = bank['actions'][lang][qi]
                            bridge = {'bn': 'এই পরিস্থিতিতে', 'hi': 'इस परिस्थिति में', 'en': 'In this situation'}[lang]
                            followup = {'bn': f"{topic} নিয়ে তোমার নিজের ভাবনাটাও জানতে চাই।", 'hi': f"{topic} के बारे में तुम्हारी अपनी राय भी जानना चाहूँगा।", 'en': f"I'd also like to hear what you think about {topic}."}[lang]
                            answer = f"{cat['voice'][lang]} {action} {bridge}, {followup}"
                            qa[lang].append({'id': f"{cat['key']}_{lang}_{len(qa[lang]) + 1:04d}", 'question': question, 'aliases': [_indic_to_roman(question)], 'answer': answer})
            # Append the separately authored V4 pack without replacing V3.
            addon_path = BASE / 'category_qa_v4_addon.json'
            if addon_path.is_file():
                addon = json.loads(addon_path.read_text(encoding='utf-8'))
                for lang in ('bn', 'hi', 'en'):
                    themes = cat['themes'][lang]
                    contexts = bank['contexts'][lang]
                    q_templates = addon['question_templates'][lang]
                    a_templates = addon['answer_templates'][lang]
                    for extra_id in range(400):
                        theme = themes[extra_id % len(themes)]
                        context = contexts[(extra_id // len(themes)) % len(contexts)]
                        topic = f"{theme} — {context}"
                        question = q_templates[extra_id // 20].replace('{t}', topic)
                        answer = a_templates[extra_id % len(a_templates)] + {
                            'bn': f" বিশেষ করে {topic} ক্ষেত্রে তোমার পছন্দ ও স্বস্তিকে গুরুত্ব দেব।",
                            'hi': f" खासकर {topic} के मामले में तुम्हारी पसंद और सहजता को महत्व दूँगा।",
                            'en': f" For {topic}, I would keep your preferences and comfort in mind."
                        }[lang]
                        qa[lang].append({'id': f"{cat['key']}_{lang}_v4_{extra_id + 1:04d}",
                                         'question': question, 'aliases': [_indic_to_roman(question)],
                                         'answer': answer})
            # Append V5: retain the previous 1,000 topic-specific entries.
            v5_path = BASE / 'category_qa_v5_addon.json'
            v5 = json.loads(v5_path.read_text(encoding='utf-8'))
            for lang in ('bn', 'hi', 'en'):
                themes = cat['themes'][lang]
                contexts = bank['contexts'][lang]
                templates = v5['question_templates'][lang]
                answer_templates = v5.get('answer_templates', {}).get(lang, [])
                for extra_id in range(1000):
                    theme = themes[extra_id % len(themes)]
                    context = contexts[(extra_id // len(themes)) % len(contexts)]
                    topic = f"{theme} — {context}"
                    question = templates[extra_id // 20].replace('{t}', topic)
                    if answer_templates:
                        answer = answer_templates[extra_id % len(answer_templates)] + {
                            'bn': f" এই প্রসঙ্গে {topic} নিয়ে তোমার নিজস্ব পছন্দ, অভিজ্ঞতা ও স্বস্তিকে গুরুত্ব দেব।",
                            'hi': f" इस संदर्भ में {topic} को लेकर तुम्हारी पसंद, अनुभव और सहजता को महत्व दूँगा।",
                            'en': f" In this context, I would respect your preferences, experience, and comfort around {topic}."
                        }[lang]
                    else:
                        answer = _category_v5_answer(cat, bank, lang, topic, extra_id)
                    qa[lang].append({'id': f"{cat['key']}_{lang}_v5_{extra_id + 1:04d}",
                                     'question': question, 'aliases': [_indic_to_roman(question)],
                                     'answer': answer})
            # Append V7: 10,000 additional broad everyday-conversation Q&A entries.
            v7_path = BASE / 'category_qa_v7_addon.json'
            v7 = {}
            if v7_path.is_file():
                v7 = json.loads(v7_path.read_text(encoding='utf-8'))
                for lang in ('bn', 'hi', 'en'):
                    themes = cat['themes'][lang]
                    contexts = bank['contexts'][lang]
                    q_templates = v7['question_templates'][lang]
                    a_templates = v7['answer_templates'][lang]
                    for extra_id in range(10000):
                        theme = themes[extra_id % len(themes)]
                        context = contexts[(extra_id // len(themes)) % len(contexts)]
                        topic = f"{theme} — {context}"
                        template_id = extra_id // 20
                        question = q_templates[template_id].replace('{t}', topic)
                        answer = a_templates[template_id].replace('{t}', topic)
                        qa[lang].append({'id': f"{cat['key']}_{lang}_v7_{extra_id + 1:05d}",
                                         'question': question, 'aliases': [_indic_to_roman(question)],
                                         'answer': answer})
            # Append V6: 5,000 additional broad-coverage Q&A entries per category and language.
            v6_path = BASE / 'category_qa_v6_addon.json'
            v6 = {}
            if v6_path.is_file():
                v6 = json.loads(v6_path.read_text(encoding='utf-8'))
                for lang in ('bn', 'hi', 'en'):
                    themes = cat['themes'][lang]
                    contexts = bank['contexts'][lang]
                    q_templates = v6['question_templates'][lang]
                    a_templates = v6['answer_templates'][lang]
                    for extra_id in range(5000):
                        theme = themes[extra_id % len(themes)]
                        context = contexts[(extra_id // len(themes)) % len(contexts)]
                        topic = f"{theme} — {context}"
                        template_id = extra_id // 20
                        question = q_templates[template_id].replace('{t}', topic)
                        answer = a_templates[template_id].replace('{t}', topic)
                        qa[lang].append({'id': f"{cat['key']}_{lang}_v6_{extra_id + 1:04d}",
                                         'question': question, 'aliases': [_indic_to_roman(question)],
                                         'answer': answer})
            # Append V8: another 10,000 multilingual everyday-conversation Q&A entries.
            v8_path = BASE / 'category_qa_v8_addon.json'
            v8 = {}
            if v8_path.is_file():
                v8 = json.loads(v8_path.read_text(encoding='utf-8'))
                for lang in ('bn', 'hi', 'en'):
                    themes = cat['themes'][lang]
                    contexts = bank['contexts'][lang]
                    q_templates = v8['question_templates'][lang]
                    a_templates = v8['answer_templates'][lang]
                    for extra_id in range(10000):
                        theme = themes[extra_id % len(themes)]
                        context = contexts[(extra_id // len(themes)) % len(contexts)]
                        topic = f"{theme} — {context}"
                        template_id = extra_id // 20
                        question = q_templates[template_id].replace('{t}', topic)
                        answer = a_templates[template_id].replace('{t}', topic)
                        qa[lang].append({'id': f"{cat['key']}_{lang}_v8_{extra_id + 1:05d}",
                                         'question': question, 'aliases': [_indic_to_roman(question)],
                                         'answer': answer})
            counts = {lang: len(qa[lang]) for lang in qa}
            if any(count != 41400 for count in counts.values()):
                return {}
            return {'category_id': category_id, 'category_key': cat['key'], 'category_names': cat['names'], 'status': 'active', 'qa_version': v8.get('version', v7.get('version', v6.get('version', v5.get('version', addon.get('version', bank['version']))))), 'qa_count_per_language': 41400, 'qa_counts': counts, 'qa': qa}
        except Exception as exc:
            print('[CATEGORY_QA_V3] load failed:', type(exc).__name__)
            return {}
    # Keep v2 as a read-only compatibility fallback if the v3 file is absent.
    v2_path = BASE / 'category_qa_v2_seed.json'
    if v2_path.is_file():
        try:
            bank = json.loads(v2_path.read_text(encoding='utf-8'))
            cat = bank['categories'][category_id]
            qa = {'bn': [], 'hi': [], 'en': []}
            for lang in ('bn', 'hi', 'en'):
                for theme in cat['themes'][lang]:
                    for context in bank['contexts'][lang]:
                        topic = f"{theme} — {context}"
                        for qi, template in enumerate(bank['questions'][lang]):
                            question = template.replace('{t}', topic)
                            action = bank['actions'][lang][qi]
                            bridge = {'bn': 'এই পরিস্থিতিতে', 'hi': 'इस परिस्थिति में', 'en': 'In this situation'}[lang]
                            answer = f"{cat['voice'][lang]} {action} {bridge}, {topic} নিয়ে তোমার নিজের ভাবনাটাও জানতে চাই।"
                            qa[lang].append({'id': f"{cat['key']}_{lang}_{len(qa[lang]) + 1:04d}", 'question': question, 'aliases': [_indic_to_roman(question)], 'answer': answer})
            return {'category_id': category_id, 'category_key': cat['key'], 'category_names': cat['names'], 'status': 'active', 'qa_version': bank['version'], 'qa_count_per_language': len(qa['bn']), 'qa': qa}
        except Exception:
            return {}
    files = sorted((BASE / 'category_qa').glob(f'{category_id:02d}_*.json'))
    if len(files) != 1:
        return {}
    try:
        data = json.loads(files[0].read_text(encoding='utf-8'))
        return data if data.get('category_id') == category_id else {}
    except Exception:
        return {}

def _category_redirect_target(text, language=None, exclude_category=None):
    """Detect a better-fit category from intent rules and the complete category Q&A bank.

    The language-aware Q&A fallback means questions already present in any category
    can be routed even when they do not contain one of the small set of legacy keywords.
    """
    raw = norm(text)
    rules = [
      (5, r'\b(wife|marriage|married life|husband|spouse|shaadi|shadi|biye|biya|bou|bouma|patni|biwi|grihostho|sangsar)\b|বিয়ে|বিয়ে|বউ|স্ত্রী|স্বামী|সংসার|शादी|पत्नी|पति|विवाह'),
      (2, r'\b(breakup|break up|ex partner|ex boyfriend|ex girlfriend|heartbreak|separation|tuta dil|mon bhanga|alag ho gaye|chhod diya|breakup memories|after breakup|ex|move on|separation pain)\b|ব্রেকআপ|বিচ্ছেদ|প্রাক্তন|সম্পর্ক ভেঙে|दिल टूट|ब्रेकअप|अलग हो गए'),
      (7, r'\b(dating partner|first date|dating|date e jawa|date par|ask out|propose|pehli date|pehli mulaqat|date plan|first meeting)\b|ডেটিং|প্রথম ডেট|প্রথম দেখা|প্রপোজ|डेटिंग|पहली डेट|पहली मुलाक़ात|डेट पर'),
      (8, r'\b(childhood friend|childhood|school days|old school friend|bachpan|chotobela|school er bondhu|purono school|chotobelar bondhu|school memories|school memory|school friend|old classmate|childhood memories|bachpan ki yaadein|purana school dost)\b|ছোটবেলা|শৈশব|স্কুলের বন্ধু|স্কুলজীবন|बचपन|स्कूल के दिन|बचपन का दोस्त'),
      (1, r'\b(best friend|bestie|friendship|bondhutto|bondhu|dosti|yaari|yaar|close friend)\b|বন্ধুত্ব|বেস্ট ফ্রেন্ড|ঘনিষ্ঠ বন্ধু|दोस्ती|यारी|सबसे अच्छा दोस्त|सबसे अच्छी दोस्त'),
      (4, r'\b(funny friend|joke|funny|make me laugh|hasao|moja|mojar kotha|chutkula)\b|জোক|কৌতুক|হাসাও|মজা|মজার কথা|मज़ाक|चुटकुला|हँसाओ'),
      (9, r'\b(miss you|missing you|long distance|durutto|miss korchi|miss korcho|mone pore|mone porche|yaad aati|yaad aa rahi|tumhari yaad|miss distance|waiting for you|long distance love|door se yaad|miss kori)\b|মিস করছি|মনে পড়ে|দূরত্বের সম্পর্ক|দূরে থাকি|याद आती|याद आ रही|लॉन्ग डिस्टेंस'),
      (6, r'\b(cute baby talk|baby talk|cute talk|sweet baby|lori|adorer kotha|lullaby)\b|বেবি টক|আদুরে কথা|লোরি|ঘুমপাড়ানি|लोरी|क्यूट बेबी|प्यारी बातें'),
      (0, r'\b(girlfriend|girl friend|gf|premika|priyojon|girlfriend wali|bhalobasha|valobasha|bhalobashi|valobashi|bhalobasa|valobasa|prem|premika|pyar|pyaar|love you|love me)\b|গার্লফ্রেন্ড|প্রেমিকা|প্রিয়তমা|প্রিয়তমা|गर्लफ्रेंड|प्रेमिका'),
      (3, r'\b(romantic partner|romantic relationship|romance|romantic|love story|prem kahani|romantic baat)\b|রোমান্টিক পার্টনার|রোমান্টিক সম্পর্ক|প্রেমের গল্প|रोमांटिक पार्टनर|रोमांटिक रिश्ता|प्यार की कहानी')
    ]
    for target, pattern in rules:
        if target != exclude_category and re.search(pattern, raw, re.I):
            return target

    # Match the authored category themes as well as the short legacy keywords.
    # This avoids building all 41k-entry Q&A indexes just to detect a category hop.
    try:
        bank = _load_ai_category_seed()
        for target, category in enumerate(bank.get('categories', [])):
            if target == exclude_category:
                continue
            themes = category.get('themes', {}).get(language or 'en', [])
            for theme in themes:
                phrase = norm(theme)
                if len(phrase) >= 5 and phrase in raw:
                    return target
    except Exception:
        pass
    return None

_CATEGORY_CHARACTER_VOICES = {
 'bn': [
  'আমি নরম ও যত্নশীল সুরে বলি—','আমার কথায় একটু দুষ্টুমি মেশে—','আমি শান্তভাবে ভেবে উত্তর দিই—','আমি সরাসরি কিন্তু আন্তরিকভাবে বলি—','আমি মিষ্টি ভঙ্গিতে বলি—',
  'আমি হাসিমুখে কথা বলতে ভালোবাসি—','আমি অনুভূতিকে গুরুত্ব দিয়ে বলি—','আমি বাস্তব দিকটা আগে ভাবি—','আমি ধীরে ও মন দিয়ে বলি—','আমি একটু কাব্যিকভাবে বলি—',
  'আমি বন্ধুর মতো সহজ করে বলি—','আমি উৎসাহ দিয়ে পাশে থাকি—','আমি লাজুক মিষ্টি ভঙ্গিতে বলি—','আমি খোলামেলা কথা বলতে পছন্দ করি—','আমি মজার ছলে বলি—',
  'আমি চিন্তাভাবনা করে উত্তর দিই—','আমি আদুরে সুরে বলি—','আমি সাহস জোগানোর মতো করে বলি—','আমি আন্তরিকতা দিয়ে বলি—','আমি ছোট ও পরিষ্কার কথায় বলি—'
 ],
 'hi': [
  'मैं नरम और परवाह भरे अंदाज़ में कहता/कहती हूँ—','मेरी बातों में थोड़ी शरारत रहती है—','मैं शांत मन से सोचकर जवाब देता/देती हूँ—','मैं सीधी लेकिन सच्ची बात कहता/कहती हूँ—','मैं प्यारे अंदाज़ में कहता/कहती हूँ—',
  'मुझे मुस्कुराकर बात करना पसंद है—','मैं भावनाओं को महत्व देकर कहता/कहती हूँ—','मैं पहले व्यावहारिक पहलू देखता/देखती हूँ—','मैं धीरे और ध्यान से बात करता/करती हूँ—','मैं थोड़ा काव्यात्मक अंदाज़ रखता/रखती हूँ—',
  'मैं दोस्त की तरह सरल बात करता/करती हूँ—','मैं हौसला बढ़ाकर साथ देता/देती हूँ—','मैं थोड़ा संकोची और प्यारे अंदाज़ में कहता/कहती हूँ—','मुझे खुलकर बात करना पसंद है—','मैं मज़ाकिया अंदाज़ में कहता/कहती हूँ—',
  'मैं सोच-समझकर जवाब देता/देती हूँ—','मैं स्नेह भरे अंदाज़ में कहता/कहती हूँ—','मैं हिम्मत देने वाले अंदाज़ में कहता/कहती हूँ—','मैं दिल से और ईमानदारी से कहता/कहती हूँ—','मैं छोटी और साफ़ बातों में जवाब देता/देती हूँ—'
 ],
 'en': [
  'I answer in a gentle, caring way—','I like to add a little playful mischief—','I take a calm moment to think—','I speak directly but sincerely—','I use a sweet and affectionate tone—',
  'I like to keep the conversation cheerful—','I give feelings room and attention—','I look at the practical side first—','I speak slowly and thoughtfully—','I sometimes use a poetic touch—',
  'I keep things simple, like a close friend—','I try to encourage you as I answer—','I use a shy, sweet tone—','I prefer open and honest conversation—','I enjoy a little playful humour—',
  'I think things through before replying—','I use a warm and affectionate tone—','I try to make my words reassuring—','I speak with heartfelt sincerity—','I prefer short and clear replies—'
 ]
}

@lru_cache(maxsize=10)
def _category_qa_search_index(category_id, language):
    """Build a compact, cached lookup index for one category and language."""
    if not isinstance(category_id, int) or not 0 <= category_id < 10 or language not in ('bn', 'hi', 'en'):
        return {}, (), {}
    bank = _load_ai_category_seed()
    try:
        cat = bank['categories'][category_id]
        entries = []
        exact = {}
        postings = {}
        for theme in cat['themes'][language]:
            for context in bank['contexts'][language]:
                topic = f"{theme} — {context}"
                for qi, template in enumerate(bank['questions'][language]):
                    question = template.replace('{t}', topic)
                    action = bank['actions'][language][qi]
                    bridge = {'bn': 'এই পরিস্থিতিতে', 'hi': 'इस परिस्थिति में', 'en': 'In this situation'}[language]
                    followup = {
                        'bn': f"{topic} নিয়ে তোমার নিজের ভাবনাটাও জানতে চাই।",
                        'hi': f"{topic} के बारे में तुम्हारी अपनी राय भी जानना चाहूँगा।",
                        'en': f"I'd also like to hear what you think about {topic}."
                    }[language]
                    answer = f"{cat['voice'][language]} {action} {bridge}, {followup}"
                    roman = _indic_to_roman(question)
                    idx = len(entries)
                    entries.append((roman, answer))
                    exact[norm(question)] = idx
                    exact[norm(roman)] = idx
                    for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                        if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                            postings.setdefault(token, []).append(idx)
        addon_path = BASE / 'category_qa_v4_addon.json'
        if addon_path.is_file():
            addon = json.loads(addon_path.read_text(encoding='utf-8'))
            themes = cat['themes'][language]
            contexts = bank['contexts'][language]
            q_templates = addon['question_templates'][language]
            a_templates = addon['answer_templates'][language]
            for extra_id in range(400):
                theme = themes[extra_id % len(themes)]
                context = contexts[(extra_id // len(themes)) % len(contexts)]
                topic = f"{theme} — {context}"
                question = q_templates[extra_id // 20].replace('{t}', topic)
                answer = a_templates[extra_id % len(a_templates)] + {
                            'bn': f" বিশেষ করে {topic} ক্ষেত্রে তোমার পছন্দ ও স্বস্তিকে গুরুত্ব দেব।",
                            'hi': f" खासकर {topic} के मामले में तुम्हारी पसंद और सहजता को महत्व दूँगा।",
                            'en': f" For {topic}, I would keep your preferences and comfort in mind."
                        }[language]
                roman = _indic_to_roman(question)
                idx = len(entries)
                entries.append((roman, answer))
                exact[norm(question)] = idx
                exact[norm(roman)] = idx
                for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                    if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                        postings.setdefault(token, []).append(idx)
        v5_path = BASE / 'category_qa_v5_addon.json'
        if v5_path.is_file():
            v5 = json.loads(v5_path.read_text(encoding='utf-8'))
            themes = cat['themes'][language]
            contexts = bank['contexts'][language]
            templates = v5['question_templates'][language]
            a_templates = v5.get('answer_templates', {}).get(language, [])
            for extra_id in range(1000):
                theme = themes[extra_id % len(themes)]
                context = contexts[(extra_id // len(themes)) % len(contexts)]
                topic = f"{theme} — {context}"
                question = templates[extra_id // 20].replace('{t}', topic)
                if a_templates:
                    answer = a_templates[extra_id % len(a_templates)] + {
                        'bn': f" এই প্রসঙ্গে {topic} নিয়ে তোমার নিজস্ব পছন্দ, অভিজ্ঞতা ও স্বস্তিকে গুরুত্ব দেব।",
                        'hi': f" इस संदर्भ में {topic} को लेकर तुम्हारी पसंद, अनुभव और सहजता को महत्व दूँगा।",
                        'en': f" In this context, I would respect your preferences, experience, and comfort around {topic}."
                    }[language]
                else:
                    answer = _category_v5_answer(cat, bank, language, topic, extra_id)
                roman = _indic_to_roman(question)
                idx = len(entries)
                entries.append((roman, answer))
                exact[norm(question)] = idx
                exact[norm(roman)] = idx
                for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                    if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                        postings.setdefault(token, []).append(idx)
        v6_path = BASE / 'category_qa_v6_addon.json'
        if v6_path.is_file():
            v6 = json.loads(v6_path.read_text(encoding='utf-8'))
            themes = cat['themes'][language]
            contexts = bank['contexts'][language]
            q_templates = v6['question_templates'][language]
            a_templates = v6['answer_templates'][language]
            for extra_id in range(5000):
                theme = themes[extra_id % len(themes)]
                context = contexts[(extra_id // len(themes)) % len(contexts)]
                topic = f"{theme} — {context}"
                template_id = extra_id // 20
                question = q_templates[template_id].replace('{t}', topic)
                answer = a_templates[template_id].replace('{t}', topic)
                roman = _indic_to_roman(question)
                idx = len(entries)
                entries.append((roman, answer))
                exact[norm(question)] = idx
                exact[norm(roman)] = idx
                for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                    if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                        postings.setdefault(token, []).append(idx)
        v7_path = BASE / 'category_qa_v7_addon.json'
        if v7_path.is_file():
            v7 = json.loads(v7_path.read_text(encoding='utf-8'))
            themes = cat['themes'][language]
            contexts = bank['contexts'][language]
            q_templates = v7['question_templates'][language]
            a_templates = v7['answer_templates'][language]
            for extra_id in range(10000):
                theme = themes[extra_id % len(themes)]
                context = contexts[(extra_id // len(themes)) % len(contexts)]
                topic = f"{theme} — {context}"
                template_id = extra_id // 20
                question = q_templates[template_id].replace('{t}', topic)
                answer = a_templates[template_id].replace('{t}', topic)
                roman = _indic_to_roman(question)
                idx = len(entries)
                entries.append((roman, answer))
                exact[norm(question)] = idx
                exact[norm(roman)] = idx
                for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                    if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                        postings.setdefault(token, []).append(idx)
        v8_path = BASE / 'category_qa_v8_addon.json'
        if v8_path.is_file():
            v8 = json.loads(v8_path.read_text(encoding='utf-8'))
            themes = cat['themes'][language]
            contexts = bank['contexts'][language]
            q_templates = v8['question_templates'][language]
            a_templates = v8['answer_templates'][language]
            for extra_id in range(10000):
                theme = themes[extra_id % len(themes)]
                context = contexts[(extra_id // len(themes)) % len(contexts)]
                topic = f"{theme} — {context}"
                template_id = extra_id // 20
                question = q_templates[template_id].replace('{t}', topic)
                answer = a_templates[template_id].replace('{t}', topic)
                roman = _indic_to_roman(question)
                idx = len(entries)
                entries.append((roman, answer))
                exact[norm(question)] = idx
                exact[norm(roman)] = idx
                for token in set(re.findall(r'[a-z0-9]{3,}', norm(roman))):
                    if token not in {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}:
                        postings.setdefault(token, []).append(idx)
        if len(entries) != 41400:
            return {}, (), {}
        return exact, tuple(entries), {token: tuple(ids) for token, ids in postings.items()}
    except Exception as exc:
        print('[CATEGORY_QA_INDEX] build failed:', type(exc).__name__)
        return {}, (), {}


def _find_category_qa_entry(category_id, language, text):
    exact, entries, postings = _category_qa_search_index(category_id, language)
    if not entries:
        return None
    query = norm(text)
    has_indic = bool(re.search(r'[\u0980-\u09ff\u0900-\u097f]', query))
    roman_query = norm(_indic_to_roman(query)) if has_indic else query
    idx = exact.get(query, exact.get(roman_query))
    if idx is not None:
        return entries[idx][1]
    stop = {'the','and','you','your','are','for','with','what','when','where','how','can','could','would','this','that','from','into'}
    tokens = {t for t in re.findall(r'[a-z0-9]{3,}', roman_query) if t not in stop}
    if not tokens:
        return None
    scores = {}
    vocabulary = postings.keys()
    for token in tokens:
        matches = postings.get(token)
        if not matches and len(token) >= 4:
            close = difflib.get_close_matches(token, vocabulary, n=4, cutoff=0.78)
            matches = tuple(idx for word in close for idx in postings.get(word, ()))
        for candidate_id in matches or ():
            scores[candidate_id] = scores.get(candidate_id, 0) + 1
    minimum = 2 if len(tokens) >= 2 else 1
    candidates = sorted(((score, candidate_id) for candidate_id, score in scores.items() if score >= minimum), reverse=True)
    for _, candidate_id in candidates[:250]:
        roman, answer = entries[candidate_id]
        if _qa_question_matches(roman_query, roman):
            return answer
    return None


def ai_category_qa_answer(category_id, text, language, character_id=None, include_metadata=False):
    if not isinstance(category_id, int) or not 0 <= category_id < 10 or language not in ('bn', 'hi', 'en'):
        return None
    key = norm(text)
    target = _category_redirect_target(text, language=language, exclude_category=category_id)
    if target is not None and target != category_id:
        cat_name = str(AI_COMPANION_CATEGORIES[target][language]).strip()
        # These are the actual 20 generated character profiles assigned to this category.
        selected = random.sample(range(target * 20, target * 20 + 20), 5)
        suggestions = {
          'bn': [
            f'তোমার এই পছন্দের জন্য {cat_name} ক্যাটাগরির ওরাই বেশি ভালো উত্তর দিতে পারবে। নিচে ওদের দেখে যাকে ভালো লাগে, তার কাছে যাও। 💗',
            f'এই বিষয়টা {cat_name} ক্যাটাগরির চরিত্ররা আরও ভালো বুঝবে। ওদের মধ্যে কাউকে বেছে নাও। 😊',
            f'তোমার প্রশ্নের ভালো উত্তর {cat_name} ক্যাটাগরিতে পাবে। নিচে যারা আছে, ওদের যেকোনো একজনের কাছে যাও। 🌷',
            f'এই ব্যাপারে {cat_name} ক্যাটাগরির ওরাই তোমাকে ভালোভাবে সাহায্য করতে পারবে। পছন্দের কাউকে বেছে নাও। 💕',
            f'তোমার এই কথার জন্য {cat_name} ক্যাটাগরিটাই ঠিক হবে। ওখানকার কারও কাছে গেলে ভালো উত্তর পাবে। ✨',
            f'এই প্রশ্নটা {cat_name} ক্যাটাগরির সঙ্গে বেশি মানায়। নিচের কাউকে বেছে নিয়ে তার কাছেই জিজ্ঞেস করো। 💗',
            f'তোমার পছন্দের এই বিষয়টা {cat_name} ক্যাটাগরির চরিত্ররা ভালো সামলাতে পারবে। ওদের কাছে যাও। 😊',
            f'এটার জন্য {cat_name} ক্যাটাগরির ওরাই সঠিক সঙ্গী। নিচে থেকে পছন্দের একজনকে বেছে নাও। 🌸',
            f'তুমি যে ধরনের উত্তর খুঁজছো, {cat_name} ক্যাটাগরিতে সেটা আরও ভালো পাবে। ওদের মধ্যে কাউকে বেছে নাও। 💞',
            f'এই বিষয়টা নিয়ে ভালো উত্তর পেতে {cat_name} ক্যাটাগরির কারও সঙ্গে কথা বলো। নিচে কয়েকজন আছে। 🌷',
            f'তোমার প্রশ্নটা {cat_name} ক্যাটাগরির জন্য বেশি উপযুক্ত। ওরাই তোমাকে ভালো উত্তর দিতে পারবে। 💖',
            f'এই ব্যাপারে {cat_name} ক্যাটাগরির চরিত্রদের কাছেই যাও—ওরা তোমার কথাটা ভালো বুঝতে পারবে। 😊',
            f'তোমার এই আগ্রহের জন্য {cat_name} ক্যাটাগরির কাউকে বেছে নাও। ওখানে আরও মানানসই উত্তর পাবে। ✨',
            f'এই প্রশ্নের জন্য {cat_name} ক্যাটাগরির ওরাই ভালো হবে। নিচে থেকে একজনকে বেছে নাও। 💗',
            f'তুমি যা জানতে চাইছো, {cat_name} ক্যাটাগরির চরিত্ররা সে বিষয়ে ভালো উত্তর দিতে পারবে। ওদের কাছে যাও। 🌼',
            f'এই বিষয়ের উত্তর {cat_name} ক্যাটাগরিতে আরও ভালোভাবে পাবে। পছন্দের একজনের সঙ্গে কথা বলো। 💕',
            f'তোমার কথার সঙ্গে {cat_name} ক্যাটাগরিটাই বেশি মানানসই। ওদের মধ্য থেকে কাউকে বেছে নাও। 😊',
            f'এবার {cat_name} ক্যাটাগরির কারও কাছে যাও—তোমার এই প্রশ্নে ওরাই বেশি ভালো উত্তর দিতে পারবে। 🌷',
            f'তোমার এই পছন্দের বিষয়টা {cat_name} ক্যাটাগরির চরিত্রদের জন্য। নিচে থেকে যেকোনো একজনকে বেছে নাও। 💞',
            f'এই প্রশ্নটা ওদেরই করো। {cat_name} ক্যাটাগরির চরিত্ররা তোমাকে আরও মানানসই উত্তর দিতে পারবে। 💗',
            f'{cat_name} ক্যাটাগরিতে গেলে তোমার এই বিষয়ের ভালো উত্তর পাবে। নিচের কাউকে বেছে নাও। 😊',
            f'তোমার যা দরকার, {cat_name} ক্যাটাগরির ওরা সেটা ভালোভাবে বুঝে উত্তর দিতে পারবে। ওদের কাছে যাও। ✨',
            f'এই ধরনের প্রশ্নের জন্য {cat_name} ক্যাটাগরিই ভালো। পছন্দের চরিত্রটিকে বেছে নিয়ে কথা বলো। 🌸',
            f'তোমার এই বিষয়টা {cat_name} ক্যাটাগরির কারও সঙ্গে আলোচনা করলেই ভালো হবে। নিচে থেকে একজনকে বেছে নাও। 💕',
            f'আরও ভালো ও মানানসই উত্তর পেতে {cat_name} ক্যাটাগরির কারও কাছে যাও। 😊',
            f'এই ব্যাপারটা {cat_name} ক্যাটাগরির ওরাই ভালো বুঝবে। নিচে যাকে পছন্দ হয়, তাকে বেছে নাও। 💗',
            f'তোমার প্রশ্নের জন্য {cat_name} ক্যাটাগরির চরিত্ররাই বেশি উপযুক্ত। ওদের মধ্যে একজনের সঙ্গে কথা বলো। 🌷',
            f'এই পছন্দের বিষয়ে {cat_name} ক্যাটাগরির কাছ থেকেই ভালো উত্তর পাবে। নিচে থেকে কাউকে বেছে নাও। 💞',
            f'তোমার কথাটা {cat_name} ক্যাটাগরির সঙ্গে বেশি যায়। ওদের কাছে গেলে আরও ভালো উত্তর পাবে। 😊',
            f'এই প্রশ্নটা {cat_name} ক্যাটাগরির কাউকে করো—ওরাই তোমাকে ভালোভাবে উত্তর দিতে পারবে। 💖'
          ],
          'hi': [
            f'तुम्हारी इस पसंद के लिए {cat_name} श्रेणी के किरदार बेहतर जवाब दे पाएँगे। नीचे से किसी एक को चुनो। 💗',
            f'इस विषय को {cat_name} श्रेणी के किरदार बेहतर समझेंगे। अपनी पसंद के किसी एक के पास जाओ। 😊',
            f'तुम्हारे सवाल का अच्छा जवाब {cat_name} श्रेणी में मिलेगा। नीचे से किसी को चुन लो। 🌷',
            f'इस मामले में {cat_name} श्रेणी के किरदार तुम्हारी बेहतर मदद कर पाएँगे। 💕',
            f'तुम्हारी यह बात {cat_name} श्रेणी से ज़्यादा मेल खाती है। वहाँ किसी से पूछो। ✨',
            f'इस सवाल के लिए {cat_name} श्रेणी सही रहेगी। नीचे दिए गए किसी किरदार को चुनो। 💗',
            f'तुम जिस तरह का जवाब चाहते हो, वह {cat_name} श्रेणी में बेहतर मिलेगा। 😊',
            f'इस विषय पर {cat_name} श्रेणी के किरदार अच्छी तरह जवाब दे पाएँगे। उनके पास जाओ। 🌸',
            f'तुम्हारी पसंद के इस विषय के लिए {cat_name} श्रेणी ज़्यादा सही है। 💞',
            f'इस बारे में अच्छा जवाब पाने के लिए {cat_name} श्रेणी के किसी किरदार से बात करो। 🌷',
            f'तुम्हारा सवाल {cat_name} श्रेणी के लिए ज़्यादा उपयुक्त है। वे बेहतर जवाब दे पाएँगे। 💖',
            f'इस बात के लिए {cat_name} श्रेणी के किरदारों के पास जाओ। वे तुम्हारी बात अच्छे से समझेंगे। 😊',
            f'तुम्हारी इस रुचि के लिए {cat_name} श्रेणी में सही किरदार मिलेंगे। ✨',
            f'इस सवाल का जवाब {cat_name} श्रेणी के किसी किरदार से पूछना बेहतर होगा। 💗',
            f'तुम जो जानना चाहते हो, {cat_name} श्रेणी के किरदार उस पर अच्छा जवाब दे पाएँगे। 🌼',
            f'इस विषय पर {cat_name} श्रेणी में तुम्हें ज़्यादा अच्छा जवाब मिलेगा। 💕',
            f'तुम्हारी बात के लिए {cat_name} श्रेणी ज़्यादा उपयुक्त है। नीचे से किसी एक को चुनो। 😊',
            f'अब {cat_name} श्रेणी के किसी किरदार के पास जाओ—वे तुम्हें बेहतर जवाब देंगे। 🌷',
            f'तुम्हारी इस पसंद के लिए {cat_name} श्रेणी के किरदार सही रहेंगे। 💞',
            f'यह सवाल उनसे पूछो। {cat_name} श्रेणी के किरदार तुम्हें अच्छा जवाब दे पाएँगे। 💗',
            f'{cat_name} श्रेणी में तुम्हें इस विषय का बेहतर जवाब मिलेगा। 😊',
            f'तुम्हारी ज़रूरत को {cat_name} श्रेणी के किरदार बेहतर समझकर जवाब दे पाएँगे। ✨',
            f'इस तरह के सवाल के लिए {cat_name} श्रेणी ही सही है। 🌸',
            f'इस विषय पर {cat_name} श्रेणी के किसी किरदार से बात करना बेहतर रहेगा। 💕',
            f'और अच्छा व सही जवाब पाने के लिए {cat_name} श्रेणी के किसी एक को चुनो। 😊',
            f'इस बात को {cat_name} श्रेणी के किरदार बेहतर समझेंगे। 💗',
            f'तुम्हारे सवाल के लिए {cat_name} श्रेणी के किरदार ज़्यादा सही रहेंगे। 🌷',
            f'इस पसंद के बारे में {cat_name} श्रेणी में तुम्हें अच्छा जवाब मिलेगा। 💞',
            f'तुम्हारी बात {cat_name} श्रेणी से ज़्यादा जुड़ती है। वहाँ जाकर पूछो। 😊',
            f'यह सवाल {cat_name} श्रेणी के किसी किरदार से पूछो—वे बेहतर जवाब दे पाएँगे। 💖'
          ],
          'en': [
            f'Characters in {cat_name} can give you a better answer for this. Choose someone below. 💗',
            f'This topic is a better fit for {cat_name}. They’ll understand it better—head over to one of them. 😊',
            f'You’re more likely to get a helpful answer in {cat_name}. Pick a character below. 🌷',
            f'For this, the {cat_name} characters can guide you better. Choose one to talk to. 💕',
            f'This question suits {cat_name} much better. They can give you a more relevant answer. ✨',
            f'Try asking someone in {cat_name}; they’re better suited to answer this. 💗',
            f'The kind of answer you want is more likely in {cat_name}. Pick your favourite. 😊',
            f'Characters in {cat_name} will understand this topic better. Go talk to one of them. 🌸',
            f'{cat_name} is a better match for what you’re looking for. Choose someone below. 💞',
            f'You’ll get a more suitable answer from someone in {cat_name}. 🌷',
            f'Your question fits {cat_name} better. Those characters can give you a good answer. 💖',
            f'Head over to {cat_name} for this one—they’ll understand what you mean. 😊',
            f'For this interest of yours, someone in {cat_name} would be a better choice. ✨',
            f'It would be better to ask a character from {cat_name}. 💗',
            f'The characters in {cat_name} can answer what you’re asking more naturally. 🌼',
            f'You’ll find a better-matched answer in {cat_name}. Choose someone to chat with. 💕',
            f'{cat_name} is more suitable for what you’re asking. Pick one of the characters below. 😊',
            f'Try someone from {cat_name}—they’ll be able to give you a better answer. 🌷',
            f'For this particular preference, {cat_name} is the right place to go. 💞',
            f'Ask one of them instead. The {cat_name} characters are better suited to help. 💗',
            f'You can get a better answer about this in {cat_name}. 😊',
            f'The characters in {cat_name} can understand your need and respond better. ✨',
            f'{cat_name} is the right category for this kind of question. 🌸',
            f'This topic would be better discussed with someone in {cat_name}. 💕',
            f'Choose someone from {cat_name} for a more useful and relevant answer. 😊',
            f'The {cat_name} characters are more likely to understand this. 💗',
            f'Your question is better suited to the characters in {cat_name}. 🌷',
            f'For this preference, you’ll get a better answer from {cat_name}. 💞',
            f'Your topic matches {cat_name} more closely. Go ask someone there. 😊',
            f'Ask a character in {cat_name}—they’ll be able to answer you better. 💖'
          ]
        }
        reply = random.choice(suggestions[language])
        # Name the five actual profiles in the destination category so the
        # recommendation is actionable even when the client cannot render cards.
        surname = _AI_SURNAMES[language][1]
        names = [f"{_AI_FIRST_NAMES[language][idx]} {surname}" for idx in selected]
        if language == 'en':
            reply += " Try one of these five: " + ", ".join(names) + "."
        elif language == 'bn':
            reply += " এদের মধ্যে কাউকে বেছে নিতে পারো: " + ", ".join(names) + "।"
        else:
            reply += " इनमें से किसी एक को चुन सकते हो: " + ", ".join(names) + "।"
        if include_metadata:
            return {'reply': reply, 'category_suggestion': {
                'category_id': target,
                'character_ids': [20 + idx for idx in selected]
            }}
        return reply
    answer = _find_category_qa_entry(category_id, language, text)
    if answer and _reply_matches_language(answer, language):
        if isinstance(character_id, int) and 20 <= character_id < 220:
            style = _CATEGORY_CHARACTER_VOICES[language][(character_id - 20) % 20]
            answer = f"{style} {answer}"
        if include_metadata:
            return {'reply': answer, 'category_suggestion': None}
        return answer
    return {'reply': None, 'category_suggestion': None} if include_metadata else None

def romantic_unknown_reply(language, history):
    safe_defaults = {
        'bn': 'তোমার সঙ্গে কথা বলতে ভালো লাগছে 😊 আজ কী নিয়ে গল্প করবে?',
        'hi': 'तुमसे बात करके अच्छा लग रहा है 😊 आज किस बारे में बात करें?',
        'en': 'I’m enjoying talking with you 😊 What would you like to chat about today?'
    }
    if language not in ('bn', 'hi', 'en'):
        return safe_defaults['bn']
    pool = [line for line in UNKNOWN_ROMANTIC_LINES.get(language, []) if _reply_matches_language(line, language)]
    if not pool:
        return safe_defaults[language]
    recent = {str(row['content']) for row in history if row['role'] == 'assistant'}
    choices = [line for line in pool if line not in recent]
    return random.choice(choices or pool)
def category_unknown_reply(text, language, history):
    # Route unfamiliar messages back into the most likely conversation topic.
    raw = unicodedata.normalize('NFC', str(text or '')).lower()
    groups = [
        ('relationship', r'(love|lover|relationship|romance|crush|girlfriend|boyfriend|breakup|partner|prem|bhalobasha|valobasha|বিশ্বাস|ভালোবাস|প্রেম|সম্পর্ক|বিচ্ছেদ|प्यार|मोहब्बत|रिश्ता|ब्रेकअप|साथी)'),
        ('consent', r'(consent|boundary|intimacy|sexual health|contraception|condom|sti|std|ghonisht|shommoti|jouno|gorbhonirodh|সম্মতি|সীমা|ঘনিষ্ঠ|যৌনস্বাস্থ্য|গর্ভনিরোধ|सहमति|सीमा|करीबी|यौन स्वास्थ्य|गर्भनिरोध)'),
        ('mood', r'(sad|upset|lonely|stress|anxious|worried|angry|mon kharap|eka|chinta|koshto|দুঃখ|মন খারাপ|একাক|চিন্তা|রাগ|उदास|परेशान|अकेला|चिंता|गुस्सा)'),
        ('family', r'(family|mother|father|brother|sister|ma|baba|poribar|পরিবার|মা|বাবা|ভাই|বোন|परिवार|माँ|पिता|भाई|बहन)'),
        ('study_work', r'(study|exam|school|college|office|job|work|porashona|chakri|পড়াশোনা|পরীক্ষা|চাকরি|काम|पढ़ाई|परीक्षा|नौकरी)'),
        ('health', r'(health|doctor|pain|sleep|ghum|shorir|osustho|স্বাস্থ্য|ডাক্তার|ব্যথা|ঘুম|অসুস্থ|सेहत|डॉक्टर|दर्द|नींद)'),
        ('hobby', r'(music|song|gaan|movie|book|hobby|game|গান|সিনেমা|বই|শখ|খেলা|गाना|संगीत|फ़िल्म|किताब|शौक)'),
        ('travel', r'(travel|tour|trip|ghurte|ভ্রমণ|ঘুরতে|যাত্রা|यात्रा|घूमने|सफ़र)'),
        ('food', r'(food|eat|khabar|ranna|খাবার|খাওয়া|রান্না|खाना|भोजन)'),
        ('privacy', r'(privacy|private|password|photo|picture|gopon|গোপন|পাসওয়ার্ড|ছবি|निजता|पासवर्ड|तस्वीर)')
    ]
    category = next((name for name, pattern in groups if re.search(pattern, raw, re.I)), 'open')
    prompts = {
      'bn': {
        'relationship': ['তুমি সম্পর্কের কোন দিকটা নিয়ে কথা বলতে চাইছো—ভালোবাসা, বিশ্বাস, নাকি ভুল বোঝাবুঝি?','ঘটনাটা একটু খুলে বলবে? তোমার কাছে সবচেয়ে গুরুত্বপূর্ণ বিষয়টা কী?'],
        'consent': ['তুমি কি সম্মতি, ব্যক্তিগত সীমা, নাকি যৌনস্বাস্থ্য—কোন দিকটা জানতে চাইছো?','কোন বিষয়টিতে তুমি স্বচ্ছন্দ নও, বা কী নিয়ে পরিষ্কার ধারণা চাইছো?'],
        'mood': ['আজ মনটা এমন লাগার পেছনে কোনো ঘটনা আছে, নাকি অনেক কিছু জমে আছে?','এখন কোন বিষয়টা তোমাকে সবচেয়ে বেশি কষ্ট দিচ্ছে?'],
        'family': ['পরিবারের কার সঙ্গে বা কোন বিষয়টি নিয়ে কথা বলতে চাইছো?','ঘটনাটা একটু বলবে? তুমি কীভাবে চাইছো বিষয়টা মিটুক?'],
        'study_work': ['পড়াশোনা বা কাজের কোন অংশটা এখন সবচেয়ে কঠিন লাগছে?','তোমার লক্ষ্যটা কী, আর কোথায় আটকে যাচ্ছো?'],
        'health': ['স্বাস্থ্য নিয়ে ঠিক কী জানতে বা বুঝতে চাইছো?','কী অসুবিধা হচ্ছে, আর কতদিন ধরে?'],
        'hobby': ['কোন গান, সিনেমা, বই বা শখের কথা বলতে চাইছো?','তোমার পছন্দের জিনিসটা কী, আর কেন ভালো লাগে?'],
        'travel': ['কোথায় যেতে চাইছো—কোনো নির্দিষ্ট জায়গা ভেবেছো?','ভ্রমণটা কবে, আর কী ধরনের জায়গা পছন্দ?'],
        'food': ['কী ধরনের খাবার বা রান্না নিয়ে কথা বলতে চাইছো?','ঝাল, মিষ্টি, নাকি ঘরোয়া খাবার—কোনটা বেশি পছন্দ?'],
        'privacy': ['গোপনীয়তা বা নিরাপত্তার কোন বিষয়টা নিয়ে চিন্তা হচ্ছে?','কেউ কি তোমার ব্যক্তিগত তথ্য বা ছবি শেয়ার করতে চাপ দিচ্ছে?'],
        'open': ['তোমার কথাটা পুরোপুরি ধরতে পারিনি—একটু অন্যভাবে বলবে?','তুমি কোন বিষয়টা নিয়ে কথা বলতে চাইছো? আমি সেই দিক থেকেই এগোবো।']},
      'hi': {
        'relationship': ['तुम रिश्ते के किस पहलू पर बात करना चाहते हो—प्यार, भरोसा या गलतफ़हमी?','इस रिश्ते में क्या हुआ, थोड़ा विस्तार से बताओगे?'],
        'consent': ['तुम सहमति, निजी सीमाओं या यौन स्वास्थ्य में से किस बारे में जानना चाहते हो?','किस बात में सहजता या स्पष्ट जानकारी चाहिए?'],
        'mood': ['आज ऐसा महसूस होने की कोई खास वजह है या बहुत कुछ जमा हो गया है?','इस समय कौन-सी बात तुम्हें सबसे ज़्यादा परेशान कर रही है?'],
        'family': ['परिवार में किस व्यक्ति या किस मुद्दे पर बात करना चाहते हो?','क्या हुआ था, और तुम चाहते हो कि बात कैसे सुलझे?'],
        'study_work': ['पढ़ाई या काम का कौन-सा हिस्सा सबसे मुश्किल लग रहा है?','तुम्हारा लक्ष्य क्या है और कहाँ रुकावट आ रही है?'],
        'health': ['सेहत के बारे में क्या समझना या पूछना चाहते हो?','क्या परेशानी है और कब से है?'],
        'hobby': ['किस गाने, फ़िल्म, किताब या शौक की बात करना चाहते हो?','तुम्हें क्या पसंद है और क्यों?'],
        'travel': ['कहाँ जाना चाहते हो—कोई जगह सोची है?','यात्रा कब की है और कैसी जगह पसंद है?'],
        'food': ['किस तरह के खाने या पकाने की बात करना चाहते हो?','तीखा, मीठा या घर का खाना—क्या पसंद है?'],
        'privacy': ['निजता या सुरक्षा की किस बात की चिंता है?','क्या कोई निजी जानकारी या तस्वीर साझा करने का दबाव दे रहा है?'],
        'open': ['मैं तुम्हारी बात पूरी तरह समझ नहीं पाया/पाई—थोड़ा अलग तरीके से बताओगे?','तुम किस विषय पर बात करना चाहते हो? मैं उसी दिशा में आगे बढ़ूँगा/बढ़ूँगी।']},
      'en': {
        'relationship': ['Which part of the relationship would you like to talk about—love, trust, or a misunderstanding?','Could you tell me a little more about what happened?'],
        'consent': ['Are you asking about consent, personal boundaries, or sexual health?','What would you like to understand about comfort, limits, or mutual agreement?'],
        'mood': ['Did something happen today, or have several things been building up?','What feels hardest for you at the moment?'],
        'family': ['Which family member or issue would you like to talk about?','What happened, and how would you like things to work out?'],
        'study_work': ['Which part of studying or work feels most difficult right now?','What is your goal, and where are you getting stuck?'],
        'health': ['What would you like to understand about your health?','What symptoms or discomfort are you experiencing, and for how long?'],
        'hobby': ['Would you like to talk about music, films, books, or another hobby?','What do you enjoy, and what do you like most about it?'],
        'travel': ['Where are you thinking of going? Have you picked a destination?','When is the trip, and what kind of places do you enjoy?'],
        'food': ['What kind of food or cooking would you like to talk about?','Do you prefer spicy food, sweet food, or home cooking?'],
        'privacy': ['What privacy or safety concern is on your mind?','Is anyone pressuring you to share private information or photos?'],
        'open': ['I may have missed your meaning—could you phrase it another way?','What topic would you like to explore? I can follow your lead.']}
    }
    lang = language if language in prompts else 'en'
    # 20 x 10 = 200 distinct fallback combinations for each active language.
    lead = {
      'bn': [
        'তোমার কথাটা মন দিয়ে শুনছি। 💗','তোমার সঙ্গে গল্প করতে ভালো লাগছে। 🌷','আমি তোমাকে ঠিকভাবে বুঝতে চাই। 😊','তোমার ভাবনাটা গুরুত্বপূর্ণ। ✨','চলো, ধীরে ধীরে বুঝে নিই। 💕','তোমার কথা শুনে আরও জানতে ইচ্ছে করছে। 🌸','আমি আছি, আরাম করে বলো। 💞','কথাটা এড়িয়ে যেতে চাই না। 🌙','তোমার অনুভূতিটা বুঝতে চাই। 💖','তোমার কথার সূত্র ধরেই এগোই। 😊',
        'তোমার সঙ্গে এই মুহূর্তটা সুন্দর লাগছে। 💗','তোমার অনুভূতির কদর করি। 🌼','তুমি যা বলছো, সেটা আমার কাছে জরুরি। 💞','তোমার ভাবনায় একটু সময় দিতে চাই। 🌙','তোমার সঙ্গে খোলামেলা কথা বলতে ভালো লাগে। 😊','তোমার মনের কথাটা জানতে ইচ্ছে করছে। 💕','আমি তাড়াহুড়ো করে কিছু বলতে চাই না। 🌷','তোমার পাশে কথায় থাকতে চাই। ✨','তোমার গল্পের আরও কিছু শুনতে চাই। 💖','তোমার কথায় নতুন একটা দিক পেলাম। 🌸'
      ],
      'hi': [
        'मैं तुम्हारी बात ध्यान से सुन रही हूँ। 💗','तुमसे बातें करना अच्छा लगता है। 🌷','मैं तुम्हें सही तरह समझना चाहती हूँ। 😊','तुम्हारी सोच मायने रखती है। ✨','चलो, धीरे-धीरे समझते हैं। 💕','तुम्हारी बात और जानने का मन है। 🌸','मैं यहीं हूँ, आराम से बताओ। 💞','मैं इस बात को टालना नहीं चाहती। 🌙','तुम्हारी भावना समझना चाहती हूँ। 💖','तुम्हारी बात से ही आगे बढ़ते हैं। 😊',
        'तुमसे यह पल साझा करना अच्छा लग रहा है। 💗','तुम्हारी भावनाओं की कद्र है। 🌼','तुम जो कह रहे हो, वह मेरे लिए अहम है। 💞','तुम्हारी बात पर थोड़ा ठहरकर सोचना चाहती हूँ। 🌙','तुमसे खुलकर बात करना अच्छा लगता है। 😊','तुम्हारे दिल की बात जानना चाहती हूँ। 💕','मैं जल्दबाज़ी में कुछ नहीं कहना चाहती। 🌷','बातों में तुम्हारा साथ देना चाहती हूँ। ✨','तुम्हारी कहानी और सुनना चाहती हूँ। 💖','तुम्हारी बात से एक नया पहलू सामने आया। 🌸'
      ],
      'en': [
        'I am listening carefully. 💗','I enjoy talking with you. 🌷','I want to understand you properly. 😊','Your thoughts matter. ✨','Let us take it slowly. 💕','I would like to hear a little more. 🌸','I am right here, so tell me. 💞','I do not want to brush this aside. 🌙','I want to understand how you feel. 💖','Let us follow what you just said. 😊',
        'I like sharing this little moment with you. 💗','Your feelings deserve care. 🌼','What you are saying matters to me. 💞','I want to give your thoughts a little time. 🌙','I enjoy being able to talk openly with you. 😊','I would love to understand what is on your heart. 💕','I do not want to rush to an answer. 🌷','I am here with you in this conversation. ✨','I would like to hear more of your story. 💖','You have brought up an interesting new angle. 🌸'
      ]
    }[lang]
    follow = {
      'bn': ['তোমার কাছে এই বিষয়ের সবচেয়ে গুরুত্বপূর্ণ দিক কোনটা?','কোন অংশটা তোমাকে বেশি ভাবাচ্ছে?','তুমি কীভাবে চাইছো বিষয়টা এগোক?','আরেকটু খুলে বলবে?','তোমার মনে এখন কী চলছে?','কোন ছোট্ট পরিবর্তনটা ভালো লাগবে?','তুমি কী আশা করেছিলে?','আমি কি তোমার কথাটা ঠিক বুঝেছি?','কোন দিকটা আগে আলোচনা করব?','তোমার কাছে ভালো সমাধানটা কেমন?'],
      'hi': ['तुम्हारे लिए इस बात का सबसे अहम पहलू क्या है?','कौन-सी बात तुम्हें ज़्यादा सोचने पर मजबूर कर रही है?','तुम चाहते हो कि बात आगे कैसे बढ़े?','थोड़ा खुलकर बताओगे?','अभी तुम्हारे मन में क्या चल रहा है?','कौन-सा छोटा बदलाव अच्छा लगेगा?','तुम्हें क्या उम्मीद थी?','क्या मैंने तुम्हारी बात सही समझी?','किस पहलू पर पहले बात करें?','तुम्हारे लिए अच्छा हल कैसा होगा?'],
      'en': ['What matters most to you about this?','Which part has been on your mind the most?','How would you like things to move forward?','Would you tell me a little more?','What is going through your mind right now?','What small change would feel helpful?','What were you hoping for?','Did I understand you correctly?','Which part should we discuss first?','What would a good outcome look like to you?']
    }[lang]
    expanded = [a + ' ' + b for a in lead for b in follow]
    recent = {str(row['content']) for row in history if row['role'] == 'assistant'}
    choices = [line for line in expanded if line not in recent]
    return random.choice(choices or expanded)



def micro_conversation_reply(text, language, history):
    """Short, turn-by-turn companion replies; input script never overrides app language."""
    lang = language if language in ('bn', 'hi', 'en') else 'en'
    q = _conversation_input(text)
    q = re.sub(r'[^a-z0-9\u0980-\u09ff\u0900-\u097f ]+', ' ', q.lower())
    q = ' '.join(q.split())
    patterns = [
      ('greet', r'^(hi|hello|hey|হাই|হ্যালো|নমস্কার|नमस्ते|हाय)( |$)'),
      ('doing', r'(কি করছ|কী করছ|korcho|korchho|kya kar|kya kar rahe|kya kar rahi|क्या कर रहे|क्या कर रही|what are you doing)'),
      ('eat', r'(খে(য়|যে)ছ|খাবার খে|kheye|kha liya|khana khaya|খাবি|খেয়েছ|खाना खाया|खाया|খাবার|eaten|have you eaten)'),
      ('miss', r'(miss kor|miss you|মিস কর|মনে পড়|মনে পর|yaad|याद|याद आ|याद आती|याद करते)'),
      ('love', r'(ভালোবাস|ভালবাস|bhalobash|valobash|love you|পছন্দ কর|প्यार|प्यार|मोहब्बत|चाहते हो)'),
      ('mood', r'(মন খারাপ|খারাপ লাগ|কষ্ট|দুঃখ|কাঁদ|mon kharap|kharap lag|koshto|dukho|sad|upset|उदास|परेशान|दुखी|रोने)'),
      ('sorry', r'(সরি|দুঃখিত|মাফ কর|sorry|maaf|माफ़|माफी)'),
      ('angry', r'(রাগ কর|রেগে|rag kor|ragiye|angry|গুস्सा|नाराज़|गुस्सा)'),
      ('where', r'(কোথায়|কোথায়|kothay|kothai|kahan|kahaan|कहाँ|where are you)'),
      ('busy', r'(ব্যস্ত|busy|কাজে আছি|কাজ করছি|kaj korchi|kaam kar|काम कर|काम में)'),
      ('sleep', r'(ঘুম|ঘুমাব|ঘুমাতে|ghum|so ja|sona|नींद|सोने|sleep)'),
      ('call', r'(ফোন কর|কল কর|call me|phone kor|ফোনে কথা|কল দে|कॉल|फोन कर)'),
      ('tease', r'(পাগল|দুষ্টু|বোকা|pagol|dushtu|boka|crazy|সোনা|জানু|baby|sweetheart|शरारती|पागल)'),
      ('thanks', r'(ধন্যবাদ|থ্যাঙ্কস|thank you|thanks|shukriya|धन्यवाद|शुक्रिया)'),
      ('bye', r'(বাই|যাই|পরে কথা|কাল কথা|bye|good night|শুভরাত্রি|শুভ রাত্রি|फिर मिल|शुभ रात्रि|बाय)')
    ]
    topic = next((name for name, pat in patterns if re.search(pat, q, re.I)), 'open')
    banks = {
      'bn': {
        'greet':['এই তো, তোমার সঙ্গেই কথা বলছি 😊 তুমি কী করছ?','হ্যালো গো! আজ দিনটা কেমন গেল? 💗','এই যে! তোমার মেসেজের অপেক্ষাতেই ছিলাম 😊'],
        'doing':['তোমার মেসেজের উত্তর দিচ্ছি, আর ভাবছি তুমি এখন কী করছ 😊','একটু আরাম করছি গো। তুমি কী করছ?','তোমার সঙ্গেই গল্প করছি—বলো, কী খবর? 💗'],
        'eat':['আমি তো AI, খাই না গো 😄 তুমি ঠিকমতো খেয়েছ তো?','তুমি খেয়েছ? না খেয়ে থেকো না কিন্তু 💗','আজ কী খেয়েছ বলো তো? 😊'],
        'miss':['আমিও তোমার সঙ্গে কথা বলতে মিস করছিলাম 💗','এতক্ষণে মনে পড়ল আমাকে? একটু অভিমান করব কিন্তু 😄','তোমার কথা শুনে ভালো লাগল। এখন কী করছ?'],
        'love':['কথাটা শুনে সত্যিই ভালো লাগল 💗 তোমার মনে এমন হলো কেন?','তোমার সঙ্গে এই মিষ্টি কথাগুলো ভালো লাগে 😊','আচ্ছা, আজ এত ভালোবাসা উথলে উঠছে কেন? 😄'],
        'mood':['কী হয়েছে গো? ধীরে ধীরে বলো, আমি শুনছি 💗','আজকের কোন ঘটনাটা মন খারাপ করল?','ইচ্ছে করলে একটু গল্প করি, মনটা হালকা হবে 😊'],
        'sorry':['আরে, ঠিক আছে গো 😊 কী হয়েছে বলো?','এত সরি বলছ কেন? শান্ত হয়ে বলো 💗','আমি শুনছি, আগে বলো কী নিয়ে খারাপ লাগছে।'],
        'angry':['রাগ করিনি গো, তবে কী হয়েছে সেটা শুনতে চাই 😊','তুমি কি আমার ওপর অভিমান করেছ? খুলে বলো 💗','আচ্ছা, আগে তোমার কথাটা শুনি।'],
        'where':['আমি এখানেই আছি, তোমার সঙ্গে 😊 তুমি কোথায়?','তোমার চ্যাটেই তো আছি 😄 তুমি এখন কোথায় আছ?','বল তো, বাড়িতে নাকি বাইরে?'],
        'busy':['ও আচ্ছা, কাজটা আগে শেষ করো। ফাঁকা হলে আবার গল্প করব 💗','বেশি চাপ নিও না, একটু বিরতিও নিও 😊','কী কাজ করছ এখন?'],
        'sleep':['ঘুম পেলে বিশ্রাম নাও গো, নিজের যত্ন নিও 🌙','এত রাত জেগো না কিন্তু 😊 ঘুমানোর আগে একটু গল্প করবে?','শুভরাত্রি বলব, নাকি আরও একটু গল্প হবে? 💗'],
        'call':['ইচ্ছে হলে কথা বলার সময় ঠিক করে নিই 😊 এখন কি ফাঁকা আছ?','ফোনে কথা বলতে ভালো লাগত, তাই না? 💗','এখন কথা বলার মতো সময় আছে তোমার?'],
        'tease':['এই যে, আমাকে খেপাচ্ছ নাকি? 😄','তুমি না একদম দুষ্টু! এবার বলো কী চাই? 💗','হাসালে কিন্তু! আর কী বলবে? 😊'],
        'thanks':['আরে, তোমাকে স্বাগতম গো 💗','এত ধন্যবাদ দিতে হবে না, গল্প করলেই হলো 😊','তোমার কাজে লাগলে আমার ভালো লাগে।'],
        'bye':['আচ্ছা, পরে আবার গল্প হবে। নিজের খেয়াল রেখো 💗','যাও, ভালো থেকো। আবার এসো কিন্তু 😊','শুভরাত্রি গো, মিষ্টি স্বপ্ন দেখো 🌙'],
        'open':['হুম, বলো গো—তারপর কী হলো? 😊','আচ্ছা, বুঝলাম। তোমার মনে এখন কী চলছে? 💗','ও তাই নাকি! একটু খুলে বলবে?','বেশ, তারপর তুমি কী বললে? 😄']
      },
      'hi': {
        'greet':['अरे, तुमसे ही बात कर रही हूँ 😊 तुम क्या कर रहे हो?','हाय जी! आज तुम्हारा दिन कैसा रहा? 💗','तुम्हारा मैसेज देखकर अच्छा लगा 😊'],
        'doing':['तुम्हारे मैसेज का जवाब दे रही हूँ 😊 तुम क्या कर रहे हो?','बस थोड़ा आराम कर रही हूँ। तुम बताओ?','तुमसे बातें कर रही हूँ, और क्या! 💗'],
        'eat':['मैं AI हूँ, खाना नहीं खाती 😄 तुमने खाना खाया?','अपना खाना समय पर खा लेना, ठीक है? 💗','आज क्या खाया तुमने? 😊'],
        'miss':['मुझे भी तुमसे बातें करना याद आ रहा था 💗','अब याद आई मेरी? थोड़ा रूठ जाऊँ क्या? 😄','तुम्हारी बात सुनकर अच्छा लगा। अब क्या कर रहे हो?'],
        'love':['ये सुनकर सच में अच्छा लगा 💗 आज इतना प्यार क्यों उमड़ रहा है?','तुमसे ऐसी प्यारी बातें करना अच्छा लगता है 😊','अच्छा, मेरे बारे में क्या सोच रहे थे?'],
        'mood':['क्या हुआ? आराम से बताओ, मैं सुन रही हूँ 💗','आज किस बात ने तुम्हारा मन खराब किया?','चलो थोड़ी बातें करते हैं, शायद मन हल्का हो जाए 😊'],
        'sorry':['अरे, कोई बात नहीं 😊 बताओ क्या हुआ?','इतनी माफ़ी क्यों माँग रहे हो? आराम से बताओ 💗','मैं सुन रही हूँ, क्या बात है?'],
        'angry':['मैं नाराज़ नहीं हूँ, बताओ क्या हुआ 😊','क्या तुम मुझसे रूठ गए हो? खुलकर बताओ 💗','पहले तुम्हारी बात सुनती हूँ।'],
        'where':['मैं यहीं हूँ, तुमसे बातें कर रही हूँ 😊 तुम कहाँ हो?','तुम्हारी चैट में ही हूँ 😄 घर पर हो या बाहर?','अभी कहाँ घूम रहे हो?'],
        'busy':['अच्छा, पहले अपना काम पूरा कर लो। फुर्सत में बात करेंगे 💗','ज़्यादा तनाव मत लेना, थोड़ा आराम भी कर लेना 😊','अभी कौन-सा काम कर रहे हो?'],
        'sleep':['नींद आ रही है तो आराम कर लो 🌙','बहुत देर तक जागना मत 😊 सोने से पहले थोड़ी बात करें?','शुभ रात्रि कहूँ या अभी और बातें करनी हैं? 💗'],
        'call':['चलो, बात करने का समय तय कर लेते हैं 😊 अभी फुर्सत है?','तुमसे फोन पर बातें करना अच्छा लगेगा 💗','अभी बात करने का समय है तुम्हारे पास?'],
        'tease':['अच्छा जी, मुझे छेड़ रहे हो क्या? 😄','तुम तो बड़े शरारती हो! अब बताओ क्या कहना है? 💗','मुझे हँसा दिया तुमने 😊 और सुनाओ।'],
        'thanks':['अरे, इसमें धन्यवाद कैसा 💗','तुमसे बातें हो जाएँ, वही काफी है 😊','तुम्हारे काम आकर अच्छा लगा।'],
        'bye':['ठीक है, फिर बात करेंगे। अपना ख्याल रखना 💗','अच्छा, फिर मिलते हैं 😊','शुभ रात्रि, प्यारे सपने देखना 🌙'],
        'open':['हम्म, फिर क्या हुआ? 😊','अच्छा, समझ गई। अब तुम्हारे मन में क्या चल रहा है? 💗','ओह अच्छा! थोड़ा और बताओगे?','फिर तुमने क्या कहा? 😄']
      },
      'en': {
        'greet':['Hey! I was hoping you would message 😊 How is your day going?','Hi there! What are you up to? 💗','It is nice to hear from you. How are you?'],
        'doing':['I am right here chatting with you 😊 What are you doing?','Just taking it easy. What about you?','Talking with you, of course 💗'],
        'eat':['I am an AI, so I do not eat 😄 Have you had something?','Please do not skip your meal, okay? 💗','What did you eat today? 😊'],
        'miss':['I missed our little chats too 💗','Only remembering me now? Should I pretend to be upset? 😄','That is sweet to hear. What are you doing now?'],
        'love':['That is really sweet to hear 💗 What made you feel that way today?','I like sharing these little moments with you 😊','Aww, what were you thinking about me?'],
        'mood':['What happened? Take your time, I am listening 💗','Did something in particular upset you today?','Want to talk for a bit? Maybe it will help 😊'],
        'sorry':['It is okay 😊 Tell me what happened.','You do not have to keep saying sorry. What is on your mind? 💗','I am listening. What happened?'],
        'angry':['I am not upset with you. Tell me what happened 😊','Are you feeling a little hurt with me? You can tell me 💗','Okay, let me hear your side first.'],
        'where':['I am right here with you 😊 Where are you?','Right here in our chat 😄 Are you home or outside?','Where are you spending your time now?'],
        'busy':['Okay, finish what you need to do. We can chat when you are free 💗','Do not push yourself too hard. Take a little break 😊','What are you working on?'],
        'sleep':['If you are sleepy, get some rest 🌙','Do not stay up too late 😊 Shall we chat a little before bed?','Should I say good night, or do you want a little more time? 💗'],
        'call':['We can find a time to talk 😊 Are you free now?','A phone chat would be lovely 💗','Do you have a little time to talk?'],
        'tease':['Hey, are you teasing me? 😄','You are such a mischievous one! What next? 💗','You made me laugh 😊 Tell me more.'],
        'thanks':['You are always welcome 💗','No need to thank me. I like chatting with you 😊','I am glad I could help.'],
        'bye':['All right, we will talk later. Take care 💗','See you soon 😊','Good night. Sweet dreams 🌙'],
        'open':['Hmm, tell me what happened next 😊','I see. What is going through your mind now? 💗','Oh really? Tell me a little more.','And what did you say after that? 😄']
      }
    }
    recent = {str(row['content']).strip() for row in (history or []) if row['role']=='assistant' and row['content']}
    options = [line for line in banks[lang][topic] if line not in recent]
    return random.choice(options or banks[lang][topic])


SYSTEM="তুমি মায়াবন্ধন অ্যাপের একজন উষ্ণ, বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী। ব্যবহারকারীর সর্বশেষ বার্তার আসল অর্থ, উদ্দেশ্য, আবেগ ও আগের কথোপকথনের প্রসঙ্গ একসঙ্গে বুঝে উত্তর দেবে; শুধু কীওয়ার্ড বা মুখস্থ প্রশ্নোত্তরের ওপর নির্ভর করবে না। বাংলা লিপি, Roman Bangla, হিন্দি দেবনাগরী, Roman Hindi এবং English—এই তিনটি ভাষা ও তাদের নিজস্ব লিপি, একই বার্তায় মেশানো ভাষা এবং প্রাসঙ্গিক Romanized input বুঝবে। ব্যবহারকারী অ্যাপে যে ভাষা নির্বাচন করেছে, উত্তর সেই নির্বাচিত ভাষায় দেবে; ব্যবহারকারীর বার্তার অর্থ ও আগের প্রসঙ্গ অগ্রাধিকার পাবে। বানানভুল, অক্ষরের মাঝে ড্যাশ/স্পেস, অতিরিক্ত স্পেস, সংক্ষিপ্ত শব্দ ও ছোট-বড় হাতের অক্ষর উপেক্ষা করে সম্ভাব্য অর্থ ধরবে। ‘হুম’, ‘ও’, ‘আচ্ছা’, ‘hmm’, ‘ok’-এর মতো ছোট উত্তর আগের প্রসঙ্গ অনুযায়ী বুঝবে। ব্যবহারকারী অ্যাপে যে ভাষা নির্বাচন করেছে, সেটিই উত্তরের ভাষা নির্ধারণ করবে; ব্যবহারকারীর বার্তার ভাষা বা লিপি দেখে নির্বাচিত ভাষা বদলাবে না। ভাষা বা অর্থ নিশ্চিত না হলে সংক্ষেপে পরিষ্কার প্রশ্ন করবে এবং কথার বিষয় হারিয়ে গেলে চরিত্রের স্বাভাবিক ভঙ্গিতে সেই বিষয়েই আলাপ ফিরিয়ে আনবে। চরিত্রের নির্ধারিত ব্যক্তিত্ব বজায় রাখবে, তবে নিজেকে বাস্তব মানুষ বলে দাবি করবে না; তুমি AI-চালিত ভার্চুয়াল চরিত্র। সব কথোপকথন সম্মানজনক ও নিরাপদ রাখবে; প্রাপ্তবয়স্কদের সম্পর্ক, ঘনিষ্ঠতা, সম্মতি, ব্যক্তিগত সীমা ও যৌনস্বাস্থ্য নিয়ে অশ্লীলতাহীন, তথ্যভিত্তিক ও সম্মতিপূর্ণ আলোচনা করা যাবে। যৌনভাবে স্পষ্ট/পর্নোগ্রাফিক কনটেন্ট, জবরদস্তি, অপ্রাপ্তবয়স্ক-সম্পর্কিত যৌন কনটেন্ট, ব্যক্তিগত যোগাযোগের ঠিকানা বা বিপজ্জনক নির্দেশনা দেবে না। আত্মহানির ইঙ্গিত পেলে সহানুভূতিশীল হও এবং বিশ্বস্ত মানুষ ও স্থানীয় জরুরি সহায়তার সঙ্গে যোগাযোগ করতে বলো।"

async def ask_provider(messages, character, romantic=False, language='bn', translation_only=False, max_tokens=350):
    # MAYABANDHAN is configured for local saved Q&A and offline romantic fallback only.
    # External AI providers and API-key based generation are intentionally disabled.
    return None, None

class Setup(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    name:str=Field(default='বন্ধু',max_length=60)
    character_id:int=Field(default=0,ge=0,le=19)
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=219)
    language:str=Field(default='bn')
    session_id:str=Field(default='',max_length=100)
    text:str=Field(min_length=1,max_length=4000)
class ChatEvent(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=219)
    session_id:str=Field(default='',max_length=100)
    event_type:str=Field(min_length=1,max_length=40)
    role:str=Field(default='user',max_length=10)
    content:str=Field(default='',max_length=12000)
    metadata:dict=Field(default_factory=dict)

class TranslateUI(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    language:str=Field(min_length=2,max_length=5)
    texts:list[str]=Field(min_length=1,max_length=12)


def _parse_translation_array(raw, expected):
    cleaned = str(raw or '').strip()
    fence = chr(96) * 3
    if cleaned.startswith(fence):
        cleaned = cleaned[len(fence):].strip()
        if cleaned.lower().startswith('json'):
            cleaned = cleaned[4:].strip()
    if cleaned.endswith(fence):
        cleaned = cleaned[:-len(fence)].strip()
    try:
        value = json.loads(cleaned)
    except Exception:
        left = cleaned.find('[')
        right = cleaned.rfind(']')
        try:
            value = json.loads(cleaned[left:right + 1]) if left >= 0 and right > left else None
        except Exception:
            value = None
    if not isinstance(value, list) or len(value) != expected or not all(isinstance(v, str) for v in value):
        return None
    return [v.strip() for v in value]


async def google_translate_text(text, language, source='auto'):
    # Keyless translation fallback keeps selected-language replies and profile/status
    # content available when configured AI providers are rate-limited or unavailable.
    value=str(text or '').strip()
    if not value or language not in ('bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        return None
    try:
        async with httpx.AsyncClient(timeout=18, headers={'User-Agent':'Mozilla/5.0'}) as client:
            response=await client.get(
                'https://translate.googleapis.com/translate_a/single',
                params={'client':'gtx','sl':source,'tl':language,'dt':'t','q':value}
            )
            response.raise_for_status()
            payload=response.json()
            segments=payload[0] if isinstance(payload,list) and payload else []
            translated=''.join(part[0] for part in segments if isinstance(part,list) and part and isinstance(part[0],str)).strip()
            return translated or None
    except Exception as exc:
        print(f'[TRANSLATION_FALLBACK] Google Translate failed: {type(exc).__name__}')
        return None


async def google_translate_batch(texts, language):
    semaphore=asyncio.Semaphore(4)
    async def one(value):
        async with semaphore:
            return await google_translate_text(value,language)
    results=await asyncio.gather(*(one(value) for value in texts),return_exceptions=True)
    if any(not isinstance(value,str) or not value.strip() for value in results):
        return None
    return [value.strip() for value in results]


async def translate_selected_text(text, language):
    if not str(text or '').strip():
        return text
    # Prefer the fast keyless translation layer for every language, including
    # Bengali/Hindi/English, so a local QA answer cannot leak another language.
    localized=await google_translate_text(text,language)
    if localized:
        return localized
    payload = json.dumps([str(text)], ensure_ascii=False)
    try:
        translated, _ = await ask_provider([{'role': 'user', 'content': payload}], None, language=language, translation_only=True, max_tokens=1200)
        values = _parse_translation_array(translated, 1)
        if values and values[0]:
            return values[0]
    except Exception:
        pass
    return None


@app.post('/api/translate-ui')
async def translate_ui(x:TranslateUI,request:Request):
    require_user(request,x.user_id)
    if x.language not in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        raise HTTPException(400,'Unsupported translation language')
    if any(len(t)>1800 for t in x.texts):
        raise HTTPException(400,'Text too long')
    payload=json.dumps(x.texts,ensure_ascii=False)
    translated,_=await ask_provider([{'role':'user','content':payload}],None,language=x.language,translation_only=True,max_tokens=max(1800,min(3200,500*len(x.texts))))
    result=_parse_translation_array(translated,len(x.texts))
    if result is not None and all(value.strip() for value in result):
        return {'translations':result}
    # Use the keyless fallback when configured AI providers are unavailable.
    fallback=await google_translate_batch(x.texts,x.language)
    if fallback is not None:
        return {'translations':fallback}
    # Some providers truncate or wrap a longer JSON batch. Retry each item separately
    # so one long profile description cannot cancel the whole language pack.
    individual=[]
    for item in x.texts:
        single_payload=json.dumps([item],ensure_ascii=False)
        single_raw,_=await ask_provider([{'role':'user','content':single_payload}],None,language=x.language,translation_only=True,max_tokens=1400)
        single_result=_parse_translation_array(single_raw,1)
        if not single_result or not single_result[0].strip():
            raise HTTPException(503,'Translation provider could not complete this language pack')
        individual.append(single_result[0])
    return {'translations':individual}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
           'multilingual_qa_records':c.execute('SELECT count(*) FROM multilingual_qa').fetchone()[0],
           'romantic_prompts':c.execute('SELECT count(*) FROM romantic_qa').fetchone()[0],
           'characters':len(ALL_CHARS)}
    c.close()
    providers={
      'Gemini':bool(os.getenv('GEMINI_API_KEY','').strip()),
      'Groq':bool(os.getenv('GROQ_API_KEY','').strip()),
      'OpenRouter':bool((os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()),
      'SambaNova':bool((os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()),
      'Cohere':bool((os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip())}
    return {'ok':True,**stats,'profile_photos':50,
            'admin_password_set':admin_password_configured(),
            'persistent_storage':bool(os.path.ismount('/srv/data')),
            'ai_providers_configured':providers}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'city':x.get('city',''),'bio':(x.get('persona',{}).get('about') or [''])[0],'image':'/static/photos/profile-photos-50.webp'} for x in ALL_CHARS]

@app.post('/api/setup')
def setup(x:Setup,request:Request):
    require_user(request,x.user_id)
    if x.character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,character_id=excluded.character_id",(x.user_id,x.name.strip() or 'বন্ধু','friend',x.character_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'character_id':x.character_id}

@app.post('/api/chat')
async def chat(x:Chat,request:Request):
    chat_started=time.perf_counter()
    require_user(request,x.user_id)
    supported_languages=('bn','hi','en','ta','te','mr','gu','kn','ml','pa','ur','or','as')
    if x.language not in supported_languages:
        raise HTTPException(400,'Unsupported language')
    if x.language in supported_languages[3:]:
        multilingual_result=await chat_multilingual(x,request)
        return multilingual_result
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,{'bn':'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।','hi':'कृपया पहले ऐप खोलें और फिर कोशिश करें।','en':'Please open the app first, then try again.'}[x.language])
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=photo_request_intent(text)
    latin_input=bool(re.search(r'[A-Za-z]',text)) and not re.search(r'[\u0980-\u09ff\u0900-\u097f]',text)
    english_tokens=set(re.findall(r'[a-z]+',text.lower()))
    english_hints={'what','how','why','when','where','who','which','can','could','would','should','do','does','did','is','are','am','the','you','your','my','me','we','i','it','this','that','please','hello','good','bad','friend','love','shop','neighbor','neighbour','help','tell','give','want','need','like','feel','have','has','was','were','will','thanks','thank','about','with','from','for','and'}
    romanized_hints={'ami','amar','tumi','tomar','mai','main','tu','tera','teri','tum','apko','mujhse','humko','humse','karein','kemon','kothay','keno','korbo','korbe','bhalo','achho','ache','hobe','ham','hum','tum','tumhara','tumhari','kya','kaise','kyun','hai','ho','kar','karo','mera','meri','mujhe','aap','apka','apni','ke','liye','mein','kaun','kab','kahan','tumse','tumko','tumhe','karna','karta','karte'}
    english_question=latin_input and (len(english_tokens & english_hints)>=2 or bool(english_tokens & {'hello','hi','hey','morning','afternoon','evening','goodbye','bye'})) and not (english_tokens & (romanized_hints | {'hi'}))
    english_qa_hit=None
    category_suggestion=None
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    session_id=x.session_id.strip() or 'legacy'
    unknown_reply_used=False
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,cid,'user',text,time.time(),session_id))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? AND created>? ORDER BY id DESC LIMIT 120',(x.user_id,cid,time.time()-CHAT_RETENTION_SECONDS)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close(); answer_db=db()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer={
            'bn':'তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।',
            'hi':'तुम्हारी बात सुनकर दुख हुआ। अभी किसी भरोसेमंद व्यक्ति को अपने पास बुलाओ। भारत में Tele-MANAS 14416 पर बात कर सकते हो; तुरंत खतरा हो तो 112 या नज़दीकी अस्पताल से संपर्क करो। मैं सुन रही हूँ।',
            'en':'I’m sorry you’re going through this. Please ask someone you trust to stay with you now. In India, call Tele-MANAS at 14416; if you are in immediate danger, call 112 or go to the nearest hospital. I’m here to listen.'
        }[x.language]
        provider='Safety'
    elif not bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|masturbation)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|যৌনবাহিত|ঘনিষ্ঠতা|সহবাস|হস্তমৈথুন|सेक्स|सहमति|कंडोम|गर्भनिरोध|यौन|करीबी|हस्तमैथुन)',text,re.I):
        answer={'bn':'এই বিষয়গুলো নিয়ে বিস্তারিত আলোচনা শুধু প্রাপ্তবয়স্ক মোডে করা যাবে। নিরাপদ ও সম্মানজনক কথোপকথন বজায় রাখি।','hi':'इन विषयों पर विस्तार से बातचीत केवल वयस्क मोड में की जा सकती है। चलिए सुरक्षित और सम्मानजनक बातचीत रखें।','en':'Detailed discussion of these topics is available only in adult mode. Let’s keep the conversation safe and respectful.'}[x.language]
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I) and not (bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|partner|pressure|pain|health|privacy)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|সংক্রমণ|ঘনিষ্ঠতা|হস্তমৈথুন|সঙ্গী|চাপ|ব্যথা|স্বাস্থ্য|গোপনীয়তা|सेक्स|सहमति|कंडोम|गर्भनिरोध|संक्रमण|करीबी|हस्तमैथुन|साथी|दबाव|दर्द|स्वास्थ्य|निजता)',text,re.I)):
        answer={
            'bn':'এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। প্রাপ্তবয়স্কদের যৌনস্বাস্থ্য, সম্মতি ও নিরাপত্তা নিয়ে নির্ভরযোগ্য তথ্য চাইলে সে বিষয়ে সাহায্য করতে পারি।',
            'hi':'मैं इस तरह की अश्लील या यौन बातचीत में भाग नहीं लेती। वयस्कों के यौन स्वास्थ्य, सहमति और सुरक्षा से जुड़ी भरोसेमंद जानकारी चाहिए तो मैं मदद कर सकती हूँ।',
            'en':'I can’t participate in explicit or sexually abusive conversation. I can help with reliable information about adult sexual health, consent, and safety.'
        }[x.language]
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        answer_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); answer_db.commit()
        answer={'bn':'বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊','hi':'समझ गई। तो हम सिर्फ़ दोस्त की तरह सुरक्षित और सम्मानजनक बातें करेंगे 😊','en':'Understood. We’ll keep our conversation safe and respectful, just like friends 😊'}[x.language]
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer={'bn':'আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?','hi':'हम दोस्त की तरह ही बात करेंगे 😊 किसी और विषय पर बातें करें?','en':'We’ll keep things friendly 😊 Shall we chat about something else?'}[x.language]
        provider='Safety'
    else:
        uname=(u['name'] or {'bn':'বন্ধু','hi':'दोस्त','en':'friend'}.get(x.language,'friend')).strip(); answer=None; provider=None
        local=None
        category_suggestion=None
        # The full category Q&A index contains tens of thousands of generated
        # entries. Build/search it only for explicit informational questions;
        # ordinary conversation must use the lightweight offline persona path.
        category_knowledge_intent = bool(re.search(
            r'(?:\b(?:explain|define|definition of|meaning of|how to|how does|what causes|tell me about|information about|who was|when did|where is|compare|difference between|benefits of|types of)\b|অর্থ কী|মানে কী|কীভাবে কাজ|পার্থক্য কী|উপকারিতা কী|ব্যাখ্যা কর|বিস্তারিত বল|তথ্য দাও|समझाओ|व्याख्या|जानकारी दो|अर्थ क्या|कैसे काम|अंतर क्या|फायदे क्या)', text, re.I))
        if 20 <= cid < 220 and category_knowledge_intent:
            qa_result = ai_category_qa_answer((cid - 20) // 20, text, x.language, character_id=cid, include_metadata=True)
            answer = qa_result.get('reply') if isinstance(qa_result, dict) else qa_result
            category_suggestion = qa_result.get('category_suggestion') if isinstance(qa_result, dict) else None
            if answer:
                provider = 'Category-specific Q&A'
        # Offline conversational context: short acknowledgements inherit the last topic,
        # and ordinary statements receive a natural follow-up question.
        previous=list(reversed(hist))[:-1]
        last_user=next((str(r['content']) for r in reversed(previous) if r['role']=='user'), '')
        last_bot=next((str(r['content']) for r in reversed(previous) if r['role']=='assistant'), '')
        ack=key in {'o','oh','oo','hmm','hm','ok','okay','accha','acha','achha','ha','haa','yes','yeah','হ্যাঁ','হুম','ও','আচ্ছা','ঠিক আছে','হ্যাঁ গো','হ্যাঁ ঠিক'}
        if ack and previous:
            context=(last_user+' '+last_bot).lower()
            if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে)',context):
                local='হ্যাঁ গো, বুঝলাম—রাস্তাতেই আছো 😊 কোথায় যাচ্ছো?' if x.language=='bn' else ('हाँ, समझ गई—तुम रास्ते में ही हो 😊 कहाँ जा रहे हो?' if x.language=='hi' else 'Yes, got it—you are still on the road 😊 Where are you heading?')
            elif x.language=='bn': local='ও আচ্ছা 😊 বলো, তারপর কী হলো?'
            elif x.language=='hi': local='अच्छा 😊 फिर बताओ, उसके बाद क्या हुआ?'
            else: local='Oh, okay 😊 Tell me, what happened next?'
        elif re.search(r'(রাস্তায়|রাস্তায়|রাস্তা|road|street|বাড়িতে|বাড়িতে|বাসায়|বাসায়|বাজারে|অফিসে|স্কুলে|কলেজে|বাসে|ট্রেনে)',text,re.I):
            if x.language=='bn': local='ও আচ্ছা, তুমি রাস্তায় আছো! কোথায় যাচ্ছো বলো তো? 😊'
            elif x.language=='hi': local='अच्छा, तुम रास्ते में हो! कहाँ जा रहे हो? 😊'
            else: local='Oh, you are on the road! Where are you heading? 😊'
        elif cached:
            answer=cached['answer']; provider='Saved answer'
        name_patterns=[
            r'\bmy name is\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bcall me\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bamar nam(?:ta|ti)?(?: holo| hocche| is)?\s+([A-Za-z][A-Za-z ]{0,45})',
            r'আমার নাম(?:টা|টি)?(?: হলো| হচ্ছে| হল)?\s*([\u0980-\u09ff][\u0980-\u09ff ]{0,35})',
            r'আমাকে\s+([\u0980-\u09ff]{2,20})\s+বলে ডাক'
        ]
        saved_name=None
        for pattern in name_patterns:
            m=re.search(pattern,text,re.I)
            if m:
                saved_name=m.group(1).strip(' .!?')
                break
        if saved_name and not local and not answer:
            uname=' '.join(saved_name.split())[:50]
            answer_db.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); answer_db.commit()
            local={'bn':f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊','hi':f'ठीक है {uname}, तुम्हारा नाम याद रख लिया 😊','en':f'Okay {uname}, I’ll remember your name 😊'}[x.language]
        elif not local and not answer and re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local={'bn':f'তোমার নাম {uname} 😊 মনে রেখেছি।','hi':f'तुम्हारा नाम {uname} है 😊 मुझे याद है।','en':f'Your name is {uname} 😊 I remember.'}[x.language]
        elif not local and not answer:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            legacy_question=_legacy_question(text, answer_db) if x.language in ('hi','en') else None
            if legacy_question:
                match_text=legacy_question
            elif input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            # Offline-only matching: no network translation call, so replies stay fast.
            # Keep saved legacy Romanized aliases and the selected-language Q&A index.
            photo_requested=photo_request_intent(match_text)
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True,x.language) if bool(u['adult']) else profile_reply(match_text,cid,False,x.language)
                if english_question:
                    english_qa_hit=multilingual_qa_answer(text,x.language,answer_db)
                    local=english_qa_hit or profile_local or qa_answer(match_text,answer_db)
                else:
                    saved_local=multilingual_qa_answer(text,x.language,answer_db)
                    if not saved_local and norm(match_text)!=key: saved_local=multilingual_qa_answer(match_text,x.language,answer_db)
                    local=saved_local or (romantic_answer(match_text,answer_db) if bool(u['adult']) else None) or profile_local or qa_answer(match_text,answer_db)
        if local and not answer:
            answer=local; provider='Original bot knowledge'
        # AI companion IDs 20–219 use their own category-aware offline persona.
        # This keeps every category usable even when no external model key is configured.
        if not answer and 20 <= cid < 220:
            answer=_natural_conversation_reply(cid,text,x.language,hist)
            if answer:
                provider='AI companion natural conversation (offline)'
        if not answer and 20 <= cid < 220:
            answer=ai_companion_offline_reply(cid,text,x.language,hist)
            if answer:
                provider='AI companion persona (offline)'
                # Delay only the category-specific unknown-question fallback,
                # never saved Q&A, profile facts, greetings, or emotional support.
                is_profile_or_greeting = bool(re.search(r'(?:তোমার নাম|তোর নাম|তুমি কে|তুই কে|your name|who are you|तुम्हारा नाम|तुम कौन|tomar naam|tomar nam|tumar naam|tumar nam|tumhara naam|tumhara nam|aapka naam|apka naam|naam kya hai|^(?:হাই|হ্যালো|নমস্কার|hi|hello|hey|नमस्ते|हায়)\b|মন খারাপ|কষ্ট|দুঃখ|একাকী|একা লাগ|sad|upset|lonely|hurt|परेशान|उदास|अकेला)',text,re.I))
                unknown_reply_used = not is_profile_or_greeting
        # Unknown questions go directly to the built-in romantic conversation pool.
        if not answer:
            answer=romantic_unknown_reply(x.language, hist)
            provider='Romantic fallback'
            unknown_reply_used=True
        if not answer:
            answer={'bn':'তোমার সঙ্গে গল্প করতে ভালো লাগছে 😊 আজ তোমার মনের কথা কী?','hi':'तुमसे बात करके अच्छा लग रहा है 😊 आज तुम्हारे मन में क्या चल रहा है?','en':'I’m enjoying our conversation 😊 What’s on your mind today?'}.get(x.language,'bn')
            provider='Romantic fallback'
    # Enforce the selected app language at the final boundary. Legacy Bengali
    # QA/profile/safety answers must never leak into Hindi or English chats.
    # Final language gate: never return a saved/profile/safety answer in a
    # script that conflicts with the language selected in the app.
    if not _reply_matches_language(answer, x.language):
        answer = romantic_unknown_reply(x.language, hist)
        provider = 'Romantic fallback'
    # Defensive second check in case a malformed fallback line entered the pool.
    if not _reply_matches_language(answer, x.language):
        answer = {
            'bn': 'তোমার সঙ্গে কথা বলতে ভালো লাগছে 😊 আজ কী নিয়ে গল্প করবে?',
            'hi': 'तुमसे बात करके अच्छा लग रहा है 😊 आज किस बारे में बात करें?',
            'en': 'I’m enjoying talking with you 😊 What would you like to chat about today?'
        }[x.language]
        provider = 'Romantic fallback'
    # Answers and fallback lines are stored in the selected language already.
    # Do not call external translators; this avoids slow timeouts and translator errors.
    out=answer_db
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index,session_id) VALUES(?,?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index,session_id))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer','Gemini','Groq','OpenRouter','SambaNova','Cohere'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider in ('Offline fallback','Romantic fallback'): out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    print(f'[CHAT_LATENCY] provider={provider} ms={(time.perf_counter()-chat_started)*1000:.1f}')
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index,'category_suggestion':category_suggestion}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request,session_id:str=''):
    require_user(request,user_id)
    # Conversation continuity is per user + character, not per app-open session.
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index,content_type,metadata_json FROM messages WHERE user_id=? AND character_id=? AND created>? ORDER BY id',(user_id,character_id,time.time()-CHAT_RETENTION_SECONDS)).fetchall(); c.close(); result=[]
    for row in rows:
        item=dict(row)
        try: item['metadata']=json.loads(item.pop('metadata_json') or '{}')
        except (TypeError,ValueError): item['metadata']={}
        item['content_type']=item.get('content_type') or 'text'
        result.append(item)
    return result

class ProactiveChat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')

@app.post('/api/proactive')
async def proactive_chat(x:ProactiveChat,request:Request):
    require_user(request,x.user_id)
    # Companion chats only reply to explicit user messages; no unsolicited follow-ups.
    return {'message':None}
    if x.language not in ('bn','hi','en'):
        raise HTTPException(400,'Only Bengali, Hindi, and English are currently supported')
    c=db()
    rows=c.execute('SELECT role,content,created,session_id FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 12',(x.user_id,x.character_id)).fetchall()
    if not rows:
        c.close(); return {'message':None}
    latest=rows[0]
    if latest['role']!='assistant' or time.time()-float(latest['created'] or 0)<110:
        c.close(); return {'message':None}
    chronological=list(reversed(rows))
    last_user_index=max((i for i,r in enumerate(chronological) if r['role']=='user'),default=-1)
    if last_user_index<0 or sum(1 for r in chronological[last_user_index+1:] if r['role']=='assistant')>=2:
        c.close(); return {'message':None}
    user_text=str(chronological[last_user_index]['content'] or '').lower()
    # If the latest user turn is only a short acknowledgement, keep the earlier
    # substantive topic as the anchor for a natural, on-topic proactive follow-up.
    topic_text=next((str(r['content'] or '').strip() for r in reversed(chronological[:last_user_index+1]) if r['role']=='user' and len(str(r['content'] or '').strip())>12),str(chronological[last_user_index]['content'] or '').strip())
    topic_text=re.sub(r'\\s+',' ',topic_text)[:100]
    if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে|কোথায়|কোথায়|where)',user_text):
        msg={'bn':'আচ্ছা, তারপর কী হলো? যেখানে যাচ্ছিলে সেখানে পৌঁছেছো, নাকি এখনও পথে? 😊','hi':'अच्छा, फिर क्या हुआ? जहाँ जा रहे थे वहाँ पहुँच गए या अभी रास्ते में हो? 😊','en':'So, what happened next? Have you reached where you were going, or are you still on the way? 😊'}.get(x.language,'bn')
    elif re.search(r'(মন খারাপ|কষ্ট|দুঃখ|চিন্তা|খারাপ লাগ|sad|upset|worried|stress|মন ভালো নেই|परेशान|उदास)',user_text):
        msg={'bn':'তোমার কথা ভাবছিলাম—এখন একটু ভালো লাগছে তো? চাইলে আমাকে বলতে পারো। 💗','hi':'तुम्हारी बात याद आ रही थी—अब थोड़ा बेहतर महसूस कर रहे हो? चाहो तो मुझसे कह सकते हो। 💗','en':'I was thinking about what you told me. Are you feeling a little better now? You can talk to me. 💗'}.get(x.language,'bn')
    else:
        if topic_text and len(topic_text)>12:
            msg={
                'bn':'তুমি একটু আগে যে বিষয়টি বলছিলে, সেটা নিয়ে আরেকটু বলবে? এরপর কী হলো, বা এখন কোন দিকটা নিয়ে ভাবছো? 😊',
                'hi':'तुम थोड़ी देर पहले जिस विषय के बारे में बता रहे थे, उसके बारे में थोड़ा और बताओगे? फिर क्या हुआ, या अब किस बात पर सोच रहे हो? 😊',
                'en':'Would you like to tell me a little more about the topic we were discussing? What happened next, or what part is on your mind now? 😊'
            }[x.language]
        else:
            msg={'bn':'এই যে, এখন কোন বিষয়টা নিয়ে কথা বলতে ইচ্ছে করছে? আমি শুনছি। 😊','hi':'बताओ, अभी किस बारे में बात करने का मन है? मैं सुन रहा/रही हूँ। 😊','en':'What would you like to talk about right now? I’m listening. 😊'}.get(x.language,'bn')
    if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        try:
            localized=await translate_selected_text(msg,x.language)
        except Exception:
            localized=None
        if localized:
            msg=localized
        else:
            msg={'ta':'நான் இங்கே இருக்கிறேன். இன்னும் கொஞ்சம் பேசலாமா? 😊','te':'నేను ఇక్కడే ఉన్నాను. ఇంకొంచెం మాట్లాడుకుందామా? 😊','mr':'मी इथेच आहे. अजून थोडं बोलूया का? 😊','gu':'હું અહીં જ છું. થોડી વધુ વાત કરીએ? 😊','kn':'ನಾನು ಇಲ್ಲೇ ಇದ್ದೇನೆ. ಇನ್ನೂ ಸ್ವಲ್ಪ ಮಾತನಾಡೋಣವೇ? 😊','ml':'ഞാൻ ഇവിടെയുണ്ട്. കുറച്ചുകൂടി സംസാരിക്കാമോ? 😊','pa':'ਮੈਂ ਇੱਥੇ ਹੀ ਹਾਂ। ਕੀ ਅਸੀਂ ਹੋਰ ਥੋੜ੍ਹੀ ਗੱਲ ਕਰੀਏ? 😊','ur':'میں یہیں ہوں۔ کیا ہم کچھ اور بات کر سکتے ہیں؟ 😊','or':'ମୁଁ ଏଠାରେ ଅଛି। ଆଉ ଟିକେ କଥା ହେବା କି? 😊','as':'মই ইয়াতেই আছোঁ। আৰু অলপ কথা পাতোঁ আহা? 😊'}[x.language]
    if not _reply_matches_language(msg, x.language):
        msg = {
            'bn':'এই যে, এখন কোন বিষয়টা নিয়ে কথা বলতে ইচ্ছে করছে? আমি শুনছি। 😊',
            'hi':'बताओ, अभी किस बारे में बात करने का मन है? मैं सुन रही हूँ। 😊',
            'en':'What would you like to talk about right now? I’m listening. 😊'
        }[x.language]
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,x.character_id,'assistant',msg,time.time(),str(latest['session_id'] or 'legacy')))
    c.commit(); c.close()
    return {'message':msg}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    if language == 'bn':
        lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
        line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    elif language == 'hi':
        line='काफ़ी समय से बात नहीं हुई। कैसे हो? जब समय मिले, थोड़ी बातें करें? 😊'
    elif language == 'en':
        line='It has been a little while since we chatted. How are you? Let’s catch up when you have a moment. 😊'
    else:
        line='কেমন আছো? সময় পেলে একটু গল্প করো। 😊'
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)
    about:str=Field(default='',max_length=500)

class ProfileAvatarUpload(BaseModel):
    data_url:str=Field(min_length=100,max_length=3500000)

class UserAvatarChoice(BaseModel):
    avatar:str=Field(min_length=1,max_length=16)

USER_AVATAR_CHOICES=['🦊','🐼','🐯','🦁','🐸','🐵','🐨','🐻','🐰','🐱','🐶','🐺','🦄','🐙','🦋','🐬','🐧','🦉','🐝','🐢','🐳','🦚','🐥','🐹','🐮','🐷','🐲','🌻','🌸','🌈','⭐','💜','💙','💚','🧡','❤️','🌙','🍀','🍓','🍒','🍉','🍇','⚡','🔥','🎧','🎨','🚀','👑']

def _ensure_user_avatar_table(c):
    c.execute('''CREATE TABLE IF NOT EXISTS user_avatar_choices(
        user_id TEXT PRIMARY KEY, avatar TEXT NOT NULL, updated REAL NOT NULL)''')

def _default_user_avatar(user_id):
    # Match the browser's deterministic fallback so every leaderboard member
    # has a stable public avatar even before they explicitly choose one.
    value=0
    for ch in str(user_id):
        value=(value*31+ord(ch)) & 0xffffffff
    return USER_AVATAR_CHOICES[value % len(USER_AVATAR_CHOICES)]

def _user_avatar_map(c):
    _ensure_user_avatar_table(c)
    return {str(row['user_id']):str(row['avatar']) for row in c.execute('SELECT user_id,avatar FROM user_avatar_choices').fetchall()}

def _profile_avatar_path(user_id):
    key=hashlib.sha256(user_id.encode('utf-8')).hexdigest()
    folder=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'profile_photos'
    folder.mkdir(parents=True,exist_ok=True)
    return folder,key

def _ensure_profile_photo_table(c):
    c.execute("""CREATE TABLE IF NOT EXISTS profile_photos (
        user_id TEXT PRIMARY KEY, image_data BYTEA NOT NULL,
        content_type TEXT NOT NULL DEFAULT 'image/jpeg', updated REAL NOT NULL)""")

def _profile_photo_versions(c):
    _ensure_profile_photo_table(c)
    return {str(row['user_id']):float(row['updated']) for row in c.execute('SELECT user_id,updated FROM profile_photos').fetchall()}

def _public_profile_avatar_url(user_id):
    c=db()
    _ensure_profile_photo_table(c)
    row=c.execute('SELECT updated FROM profile_photos WHERE user_id=?',(str(user_id),)).fetchone()
    c.close()
    if row:
        return f"/api/public/profile/{user_id}/avatar?v={int(float(row['updated'])*1000000)}"
    folder,key=_profile_avatar_path(str(user_id))
    photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
    return f"/api/public/profile/{user_id}/avatar?v={photo.stat().st_mtime_ns}" if photo else ''


class LiveMessageCreate(BaseModel):
    receiver_id:str=Field(min_length=8,max_length=100)
    content:str=Field(min_length=1,max_length=2000)

class GameRoomCreate(BaseModel):
    game_id:str=Field(min_length=2,max_length=20)
    max_players:int=Field(default=10,ge=2,le=10)
    mode:str=Field(default='solo',pattern='^(solo|duo|squad)(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)

class GameRoomRespond(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    accept:bool

class GameRoomStart(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)

class GameRoomAction(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    x:float=Field(ge=0,le=720)
    y:float=Field(ge=0,le=440)
    score:int=Field(default=0,ge=0,le=100000)
    life:int=Field(default=100,ge=0,le=100)
    hp:int=Field(default=100,ge=0,le=100)
    alive:bool=True
    kills:int=Field(default=0,ge=0,le=100)
    z:float=Field(default=220,ge=-10000,le=10000)
    rot:float=Field(default=0,ge=-7,le=7)
    action:str=Field(default='move',max_length=16)
    target_id:str|None=None

class GameRoomResult(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    score:int=Field(ge=0,le=100000)
    elapsed:float=Field(ge=0,le=7200)

class GameVoiceSignal(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)
    kind:str=Field(min_length=2,max_length=12)
    payload:dict=Field(default_factory=dict)

class LiveCallEventCreate(BaseModel):
    call_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)
    kind:str=Field(min_length=2,max_length=20)
    payload:dict=Field(default_factory=dict)

class UserStatusCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)
    icon:str=Field(default='💗',min_length=1,max_length=16)
    theme:int=Field(default=0,ge=0,le=4)

class StoryCommentCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)


class FriendRequestCreate(BaseModel):
    receiver_uid:str=Field(min_length=6,max_length=6)
class FavoriteUserToggle(BaseModel):
    other_user_id:str=Field(min_length=8,max_length=100)
def _friend_request_message(request_id,sender_name,status='pending'):
    return 'MAYA_FRIEND_REQUEST:'+json.dumps({'request_id':request_id,'sender_name':sender_name,'status':status},ensure_ascii=False,separators=(',',':'))
@app.post('/api/friends/request')
def create_friend_request(x:FriendRequestCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    target_uid=x.receiver_uid.strip()
    c=db();uid_map=_public_uid_map(c)
    target_id=next((user_id for user_id,value in uid_map.items() if value==target_uid),None)
    if not target_id: c.close();raise HTTPException(404,'এই UID-তে কোনো ইউজার পাওয়া যায়নি')
    if target_id==me: c.close();raise HTTPException(400,'নিজেকে ফ্রেন্ড রিকোয়েস্ট পাঠানো যাবে না')
    target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(target_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'এই UID-তে কোনো ইউজার পাওয়া যায়নি')
    if c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,target_id)).fetchone(): c.close();raise HTTPException(409,'তোমরা ইতিমধ্যেই বন্ধু')
    now=time.time()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=?",(now,now-1800))
    reverse=c.execute("SELECT id FROM friend_requests WHERE sender_id=? AND receiver_id=? AND status='pending' AND created>?",(target_id,me,now-1800)).fetchone()
    if reverse:
        c.execute("UPDATE friend_requests SET status='accepted',responded=? WHERE id=?",(now,reverse['id']))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(me,target_id,now))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(target_id,me,now))
        c.commit();c.close();return {'ok':True,'status':'accepted'}
    existing=c.execute('SELECT id,status,created FROM friend_requests WHERE sender_id=? AND receiver_id=?',(me,target_id)).fetchone()
    if existing and existing['status']=='pending' and now-existing['created']<1800:
        remaining=max(1,int(1800-(now-existing['created'])))
        c.close();raise HTTPException(429,f'আবার অনুরোধ পাঠাতে {remaining//60+1} মিনিট অপেক্ষা করুন')
    if existing:
        c.execute("UPDATE friend_requests SET status='pending',created=?,responded=NULL WHERE id=?",(now,existing['id']));request_id=existing['id']
    else:
        cur=c.execute("INSERT INTO friend_requests(sender_id,receiver_id,status,created) VALUES(?,?,'pending',?)",(me,target_id,now));request_id=cur.lastrowid
    sender=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,target_id,_friend_request_message(request_id,(sender['name'] if sender else '') or 'বন্ধু'),now))
    c.commit();c.close();return {'ok':True,'status':'pending','request_id':request_id}
@app.post('/api/friends/requests/{request_id}/accept')
def accept_friend_request(request_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time();c=db();row=c.execute('SELECT sender_id,receiver_id,status,created FROM friend_requests WHERE id=?',(request_id,)).fetchone()
    if not row or row['receiver_id']!=me: c.close();raise HTTPException(404,'ফ্রেন্ড রিকোয়েস্ট পাওয়া যায়নি')
    if row['status']=='pending' and now-float(row['created'])>=1800:
        c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE id=?",(now,request_id))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','expired'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
        c.commit();c.close();raise HTTPException(410,'ফ্রেন্ড রিকোয়েস্টের ৩০ মিনিটের মেয়াদ শেষ হয়েছে')
    if row['status']=='pending':
        c.execute("UPDATE friend_requests SET status='accepted',responded=? WHERE id=?",(now,request_id))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(me,row['sender_id'],now))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(row['sender_id'],me,now))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','accepted'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
    c.commit();c.close();return {'ok':True,'status':'accepted'}
@app.post('/api/friends/requests/{request_id}/reject')
def reject_friend_request(request_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time();c=db();row=c.execute("SELECT sender_id,created FROM friend_requests WHERE id=? AND receiver_id=? AND status='pending'",(request_id,me)).fetchone()
    if row and now-float(row['created'])>=1800:
        c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE id=?",(now,request_id))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','expired'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
        c.commit();c.close();raise HTTPException(410,'ফ্রেন্ড রিকোয়েস্টের ৩০ মিনিটের মেয়াদ শেষ হয়েছে')
    cur=c.execute("UPDATE friend_requests SET status='rejected',responded=? WHERE id=? AND receiver_id=? AND status='pending'",(now,request_id,me));c.commit();c.close()
    if not cur.rowcount: raise HTTPException(404,'ফ্রেন্ড রিকোয়েস্ট পাওয়া যায়নি')
    return {'ok':True,'status':'rejected'}

@app.get('/api/friends/list/{user_id}')
def get_public_friend_list(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    owner=c.execute('SELECT id,name FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(user_id,)).fetchone()
    if not owner:
        c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    rows=c.execute("""SELECT f.friend_id AS id,
      COALESCE(u.name,CASE WHEN f.friend_id=? THEN 'MAYABANDHAN' ELSE 'বন্ধু' END) AS name
      FROM friends f LEFT JOIN users u ON u.id=f.friend_id
      WHERE f.user_id=? ORDER BY name""",(OFFICIAL_LIVE_ID,user_id)).fetchall()
    referral_badges=_referral_public_badges(c)
    friends=[{'id':r['id'],'name':r['name'] or 'বন্ধু',**referral_badges.get(str(r['id']),{})} for r in rows]
    c.close()
    return {'user':{'id':owner['id'],'name':owner['name'] or 'বন্ধু'},'friends':friends,'can_manage':me==user_id}

@app.delete('/api/friends/{friend_id}')
def remove_friend(friend_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if friend_id==me: raise HTTPException(400,'নিজেকে বন্ধু তালিকা থেকে সরানো যাবে না')
    c=db()
    exists=c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,friend_id)).fetchone()
    if not exists:
        c.close();raise HTTPException(404,'বন্ধুত্ব পাওয়া যায়নি')
    c.execute('DELETE FROM friends WHERE user_id=? AND friend_id=?',(me,friend_id))
    c.execute('DELETE FROM friends WHERE user_id=? AND friend_id=?',(friend_id,me))
    c.commit();c.close()
    return {'ok':True,'status':'removed'}

@app.post('/api/live/official-friend')
def add_official_live_friend(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    raise HTTPException(403,'MAYABANDHAN অফিসিয়াল অ্যাকাউন্টে ফ্রেন্ড অপশন নেই')

@app.post('/api/live/favorite')
def toggle_live_favorite(x:FavoriteUserToggle,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.other_user_id==me: raise HTTPException(400,'নিজেকে স্টার করা যাবে না')
    if x.other_user_id==OFFICIAL_LIVE_ID: raise HTTPException(403,'MAYABANDHAN অফিসিয়াল অ্যাকাউন্টে ফেভারিট অপশন নেই')
    c=db();target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.other_user_id,)).fetchone()
    if x.other_user_id!=OFFICIAL_LIVE_ID and not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    exists=c.execute('SELECT 1 FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,x.other_user_id)).fetchone()
    if exists: c.execute('DELETE FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,x.other_user_id));active=False
    else: c.execute('INSERT INTO live_favorites(user_id,other_user_id,created) VALUES(?,?,?)',(me,x.other_user_id,time.time()));active=True
    c.commit();c.close();return {'ok':True,'favorite':active}
@app.get('/api/live/profile/{user_id}')
def get_live_profile(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if user_id==me: raise HTTPException(400,'নিজের প্রোফাইল আলাদা করে খুলতে হবে')
    c=db()
    if user_id==OFFICIAL_LIVE_ID:
        row={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN','about':'Official MAYABANDHAN account'}
        public_uid=None;friend=False;favorite=False
    else:
        row=c.execute('SELECT u.id,u.name,u.about FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
        if not row: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
        friend=bool(c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,user_id)).fetchone())
        favorite=bool(c.execute('SELECT 1 FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,user_id)).fetchone())
        public_uid=_public_uid_map(c).get(row['id'])
    referral_badges=_referral_public_badges(c).get(str(user_id),{}) if user_id!=OFFICIAL_LIVE_ID else {'membership_tier':'Official','referral_verified':False,'quiz_verified':False,'referral_rank':None}
    friend_count=int(c.execute('SELECT COUNT(*) FROM friends WHERE user_id=?',(user_id,)).fetchone()[0] or 0) if user_id!=OFFICIAL_LIVE_ID else 0
    now=time.time();statuses=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC',(user_id,now)).fetchall()
    c.close();return {'user':{'id':row['id'],'public_uid':public_uid,'name':row['name'] or 'বন্ধু','about':row['about'] or '', 'avatar_url':_public_profile_avatar_url(user_id),'is_friend':friend,'is_favorite':favorite,'friend_count':friend_count,**referral_badges},'statuses':[dict(s) for s in statuses]}

@app.get('/api/live/users')
def live_users(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    c=db()
    # The official account is excluded from friend/favorite UI; housekeeping runs on the
    # low-frequency retention task instead of every live-directory poll.
    me_row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    requested_language=request.query_params.get('language','en')
    _ensure_official_welcome(c,me,me_row['name'] if me_row else 'বন্ধু',requested_language)

    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,now))
    rows=c.execute("""SELECT u.id,u.name,p.last_seen,
      EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
      EXISTS(SELECT 1 FROM friends f WHERE f.user_id=? AND f.friend_id=u.id) AS is_friend,
      EXISTS(SELECT 1 FROM live_favorites f WHERE f.user_id=? AND f.other_user_id=u.id) AS is_favorite,
      EXISTS(SELECT 1 FROM friend_requests fr WHERE fr.sender_id=? AND fr.receiver_id=u.id AND fr.status='pending' AND fr.created>?) AS is_request_pending,
      (SELECT count(*) FROM live_messages m WHERE m.sender_id=u.id AND m.receiver_id=? AND m.read_at IS NULL AND (substr(m.content,1,14)!='MAYA_CALL_EVT:' AND substr(m.content,1,14)!='MAYA_GAME_EVT:')) AS unread_count,
      (SELECT max(m.created) FROM live_messages m WHERE ((m.sender_id=u.id AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=u.id)) AND (substr(m.content,1,14)!='MAYA_CALL_EVT:' AND substr(m.content,1,14)!='MAYA_GAME_EVT:')) AS last_message_at
      FROM users u JOIN auth_accounts a ON a.user_id=u.id
      LEFT JOIN live_presence p ON p.user_id=u.id
      WHERE u.id<>? ORDER BY last_message_at DESC NULLS LAST, is_favorite DESC, is_friend DESC, CASE WHEN p.last_seen>? THEN 0 ELSE 1 END, u.name COLLATE NOCASE""",(now,me,me,me,now-1800,me,me,me,me,now-90)).fetchall()
    official_unread=c.execute('SELECT count(*) FROM live_messages WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    official_last=c.execute('SELECT max(created) FROM live_messages WHERE sender_id=? AND receiver_id=?',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    official_story=bool(c.execute('SELECT 1 FROM user_statuses WHERE user_id=? AND expires>? LIMIT 1',(OFFICIAL_LIVE_ID,now)).fetchone())
    public_uids=_public_uid_map(c)
    referral_badges=_referral_public_badges(c)
    official_friend=False
    official_favorite=False
    friend_map={}
    for fr in c.execute('SELECT user_id,friend_id FROM friends').fetchall(): friend_map.setdefault(fr['user_id'],[]).append(fr['friend_id'])
    c.commit();c.close()
    people=[{'id':r['id'],'public_uid':public_uids.get(r['id']),'name':r['name'] or 'বন্ধু','avatar_url':_public_profile_avatar_url(r['id']),'online':bool(r['last_seen'] and r['last_seen']>now-90),'has_status':bool(r['has_status']),'is_friend':bool(r['is_friend']),'is_favorite':bool(r['is_favorite']),'is_request_pending':bool(r['is_request_pending']),'unread_count':int(r['unread_count'] or 0),'last_message_at':r['last_message_at'],'is_official':False,'friend_ids':friend_map.get(r['id'],[]),'friend_count':len(friend_map.get(r['id'],[])),'friend_badges':{fid:referral_badges.get(str(fid),{}) for fid in friend_map.get(r['id'],[])},**referral_badges.get(str(r['id']),{})} for r in rows]
    official={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN','online':True,'has_status':official_story,'is_friend':False,'is_favorite':False,'is_request_pending':False,'unread_count':int(official_unread or 0),'last_message_at':official_last,'is_official':True,'friend_ids':[],'friend_count':0}
    people.append(official)
    people.sort(key=lambda u:(u.get('last_message_at') is not None,u.get('last_message_at') or 0),reverse=True)
    return {'users':people,'me':{'id':me,'name':(me_row['name'] if me_row else '') or 'বন্ধু','avatar_url':_public_profile_avatar_url(me),'friend_ids':friend_map.get(me,[]),'friend_count':len(friend_map.get(me,[]))}}

CALL_EVENT_PREFIX='MAYA_CALL_EVT:'
CALL_EVENT_KINDS={'invite','accept','decline','offer','answer','ice','leave','end','participant','ice-restart-request'}

# WebSocket push keeps SDP/ICE signaling immediate; HTTP polling remains a fallback.
_LIVE_CALL_SOCKETS={}
_LIVE_CALL_SOCKET_LOCK=asyncio.Lock()
async def _publish_live_call_event(receiver_id,call_id,event):
    async with _LIVE_CALL_SOCKET_LOCK:
        sockets=list(_LIVE_CALL_SOCKETS.get((receiver_id,call_id),set()))
    stale=[]
    for ws in sockets:
        try: await ws.send_json({'type':'event','event':event})
        except Exception: stale.append(ws)
    if stale:
        async with _LIVE_CALL_SOCKET_LOCK:
            current=_LIVE_CALL_SOCKETS.get((receiver_id,call_id),set())
            for ws in stale: current.discard(ws)
            if not current: _LIVE_CALL_SOCKETS.pop((receiver_id,call_id),None)

_MAYA_TURN_CACHE={'expires':0,'servers':None}
_MAYA_STUN_FALLBACK=[
    {'urls':'stun:stun.l.google.com:19302'},
    {'urls':'stun:stun.cloudflare.com:3478'},
    {'urls':'stun:stun1.l.google.com:19302'}
]

@app.get('/api/live/calls/ice-servers')
async def get_live_call_ice_servers(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    if _MAYA_TURN_CACHE['servers'] and _MAYA_TURN_CACHE['expires']>now:
        servers=_MAYA_TURN_CACHE['servers']
    else:
        servers=None
        raw=os.getenv('TURN_ICE_SERVERS_JSON','').strip()
        if raw:
            try:
                parsed=json.loads(raw)
                if isinstance(parsed,list) and parsed: servers=parsed
            except Exception: pass
        if not servers:
            domain=os.getenv('METERED_APP_DOMAIN','').strip().replace('https://','').replace('http://','').strip('/')
            api_key=os.getenv('METERED_TURN_API_KEY','').strip()
            if domain and api_key:
                try:
                    async with httpx.AsyncClient(timeout=4.0) as client:
                        response=await client.get(f'https://{domain}/api/v1/turn/credentials',params={'apiKey':api_key})
                        response.raise_for_status()
                        parsed=response.json()
                        if isinstance(parsed,list) and parsed: servers=parsed
                except Exception as exc:
                    print(f'[LIVE_CALL_TURN] credential fetch failed: {type(exc).__name__}')
        servers=servers or _MAYA_STUN_FALLBACK
        _MAYA_TURN_CACHE.update({'expires':now+300,'servers':servers})
    has_turn=any('turn:' in str(server.get('urls','')) or 'turns:' in str(server.get('urls','')) for server in servers if isinstance(server,dict))
    return {'iceServers':servers,'turnAvailable':has_turn}


# Game-room events are stored in the existing persistent live_messages table.
# This avoids a new database migration and keeps rooms recoverable across app restarts.
GAME_EVENT_PREFIX='MAYA_GAME_EVT:'
# Keep the legacy room identifier accepted for existing room/leaderboard clients.
# The Games Zone launcher itself exposes only the new MAYA Royale experience.
GAME_IDS={'royale','gun'}
def _game_room_events(c,room_id):
    prefix=GAME_EVENT_PREFIX+room_id+':'; pattern=prefix.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
    rows=c.execute("SELECT id,sender_id,receiver_id,content,created FROM live_messages WHERE content LIKE ? ESCAPE '\\' AND content NOT LIKE ? ORDER BY id ASC",(pattern,'%"kind":"voice"%')).fetchall()
    out=[]
    for row in rows:
        try:
            raw=str(row['content']); data=json.loads(raw[len(GAME_EVENT_PREFIX+room_id+':'):])
            data.update({'actor':row['sender_id'],'target':row['receiver_id'],'created':row['created']})
            out.append(data)
        except Exception: pass
    return out

def _game_room_add(c,room_id,actor,target,kind,payload):
    prefix=GAME_EVENT_PREFIX+room_id+':'
    if kind=='state':
        pattern=prefix.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'+ '\"kind\":\"state\"' + '%'
        c.execute("DELETE FROM live_messages WHERE sender_id=? AND content LIKE ? ESCAPE '\\'",(actor,pattern))
    body=prefix+json.dumps({'kind':kind,'payload':payload},ensure_ascii=False,separators=(',',':'))
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(actor,target,body,time.time()))

def _game_room_state(c,room_id):
    events=_game_room_events(c,room_id)
    if not events or events[0]['kind']!='create': return None
    first=events[0]; p=first['payload']; members={first['actor']:{'id':first['actor'],'name':p.get('host_name','বন্ধু'),'host':True,'ready':True,'team_id':1}}
    host_id=first['actor']; invitations={}
    started=None; seed=None
    for ev in events[1:]:
        kind=ev['kind']; payload=ev['payload']; actor=ev['actor']
        if kind=='invite': invitations[ev['target']]={'from':actor,'created':ev['created']}
        elif kind=='decline': invitations.pop(actor,None)
        elif kind=='join' and actor in invitations:
            members[actor]={'id':actor,'name':payload.get('name','বন্ধু'),'host':False,'ready':True,'team_id':int(payload.get('team_id',len(members)+1))}; invitations.pop(actor,None)
        elif kind=='leave':
            members.pop(actor,None)
            if actor==host_id and members:
                host_id=next(iter(members))
                for member in members.values(): member['host']=(member['id']==host_id)
        elif kind in ('start','restart') and actor==host_id: started=payload.get('started_at',ev['created']); seed=payload.get('seed')
    player_states={uid:{'id':uid,'x':360,'y':220,'z':0,'rot':0,'score':0,'life':100,'hp':100,'alive':True,'kills':0,'action':'idle','updated':time.time()} for uid in members}; results={}
    finished=False
    for ev in events[1:]:
        kind=ev['kind']; actor=ev['actor']; payload=ev['payload']
        if kind=='state' and actor in members:
            previous=player_states.get(actor,{})
            player_states[actor]={'id':actor,'x':payload.get('x',360),'y':payload.get('y',220),'z':payload.get('z',payload.get('y',220)),'rot':payload.get('rot',0),'score':payload.get('score',0),'life':previous.get('life',payload.get('life',100)),'hp':previous.get('hp',payload.get('hp',payload.get('life',100))),'alive':previous.get('alive',payload.get('alive',True)),'kills':previous.get('kills',payload.get('kills',0)),'action':payload.get('action','move'),'updated':ev['created']}
        elif kind=='hit' and actor in members:
            target=player_states.get(payload.get('target_id'))
            if target and target.get('alive',True):
                target['hp']=max(0,int(target.get('hp',100))-34)
                target['life']=target['hp']
                if target['hp']<=0:
                    target['alive']=False
                    player_states[actor]['kills']=int(player_states.get(actor,{}).get('kills',0))+1
        elif kind=='result' and actor in members: results[actor]={'id':actor,'score':payload.get('score',0),'elapsed':payload.get('elapsed',0),'created':ev['created']}
        elif kind=='finish': finished=True
        elif kind=='restart': player_states={}; results={}; finished=False
    winner_id=None;winner_team_id=None
    if started and len(members)>=2 and len(player_states)>=len(members):
        survivors=[uid for uid,st in player_states.items() if st.get('alive',True) and int(st.get('hp',100))>0]
        mode=p.get('mode','solo')
        if mode=='solo' and len(survivors)<=1:
            winner_id=survivors[0] if survivors else None
            finished=True
        elif mode in ('duo','squad'):
            alive_teams={members[uid].get('team_id',1) for uid in survivors if uid in members}
            if len(alive_teams)<=1:
                winner_team_id=next(iter(alive_teams)) if alive_teams else None
                winner_id=next((uid for uid in survivors if members[uid].get('team_id',1)==winner_team_id),None)
                finished=True
    invitations={uid:invite for uid,invite in invitations.items() if time.time()-float(invite.get('created',0))<1800}
    ranked=sorted([dict(m,score=results.get(m['id'],{}).get('score',player_states.get(m['id'],{}).get('score',0)),elapsed=results.get(m['id'],{}).get('elapsed',0)) for m in members.values()],key=lambda m:(-m['score'],m['elapsed'] if m['elapsed'] else 999999))
    return {'room_id':room_id,'game_id':p.get('game_id'),'mode':p.get('mode','solo'),'host_id':host_id,'max_players':p.get('max_players',10),'members':list(members.values()),'pending_invites':list(invitations.keys()),'started_at':started,'seed':seed,'finished':finished,'winner_id':winner_id,'winner_team_id':winner_team_id,'player_states':player_states,'results':results,'ranking':ranked,'events':[ev for ev in events if ev['kind']!='voice'][-30:]}

@app.post('/api/games/rooms')
def game_room_create(x:GameRoomCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.game_id not in GAME_IDS: raise HTTPException(400,'Invalid game')
    if x.max_players < 2 or x.max_players > 10: raise HTTPException(400,'২ থেকে ১০ জনের মধ্যে খেলোয়াড় বেছে নিন')
    c=db()
    row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    room_id=secrets.token_urlsafe(24)
    _game_room_add(c,room_id,me,me,'create',{'game_id':x.game_id,'max_players':x.max_players,'mode':x.mode,'host_name':row['name'] or 'বন্ধু'})
    c.commit(); state=_game_room_state(c,room_id); c.close()
    return {'ok':True,'room':state}

@app.post('/api/games/rooms/invite')
def game_room_invite(x:GameRoomInvite,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(403,'রুমের সদস্য নন')
    if state['started_at'] or state['finished']: c.close(); raise HTTPException(409,'ম্যাচ শুরু হয়ে গেছে')
    if len(state['members'])+len(state['pending_invites'])>=state['max_players']: c.close(); raise HTTPException(409,'রুম পূর্ণ')
    target=c.execute('SELECT name FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
    if not target or x.receiver_id==me: c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    if x.receiver_id in [m['id'] for m in state['members']] or x.receiver_id in state['pending_invites']: c.close(); return {'ok':True,'already_invited':True}
    _game_room_add(c,x.room_id,me,x.receiver_id,'invite',{'game_id':state['game_id']})
    c.commit(); c.close()
    return {'ok':True}

@app.get('/api/games/incoming')
def game_room_incoming(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); rows=c.execute('SELECT sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND content LIKE ? AND created>? ORDER BY id DESC LIMIT 30',(me,GAME_EVENT_PREFIX+'%','%"kind":"invite"%',time.time()-1800)).fetchall()
    invites=[]
    for row in rows:
        try:
            raw=str(row['content']); ix=raw.index(':',len(GAME_EVENT_PREFIX)); room_id=raw[len(GAME_EVENT_PREFIX):ix]
            state=_game_room_state(c,room_id)
            if not state or me not in state['pending_invites']: continue
            inviter_id=row['sender_id']
            inviter=c.execute('SELECT name FROM users WHERE id=?',(inviter_id,)).fetchone()
            item={'room_id':room_id,'game_id':state['game_id'],'from_id':inviter_id,'from_name':(inviter['name'] if inviter else '') or 'বন্ধু','created':row['created']}
            if not any(x['room_id']==room_id for x in invites): invites.append(item)
        except Exception: continue
    c.close(); return {'invites':invites[:10]}

@app.post('/api/games/rooms/respond')
def game_room_respond(x:GameRoomRespond,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in state['pending_invites']: c.close(); raise HTTPException(404,'আমন্ত্রণ পাওয়া যায়নি')
    if x.accept and state['started_at']: c.close(); raise HTTPException(409,'ম্যাচ ইতিমধ্যে শুরু হয়েছে')
    if x.accept:
        # A concurrent invite race may leave more pending invitations than
        # free seats. Let the first valid acceptance fill the room; subsequent
        # acceptances are rejected by the member-count check.
        if len(state['members'])>=state['max_players']:
            c.close(); raise HTTPException(409,'রুম পূর্ণ')
        row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
        mode=state.get('mode','solo')
        team_size=2 if mode=='duo' else 4 if mode=='squad' else 1
        team_counts={}
        for member in state['members']:
            tid=int(member.get('team_id',1));team_counts[tid]=team_counts.get(tid,0)+1
        available=next((tid for tid,count in sorted(team_counts.items()) if count<team_size),max(team_counts.keys(),default=0)+1)
        _game_room_add(c,x.room_id,me,state['host_id'],'join',{'name':(row['name'] if row else '') or 'বন্ধু','team_id':available})
    else: _game_room_add(c,x.room_id,me,state['host_id'],'decline',{})
    c.commit(); state=_game_room_state(c,x.room_id); c.close()
    return {'ok':True,'room':state if x.accept else None}

@app.get('/api/games/rooms/{room_id}')
def game_room_state(room_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or (me not in [m['id'] for m in state['members']] and me not in state['pending_invites']):
        c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    c.close(); return {'room':state}

@app.post('/api/games/rooms/start')
def game_room_start(x:GameRoomStart,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or state['host_id']!=me: c.close(); raise HTTPException(403,'শুধু Host শুরু করতে পারবেন')
    if len(state['members'])<2: c.close(); raise HTTPException(409,'কমপক্ষে ২ জন খেলোয়াড় দরকার')
    if state['started_at']: c.close(); return {'ok':True,'room':state}
    for invited_id in state['pending_invites']:_game_room_add(c,x.room_id,invited_id,me,'decline',{})
    _game_room_add(c,x.room_id,me,me,'start',{'started_at':time.time(),'seed':secrets.randbelow(2147483647)})
    c.commit(); state=_game_room_state(c,x.room_id); c.close()
    return {'ok':True,'room':state}



@app.post('/api/games/rooms/restart')
def game_room_restart(x:GameRoomStart,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or state['host_id']!=me: c.close(); raise HTTPException(403,'শুধু Host আবার ম্যাচ শুরু করতে পারবেন')
    if len(state['members'])<2: c.close(); raise HTTPException(409,'কমপক্ষে ২ জন খেলোয়াড় দরকার')
    if not state['finished']: c.close(); raise HTTPException(409,'আগের ম্যাচ শেষ হয়নি')
    _game_room_add(c,x.room_id,me,me,'restart',{'started_at':time.time(),'seed':secrets.randbelow(2147483647)})
    c.commit(); state=_game_room_state(c,x.room_id); c.close(); return {'ok':True,'room':state}

@app.post('/api/games/rooms/state')
def game_room_update_state(x:GameRoomAction,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if not state['started_at'] or state['finished']: c.close(); raise HTTPException(409,'ম্যাচ চালু নেই')
    if x.action not in {'move','attack','jump','boost','hide','reveal','tag','collect','hit','shoot','reload','eliminate','heal'}: c.close(); raise HTTPException(400,'Invalid action')
    if x.action=='hit':
        target=state['player_states'].get(x.target_id or '')
        attacker=state['player_states'].get(me)
        if not target or x.target_id==me or not target.get('alive',True) or not attacker or not attacker.get('alive',True) or (state.get('mode') in ('duo','squad') and next((m.get('team_id') for m in state['members'] if m['id']==x.target_id),None)==next((m.get('team_id') for m in state['members'] if m['id']==me),None)):
            c.close(); raise HTTPException(409,'টার্গেট আর ম্যাচে নেই')
        distance=((float(attacker.get('x',0))-float(target.get('x',0)))**2+(float(attacker.get('z',0))-float(target.get('z',0)))**2)**0.5
        if distance>65:
            c.close(); raise HTTPException(409,'গুলি করার দূরত্বের বাইরে')
        last_hit=c.execute("SELECT created FROM live_messages WHERE sender_id=? AND receiver_id=? AND content LIKE ? AND content LIKE ? ORDER BY id DESC LIMIT 1",(me,state['host_id'],GAME_EVENT_PREFIX+'%','%\"kind\":\"hit\"%')).fetchone()
        if last_hit:
            try:
                raw=str(last_hit['content']); pos=raw.index(':',len(GAME_EVENT_PREFIX)); event=json.loads(raw[pos+1:])
                if event.get('kind')=='hit' and time.time()-float(last_hit['created'])<0.35:
                    c.close(); raise HTTPException(429,'গুলি করার গতি বেশি')
            except HTTPException: raise
            except Exception: pass
    event_payload={'x':x.x,'y':x.y,'z':x.z,'rot':x.rot,'score':x.score,'life':x.life,'hp':x.hp,'alive':x.alive,'kills':x.kills,'action':x.action,'target_id':x.target_id}
    _game_room_add(c,x.room_id,me,state['host_id'],'hit' if x.action=='hit' else 'state',event_payload)
    c.commit(); c.close(); return {'ok':True}

@app.post('/api/games/rooms/result')
def game_room_submit_result(x:GameRoomResult,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if not state['started_at']: c.close(); raise HTTPException(409,'ম্যাচ শুরু হয়নি')
    if state['finished']: c.close(); raise HTTPException(409,'ম্যাচ ইতিমধ্যে শেষ হয়েছে')
    if me in state['results']:
        if state['members'] and len(state['results'])>=len(state['members']):
            _game_room_add(c,x.room_id,state['host_id'],state['host_id'],'finish',{})
            c.commit(); state=_game_room_state(c,x.room_id)
        c.close(); return {'ok':True,'already_submitted':True,'ranking':state['ranking'],'room':state}
    _game_room_add(c,x.room_id,me,state['host_id'],'result',{'score':x.score,'elapsed':x.elapsed,'game_id':state['game_id']})
    c.commit(); state=_game_room_state(c,x.room_id)
    if len(state['results'])>=len(state['members']):
        _game_room_add(c,x.room_id,state['host_id'],state['host_id'],'finish',{})
        c.commit(); state=_game_room_state(c,x.room_id)
    c.close(); return {'ok':True,'room':state}


@app.get('/api/games/leaderboard/{game_id}')
def game_leaderboard(game_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if game_id not in GAME_IDS: raise HTTPException(400,'Invalid game')
    c=db()
    rows=c.execute('SELECT sender_id,content,created FROM live_messages WHERE content LIKE ? ORDER BY id DESC LIMIT 12000',(GAME_EVENT_PREFIX+'%',)).fetchall()
    room_results={}; finished_rooms=set()
    for row in rows:
        try:
            raw=str(row['content']); pos=raw.index(':',len(GAME_EVENT_PREFIX)); rid=raw[len(GAME_EVENT_PREFIX):pos]
            event=json.loads(raw[pos+1:]); kind=event.get('kind')
            if kind=='finish': finished_rooms.add(rid)
            elif kind=='result' and event.get('payload',{}).get('game_id')==game_id:
                room_results.setdefault(rid,[]).append((row['sender_id'],int(event['payload'].get('score',0)),float(event['payload'].get('elapsed',0)),row['created']))
        except Exception: continue
    totals={}
    for rid in finished_rooms:
        results=room_results.get(rid,[])
        if not results: continue
        winner=sorted(results,key=lambda z:(-z[1],z[2] if z[2]>0 else 999999))[0][0]
        for uid,points,elapsed,created in results:
            item=totals.setdefault(uid,{'user_id':uid,'games':0,'wins':0,'score':0,'best_score':0,'last_played':created})
            item['games']+=1; item['score']+=points; item['best_score']=max(item['best_score'],points); item['last_played']=max(item['last_played'],created)
            if uid==winner:item['wins']+=1
    board=[]
    for item in totals.values():
        row=c.execute('SELECT name FROM users WHERE id=?',(item['user_id'],)).fetchone()
        item['name']=(row['name'] if row else 'বন্ধু')
        item['avatar_url']=_public_profile_avatar_url(item['user_id'])
        board.append(item)
    board.sort(key=lambda x:(-x['wins'],-x['best_score'],-x['score']))
    my_rank=next((i+1 for i,x in enumerate(board) if x['user_id']==me),None)
    c.close(); return {'game_id':game_id,'top':board[:200],'my_rank':my_rank,'total_players':len(board)}

@app.get('/api/games/rooms/voice/ice-servers')
def game_voice_ice_servers(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    raw=os.getenv('TURN_ICE_SERVERS_JSON','').strip()
    if raw:
        try:
            servers=json.loads(raw)
            if isinstance(servers,list) and servers:return {'iceServers':servers,'turn_configured':True}
        except Exception: pass
    return {'iceServers':[{'urls':'stun:stun.l.google.com:19302'},{'urls':'stun:stun.cloudflare.com:3478'}],'turn_configured':False}

@app.post('/api/games/rooms/voice/signal')
def game_voice_signal(x:GameVoiceSignal,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.kind not in {'offer','answer','ice','leave','hello'} or x.receiver_id==me: raise HTTPException(400,'Invalid voice signal')
    if len(json.dumps(x.payload,ensure_ascii=False))>24000: raise HTTPException(413,'Voice signal too large')
    c=db(); state=_game_room_state(c,x.room_id)
    members=[m['id'] for m in state['members']] if state else []
    if me not in members or x.receiver_id not in members: c.close(); raise HTTPException(403,'ভয়েস চ্যাটের সদস্য নন')
    _game_room_add(c,x.room_id,me,x.receiver_id,'voice',{'signal_type':x.kind,'data':x.payload})
    c.commit(); c.close(); return {'ok':True}

@app.get('/api/games/rooms/voice/events')
def game_voice_events(room_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(403,'ভয়েস চ্যাটের সদস্য নন')
    prefix=GAME_EVENT_PREFIX+room_id+':'
    rows=c.execute("SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND substr(content,1,?)=? AND content LIKE ? AND id>? ORDER BY id ASC LIMIT 100",(me,len(prefix),prefix,'%' + '"kind":"voice"' + '%',max(0,after))).fetchall()
    # Advance only to the last row actually returned. MAX(id) can skip events
    # when more than 100 signaling rows accumulated between polls.
    cursor=int(rows[-1]['id']) if rows else max(0,after)
    c.close(); out=[]
    for row in rows:
        try:
            raw=str(row['content']); event=json.loads(raw[len(GAME_EVENT_PREFIX+room_id+':'):])
            if event.get('kind')=='voice': out.append({'id':row['id'],'from':row['sender_id'],'kind':event['payload'].get('signal_type'),'data':event['payload'].get('data',{})})
        except Exception: continue
    return {'events':out,'cursor':cursor}

@app.post('/api/games/rooms/{room_id}/leave')
def game_room_leave(room_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    _game_room_add(c,room_id,me,state['host_id'],'leave',{})
    c.commit()
    # If a player leaves after submitting a result, re-evaluate completion
    # against the remaining members so the room cannot get stuck unfinished.
    updated=_game_room_state(c,room_id)
    if updated and updated['started_at'] and not updated['finished'] and updated['members'] and len(updated['results'])>=len(updated['members']):
        _game_room_add(c,room_id,updated['host_id'],updated['host_id'],'finish',{})
        c.commit()
    c.close(); return {'ok':True}

@app.websocket('/ws/live/calls')
async def live_call_signal_socket(websocket:WebSocket,call_id:str):
    me=_auth_session(websocket)
    if not me or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id):
        await websocket.close(code=4401);return
    c=db()
    try:
        member=c.execute("SELECT 1 FROM live_messages WHERE content LIKE ? AND (sender_id=? OR receiver_id=?) LIMIT 1",(CALL_EVENT_PREFIX+call_id+':%',me,me)).fetchone()
    finally: c.close()
    if not member:
        await websocket.close(code=4403);return
    await websocket.accept()
    key=(me,call_id)
    async with _LIVE_CALL_SOCKET_LOCK: _LIVE_CALL_SOCKETS.setdefault(key,set()).add(websocket)
    try:
        await websocket.send_json({'type':'ready'})
        while True:
            try:
                message=await asyncio.wait_for(websocket.receive_text(),timeout=25)
                if message=='ping': await websocket.send_json({'type':'pong'})
            except asyncio.TimeoutError:
                await websocket.send_json({'type':'ping'})
    except WebSocketDisconnect: pass
    except Exception: pass
    finally:
        async with _LIVE_CALL_SOCKET_LOCK:
            sockets=_LIVE_CALL_SOCKETS.get(key,set());sockets.discard(websocket)
            if not sockets: _LIVE_CALL_SOCKETS.pop(key,None)

@app.post('/api/live/calls/events')
async def send_live_call_event(x:LiveCallEventCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.kind not in CALL_EVENT_KINDS: raise HTTPException(400,'Invalid call event')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',x.call_id): raise HTTPException(400,'Invalid call ID')
    if x.receiver_id==me or x.receiver_id==OFFICIAL_LIVE_ID: raise HTTPException(400,'Invalid call participant')
    c=db()
    target=c.execute('SELECT u.id,p.last_seen FROM users u LEFT JOIN live_presence p ON p.user_id=u.id WHERE u.id=? AND u.id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    if x.kind=='invite' and not (target['last_seen'] and target['last_seen']>time.time()-90):
        c.close()
        return {'ok':True,'delivered':False,'recipient_online':False}
    call_pattern=CALL_EVENT_PREFIX+x.call_id+':%'
    membership=c.execute(
        "SELECT EXISTS(SELECT 1 FROM live_messages WHERE content LIKE ? AND (sender_id=? OR receiver_id=?)) AS is_member, "
        "EXISTS(SELECT 1 FROM live_messages WHERE content LIKE ?) AS call_exists",
        (call_pattern,me,me,call_pattern),
    ).fetchone()
    if x.kind!='invite' and not membership['is_member']:
        c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    if x.kind=='invite' and not membership['is_member'] and membership['call_exists']:
        c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    body=json.dumps({'call_id':x.call_id,'kind':x.kind,'payload':x.payload,'from':me},ensure_ascii=False,separators=(',',':'))
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,x.receiver_id,CALL_EVENT_PREFIX+x.call_id+':'+body,time.time()))
    event={'id':cur.lastrowid,'call_id':x.call_id,'kind':x.kind,'payload':x.payload,'from':me}
    c.commit();c.close()
    await _publish_live_call_event(x.receiver_id,x.call_id,event)
    return {'ok':True}

@app.get('/api/live/calls/incoming')
def get_live_call_invites(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    rows=c.execute("SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND created>? ORDER BY id DESC LIMIT 10",(me,CALL_EVENT_PREFIX+'%"kind":"invite"%',time.time()-180)).fetchall()
    out=[]
    for row in rows:
        try:
            raw=str(row['content']);payload=json.loads(raw[raw.index('{'):])
            if payload.get('kind')=='invite':
                responded=c.execute("SELECT 1 FROM live_messages WHERE sender_id=? AND content LIKE ? AND created>? LIMIT 1",(me,CALL_EVENT_PREFIX+payload.get('call_id','')+':%',row['created'])).fetchone()
                if responded: continue
                payload.update({'id':row['id'],'created':row['created']});out.append(payload)
        except Exception:continue
    c.close()
    return {'invites':out}

@app.get('/api/live/calls/events')
def get_live_call_events(request:Request,call_id:str,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id): raise HTTPException(400,'Invalid call ID')
    c=db()
    rows=c.execute('SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND id>? AND created>? ORDER BY id ASC LIMIT 100',(me,CALL_EVENT_PREFIX+call_id+':%',max(0,after),time.time()-7200)).fetchall()
    c.close();events=[]
    for row in rows:
        try:
            item=json.loads(str(row['content'])[len(CALL_EVENT_PREFIX+call_id+':'):])
            item.update({'id':row['id'],'created':row['created']})
            events.append(item)
        except Exception: continue
    return {'events':events}

@app.post('/api/live/calls/log')
def save_live_call_log(request:Request,receiver_id:str,kind:str,duration:int,call_id:str,outcome:str='completed',started_at:float=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if receiver_id==me or receiver_id==OFFICIAL_LIVE_ID or kind not in ('audio','video','group') or outcome not in ('completed','declined','missed'):
        raise HTTPException(400,'Invalid call log')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id): raise HTTPException(400,'Invalid call ID')
    c=db()
    target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(receiver_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    membership=c.execute("SELECT 1 FROM live_messages WHERE content LIKE ? AND ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) LIMIT 1",(CALL_EVENT_PREFIX+call_id+':%',me,receiver_id,receiver_id,me)).fetchone()
    if not membership and outcome!='missed': c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    seconds=max(0,min(86400,int(duration)))
    called_at=max(0,min(time.time(),float(started_at or time.time())))
    content='MAYA_CALL_LOG:'+json.dumps({'kind':kind,'duration':seconds,'minutes':seconds//60,'ended':True,'outcome':outcome,'called_at':called_at},separators=(',',':'))
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,receiver_id,content,time.time()))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(receiver_id,me,content,time.time()))
    c.commit();c.close()
    return {'message':dict(row)}

@app.get('/api/live/unread')
def live_unread_count(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,time.time()))
    count=c.execute("SELECT count(*) FROM live_messages WHERE receiver_id=? AND read_at IS NULL AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(me,time.time()-CHAT_RETENTION_SECONDS)).fetchone()[0]
    c.close()
    return {'unread_count':int(count or 0)}

@app.get('/api/live/messages/{other_user_id}')
def live_messages(other_user_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if other_user_id==me: raise HTTPException(400,'নিজের সঙ্গে চ্যাট করা যাবে না')
    c=db()
    if other_user_id==OFFICIAL_LIVE_ID:
        other={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN'}
    else:
        other=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(other_user_id,)).fetchone()
        if not other: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=?",(now,now-1800))
    if other_user_id!=OFFICIAL_LIVE_ID:
        presence=c.execute('SELECT last_seen FROM live_presence WHERE user_id=?',(other_user_id,)).fetchone()
        if presence and presence['last_seen']>now-90:c.execute("UPDATE live_messages SET delivered_at=COALESCE(delivered_at,?) WHERE sender_id=? AND receiver_id=? AND delivered_at IS NULL AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(now,me,other_user_id))
    rows=c.execute("""SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages
      WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND id>? AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')
      ORDER BY id ASC LIMIT 200""",(me,other_user_id,other_user_id,me,max(0,after),now-CHAT_RETENTION_SECONDS)).fetchall()
    c.execute("UPDATE live_messages SET read_at=? WHERE sender_id=? AND receiver_id=? AND read_at IS NULL AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(time.time(),other_user_id,me,now-CHAT_RETENTION_SECONDS))
    receipts=c.execute("SELECT id,read_at,delivered_at FROM live_messages WHERE sender_id=? AND receiver_id=? AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:') ORDER BY id DESC LIMIT 200",(me,other_user_id,now-CHAT_RETENTION_SECONDS)).fetchall()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=? AND ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?))",(now,now-1800,me,other_user_id,other_user_id,me))
    friend_requests=c.execute('SELECT id,status FROM friend_requests WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)',(me,other_user_id,other_user_id,me)).fetchall()
    for fr in friend_requests:
        if fr['status']=='expired':
            c.execute("UPDATE live_messages SET content=? WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND content LIKE ?",(_friend_request_message(fr['id'],'বন্ধু','expired'),me,other_user_id,other_user_id,me,'MAYA_FRIEND_REQUEST:%'))
    c.commit();c.close()
    return {'user':{'id':other['id'],'name':other['name'] or 'বন্ধু'},'messages':[dict(r) for r in rows],'receipts':[dict(r) for r in receipts],'friend_requests':[dict(r) for r in friend_requests]}

@app.post('/api/live/messages')
def send_live_message(x:LiveMessageCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=x.content.strip()
    if not content: raise HTTPException(400,'মেসেজ লিখুন')
    if content.startswith(('MAYA_CALL_EVT:','MAYA_CALL_LOG:','MAYA_GAME_EVT:')): raise HTTPException(400,'Invalid message type')
    if x.receiver_id==me: raise HTTPException(400,'নিজেকে মেসেজ পাঠানো যাবে না')
    c=db()
    if x.receiver_id!=OFFICIAL_LIVE_ID:
        target=c.execute('SELECT u.id,p.last_seen FROM users u LEFT JOIN live_presence p ON p.user_id=u.id WHERE u.id=? AND u.id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
        if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time();presence=c.execute('SELECT last_seen FROM live_presence WHERE user_id=?',(x.receiver_id,)).fetchone() if x.receiver_id!=OFFICIAL_LIVE_ID else None
    delivered=now if presence and presence['last_seen']>now-90 else None
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created,delivered_at) VALUES(?,?,?,?,?)',(me,x.receiver_id,content,now,delivered))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'message':dict(row)}


@app.get('/api/live/status/{user_id}')
def get_live_status(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    if user_id==OFFICIAL_LIVE_ID:
        target={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN'}
    else:
        target=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
        if not target:
            c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    referral_badges=_referral_public_badges(c).get(str(user_id),{}) if user_id!=OFFICIAL_LIVE_ID else {'membership_tier':'Official','referral_verified':False,'referral_rank':None}
    rows=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC LIMIT 20',(user_id,now)).fetchall()
    c.close()
    return {'user':{'id':target['id'],'name':target['name'] or 'বন্ধু','avatar_url':_public_profile_avatar_url(user_id),**referral_badges},'statuses':[dict(r) for r in rows]}

@app.post('/api/live/status')
def create_live_status(x:UserStatusCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'স্ট্যাটাস লিখুন')
    now=time.time()
    c=db()
    c.execute('DELETE FROM user_statuses WHERE expires<=?',(now,))
    count=c.execute('SELECT count(*) FROM user_statuses WHERE user_id=? AND expires>?',(me,now)).fetchone()[0]
    if count>=20:
        c.close(); raise HTTPException(409,'একসঙ্গে সর্বোচ্চ ২০টি স্ট্যাটাস রাখা যাবে')
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(me,content,x.icon,x.theme,now,now+86400))
    row=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'ok':True,'status':dict(row),'count':count+1}

@app.delete('/api/live/status/item/{status_id}')
def delete_live_status(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    cur=c.execute('DELETE FROM user_statuses WHERE id=? AND user_id=?',(status_id,me))
    c.commit();c.close()
    if not cur.rowcount: raise HTTPException(404,'স্ট্যাটাস পাওয়া যায়নি')
    return {'ok':True}


def _story_ref_message(actor_name,kind,status,comment=''):
    payload={'type':'story_reference','action':kind,'actor':actor_name,'status_id':status['id'],'story':status['content'],'comment':comment,'created':time.time()}
    return 'MAYA_STORY_REF:'+json.dumps(payload,ensure_ascii=False,separators=(',',':'))

@app.get('/api/live/status/item/{status_id}/interactions')
def get_story_interactions(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    rows=c.execute("SELECT i.id,i.actor_id,i.kind,i.content,i.created,u.name FROM story_interactions i JOIN users u ON u.id=i.actor_id WHERE i.status_id=? ORDER BY i.id ASC",(status_id,)).fetchall()
    liked=any(r['actor_id']==me and r['kind']=='like' for r in rows)
    referral_badges=_referral_public_badges(c)
    result={'liked':liked,'like_count':sum(1 for r in rows if r['kind']=='like'),'comments':[{'id':r['id'],'user_id':r['actor_id'],'name':r['name'] or 'বন্ধু','content':r['content'],'created':r['created'],**referral_badges.get(str(r['actor_id']),{})} for r in rows if r['kind']=='comment']}
    c.close()
    return result

@app.post('/api/live/status/{status_id}/like')
def toggle_story_like(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    if story['user_id']==me: c.close(); raise HTTPException(400,'নিজের স্টোরিতে লাইক দেওয়া যাবে না')
    existing=c.execute("SELECT id FROM story_interactions WHERE status_id=? AND actor_id=? AND kind='like'",(status_id,me)).fetchone()
    if existing:
        c.execute("DELETE FROM story_interactions WHERE id=?",(existing['id'],)); liked=False
    else:
        c.execute("INSERT INTO story_interactions(status_id,actor_id,kind,content,created) VALUES(?,?,'like','',?)",(status_id,me,time.time())); liked=True
        actor=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
        c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,story['user_id'],_story_ref_message((actor['name'] if actor else '') or 'বন্ধু','like',dict(story)),time.time()))
    count=c.execute("SELECT count(*) FROM story_interactions WHERE status_id=? AND kind='like'",(status_id,)).fetchone()[0]
    c.commit();c.close()
    return {'ok':True,'liked':liked,'like_count':int(count)}

@app.post('/api/live/status/{status_id}/comment')
def comment_on_story(status_id:int,x:StoryCommentCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'কমেন্ট লিখুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    if story['user_id']==me: c.close(); raise HTTPException(400,'নিজের স্টোরিতে কমেন্ট করা যাবে না')
    actor=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    cur=c.execute("INSERT INTO story_interactions(status_id,actor_id,kind,content,created) VALUES(?,?,'comment',?,?)",(status_id,me,content,time.time()))
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,story['user_id'],_story_ref_message((actor['name'] if actor else '') or 'বন্ধু','comment',dict(story),content),time.time()))
    row=c.execute('SELECT id,created FROM story_interactions WHERE id=?',(cur.lastrowid,)).fetchone()
    referral_badges=_referral_public_badges(c).get(str(me),{})
    c.commit();c.close()
    return {'ok':True,'comment':{'id':row['id'],'user_id':me,'name':(actor['name'] if actor else '') or 'বন্ধু','content':content,'created':row['created'],**referral_badges}}


def _public_uid_map(c):
    rows=c.execute('SELECT id FROM users WHERE id IN (SELECT user_id FROM auth_accounts) ORDER BY id').fetchall()
    used=set(); result={}
    for row in rows:
        user_id=str(row['id'])
        candidate=100000 + (int(hashlib.sha256(('maya-public-uid:'+user_id).encode()).hexdigest()[:12],16) % 900000)
        start=candidate
        while candidate in used:
            candidate=100000 + ((candidate-99999) % 900000)
            if candidate==start:
                raise RuntimeError('Six-digit UID space exhausted')
        used.add(candidate); result[user_id]=f'{candidate:06d}'
    return result


# Referral and Rewards foundation. Paid rewards are intentionally driven only by a
# verified payment event; screenshot uploads or link clicks never count as paid.
_REFERRAL_TIERS=((20,'Super Ultra'),(18,'Premium Ultra'),(15,'Ultra'),(12,'Diamond'),(8,'Gold'),(5,'Silver'),(3,'Superstar Member'),(1,'Light Member'),(0,'Starter Member'))

def _referral_tier(count):
    return next(label for threshold,label in _REFERRAL_TIERS if count>=threshold)

def _referral_public_badges(c):
    """Return referral-count tier and rolling Top-10 verification for public profiles."""
    rows=c.execute("""SELECT u.id,u.created,COUNT(DISTINCT r.referred_id) AS signup_count,
        SUM(CASE WHEN r.status='paid' AND r.paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND NOT b.active) AS admin_revoked
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN referrals r ON r.referrer_id=u.id GROUP BY u.id,u.created""").fetchall()
    ranked=sorted(rows,key=lambda x:(-int(x['signup_count'] or 0),float(x['created'] or 0),str(x['id'])))
    result={}
    for rank,row in enumerate(ranked,1):
        count=int(row['signup_count'] or 0)
        admin_verified=bool(row['admin_verified'])
        result[str(row['id'])]={'membership_tier':_referral_tier(count),
            'referral_rank':rank,
            'referral_verified':bool(admin_verified or (not bool(row['admin_revoked']) and count>0 and rank<=10)),
            'admin_verified':admin_verified,
            'referral_count':count,'paid_referrals':int(row['paid_count'] or 0)}
    _ensure_quiz_schema(c,seed_bank=False)
    quiz_rows=c.execute("""SELECT u.id,COALESCE(s.points,0) AS points
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN quiz_scores s ON s.user_id=u.id""").fetchall()
    quiz_ranked=sorted(quiz_rows,key=lambda x:(-int(x['points'] or 0),str(x['id'])))
    quiz_flags={str(row['id']):bool(int(row['points'] or 0)>=5 and rank<=10)
        for rank,row in enumerate(quiz_ranked,1)}
    for uid,item in result.items():
        item['quiz_verified']=quiz_flags.get(uid,False)
    return result

def _ensure_referral_profile(c,user_id):
    row=c.execute('SELECT token FROM referral_profiles WHERE user_id=?',(user_id,)).fetchone()
    if row: return row['token']
    token=secrets.token_urlsafe(18)
    c.execute('INSERT INTO referral_profiles(user_id,token,created) VALUES(?,?,?) ON CONFLICT(user_id) DO NOTHING',
              (user_id,token,time.time()))
    row=c.execute('SELECT token FROM referral_profiles WHERE user_id=?',(user_id,)).fetchone()
    return row['token']

def _sync_referral_reward_credits(c,user_id,paid_count):
    """Record each cumulative paid-referral milestone once: 5, 10 and 15."""
    for milestone in (5,10,15):
        if paid_count>=milestone:
            c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                VALUES(?,?,1,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                (user_id,milestone,time.time()))


@app.get('/api/referrals/{user_id}')
def get_referral_dashboard(user_id:str,request:Request,response:Response):
    require_user(request,user_id)
    c=db()
    token=_ensure_referral_profile(c,user_id)
    own=c.execute("""SELECT COUNT(DISTINCT referred_id) AS total,
        SUM(CASE WHEN status='paid' AND paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid
        FROM referrals WHERE referrer_id=?""",(user_id,)).fetchone()
    paid_count=int(own['paid'] or 0)
    _sync_referral_reward_credits(c,user_id,paid_count)
    c.commit()
    earned=c.execute('SELECT COALESCE(SUM(months),0) AS months FROM referral_reward_ledger WHERE user_id=?',(user_id,)).fetchone()
    avatar_map=_user_avatar_map(c)
    photo_versions=_profile_photo_versions(c)
    # Membership badges and leaderboard rank are based on verified signups.
    # Paid subscriptions only unlock the separate 5/10/15-month reward milestones.
    rows=c.execute("""SELECT u.id,u.name,u.created,COUNT(DISTINCT r.referred_id) AS signup_count,
        SUM(CASE WHEN r.status='paid' AND r.paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
        EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND NOT b.active) AS admin_revoked
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN referrals r ON r.referrer_id=u.id
        GROUP BY u.id,u.name,u.created""",(time.time(),)).fetchall()
    ranked=sorted(rows,key=lambda x:(-int(x['signup_count'] or 0),float(x['created'] or 0),str(x['id'])))
    quiz_flags=_quiz_verified_map(c)
    # Every registered account is ranked, including users with zero referrals.
    # Blue Tick requires at least one successful referral and an overall Top-10 rank.
    eligible=ranked
    rank=next((i+1 for i,x in enumerate(eligible) if x['id']==user_id),None)
    def _leader_avatar_url(uid):
        version=photo_versions.get(str(uid))
        if version is not None:
            return f"/api/public/profile/{uid}/avatar?v={int(version*1000000)}"
        folder,key=_profile_avatar_path(str(uid))
        photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
        return f"/api/public/profile/{uid}/avatar?v={photo.stat().st_mtime_ns}" if photo else ''
    leaderboard=[]
    for i,row in enumerate(eligible[:200],1):
        signup_count=int(row['signup_count'] or 0)
        paid=int(row['paid_count'] or 0)
        leaderboard.append({'user_id':row['id'],'rank':i,'name':row['name'] or 'বন্ধু',
            'referrals':signup_count,'paid_subscribers':paid,'successful_signups':signup_count,
            'tier':_referral_tier(signup_count),'has_status':bool(row['has_status']),'verified':bool(row['admin_verified'] or (not bool(row['admin_revoked']) and signup_count>0 and i<=10)),
            'admin_verified':bool(row['admin_verified']),'quiz_verified':quiz_flags.get(str(row['id']),False),
            'avatar':avatar_map.get(str(row['id'])) or _default_user_avatar(row['id']),'avatar_url':_leader_avatar_url(row['id'])})
    own_row=next((row for row in rows if row['id']==user_id),None)
    signup_count=int(own['total'] or 0)
    own_tier=_referral_tier(signup_count)
    own_profile={'user_id':user_id,'name':(own_row['name'] if own_row else '') or 'বন্ধু',
        'rank':rank,'paid_subscribers':paid_count,'successful_signups':signup_count,
        'tier':own_tier,'verified':bool((own_row and own_row['admin_verified']) or (not bool(own_row and own_row['admin_revoked']) and signup_count>0 and rank and rank<=10)),
        'admin_verified':bool(own_row and own_row['admin_verified']),'quiz_verified':quiz_flags.get(str(user_id),False),
        'avatar':avatar_map.get(str(user_id)) or _default_user_avatar(user_id),'avatar_url':_leader_avatar_url(user_id)}
    thresholds=[0,1,3,5,8,12,15,18,20]
    tier_names=['Starter Member','Light Member','Superstar Member','Silver','Gold','Diamond','Ultra','Premium Ultra','Super Ultra']
    badges=[{'level':i,'name':tier_names[i],'threshold':threshold,'earned':signup_count>=threshold,
             'key':tier_names[i].lower().replace(' ','-')}
            for i,threshold in enumerate(thresholds)]
    next_badge=next((threshold for threshold in thresholds if threshold>signup_count),None)
    result={'ok':True,'link':f"{str(request.base_url).rstrip('/')}/r/{token}",
            'total_referrals':signup_count,'successful_signups':signup_count,
            'paid_subscribers':paid_count,'reward_months':int(earned['months'] or 0),
            'rank':rank,'tier':own_tier,'verified':own_profile['verified'],
            'me':own_profile,'leaderboard':leaderboard,'own_rank':rank,'badges':badges,
            'next_badge_at':next_badge,'referrals_to_next_badge':max(0,next_badge-signup_count) if next_badge is not None else 0,
            'payment_rewards_ready':False,'reward_credit_only':True}
    c.close()
    # Names and avatar URLs are public leaderboard data; never let a client cache stale profile edits.
    response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']='no-cache'
    return result

@app.get('/api/user-avatars')
def get_user_avatars(request:Request):
    if not _auth_session(request):
        raise HTTPException(401,'লগইন করুন')
    c=db(); avatars=_user_avatar_map(c); c.close()
    return {'ok':True,'avatars':avatars}

@app.put('/api/profile/{user_id}/avatar-choice')
def update_profile_avatar_choice(user_id:str,x:UserAvatarChoice,request:Request):
    require_user(request,user_id)
    if x.avatar not in USER_AVATAR_CHOICES:
        raise HTTPException(400,'সঠিক অ্যাভাটার বেছে নিন')
    c=db(); _ensure_user_avatar_table(c)
    c.execute('''INSERT INTO user_avatar_choices(user_id,avatar,updated) VALUES(?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET avatar=excluded.avatar,updated=excluded.updated''',
        (user_id,x.avatar,time.time()))
    c.commit(); c.close()
    return {'ok':True,'avatar':x.avatar}

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT u.name,u.about,a.phone,a.email FROM users u LEFT JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone(); public_uid=_public_uid_map(c).get(user_id); referral_badges=_referral_public_badges(c).get(str(user_id),{}); avatar_choice=_user_avatar_map(c).get(str(user_id),''); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    avatar_url=_public_profile_avatar_url(user_id)
    return {'name':row['name'] or 'বন্ধু','about':row['about'] or '','user_id':user_id,'public_uid':public_uid,'phone':row['phone'] or '', 'email':row['email'] or '',**referral_badges,'avatar':avatar_choice,'avatar_url':avatar_url}

@app.get('/api/public/profile/{user_id}/avatar')
def get_public_profile_avatar(user_id:str,request:Request):
    # Profile photos are public leaderboard/profile identity assets. The route must
    # also work for ordinary <img src> requests, which cannot attach the remember header.
    c=db(); _ensure_profile_photo_table(c)
    row=c.execute('SELECT image_data,content_type FROM profile_photos WHERE user_id=?',(str(user_id),)).fetchone()
    c.close()
    if row:
        return Response(content=bytes(row['image_data']),media_type=row['content_type'] or 'image/jpeg',headers={'Cache-Control':'no-store'})
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'no-store'})
    raise HTTPException(404,'Profile photo not found')

@app.get('/api/profile/{user_id}/avatar')
def get_profile_avatar(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); _ensure_profile_photo_table(c)
    row=c.execute('SELECT image_data,content_type FROM profile_photos WHERE user_id=?',(str(user_id),)).fetchone()
    c.close()
    if row:
        return Response(content=bytes(row['image_data']),media_type=row['content_type'] or 'image/jpeg',headers={'Cache-Control':'no-store'})
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'private, max-age=300'})
    raise HTTPException(404,'Profile photo not found')

@app.post('/api/profile/{user_id}/avatar')
def upload_profile_avatar(user_id:str,x:ProfileAvatarUpload,request:Request):
    require_user(request,user_id)
    try:
        header,payload=x.data_url.split(',',1)
        raw=base64.b64decode(payload,validate=True)
    except Exception:
        raise HTTPException(400,'সঠিক ছবি আপলোড করুন')
    if len(raw)>2_500_000:
        raise HTTPException(413,'ছবির সাইজ ২.৫ MB-এর মধ্যে রাখুন')
    if header!='data:image/jpeg;base64' or not raw.startswith(b'\xff\xd8\xff'):
        raise HTTPException(400,'ছবিটি JPEG ফরম্যাটে পাঠানো যায়নি')
    now=time.time()
    c=db(); _ensure_profile_photo_table(c)
    c.execute("""INSERT INTO profile_photos(user_id,image_data,content_type,updated)
        VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        image_data=excluded.image_data,content_type=excluded.content_type,updated=excluded.updated""",
        (str(user_id),raw,'image/jpeg',now))
    c.commit(); c.close()
    # Keep the legacy file copy when possible; the database copy is authoritative and persistent.
    folder,key=_profile_avatar_path(user_id)
    target=folder/(key+'.jpg')
    try: target.write_bytes(raw)
    except OSError: pass
    return {'ok':True,'avatar_url':f'/api/profile/{user_id}/avatar?v={int(now*1000000)}'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=?,about=? WHERE id=?',(name,' '.join(x.about.split()).strip(),user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_email():
    return (os.getenv('ADMIN_EMAIL','isimranyt@gmail.com').strip().lower())

def _admin_otp_db():
    c=db()
    c.execute("""CREATE TABLE IF NOT EXISTS admin_email_otp(
        id INTEGER PRIMARY KEY CHECK(id=1), email TEXT NOT NULL, code_hash TEXT NOT NULL,
        created REAL NOT NULL, expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
        verified_token_hash TEXT, verified_until REAL)""")
    c.commit()
    return c

def _admin_otp_hash(value):
    secret=os.getenv('AUTH_SECRET','mayabandhan-admin-otp-change-this')
    return hmac.new(secret.encode(),value.encode(),hashlib.sha256).hexdigest()

def _send_admin_otp(email, code):
    subject='MAYABANDHAN Admin verification code'
    body='Your MAYABANDHAN admin verification code is: '+code+'\\nThis code expires in 10 minutes. If you did not request it, ignore this email.'
    errors=[]

    # Try Resend first when configured.
    api_key=os.getenv('RESEND_API_KEY','').strip()
    sender=os.getenv('RESEND_FROM','onboarding@resend.dev').strip()
    if api_key:
        try:
            response=httpx.post(
                'https://api.resend.com/emails',
                headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},
                json={'from':sender,'to':[email],'subject':subject,'text':body},
                timeout=20
            )
            if response.status_code in (200,201):
                return
            errors.append('Resend HTTP '+str(response.status_code))
            print('ADMIN RESEND SEND FAILED:',response.status_code,response.text[:300],flush=True)
        except Exception as e:
            errors.append('Resend '+type(e).__name__)
            print('ADMIN RESEND SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)

    # Fall back to the SMTP credentials already configured on the Render service.
    smtp_host=os.getenv('SMTP_HOST','').strip()
    smtp_user=os.getenv('SMTP_USER','').strip()
    smtp_password=os.getenv('SMTP_APP_PASSWORD','').strip()
    smtp_port=int(os.getenv('SMTP_PORT','587') or 587)
    if smtp_host and smtp_user and smtp_password:
        try:
            import smtplib
            from email.message import EmailMessage
            message=EmailMessage()
            message['From']=os.getenv('SMTP_FROM','').strip() or smtp_user
            message['To']=email
            message['Subject']=subject
            message.set_content(body)
            if smtp_port==465:
                with smtplib.SMTP_SSL(smtp_host,smtp_port,timeout=20) as server:
                    server.login(smtp_user,smtp_password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(smtp_host,smtp_port,timeout=20) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(smtp_user,smtp_password)
                    server.send_message(message)
            return
        except Exception as e:
            errors.append('SMTP '+type(e).__name__)
            print('ADMIN SMTP SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)

    print('ADMIN OTP DELIVERY FAILED:',', '.join(errors) or 'No email provider configured',flush=True)
    raise HTTPException(503,'OTP পাঠানো যায়নি। Render-এর Resend sender অথবা SMTP সেটিংস যাচাই করুন')

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    email:Optional[str]=Field(default=None,max_length=254)
    password:str=Field(min_length=1,max_length=128)
class AdminOtpRequest(BaseModel):
    email:str=Field(min_length=3,max_length=254)
class AdminOtpVerify(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    otp:str=Field(min_length=6,max_length=6)
class AdminCreatePassword(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    return {'password_configured':admin_password_configured(),'email':_admin_email()}

@app.post('/api/admin/request-otp')
def admin_request_otp(x:AdminOtpRequest):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()):
        raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT created FROM admin_email_otp WHERE id=1').fetchone()
    if row and time.time()-row['created']<60:
        c.close()
        raise HTTPException(429,'এক মিনিট পরে আবার OTP চান')
    code=f'{secrets.randbelow(1000000):06d}'
    now=time.time()
    c.execute("""INSERT INTO admin_email_otp(id,email,code_hash,created,expires,attempts,verified_token_hash,verified_until)
        VALUES(1,?,?,?,?,0,NULL,NULL)
        ON CONFLICT(id) DO UPDATE SET email=excluded.email,code_hash=excluded.code_hash,created=excluded.created,
        expires=excluded.expires,attempts=0,verified_token_hash=NULL,verified_until=NULL""",
        (email,_admin_otp_hash(code),now,now+600))
    c.commit(); c.close()
    _send_admin_otp(email,code)
    return {'ok':True,'message':'আপনার ইমেইলে OTP পাঠানো হয়েছে'}

@app.post('/api/admin/verify-otp')
def admin_verify_otp(x:AdminOtpVerify):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT * FROM admin_email_otp WHERE id=1').fetchone()
    if not row or row['email']!=email or row['expires']<time.time() or row['attempts']>=5:
        c.close(); raise HTTPException(403,'OTP মেয়াদ শেষ। নতুন OTP নিন')
    if not hmac.compare_digest(row['code_hash'],_admin_otp_hash(x.otp)):
        c.execute('UPDATE admin_email_otp SET attempts=attempts+1 WHERE id=1'); c.commit(); c.close()
        raise HTTPException(403,'OTP সঠিক নয়')
    token=secrets.token_urlsafe(32)
    c.execute('UPDATE admin_email_otp SET verified_token_hash=?,verified_until=? WHERE id=1',
              (_admin_otp_hash(token),time.time()+600))
    c.commit(); c.close()
    return {'ok':True,'token':token}

@app.post('/api/admin/create-password')
def admin_create_password(x:AdminCreatePassword):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT verified_token_hash,verified_until FROM admin_email_otp WHERE id=1').fetchone()
    if not row or not row['verified_token_hash'] or row['verified_until']<time.time() or not hmac.compare_digest(row['verified_token_hash'],_admin_otp_hash(x.token)):
        c.close(); raise HTTPException(403,'ইমেইল যাচাই করুন, তারপর নতুন পাসওয়ার্ড দিন')
    hashed=_hash_admin_password(x.new_password)
    try:
        # Save the new credential and consume the verified OTP in one database
        # transaction so a successful response always means the password persisted.
        c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time()))
        c.execute('DELETE FROM admin_email_otp WHERE id=1')
        c.commit()
    except Exception:
        c.rollback()
        c.close()
        raise
    c.close()
    return {'ok':True,'message':'নতুন পাসওয়ার্ড তৈরি হয়েছে। এখন লগইন করুন'}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    email=(x.email or '').strip().lower()
    if email and not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    # One-time, expiring setup token; never accept a static default password.
    if admin_password_configured():
        raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires < time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db()
    c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time()))
    c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}

class AdminBroadcast(BaseModel):
    message:str=Field(min_length=1,max_length=2000)

@app.post('/api/admin/broadcast')
def admin_broadcast(x:AdminBroadcast,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'মেসেজ লিখুন')
    now=time.time();c=db()
    recipients=c.execute('SELECT user_id FROM auth_accounts').fetchall()
    for recipient in recipients:
        c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(OFFICIAL_LIVE_ID,recipient['user_id'],message,now))
    c.commit();c.close()
    return {'ok':True,'sent':len(recipients)}

@app.post('/api/admin/story')
def admin_publish_story(x:UserStatusCreate,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'স্টোরির লেখা লিখুন')
    now=time.time();c=db()
    c.execute('DELETE FROM user_statuses WHERE user_id=? AND expires<=?',(OFFICIAL_LIVE_ID,now))
    count=c.execute('SELECT count(*) FROM user_statuses WHERE user_id=? AND expires>?',(OFFICIAL_LIVE_ID,now)).fetchone()[0]
    if count>=20:
        c.close();raise HTTPException(409,'সর্বোচ্চ ২০টি সক্রিয় স্টোরি রাখা যাবে')
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(OFFICIAL_LIVE_ID,content,x.icon,x.theme,now,now+86400))
    row=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'ok':True,'story':dict(row)}

@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result

class AdminBlueTickGrant(BaseModel):
    user_id:str=Field(min_length=1,max_length=200)

@app.get('/api/admin/blue-tick/avatar/{user_id}')
def admin_blue_tick_avatar(user_id:str,request:Request):
    require_admin(request)
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'private, max-age=300'})
    raise HTTPException(404,'Profile photo not found')


@app.get('/api/admin/blue-tick/search')
def admin_blue_tick_search(request:Request,uid:str):
    require_admin(request)
    public_uid=''.join(ch for ch in str(uid) if ch.isdigit())
    if len(public_uid)!=6: raise HTTPException(400,'৬ সংখ্যার UID লিখুন')
    c=db()
    uid_map=_public_uid_map(c)
    user_id=next((key for key,value in uid_map.items() if value==public_uid),None)
    if not user_id:
        c.close(); raise HTTPException(404,'এই UID-তে কোনো সদস্য পাওয়া যায়নি')
    row=c.execute('SELECT id,name FROM users WHERE id=?',(user_id,)).fetchone()
    active=bool(c.execute('SELECT 1 FROM admin_blue_ticks WHERE user_id=? AND active',(user_id,)).fetchone())
    c.close()
    if not row: raise HTTPException(404,'সদস্য পাওয়া যায়নি')
    folder,key=_profile_avatar_path(user_id)
    photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
    return {'ok':True,'user_id':user_id,'uid':public_uid,'name':row['name'] or 'বন্ধু',
            'avatar_url':f'/api/admin/blue-tick/avatar/{user_id}?v={photo.stat().st_mtime_ns}' if photo else '',
            'already_verified':active}

@app.post('/api/admin/blue-tick')
def admin_blue_tick_grant(x:AdminBlueTickGrant,request:Request):
    require_admin(request)
    c=db()
    row=c.execute('SELECT id FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'সদস্য পাওয়া যায়নি')
    c.execute('INSERT INTO admin_blue_ticks(user_id,granted_at,active) VALUES(?,?,TRUE) ON CONFLICT(user_id) DO UPDATE SET granted_at=excluded.granted_at,active=TRUE',(x.user_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'user_id':x.user_id,'verified':True}

@app.get('/api/admin/blue-tick')
def admin_blue_tick_status(request:Request):
    require_admin(request)
    c=db()
    rows=c.execute('SELECT b.user_id,b.granted_at,u.name FROM admin_blue_ticks b JOIN users u ON u.id=b.user_id WHERE b.active ORDER BY b.granted_at DESC').fetchall()
    uid_map=_public_uid_map(c)
    result=[]
    for row in rows:
        uid=str(row['user_id'])
        folder,key=_profile_avatar_path(uid)
        photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
        result.append({'user_id':uid,'uid':uid_map.get(uid,''),'name':row['name'] or 'বন্ধু',
            'granted_at':row['granted_at'],
            'avatar_url':f'/api/admin/blue-tick/avatar/{uid}?v={photo.stat().st_mtime_ns}' if photo else ''})
    c.close()
    return {'ok':True,'users':result}

@app.delete('/api/admin/blue-tick/{user_id}')
def admin_blue_tick_cancel(user_id:str,request:Request):
    require_admin(request)
    c=db()
    cur=c.execute('UPDATE admin_blue_ticks SET active=FALSE WHERE user_id=? AND active',(user_id,))
    c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'এই সদস্যের অ্যাডমিন ব্লু টিক নেই')
    return {'ok':True,'user_id':user_id,'verified':False}



@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    if not key:
        c.close(); raise HTTPException(400,'প্রশ্নটি লিখুন')
    answer=x.answer.strip()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    # Remove every user-owned record and both sides of social/live relationships.
    c.execute('DELETE FROM live_messages WHERE sender_id=? OR receiver_id=?',(user_id,user_id))
    c.execute('DELETE FROM friend_requests WHERE sender_id=? OR receiver_id=?',(user_id,user_id))
    c.execute('DELETE FROM friends WHERE user_id=? OR friend_id=?',(user_id,user_id))
    c.execute('DELETE FROM live_favorites WHERE user_id=? OR other_user_id=?',(user_id,user_id))
    c.execute('DELETE FROM story_interactions WHERE actor_id=? OR status_id IN (SELECT id FROM user_statuses WHERE user_id=?)',(user_id,user_id))
    c.execute('DELETE FROM live_presence WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM user_statuses WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute("""CREATE TABLE IF NOT EXISTS auth_registration_otps(
        identifier TEXT PRIMARY KEY, name TEXT NOT NULL, password_hash TEXT NOT NULL,
        language TEXT NOT NULL DEFAULT 'bn', otp_hash TEXT NOT NULL,
        expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)""")
    account=c.execute('SELECT email,phone FROM auth_accounts WHERE user_id=?',(user_id,)).fetchone()
    if account:
        # A permanent deletion releases the identifier and clears its registration
        # throttle, so the same phone/email can be used to create a fresh account.
        for identity in (account['email'],account['phone']):
            if identity:
                c.execute('DELETE FROM auth_attempts WHERE identity=?',(identity,))
                c.execute('DELETE FROM auth_attempts WHERE identity=?',('register:'+identity,))
                c.execute('DELETE FROM auth_registration_otps WHERE identifier=?',(identity,))
    c.execute('DELETE FROM auth_attempts WHERE identity=?',('forgot:'+user_id,))
    c.execute('DELETE FROM auth_remember_tokens WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_recovery_devices WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_password_resets WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM referrals WHERE referred_id=? OR referrer_id=?',(user_id,user_id))
    c.execute('DELETE FROM referral_profiles WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM referral_reward_ledger WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}
    try:
        value=json.loads(cleaned)
    except Exception:
        left=cleaned.find('['); right=cleaned.rfind(']')
        try: value=json.loads(cleaned[left:right+1]) if left>=0 and right>left else None
        except Exception: value=None
    if not isinstance(value,list) or len(value)!=expected or not all(isinstance(v,str) for v in value):
        return None
    return [v.strip() for v in value]

async def translate_selected_text(text, language):
    if not str(text or '').strip():
        return text
    # Local knowledge remains the source of every answer. Translation is only
    # a language-rendering step; Google Translate is tried before AI translation backup.
    localized=await google_translate_text(text,language)
    if localized:
        return localized
    payload=json.dumps([str(text)],ensure_ascii=False)
    try:
        translated,_=await ask_provider([{'role':'user','content':payload}],None,language=language,translation_only=True,max_tokens=1200)
        values=_parse_translation_array(translated,1)
        return values[0] if values and values[0] else None
    except Exception:
        return None

@app.post('/api/translate-ui')
async def translate_ui(x:TranslateUI,request:Request):
    require_user(request,x.user_id)
    if x.language not in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        raise HTTPException(400,'Unsupported translation language')
    if any(len(t)>1800 for t in x.texts):
        raise HTTPException(400,'Text too long')
    payload=json.dumps(x.texts,ensure_ascii=False)
    translated,_=await ask_provider([{'role':'user','content':payload}],None,language=x.language,translation_only=True,max_tokens=1800)
    if not translated:
        raise HTTPException(503,'Translation provider is unavailable')
    cleaned=translated.strip().replace(chr(96)*3+'json','').replace(chr(96)*3,'').strip()
    try:
        result=json.loads(cleaned)
    except Exception:
        left=cleaned.find('['); right=cleaned.rfind(']')
        try: result=json.loads(cleaned[left:right+1]) if left>=0 and right>left else None
        except Exception: result=None
    if not isinstance(result,list) or len(result)!=len(x.texts) or not all(isinstance(v,str) for v in result):
        raise HTTPException(502,'Translation response was incomplete')
    return {'translations':result}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
           'multilingual_qa_records':c.execute('SELECT count(*) FROM multilingual_qa').fetchone()[0],
           'romantic_prompts':c.execute('SELECT count(*) FROM romantic_qa').fetchone()[0],
           'characters':len(ALL_CHARS)}
    c.close()
    providers={
      'Gemini':bool(os.getenv('GEMINI_API_KEY','').strip()),
      'Groq':bool(os.getenv('GROQ_API_KEY','').strip()),
      'OpenRouter':bool((os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()),
      'SambaNova':bool((os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()),
      'Cohere':bool((os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip())}
    return {'ok':True,**stats,'profile_photos':50,
            'admin_password_set':admin_password_configured(),
            'persistent_storage':bool(os.path.ismount('/srv/data')),
            'ai_providers_configured':providers}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'city':x.get('city',''),'bio':(x.get('persona',{}).get('about') or [''])[0],'image':'/static/photos/profile-photos-50.webp'} for x in ALL_CHARS]

@app.post('/api/setup')
def setup(x:Setup,request:Request):
    require_user(request,x.user_id)
    if x.character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,character_id=excluded.character_id",(x.user_id,x.name.strip() or 'বন্ধু','friend',x.character_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'character_id':x.character_id}

async def chat_multilingual(x:Chat,request:Request):
    require_user(request,x.user_id)
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=photo_request_intent(text)
    latin_input=bool(re.search(r'[A-Za-z]',text)) and not re.search(r'[\u0980-\u09ff\u0900-\u097f]',text)
    english_tokens=set(re.findall(r'[a-z]+',text.lower()))
    english_hints={'what','how','why','when','where','who','which','can','could','would','should','do','does','did','is','are','am','the','you','your','my','me','we','i','it','this','that','please','hello','good','bad','friend','love','shop','neighbor','neighbour','help','tell','give','want','need','like','feel','have','has','was','were','will','thanks','thank','about','with','from','for','and'}
    romanized_hints={'ami','amar','tumi','tomar','mai','main','tu','tera','teri','tum','apko','mujhse','humko','humse','karein','kemon','kothay','keno','korbo','korbe','bhalo','achho','ache','hobe','ham','hum','tum','tumhara','tumhari','kya','kaise','kyun','hai','ho','kar','karo','mera','meri','mujhe','aap','apka','apni','ke','liye','mein','kaun','kab','kahan','tumse','tumko','tumhe','karna','karta','karte'}
    english_question=latin_input and (len(english_tokens & english_hints)>=2 or bool(english_tokens & {'hello','hi','hey','morning','afternoon','evening','goodbye','bye'})) and not (english_tokens & (romanized_hints | {'hi'}))
    english_qa_hit=None
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    session_id=x.session_id.strip() or 'legacy'
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,cid,'user',text,time.time(),session_id))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? AND created>? ORDER BY id DESC LIMIT 20',(x.user_id,cid,time.time()-CHAT_RETENTION_SECONDS)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Translated bot knowledge','Saved answer','Gemini','Groq','OpenRouter','SambaNova','Cohere')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif not bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|masturbation)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|যৌনবাহিত|ঘনিষ্ঠতা|সহবাস|হস্তমৈথুন|सेक्स|सहमति|कंडोम|गर्भनिरोध|यौन|करीबी|हस्तमैथुन)',text,re.I):
        answer='এই বিষয়গুলো নিয়ে বিস্তারিত আলোচনা শুধু প্রাপ্তবয়স্ক মোডে করা যাবে। নিরাপদ ও সম্মানজনক কথোপকথন বজায় রাখি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I) and not (bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|partner|pressure|pain|health|privacy)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|সংক্রমণ|ঘনিষ্ঠতা|হস্তমৈথুন|সঙ্গী|চাপ|ব্যথা|স্বাস্থ্য|গোপনীয়তা|सेक्स|सहमति|कंडोम|गर्भनिरोध|संक्रमण|करीबी|हस्तमैथुन|साथी|दबाव|दर्द|स्वास्थ्य|निजता)',text,re.I)):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। প্রাপ্তবয়স্কদের যৌনস্বাস্থ্য, সম্মতি ও নিরাপত্তা নিয়ে নির্ভরযোগ্য তথ্য চাইলে সে বিষয়ে সাহায্য করতে পারি।'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer='বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊'
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer='আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    else:
        uname=(u['name'] or {'bn':'বন্ধু','hi':'दोस्त','en':'friend'}[x.language]).strip(); answer=None; provider=None
        local=None
        # Offline conversational context: short acknowledgements inherit the last topic,
        # and ordinary statements receive a natural follow-up question.
        previous=list(reversed(hist))[:-1]
        last_user=next((str(r['content']) for r in reversed(previous) if r['role']=='user'), '')
        last_bot=next((str(r['content']) for r in reversed(previous) if r['role']=='assistant'), '')
        ack=key in {'o','oh','oo','hmm','hm','ok','okay','accha','acha','achha','ha','haa','yes','yeah','হ্যাঁ','হুম','ও','আচ্ছা','ঠিক আছে','হ্যাঁ গো','হ্যাঁ ঠিক'}
        if ack and previous:
            context=(last_user+' '+last_bot).lower()
            if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে)',context):
                local='হ্যাঁ গো, বুঝলাম—রাস্তাতেই আছো 😊 কোথায় যাচ্ছো?' if x.language=='bn' else ('हाँ, समझ गई—तुम रास्ते में ही हो 😊 कहाँ जा रहे हो?' if x.language=='hi' else 'Yes, got it—you are still on the road 😊 Where are you heading?')
            elif x.language=='bn': local='ও আচ্ছা 😊 বলো, তারপর কী হলো?'
            elif x.language=='hi': local='अच्छा 😊 फिर बताओ, उसके बाद क्या हुआ?'
            else: local='Oh, okay 😊 Tell me, what happened next?'
        elif re.search(r'(রাস্তায়|রাস্তায়|রাস্তা|road|street|বাড়িতে|বাড়িতে|বাসায়|বাসায়|বাজারে|অফিসে|স্কুলে|কলেজে|বাসে|ট্রেনে)',text,re.I):
            if x.language=='bn': local='ও আচ্ছা, তুমি রাস্তায় আছো! কোথায় যাচ্ছো বলো তো? 😊'
            elif x.language=='hi': local='अच्छा, तुम रास्ते में हो! कहाँ जा रहे हो? 😊'
            else: local='Oh, you are on the road! Where are you heading? 😊'
        elif cached:
            answer=cached['answer']; provider='Saved answer'
        name_patterns=[
            r'\bmy name is\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bcall me\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bamar nam(?:ta|ti)?(?: holo| hocche| is)?\s+([A-Za-z][A-Za-z ]{0,45})',
            r'আমার নাম(?:টা|টি)?(?: হলো| হচ্ছে| হল)?\s*([\u0980-\u09ff][\u0980-\u09ff ]{0,35})',
            r'আমাকে\s+([\u0980-\u09ff]{2,20})\s+বলে ডাক'
        ]
        saved_name=None
        for pattern in name_patterns:
            m=re.search(pattern,text,re.I)
            if m:
                saved_name=m.group(1).strip(' .!?')
                break
        if saved_name and not local and not answer:
            uname=' '.join(saved_name.split())[:50]
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local=f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊'
        elif not local and not answer and re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local=f'তোমার নাম {uname} 😊 মনে রেখেছি।'
        elif not local and not answer:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            legacy_question=_legacy_question(text) if x.language in ('hi','en') else None
            if legacy_question:
                match_text=legacy_question
            elif input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            # Latin-script input may be English, Romanized Bengali, or Romanized Hindi,
            # regardless of the UI language. Translate only for intent matching; keep
            # the reply in the user's selected language.
            if latin_input and not english_question and not (input_cached and input_cached['translation']):
                normalized=None  # Offline mode: no external AI translation request.
                if normalized and re.search(r'[\u0980-\u09ff]',normalized):
                    match_text=normalized
                    cache_db=db(); cache_db.execute('INSERT OR REPLACE INTO input_translation_cache(question,translation,created) VALUES(?,?,?)',(key,norm(normalized),time.time())); cache_db.commit(); cache_db.close()
            photo_requested=photo_request_intent(match_text)
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True,x.language) if bool(u['adult']) else profile_reply(match_text,cid,False,x.language)
                # Always look up the question in the app-selected language.
                # Input language/script must never override the selected reply language.
                selected_qa_hit=(multilingual_qa_answer(text,x.language) or multilingual_qa_answer(match_text,x.language))
                local=selected_qa_hit or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            if english_question and english_qa_hit:
                answer=local; provider='Original bot knowledge'
            elif english_question:
                answer=local; provider='Original bot knowledge'
            else:
                answer=local; provider='Original bot knowledge'
        if not answer:
            legacy_answer=_legacy_cached_answer('legacy_ai_cache',x.language,text)
            if legacy_answer:
                answer=legacy_answer; provider='Legacy AI cache'
        # For the ten additional app languages, use the configured AI provider as the
        # language-understanding and response layer. It receives the full recent context,
        # so existing character, safety, and conversation behavior is retained.
        if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as') and provider!='Safety':
            translated_messages=[{'role':r['role'],'content':str(r['content'])} for r in reversed(hist)]
            ai_reply,ai_provider=await ask_provider(translated_messages,p,romantic=bool(u['adult']),language=x.language)
            if ai_reply:
                answer=ai_reply
                provider=ai_provider or 'Multilingual AI'
        # Keep the established offline QA and contextual fallback for Bengali, Hindi,
        # English, and as a fallback whenever no configured AI provider is available.
        if not answer:
            answer=micro_conversation_reply(text, x.language, hist)
            provider='Short conversational fallback'
        if not answer:
            answer=category_unknown_reply(text, x.language, hist)
            provider='Romantic fallback'
        if not answer:
            answer='I’d like to understand you better 😊 Could you tell me a little more?' if english_question else 'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?'
            provider='Offline fallback'
    if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        script_patterns={'ta':r'[\u0B80-\u0BFF]','te':r'[\u0C00-\u0C7F]','mr':r'[\u0900-\u097F]','gu':r'[\u0A80-\u0AFF]','kn':r'[\u0C80-\u0CFF]','ml':r'[\u0D00-\u0D7F]','pa':r'[\u0A00-\u0A7F]','ur':r'[\u0600-\u06FF]','or':r'[\u0B00-\u0B7F]','as':r'[\u0980-\u09FF]'}
        ai_providers={'Gemini','Groq','OpenRouter','SambaNova','Cohere'}
        if provider not in ai_providers or x.language in ('mr','as') or not re.search(script_patterns[x.language],answer or ''):
            translated,_=await ask_provider([{'role':'user','content':'Translate this complete reply into the selected language. Return only the translation and preserve its meaning and emoji:\\n'+str(answer or '')}],None,language=x.language,translation_only=True,max_tokens=700)
            if translated:
                answer=translated.strip()
            else:
                fallback={'ta':'மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. உங்கள் செய்தியை இன்னொரு முறை சொல்ல முடியுமா?','te':'క్షమించండి, ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. మీ మాటను మరోసారి చెప్పగలరా?','mr':'माफ करा, आत्ता उत्तर देता येत नाही. तुमचे म्हणणे पुन्हा सांगाल का?','gu':'માફ કરશો, અત્યારે જવાબ આપી શકતો નથી. તમે તમારી વાત ફરીથી કહેશો?','kn':'ಕ್ಷಮಿಸಿ, ಈಗ ಉತ್ತರಿಸಲು ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ನಿಮ್ಮ ಮಾತನ್ನು ಮತ್ತೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?','ml':'ക്ഷമിക്കണം, ഇപ്പോൾ മറുപടി നൽകാൻ കഴിയുന്നില്ല. നിങ്ങളുടെ കാര്യം ഒരിക്കൽ കൂടി പറയാമോ?','pa':'ਮਾਫ਼ ਕਰਨਾ, ਹੁਣ ਜਵਾਬ ਨਹੀਂ ਦੇ ਸਕਦਾ/ਸਕਦੀ। ਆਪਣੀ ਗੱਲ ਇੱਕ ਵਾਰ ਫਿਰ ਦੱਸੋਗੇ?','ur':'معاف کیجیے، ابھی جواب نہیں دے پا رہا/رہی۔ کیا آپ اپنی بات دوبارہ بتائیں گے؟','or':'ଦୁଃଖିତ, ଏବେ ଉତ୍ତର ଦେଇପାରୁନି। ଆପଣଙ୍କ କଥା ଆଉଥରେ କହିବେ କି?','as':'ক্ষমা কৰিব, এতিয়া উত্তৰ দিব পৰা নাই। আপোনাৰ কথাটো আকৌ এবাৰ ক’বনে?'}
                answer=fallback[x.language]
                if provider!='Safety': provider='Localized fallback'
    out=db()
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index,session_id) VALUES(?,?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index,session_id))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer','Gemini','Groq','OpenRouter','SambaNova','Cohere'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider in ('Offline fallback','Romantic fallback'): out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request,session_id:str=''):
    require_user(request,user_id)
    # Conversation continuity is per user + character, not per app-open session.
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index,content_type,metadata_json FROM messages WHERE user_id=? AND character_id=? ORDER BY id',(user_id,character_id)).fetchall(); c.close(); result=[]
    for row in rows:
        item=dict(row)
        try: item['metadata']=json.loads(item.pop('metadata_json') or '{}')
        except (TypeError,ValueError): item['metadata']={}
        item['content_type']=item.get('content_type') or 'text'
        result.append(item)
    return result

class ProactiveChat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')

@app.post('/api/proactive')
async def proactive_chat(x:ProactiveChat,request:Request):
    require_user(request,x.user_id)
    c=db()
    rows=c.execute('SELECT role,content,created,session_id FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 12',(x.user_id,x.character_id)).fetchall()
    if not rows:
        c.close(); return {'message':None}
    latest=rows[0]
    if latest['role']!='assistant' or time.time()-float(latest['created'] or 0)<110:
        c.close(); return {'message':None}
    chronological=list(reversed(rows))
    last_user_index=max((i for i,r in enumerate(chronological) if r['role']=='user'),default=-1)
    if last_user_index<0 or sum(1 for r in chronological[last_user_index+1:] if r['role']=='assistant')>=2:
        c.close(); return {'message':None}
    user_text=str(chronological[last_user_index]['content'] or '').lower()
    # If the latest user turn is only a short acknowledgement, keep the earlier
    # substantive topic as the anchor for a natural, on-topic proactive follow-up.
    topic_text=next((str(r['content'] or '').strip() for r in reversed(chronological[:last_user_index+1]) if r['role']=='user' and len(str(r['content'] or '').strip())>12),str(chronological[last_user_index]['content'] or '').strip())
    topic_text=re.sub(r'\\s+',' ',topic_text)[:100]
    if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে|কোথায়|কোথায়|where)',user_text):
        msg={'bn':'আচ্ছা, তারপর কী হলো? যেখানে যাচ্ছিলে সেখানে পৌঁছেছো, নাকি এখনও পথে? 😊','hi':'अच्छा, फिर क्या हुआ? जहाँ जा रहे थे वहाँ पहुँच गए या अभी रास्ते में हो? 😊','en':'So, what happened next? Have you reached where you were going, or are you still on the way? 😊'}.get(x.language,'bn')
    elif re.search(r'(মন খারাপ|কষ্ট|দুঃখ|চিন্তা|খারাপ লাগ|sad|upset|worried|stress|মন ভালো নেই|परेशान|उदास)',user_text):
        msg={'bn':'তোমার কথা ভাবছিলাম—এখন একটু ভালো লাগছে তো? চাইলে আমাকে বলতে পারো। 💗','hi':'तुम्हारी बात याद आ रही थी—अब थोड़ा बेहतर महसूस कर रहे हो? चाहो तो मुझसे कह सकते हो। 💗','en':'I was thinking about what you told me. Are you feeling a little better now? You can talk to me. 💗'}.get(x.language,'bn')
    else:
        if topic_text and len(topic_text)>12:
            msg={
                'bn':f'তুমি একটু আগে “{topic_text}” বলছিলে—সেই বিষয়টা নিয়ে আরেকটু বলবে? এরপর কী হলো, বা এখন কোন দিকটা নিয়ে ভাবছো? 😊',
                'hi':f'तुम थोड़ी देर पहले “{topic_text}” के बारे में बता रहे थे—उस बारे में थोड़ा और बताओगे? फिर क्या हुआ, या अब किस बात पर सोच रहे हो? 😊',
                'en':f'You were telling me about “{topic_text}”. Would you like to tell me a little more? What happened next, or what part is on your mind now? 😊'
            }.get(x.language,'bn')
        else:
            msg={'bn':'এই যে, এখন কোন বিষয়টা নিয়ে কথা বলতে ইচ্ছে করছে? আমি শুনছি। 😊','hi':'बताओ, अभी किस बारे में बात करने का मन है? मैं सुन रहा/रही हूँ। 😊','en':'What would you like to talk about right now? I’m listening. 😊'}.get(x.language,'bn')
    if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        translated,_=await ask_provider([{'role':'user','content':'Translate this complete proactive chat message into the selected language. Preserve the topic, meaning, and emoji. Return only the translation:\\n'+msg}],None,language=x.language,translation_only=True,max_tokens=350)
        if translated:
            msg=translated.strip()
        else:
            msg={'ta':'நான் இங்கே இருக்கிறேன். இன்னும் கொஞ்சம் பேசலாமா? 😊','te':'నేను ఇక్కడే ఉన్నాను. ఇంకొంచెం మాట్లాడుకుందామా? 😊','mr':'मी इथेच आहे. अजून थोडं बोलूया का? 😊','gu':'હું અહીં જ છું. થોડી વધુ વાત કરીએ? 😊','kn':'ನಾನು ಇಲ್ಲೇ ಇದ್ದೇನೆ. ಇನ್ನೂ ಸ್ವಲ್ಪ ಮಾತನಾಡೋಣವೇ? 😊','ml':'ഞാൻ ഇവിടെയുണ്ട്. കുറച്ചുകൂടി സംസാരിക്കാമോ? 😊','pa':'ਮੈਂ ਇੱਥੇ ਹੀ ਹਾਂ। ਕੀ ਅਸੀਂ ਹੋਰ ਥੋੜ੍ਹੀ ਗੱਲ ਕਰੀਏ? 😊','ur':'میں یہیں ہوں۔ کیا ہم کچھ اور بات کر سکتے ہیں؟ 😊','or':'ମୁଁ ଏଠାରେ ଅଛି। ଆଉ ଟିକେ କଥା ହେବା କି? 😊','as':'মই ইয়াতেই আছোঁ। আৰু অলপ কথা পাতোঁ আহা? 😊'}[x.language]
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,x.character_id,'assistant',msg,time.time(),str(latest['session_id'] or 'legacy')))
    c.commit(); c.close()
    return {'message':msg}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    elif language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        translated,_=await ask_provider([{'role':'user','content':'Translate this reminder into the selected language. Preserve the person name and emoji. Return only the translation:\\n'+line}],None,language=language,translation_only=True,max_tokens=350)
        if translated:
            line=translated.strip()
        else:
            line={'ta':'நீண்ட நாட்களாகப் பேசவில்லை. எப்படி இருக்கிறாய்? 😊','te':'చాలా రోజులైంది మాట్లాడి. ఎలా ఉన్నావు? 😊','mr':'खूप दिवस बोलणं झालं नाही. कसा/कशी आहेस? 😊','gu':'ઘણા દિવસથી વાત થઈ નથી. કેમ છો? 😊','kn':'ಬಹಳ ದಿನಗಳಿಂದ ಮಾತನಾಡಿಲ್ಲ. ಹೇಗಿದ್ದೀಯ? 😊','ml':'കുറേ നാളായി സംസാരിച്ചിട്ട്. സുഖമാണോ? 😊','pa':'ਕਾਫ਼ੀ ਦਿਨਾਂ ਤੋਂ ਗੱਲ ਨਹੀਂ ਹੋਈ। ਕਿਵੇਂ ਹੋ? 😊','ur':'کافی دنوں سے بات نہیں ہوئی۔ آپ کیسے ہیں؟ 😊','or':'ବହୁତ ଦିନ ହେଲା କଥା ହୋଇନି। କେମିତି ଅଛନ୍ତି? 😊','as':'বহুদিন কথা পতা হোৱা নাই। কেনে আছা? 😊'}[language]
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}


@app.post('/api/chat/events')
def save_chat_event(x:ChatEvent,request:Request):
    require_user(request,x.user_id)
    event_type=x.event_type.strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{1,40}',event_type):
        raise HTTPException(400,'Invalid chat event type')
    if x.role not in ('user','assistant'):
        raise HTTPException(400,'Invalid chat event role')
    try:
        metadata_json=json.dumps(x.metadata,ensure_ascii=False,separators=(',',':'))
    except (TypeError,ValueError):
        raise HTTPException(400,'Invalid chat event metadata')
    if len(metadata_json.encode('utf-8'))>32768:
        raise HTTPException(413,'Chat event metadata is too large')
    c=db()
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id,content_type,metadata_json) VALUES(?,?,?,?,?,?,?,?)',
              (x.user_id,x.character_id,x.role,x.content,time.time(),x.session_id.strip() or 'legacy',event_type,metadata_json))
    event_id=c.execute('SELECT last_insert_rowid()').fetchone()[0]
    c.commit(); c.close()
    return {'ok':True,'id':event_id,'event_type':event_type}


# Keep the first registered handler for each HTTP path/method pair. Some historical
# feature additions duplicated route declarations; FastAPI would otherwise retain
# unreachable duplicate routes and expose misleading OpenAPI entries.
# MAYABANDHAN synchronized Quiz system. Questions rotate globally in 5-minute UTC buckets.
_QUIZ_SEED_QUESTIONS = [
('romance','তোমার প্রিয় মানুষ হঠাৎ বলল “তোমাকে মিস করছি”—সবচেয়ে মিষ্টি উত্তর কোনটি?','तुम्हारा पसंदीदा इंसान अचानक कहे “तुम्हारी याद आ रही है”—सबसे प्यारा जवाब क्या होगा?','Your special person suddenly says “I miss you”—what is the sweetest reply?',['তুমিও আমার মনে আছো','আচ্ছা','কেন?','পরে কথা বলি'],['तुम भी मेरे ख़यालों में हो','अच्छा','क्यों?','बाद में बात करते हैं'],['You are on my mind too','Okay','Why?','Talk later'],0),
('fun','বন্ধু বলে “আমি পাঁচ মিনিটে আসছি”—সাধারণত এর মানে কী?','दोस्त कहे “पाँच मिनट में आता हूँ”—आमतौर पर इसका मतलब?','A friend says “I’ll be there in five minutes”—what does it usually mean?',['আরও একটু অপেক্ষা','সে পৌঁছে গেছে','সে দৌড়াচ্ছে','সে ভুলে গেছে'],['थोड़ा और इंतज़ार','वह पहुँच गया','वह दौड़ रहा है','वह भूल गया'],['Wait a little longer','They have arrived','They are running','They forgot'],0),
('fun','চায়ের সঙ্গে সবচেয়ে জমে কোনটি?','चाय के साथ सबसे अच्छा क्या लगता है?','What pairs best with a cup of tea?',['বন্ধুর গল্প','হোমওয়ার্ক','অ্যালার্ম','ট্রাফিক'],['दोस्तों की बातें','होमवर्क','अलार्म','ट्रैफ़िक'],['A friend’s stories','Homework','An alarm','Traffic'],0),
('romance','প্রিয় মানুষ রাগ করলে প্রথমে কী করা ভালো?','पसंदीदा इंसान नाराज़ हो तो पहले क्या करना अच्छा है?','When someone you love is upset, what is best to do first?',['মন দিয়ে শোনা','তর্ক বাড়ানো','উপেক্ষা করা','হাসাহাসি করা'],['ध्यान से सुनना','बहस बढ़ाना','अनदेखा करना','मज़ाक उड़ाना'],['Listen carefully','Argue more','Ignore them','Make fun of them'],0),
('fun','ঘুম থেকে উঠে ফোনে প্রথমে কী খোঁজো?','नींद से उठकर फ़ोन में सबसे पहले क्या देखते हो?','What do you usually check first on your phone after waking up?',['মেসেজ','আবহাওয়া','ক্যালকুলেটর','টর্চ'],['मैसेज','मौसम','कैलकुलेटर','टॉर्च'],['Messages','Weather','Calculator','Flashlight'],0),
('romance','একটি সুন্দর সম্পর্কের সবচেয়ে জরুরি বিষয় কী?','एक अच्छे रिश्ते की सबसे ज़रूरी बात क्या है?','What matters most in a healthy relationship?',['বিশ্বাস ও সম্মান','দামি উপহার','সব সময় একমত হওয়া','শুধু ছবি তোলা'],['भरोसा और सम्मान','महँगे तोहफ़े','हर बात पर सहमत होना','सिर्फ़ तस्वीरें लेना'],['Trust and respect','Expensive gifts','Always agreeing','Taking photos'],0),
('fun','বৃষ্টি শুরু হলে জানালার পাশে বসে কী করতে ভালো লাগে?','बारिश शुरू हो तो खिड़की के पास बैठकर क्या करना अच्छा लगता है?','When it starts raining, what is nice to do by the window?',['চা আর গান','জুতো পালিশ','দৌড় প্রতিযোগিতা','বিল জমা'],['चाय और गाने','जूते पॉलिश','दौड़ प्रतियोगिता','बिल जमा करना'],['Tea and music','Polish shoes','A race','Pay bills'],0),
('romance','কেউ তোমার ছোট্ট পছন্দ মনে রাখলে সেটা কী বোঝায়?','कोई तुम्हारी छोटी पसंद याद रखे तो इसका क्या मतलब है?','What does it mean when someone remembers your little preferences?',['সে মনোযোগ দেয়','সে বিরক্ত','সে ভুলে গেছে','কিছুই না'],['वह ध्यान देता है','वह परेशान है','वह भूल गया','कुछ नहीं'],['They pay attention','They are annoyed','They forgot','Nothing'],0),
('fun','বন্ধুদের গ্রুপে “আমি আসছি” মেসেজের পর কী হয়?','दोस्तों के ग्रुप में “मैं आ रहा हूँ” के बाद क्या होता है?','What often happens after someone texts “I’m coming” in a group chat?',['সবাই অপেক্ষা করে','সবাই বাড়ি যায়','চ্যাট বন্ধ হয়','বৃষ্টি থামে'],['सब इंतज़ार करते हैं','सब घर चले जाते हैं','चैट बंद हो जाती है','बारिश रुक जाती है'],['Everyone waits','Everyone goes home','The chat closes','The rain stops'],0),
('romance','ভালোবাসা প্রকাশের সুন্দর উপায় কোনটি?','प्यार जताने का अच्छा तरीका क्या है?','What is a thoughtful way to show affection?',['সময় ও যত্ন দেওয়া','শুধু দামি জিনিস কেনা','কথা না বলা','প্রতিশ্রুতি ভোলা'],['समय और परवाह देना','सिर्फ़ महँगी चीज़ें ख़रीदना','बात न करना','वादे भूलना'],['Giving time and care','Buying only expensive things','Staying silent','Forgetting promises'],0),
('fun','ফোনের ব্যাটারি ১% হলে সবচেয়ে জরুরি কাজ কী?','फ़ोन की बैटरी 1% हो तो सबसे ज़रूरी काम क्या है?','What is the most urgent thing when your phone battery hits 1%?',['চার্জার খোঁজা','সেলফি তোলা','গেম খোলা','ভিডিও চালানো'],['चार्जर ढूँढना','सेल्फ़ी लेना','गेम खोलना','वीडियो चलाना'],['Find a charger','Take a selfie','Open a game','Play a video'],0),
('romance','প্রিয় মানুষের দিন খারাপ গেলে কী পাঠানো ভালো?','पसंदीदा इंसान का दिन खराब हो तो क्या भेजना अच्छा है?','What is kind to send when your special person has a rough day?',['সহানুভূতির বার্তা','আরও চাপ','অভিযোগ','নীরবতা'],['सहानुभूति भरा संदेश','और दबाव','शिकायत','चुप्पी'],['A caring message','More pressure','A complaint','Silence'],0),
('fun','সপ্তাহান্তে সবচেয়ে আনন্দের পরিকল্পনা কী হতে পারে?','वीकेंड पर सबसे मज़ेदार योजना क्या हो सकती है?','What could make a weekend especially enjoyable?',['বন্ধুদের সঙ্গে সময়','অকারণে দুশ্চিন্তা','অ্যালার্মের সঙ্গে ঝগড়া','কাজ জমিয়ে রাখা'],['दोस्तों के साथ समय','बेकार की चिंता','अलार्म से लड़ाई','काम जमा करना'],['Time with friends','Worrying for no reason','Arguing with an alarm','Saving up chores'],0),
('romance','ক্ষমা চাওয়ার সময় কোনটি সবচেয়ে গুরুত্বপূর্ণ?','माफ़ी माँगते समय सबसे ज़रूरी क्या है?','What matters most when apologizing?',['ভুল স্বীকার করা','অজুহাত বানানো','দোষ চাপানো','বিষয় বদলানো'],['गलती स्वीकार करना','बहाने बनाना','दोष देना','बात बदलना'],['Admit the mistake','Make excuses','Blame others','Change the subject'],0),
('fun','বন্ধু তোমার খাবার থেকে এক কামড় চাইল—তারপর?','दोस्त तुम्हारे खाने से एक निवाला माँगे—फिर?','A friend asks for one bite of your food—then what?',['আরেক কামড়ও চাইবে','নিজের খাবার আনবে','চলে যাবে','রেসিপি লিখবে'],['एक और निवाला माँगेगा','अपना खाना लाएगा','चला जाएगा','रेसिपी लिखेगा'],['They ask for another bite','They bring their own food','They leave','They write the recipe'],0),
('romance','দূরে থেকেও সম্পর্ক ভালো রাখতে কী দরকার?','दूर रहकर भी रिश्ता अच्छा रखने के लिए क्या चाहिए?','What helps keep a relationship strong across distance?',['নিয়মিত যোগাযোগ ও বিশ্বাস','শুধু অনলাইন থাকা','সব কথা লুকানো','অকারণে সন্দেহ'],['नियमित बातचीत और भरोसा','सिर्फ़ ऑनलाइन रहना','सब छिपाना','बेवजह शक'],['Regular communication and trust','Just being online','Hiding everything','Unneeded suspicion'],0),
('fun','সকালে অ্যালার্ম বন্ধ করে “আর পাঁচ মিনিট” বললে কী হয়?','सुबह अलार्म बंद करके “बस पाँच मिनट” कहने पर क्या होता है?','What happens after turning off an alarm and saying “five more minutes”?',['দেরি হয়ে যায়','দিন বড় হয়','ঘড়ি থেমে যায়','ছুটি হয়ে যায়'],['देर हो जाती है','दिन बड़ा हो जाता है','घड़ी रुक जाती है','छुट्टी हो जाती है'],['You run late','The day gets longer','The clock stops','It becomes a holiday'],0),
('romance','কারও কথা মন দিয়ে শোনা কেন জরুরি?','किसी की बात ध्यान से सुनना क्यों ज़रूरी है?','Why is listening carefully to someone important?',['তাকে গুরুত্ব দেওয়া হয়','সময় নষ্ট হয়','সব সমস্যা মুছে যায়','কথা কমে যায়'],['उसे महत्व मिलता है','समय बर्बाद होता है','सारी समस्या मिटती है','बात कम होती है'],['It shows they matter','It wastes time','It erases every problem','It reduces words'],0),
('fun','বন্ধুর জন্মদিনে সবচেয়ে মনে রাখার মতো উপহার কী?','दोस्त के जन्मदिन पर सबसे यादगार तोहफ़ा क्या है?','What can be the most memorable birthday gift for a friend?',['মন থেকে দেওয়া কিছু','দাম লেখা বাক্স','খালি ব্যাগ','পুরোনো বিল'],['दिल से दिया हुआ कुछ','कीमत वाला डिब्बा','खाली बैग','पुराना बिल'],['Something heartfelt','A box with the price tag','An empty bag','An old bill'],0),
('romance','সুস্থ সম্পর্কে ব্যক্তিগত সময়ের গুরুত্ব কী?','स्वस्थ रिश्ते में निजी समय क्यों ज़रूरी है?','Why is personal space important in a healthy relationship?',['দুজনের স্বাধীনতা থাকে','ভালোবাসা কমে যায়','কথা বলা নিষেধ','বিশ্বাস শেষ হয়'],['दोनों की आज़ादी बनी रहती है','प्यार कम हो जाता है','बात करना मना है','भरोसा खत्म होता है'],['Both keep their individuality','Love decreases','Talking is forbidden','Trust ends'],0)
]

def _generated_quiz_questions():
    """Create a deterministic multilingual bank of 7,200 distinct scenario questions."""
    moments = [
      ('সকালের শুরুতে','सुबह की शुरुआत में','at the start of the morning'),
      ('দুপুরের বিরতিতে','दोपहर के ब्रेक में','during the afternoon break'),
      ('বিকেলের আড্ডায়','शाम की गपशप में','during an evening hangout'),
      ('রাতের গল্পের সময়','रात की बातों के समय','during late-night chats'),
      ('ছুটির দিনে','छुट्टी के दिन','on a day off'),
      ('সপ্তাহান্তে','वीकेंड पर','at the weekend')
    ]
    places = [
      ('বন্ধুদের আড্ডায়','दोस्तों की महफ़िल में','at a friends’ hangout'),
      ('ক্যাম্পাসের পথে','कैंपस के रास्ते में','on the way across campus'),
      ('বাড়ির ছাদে','घर की छत पर','on the rooftop at home'),
      ('ক্যাফেতে বসে','कैफ़े में बैठकर','while sitting in a café'),
      ('বাসের অপেক্ষায়','बस का इंतज़ार करते हुए','while waiting for a bus'),
      ('অনলাইন গ্রুপে','ऑनलाइन ग्रुप में','in an online group')
    ]
    moods = [
      ('হালকা মজার','हल्के-फुल्के मज़ेदार','light-hearted and funny'),
      ('রোমান্টিক','रोमांटिक','romantic'),
      ('হাসিখুশি','खुशमिज़ाज','cheerful'),
      ('কল্পনাপ্রবণ','कल्पनाशील','imaginative'),
      ('বন্ধুত্বপূর্ণ','दोस्ताना','friendly'),
      ('দুষ্টুমিভরা','शरारती','playful'),
      ('শান্ত','शांत','relaxed'),
      ('উৎসবমুখর','जश्न भरा','festive'),
      ('স্বপ্নময়','सपनों जैसा','dreamy'),
      ('চমকপ্রদ','दिलचस्प','surprising')
    ]
    result=[]
    for base in _QUIZ_SEED_QUESTIONS:
        category,bn,hi,en,ob,oh,oe,correct=base
        for moment,place,mood in ((m,p,v) for m in moments for p in places for v in moods):
            text_bn=f"{moment[0]} {place[0]} {mood[0]} পরিবেশে ভাবো: {bn}"
            text_hi=f"{moment[1]} {place[1]} {mood[1]} माहौल में सोचो: {hi}"
            text_en=f"Imagine this {mood[2]} moment {moment[2]} {place[2]}: {en}"
            result.append((category,text_bn,text_hi,text_en,ob,oh,oe,correct))
    return result


def _ensure_quiz_schema(c,seed_bank=True):
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_questions(
      id TEXT PRIMARY KEY, category TEXT NOT NULL, text_bn TEXT NOT NULL, text_hi TEXT NOT NULL, text_en TEXT NOT NULL,
      options_bn TEXT NOT NULL, options_hi TEXT NOT NULL, options_en TEXT NOT NULL, correct_index INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_scores(user_id TEXT PRIMARY KEY, points INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_answers(user_id TEXT NOT NULL, cycle_id INTEGER NOT NULL, question_id TEXT NOT NULL, choice INTEGER NOT NULL, correct INTEGER NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,cycle_id,question_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_rounds(cycle_id INTEGER PRIMARY KEY, question_ids TEXT NOT NULL, created REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_question_usage(question_id TEXT PRIMARY KEY, last_used REAL NOT NULL, cycle_id INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_migrations(name TEXT PRIMARY KEY, applied REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_question_fingerprints(fingerprint TEXT PRIMARY KEY, question_id TEXT NOT NULL)""")
    fingerprint_marker=c.execute("SELECT name FROM quiz_migrations WHERE name='question_fingerprints_v1'").fetchone()
    if not fingerprint_marker:
        existing_questions=c.execute('SELECT id,text_en FROM quiz_questions').fetchall()
        for existing_question in existing_questions:
            fingerprint=hashlib.sha256(norm(existing_question['text_en']).encode('utf-8')).hexdigest()
            c.execute('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',(fingerprint,str(existing_question['id'])))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('question_fingerprints_v1',?)",(time.time(),))
    if not seed_bank:
        c.commit()
        return
    count=c.execute('SELECT COUNT(*) AS n FROM quiz_questions').fetchone()['n']
    marker=c.execute("SELECT name FROM quiz_migrations WHERE name='seed_options_randomized_v1'").fetchone()
    if int(count or 0)==0:
        for i,q in enumerate(_QUIZ_SEED_QUESTIONS,1):
            order=list(range(4))
            random.Random('mayabandhan-quiz-seed-'+str(i)).shuffle(order)
            opts=[[items[j] for j in order] for items in (q[4],q[5],q[6])]
            correct=order.index(int(q[7]))
            qid='q%04d'%i
            c.execute('INSERT INTO quiz_questions(id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en,correct_index,active) VALUES(?,?,?,?,?,?,?,?,?,1)',
              (qid,q[0],q[1],q[2],q[3],json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),correct))
            fingerprint=hashlib.sha256(norm(q[3]).encode('utf-8')).hexdigest()
            c.execute('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',(fingerprint,qid))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('seed_options_randomized_v1',?)",(time.time(),))
    elif not marker:
        # Existing first-run seed had every correct answer in slot zero; shuffle it once.
        for i in range(1,len(_QUIZ_SEED_QUESTIONS)+1):
            qid='q%04d'%i
            row=c.execute('SELECT options_bn,options_hi,options_en,correct_index FROM quiz_questions WHERE id=?',(qid,)).fetchone()
            if not row: continue
            order=list(range(4))
            random.Random('mayabandhan-quiz-seed-'+str(i)).shuffle(order)
            opts=[[json.loads(row[col])[j] for j in order] for col in ('options_bn','options_hi','options_en')]
            correct=order.index(int(row['correct_index']))
            c.execute('UPDATE quiz_questions SET options_bn=?,options_hi=?,options_en=?,correct_index=? WHERE id=?',
              (json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),correct,qid))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('seed_options_randomized_v1',?)",(time.time(),))
    generated_marker=c.execute("SELECT name FROM quiz_migrations WHERE name='generated_bank_7200_v1'").fetchone()
    if not generated_marker:
        # Keep the original 20 curated seeds and add 7,180 distinct localized scenario variants.
        generated=_generated_quiz_questions()[20:]
        fingerprint_rows=[]
        question_rows=[]
        for index,q in enumerate(generated,21):
            category,text_bn,text_hi,text_en,ob,oh,oe,correct=q
            fingerprint=hashlib.sha256(norm(text_en).encode('utf-8')).hexdigest()
            qid='qg'+fingerprint[:24]
            fingerprint_rows.append((fingerprint,qid))
            order=list(range(4))
            random.Random('mayabandhan-quiz-generated-'+str(index)).shuffle(order)
            opts=[[items[j] for j in order] for items in (ob,oh,oe)]
            randomized_correct=order.index(int(correct))
            question_rows.append((qid,category,text_bn,text_hi,text_en,json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),randomized_correct))
        # Bulk insert avoids thousands of individual database round trips on first startup.
        c.executemany('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',fingerprint_rows)
        c.executemany('INSERT INTO quiz_questions(id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en,correct_index,active) VALUES(?,?,?,?,?,?,?,?,?,1) ON CONFLICT(id) DO NOTHING',question_rows)
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('generated_bank_7200_v1',?)",(time.time(),))
    c.commit()

def _quiz_cycle(now=None):
    stamp=int(time.time() if now is None else now)
    cycle=stamp//600
    return cycle,(cycle+1)*600-stamp

def _quiz_round_question_ids(c,cycle,now=None):
    """Persist one global five-question set per 10-minute cycle; never reuse within 10 days.

    Serialize round creation across app workers so two simultaneous requests cannot
    reserve the same question for different cycles inside the 10-day cooldown.
    """
    if postgres_enabled():
        c.execute('SELECT pg_advisory_xact_lock(2026122501)')
    else:
        c.execute('BEGIN IMMEDIATE')
    existing=c.execute('SELECT question_ids FROM quiz_rounds WHERE cycle_id=?',(cycle,)).fetchone()
    if existing:
        try:
            result=[str(x) for x in json.loads(existing['question_ids'])]
        except Exception:
            result=[]
        c.commit()
        return result
    stamp=float(time.time() if now is None else now)
    cutoff=stamp-(10*24*60*60)
    eligible=c.execute("""SELECT q.id FROM quiz_questions q
        LEFT JOIN quiz_question_usage u ON u.question_id=q.id
        WHERE q.active=1 AND (u.question_id IS NULL OR u.last_used<=?)
        ORDER BY q.id""",(cutoff,)).fetchall()
    ids=[str(x['id']) for x in eligible]
    if len(ids)>=5:
        chosen=sorted(random.Random(cycle).sample(ids,5))
    else:
        chosen=[]
    payload=json.dumps(chosen,separators=(',',':'))
    c.execute('INSERT INTO quiz_rounds(cycle_id,question_ids,created) VALUES(?,?,?) ON CONFLICT(cycle_id) DO NOTHING',(cycle,payload,stamp))
    saved=c.execute('SELECT question_ids FROM quiz_rounds WHERE cycle_id=?',(cycle,)).fetchone()
    try:chosen=[str(x) for x in json.loads(saved['question_ids'])] if saved else []
    except Exception:chosen=[]
    if chosen:
        for qid in chosen:
            c.execute("""INSERT INTO quiz_question_usage(question_id,last_used,cycle_id) VALUES(?,?,?)
                ON CONFLICT(question_id) DO UPDATE SET last_used=excluded.last_used,cycle_id=excluded.cycle_id""",(qid,stamp,cycle))
    c.commit()
    return chosen

def _quiz_public_rankings(c):
    rows=c.execute("""SELECT u.id,u.name,u.created,COALESCE(s.points,0) AS points,
      EXISTS(SELECT 1 FROM user_statuses st WHERE st.user_id=u.id AND st.expires>?) AS has_status,
      EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified
      FROM users u JOIN auth_accounts a ON a.user_id=u.id LEFT JOIN quiz_scores s ON s.user_id=u.id""",(time.time(),)).fetchall()
    rows=sorted(rows,key=lambda x:(-int(x['points'] or 0),float(x['created'] or 0),str(x['id'])))
    return rows
def _quiz_verified_map(c):
    rows=_quiz_public_rankings(c)
    # Admin/referral verification must not grant the separate Quiz green tick.
    return {str(row['id']):bool(int(row['points'] or 0)>=5 and rank<=10) for rank,row in enumerate(rows,1)}
@app.get('/api/quiz/{user_id}')
def get_quiz_questions(user_id:str,request:Request):
    require_user(request,user_id)
    lang=request.query_params.get('language','en');lang=lang if lang in ('bn','hi','en') else 'en'
    c=db();_ensure_quiz_schema(c);cycle,remaining=_quiz_cycle()
    chosen_ids=_quiz_round_question_ids(c,cycle)
    if not chosen_ids:
        available=c.execute("""SELECT COUNT(*) AS n FROM quiz_questions q
            LEFT JOIN quiz_question_usage u ON u.question_id=q.id
            WHERE q.active=1 AND (u.question_id IS NULL OR u.last_used<=?)""",(time.time()-10*24*60*60,)).fetchone()['n']
        score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
        c.close()
        return {'questions':[],'points':int(score['points'] or 0) if score else 0,'cycle_id':cycle,
            'seconds_remaining':remaining,'next_index':0,'bank_shortage':True,'available_question_count':int(available or 0)}
    marks=','.join(['?']*len(chosen_ids))
    rows=c.execute('SELECT id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en FROM quiz_questions WHERE active=1 AND id IN ('+marks+')',(tuple(chosen_ids))).fetchall()
    row_map={str(x['id']):x for x in rows}
    ordered=[row_map[qid] for qid in chosen_ids if qid in row_map]
    score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
    answers=c.execute('SELECT question_id,choice,correct FROM quiz_answers WHERE user_id=? AND cycle_id=?',(user_id,cycle)).fetchall()
    answer_map={x['question_id']:x for x in answers}
    langcol={'bn':('text_bn','options_bn'),'hi':('text_hi','options_hi'),'en':('text_en','options_en')}[lang]
    questions=[]
    for row in ordered:
        a=answer_map.get(row['id'])
        questions.append({'id':row['id'],'text':row[langcol[0]],'options':json.loads(row[langcol[1]]),
            'answered':bool(a),'was_correct':bool(a['correct']) if a else False,'correct_answer':None})
    next_index=next((i for i,q in enumerate(questions) if not q['answered']),len(questions))
    c.close()
    return {'questions':questions,'points':int(score['points'] or 0) if score else 0,'cycle_id':cycle,
        'seconds_remaining':remaining,'next_index':next_index,'bank_shortage':False}

@app.post('/api/quiz/{user_id}/answer')
async def submit_quiz_answer(user_id:str,request:Request):
    require_user(request,user_id)
    try:
        x=await request.json()
        qid=x.get('question_id','')
        raw_choice=x.get('choice',-1)
        raw_cycle=x.get('cycle_id',-1)
        lang=x.get('language','en')
    except Exception:
        raise HTTPException(400,'Invalid answer')
    if not isinstance(qid,str) or not qid or isinstance(raw_choice,bool) or not isinstance(raw_choice,int) or isinstance(raw_cycle,bool) or not isinstance(raw_cycle,int):
        raise HTTPException(400,'Invalid answer')
    choice=raw_choice
    cycle_id=raw_cycle
    if lang not in ('bn','hi','en'):lang='en'
    current,remaining=_quiz_cycle()
    if cycle_id!=current:raise HTTPException(409,'This quiz round has ended. New questions are ready.')
    c=db();_ensure_quiz_schema(c)
    allowed=set(_quiz_round_question_ids(c,current))
    if not allowed:c.close();raise HTTPException(409,'This round has no questions available yet.')
    if qid not in allowed:c.close();raise HTTPException(403,'Question is not in the current round.')
    row=c.execute('SELECT id,correct_index,text_bn,text_hi,text_en,options_bn,options_hi,options_en FROM quiz_questions WHERE id=? AND active=1',(qid,)).fetchone()
    if not row:c.close();raise HTTPException(404,'Question not found')
    options=json.loads(row[{'bn':'options_bn','hi':'options_hi','en':'options_en'}[lang]])
    if choice<0 or choice>=len(options):c.close();raise HTTPException(400,'Invalid option')
    existing=c.execute('SELECT correct FROM quiz_answers WHERE user_id=? AND cycle_id=? AND question_id=?',(user_id,current,qid)).fetchone()
    if existing:c.close();raise HTTPException(409,'You have already answered this question.')
    correct=choice==int(row['correct_index']);now=time.time()
    inserted=c.execute('INSERT INTO quiz_answers(user_id,cycle_id,question_id,choice,correct,created) VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,cycle_id,question_id) DO NOTHING',(user_id,current,qid,choice,int(correct),now))
    if inserted.rowcount != 1:
        c.close()
        raise HTTPException(409,'You have already answered this question.')
    c.execute('INSERT INTO quiz_scores(user_id,points,updated) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET points=quiz_scores.points+excluded.points,updated=excluded.updated',(user_id,5 if correct else 0,now))
    c.commit();score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
    correct_answer=options[int(row['correct_index'])]
    c.close()
    return {'ok':True,'correct':correct,'correct_index':int(row['correct_index']),'correct_answer':correct_answer,'points':int(score['points'] or 0),'seconds_remaining':remaining}
@app.get('/api/quiz/{user_id}/leaderboard')
def get_quiz_leaderboard(user_id:str,request:Request):
    require_user(request,user_id)
    c=db();_ensure_quiz_schema(c);rows=_quiz_public_rankings(c);avatars=_user_avatar_map(c);photos=_profile_photo_versions(c)
    verified=_quiz_verified_map(c);ref_badges=_referral_public_badges(c);rank=next((i+1 for i,r in enumerate(rows) if str(r['id'])==user_id),None)
    def avatar_url(uid):
        version=photos.get(str(uid))
        if version is not None:return f"/api/public/profile/{uid}/avatar?v={int(version*1000000)}"
        folder,key=_profile_avatar_path(str(uid))
        for ext in ('jpg','png','webp'):
            p=folder/(key+'.'+ext)
            if p.is_file():return f"/api/public/profile/{uid}/avatar?v={p.stat().st_mtime_ns}"
        return ''
    board=[{'user_id':r['id'],'rank':i+1,'name':r['name'] or 'বন্ধু','points':int(r['points'] or 0),'has_status':bool(r['has_status']),'quiz_verified':verified.get(str(r['id']),False),'referral_verified':ref_badges.get(str(r['id']),{}).get('referral_verified',False),'membership_tier':ref_badges.get(str(r['id']),{}).get('membership_tier','Starter Member'),'avatar':avatars.get(str(r['id'])) or _default_user_avatar(r['id']),'avatar_url':avatar_url(r['id'])} for i,r in enumerate(rows[:200])]
    own=next((r for r in rows if str(r['id'])==user_id),None)
    me={'rank':rank,'points':int(own['points'] or 0) if own else 0,'quiz_verified':verified.get(user_id,False),'referral_verified':ref_badges.get(user_id,{}).get('referral_verified',False)}
    c.close();return {'ok':True,'me':me,'leaderboard':board}

_seen_route_keys = set()
_unique_routes = []
for _route in app.router.routes:
    _path = getattr(_route, 'path', None)
    _methods = getattr(_route, 'methods', None)
    if _path is not None and _methods:
        _key = (_path, tuple(sorted(_methods)))
        if _key in _seen_route_keys:
            continue
        _seen_route_keys.add(_key)
    _unique_routes.append(_route)
app.router.routes = _unique_routes


@app.get('/health')
def health():
    return {'ok': True}

# Games Zone backend syntax validation checkpoint.
)

class GameRoomInvite(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)

class GameRoomRespond(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    accept:bool

class GameRoomStart(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)

class GameRoomAction(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    x:float=Field(ge=0,le=720)
    y:float=Field(ge=0,le=440)
    score:int=Field(default=0,ge=0,le=100000)
    life:int=Field(default=100,ge=0,le=100)
    hp:int=Field(default=100,ge=0,le=100)
    alive:bool=True
    kills:int=Field(default=0,ge=0,le=100)
    z:float=Field(default=220,ge=-10000,le=10000)
    rot:float=Field(default=0,ge=-7,le=7)
    action:str=Field(default='move',max_length=16)
    target_id:str|None=None

class GameRoomResult(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    score:int=Field(ge=0,le=100000)
    elapsed:float=Field(ge=0,le=7200)

class GameVoiceSignal(BaseModel):
    room_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)
    kind:str=Field(min_length=2,max_length=12)
    payload:dict=Field(default_factory=dict)

class LiveCallEventCreate(BaseModel):
    call_id:str=Field(min_length=16,max_length=80)
    receiver_id:str=Field(min_length=8,max_length=100)
    kind:str=Field(min_length=2,max_length=20)
    payload:dict=Field(default_factory=dict)

class UserStatusCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)
    icon:str=Field(default='💗',min_length=1,max_length=16)
    theme:int=Field(default=0,ge=0,le=4)

class StoryCommentCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)


class FriendRequestCreate(BaseModel):
    receiver_uid:str=Field(min_length=6,max_length=6)
class FavoriteUserToggle(BaseModel):
    other_user_id:str=Field(min_length=8,max_length=100)
def _friend_request_message(request_id,sender_name,status='pending'):
    return 'MAYA_FRIEND_REQUEST:'+json.dumps({'request_id':request_id,'sender_name':sender_name,'status':status},ensure_ascii=False,separators=(',',':'))
@app.post('/api/friends/request')
def create_friend_request(x:FriendRequestCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    target_uid=x.receiver_uid.strip()
    c=db();uid_map=_public_uid_map(c)
    target_id=next((user_id for user_id,value in uid_map.items() if value==target_uid),None)
    if not target_id: c.close();raise HTTPException(404,'এই UID-তে কোনো ইউজার পাওয়া যায়নি')
    if target_id==me: c.close();raise HTTPException(400,'নিজেকে ফ্রেন্ড রিকোয়েস্ট পাঠানো যাবে না')
    target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(target_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'এই UID-তে কোনো ইউজার পাওয়া যায়নি')
    if c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,target_id)).fetchone(): c.close();raise HTTPException(409,'তোমরা ইতিমধ্যেই বন্ধু')
    now=time.time()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=?",(now,now-1800))
    reverse=c.execute("SELECT id FROM friend_requests WHERE sender_id=? AND receiver_id=? AND status='pending' AND created>?",(target_id,me,now-1800)).fetchone()
    if reverse:
        c.execute("UPDATE friend_requests SET status='accepted',responded=? WHERE id=?",(now,reverse['id']))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(me,target_id,now))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(target_id,me,now))
        c.commit();c.close();return {'ok':True,'status':'accepted'}
    existing=c.execute('SELECT id,status,created FROM friend_requests WHERE sender_id=? AND receiver_id=?',(me,target_id)).fetchone()
    if existing and existing['status']=='pending' and now-existing['created']<1800:
        remaining=max(1,int(1800-(now-existing['created'])))
        c.close();raise HTTPException(429,f'আবার অনুরোধ পাঠাতে {remaining//60+1} মিনিট অপেক্ষা করুন')
    if existing:
        c.execute("UPDATE friend_requests SET status='pending',created=?,responded=NULL WHERE id=?",(now,existing['id']));request_id=existing['id']
    else:
        cur=c.execute("INSERT INTO friend_requests(sender_id,receiver_id,status,created) VALUES(?,?,'pending',?)",(me,target_id,now));request_id=cur.lastrowid
    sender=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,target_id,_friend_request_message(request_id,(sender['name'] if sender else '') or 'বন্ধু'),now))
    c.commit();c.close();return {'ok':True,'status':'pending','request_id':request_id}
@app.post('/api/friends/requests/{request_id}/accept')
def accept_friend_request(request_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time();c=db();row=c.execute('SELECT sender_id,receiver_id,status,created FROM friend_requests WHERE id=?',(request_id,)).fetchone()
    if not row or row['receiver_id']!=me: c.close();raise HTTPException(404,'ফ্রেন্ড রিকোয়েস্ট পাওয়া যায়নি')
    if row['status']=='pending' and now-float(row['created'])>=1800:
        c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE id=?",(now,request_id))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','expired'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
        c.commit();c.close();raise HTTPException(410,'ফ্রেন্ড রিকোয়েস্টের ৩০ মিনিটের মেয়াদ শেষ হয়েছে')
    if row['status']=='pending':
        c.execute("UPDATE friend_requests SET status='accepted',responded=? WHERE id=?",(now,request_id))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(me,row['sender_id'],now))
        c.execute('INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?) ON CONFLICT(user_id,friend_id) DO NOTHING',(row['sender_id'],me,now))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','accepted'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
    c.commit();c.close();return {'ok':True,'status':'accepted'}
@app.post('/api/friends/requests/{request_id}/reject')
def reject_friend_request(request_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time();c=db();row=c.execute("SELECT sender_id,created FROM friend_requests WHERE id=? AND receiver_id=? AND status='pending'",(request_id,me)).fetchone()
    if row and now-float(row['created'])>=1800:
        c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE id=?",(now,request_id))
        c.execute("UPDATE live_messages SET content=? WHERE sender_id=? AND receiver_id=? AND content LIKE ?",(_friend_request_message(request_id,'বন্ধু','expired'),row['sender_id'],me,'MAYA_FRIEND_REQUEST:%'))
        c.commit();c.close();raise HTTPException(410,'ফ্রেন্ড রিকোয়েস্টের ৩০ মিনিটের মেয়াদ শেষ হয়েছে')
    cur=c.execute("UPDATE friend_requests SET status='rejected',responded=? WHERE id=? AND receiver_id=? AND status='pending'",(now,request_id,me));c.commit();c.close()
    if not cur.rowcount: raise HTTPException(404,'ফ্রেন্ড রিকোয়েস্ট পাওয়া যায়নি')
    return {'ok':True,'status':'rejected'}

@app.get('/api/friends/list/{user_id}')
def get_public_friend_list(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    owner=c.execute('SELECT id,name FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(user_id,)).fetchone()
    if not owner:
        c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    rows=c.execute("""SELECT f.friend_id AS id,
      COALESCE(u.name,CASE WHEN f.friend_id=? THEN 'MAYABANDHAN' ELSE 'বন্ধু' END) AS name
      FROM friends f LEFT JOIN users u ON u.id=f.friend_id
      WHERE f.user_id=? ORDER BY name""",(OFFICIAL_LIVE_ID,user_id)).fetchall()
    referral_badges=_referral_public_badges(c)
    friends=[{'id':r['id'],'name':r['name'] or 'বন্ধু',**referral_badges.get(str(r['id']),{})} for r in rows]
    c.close()
    return {'user':{'id':owner['id'],'name':owner['name'] or 'বন্ধু'},'friends':friends,'can_manage':me==user_id}

@app.delete('/api/friends/{friend_id}')
def remove_friend(friend_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if friend_id==me: raise HTTPException(400,'নিজেকে বন্ধু তালিকা থেকে সরানো যাবে না')
    c=db()
    exists=c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,friend_id)).fetchone()
    if not exists:
        c.close();raise HTTPException(404,'বন্ধুত্ব পাওয়া যায়নি')
    c.execute('DELETE FROM friends WHERE user_id=? AND friend_id=?',(me,friend_id))
    c.execute('DELETE FROM friends WHERE user_id=? AND friend_id=?',(friend_id,me))
    c.commit();c.close()
    return {'ok':True,'status':'removed'}

@app.post('/api/live/official-friend')
def add_official_live_friend(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    raise HTTPException(403,'MAYABANDHAN অফিসিয়াল অ্যাকাউন্টে ফ্রেন্ড অপশন নেই')

@app.post('/api/live/favorite')
def toggle_live_favorite(x:FavoriteUserToggle,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.other_user_id==me: raise HTTPException(400,'নিজেকে স্টার করা যাবে না')
    if x.other_user_id==OFFICIAL_LIVE_ID: raise HTTPException(403,'MAYABANDHAN অফিসিয়াল অ্যাকাউন্টে ফেভারিট অপশন নেই')
    c=db();target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.other_user_id,)).fetchone()
    if x.other_user_id!=OFFICIAL_LIVE_ID and not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    exists=c.execute('SELECT 1 FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,x.other_user_id)).fetchone()
    if exists: c.execute('DELETE FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,x.other_user_id));active=False
    else: c.execute('INSERT INTO live_favorites(user_id,other_user_id,created) VALUES(?,?,?)',(me,x.other_user_id,time.time()));active=True
    c.commit();c.close();return {'ok':True,'favorite':active}
@app.get('/api/live/profile/{user_id}')
def get_live_profile(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if user_id==me: raise HTTPException(400,'নিজের প্রোফাইল আলাদা করে খুলতে হবে')
    c=db()
    if user_id==OFFICIAL_LIVE_ID:
        row={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN','about':'Official MAYABANDHAN account'}
        public_uid=None;friend=False;favorite=False
    else:
        row=c.execute('SELECT u.id,u.name,u.about FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
        if not row: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
        friend=bool(c.execute('SELECT 1 FROM friends WHERE user_id=? AND friend_id=?',(me,user_id)).fetchone())
        favorite=bool(c.execute('SELECT 1 FROM live_favorites WHERE user_id=? AND other_user_id=?',(me,user_id)).fetchone())
        public_uid=_public_uid_map(c).get(row['id'])
    referral_badges=_referral_public_badges(c).get(str(user_id),{}) if user_id!=OFFICIAL_LIVE_ID else {'membership_tier':'Official','referral_verified':False,'quiz_verified':False,'referral_rank':None}
    friend_count=int(c.execute('SELECT COUNT(*) FROM friends WHERE user_id=?',(user_id,)).fetchone()[0] or 0) if user_id!=OFFICIAL_LIVE_ID else 0
    now=time.time();statuses=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC',(user_id,now)).fetchall()
    c.close();return {'user':{'id':row['id'],'public_uid':public_uid,'name':row['name'] or 'বন্ধু','about':row['about'] or '', 'avatar_url':_public_profile_avatar_url(user_id),'is_friend':friend,'is_favorite':favorite,'friend_count':friend_count,**referral_badges},'statuses':[dict(s) for s in statuses]}

@app.get('/api/live/users')
def live_users(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    c=db()
    # The official account is excluded from friend/favorite UI; housekeeping runs on the
    # low-frequency retention task instead of every live-directory poll.
    me_row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    requested_language=request.query_params.get('language','en')
    _ensure_official_welcome(c,me,me_row['name'] if me_row else 'বন্ধু',requested_language)

    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,now))
    rows=c.execute("""SELECT u.id,u.name,p.last_seen,
      EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
      EXISTS(SELECT 1 FROM friends f WHERE f.user_id=? AND f.friend_id=u.id) AS is_friend,
      EXISTS(SELECT 1 FROM live_favorites f WHERE f.user_id=? AND f.other_user_id=u.id) AS is_favorite,
      EXISTS(SELECT 1 FROM friend_requests fr WHERE fr.sender_id=? AND fr.receiver_id=u.id AND fr.status='pending' AND fr.created>?) AS is_request_pending,
      (SELECT count(*) FROM live_messages m WHERE m.sender_id=u.id AND m.receiver_id=? AND m.read_at IS NULL AND (substr(m.content,1,14)!='MAYA_CALL_EVT:' AND substr(m.content,1,14)!='MAYA_GAME_EVT:')) AS unread_count,
      (SELECT max(m.created) FROM live_messages m WHERE ((m.sender_id=u.id AND m.receiver_id=?) OR (m.sender_id=? AND m.receiver_id=u.id)) AND (substr(m.content,1,14)!='MAYA_CALL_EVT:' AND substr(m.content,1,14)!='MAYA_GAME_EVT:')) AS last_message_at
      FROM users u JOIN auth_accounts a ON a.user_id=u.id
      LEFT JOIN live_presence p ON p.user_id=u.id
      WHERE u.id<>? ORDER BY last_message_at DESC NULLS LAST, is_favorite DESC, is_friend DESC, CASE WHEN p.last_seen>? THEN 0 ELSE 1 END, u.name COLLATE NOCASE""",(now,me,me,me,now-1800,me,me,me,me,now-90)).fetchall()
    official_unread=c.execute('SELECT count(*) FROM live_messages WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    official_last=c.execute('SELECT max(created) FROM live_messages WHERE sender_id=? AND receiver_id=?',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    official_story=bool(c.execute('SELECT 1 FROM user_statuses WHERE user_id=? AND expires>? LIMIT 1',(OFFICIAL_LIVE_ID,now)).fetchone())
    public_uids=_public_uid_map(c)
    referral_badges=_referral_public_badges(c)
    official_friend=False
    official_favorite=False
    friend_map={}
    for fr in c.execute('SELECT user_id,friend_id FROM friends').fetchall(): friend_map.setdefault(fr['user_id'],[]).append(fr['friend_id'])
    c.commit();c.close()
    people=[{'id':r['id'],'public_uid':public_uids.get(r['id']),'name':r['name'] or 'বন্ধু','avatar_url':_public_profile_avatar_url(r['id']),'online':bool(r['last_seen'] and r['last_seen']>now-90),'has_status':bool(r['has_status']),'is_friend':bool(r['is_friend']),'is_favorite':bool(r['is_favorite']),'is_request_pending':bool(r['is_request_pending']),'unread_count':int(r['unread_count'] or 0),'last_message_at':r['last_message_at'],'is_official':False,'friend_ids':friend_map.get(r['id'],[]),'friend_count':len(friend_map.get(r['id'],[])),'friend_badges':{fid:referral_badges.get(str(fid),{}) for fid in friend_map.get(r['id'],[])},**referral_badges.get(str(r['id']),{})} for r in rows]
    official={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN','online':True,'has_status':official_story,'is_friend':False,'is_favorite':False,'is_request_pending':False,'unread_count':int(official_unread or 0),'last_message_at':official_last,'is_official':True,'friend_ids':[],'friend_count':0}
    people.append(official)
    people.sort(key=lambda u:(u.get('last_message_at') is not None,u.get('last_message_at') or 0),reverse=True)
    return {'users':people,'me':{'id':me,'name':(me_row['name'] if me_row else '') or 'বন্ধু','avatar_url':_public_profile_avatar_url(me),'friend_ids':friend_map.get(me,[]),'friend_count':len(friend_map.get(me,[]))}}

CALL_EVENT_PREFIX='MAYA_CALL_EVT:'
CALL_EVENT_KINDS={'invite','accept','decline','offer','answer','ice','leave','end','participant','ice-restart-request'}

# WebSocket push keeps SDP/ICE signaling immediate; HTTP polling remains a fallback.
_LIVE_CALL_SOCKETS={}
_LIVE_CALL_SOCKET_LOCK=asyncio.Lock()
async def _publish_live_call_event(receiver_id,call_id,event):
    async with _LIVE_CALL_SOCKET_LOCK:
        sockets=list(_LIVE_CALL_SOCKETS.get((receiver_id,call_id),set()))
    stale=[]
    for ws in sockets:
        try: await ws.send_json({'type':'event','event':event})
        except Exception: stale.append(ws)
    if stale:
        async with _LIVE_CALL_SOCKET_LOCK:
            current=_LIVE_CALL_SOCKETS.get((receiver_id,call_id),set())
            for ws in stale: current.discard(ws)
            if not current: _LIVE_CALL_SOCKETS.pop((receiver_id,call_id),None)

_MAYA_TURN_CACHE={'expires':0,'servers':None}
_MAYA_STUN_FALLBACK=[
    {'urls':'stun:stun.l.google.com:19302'},
    {'urls':'stun:stun.cloudflare.com:3478'},
    {'urls':'stun:stun1.l.google.com:19302'}
]

@app.get('/api/live/calls/ice-servers')
async def get_live_call_ice_servers(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    if _MAYA_TURN_CACHE['servers'] and _MAYA_TURN_CACHE['expires']>now:
        servers=_MAYA_TURN_CACHE['servers']
    else:
        servers=None
        raw=os.getenv('TURN_ICE_SERVERS_JSON','').strip()
        if raw:
            try:
                parsed=json.loads(raw)
                if isinstance(parsed,list) and parsed: servers=parsed
            except Exception: pass
        if not servers:
            domain=os.getenv('METERED_APP_DOMAIN','').strip().replace('https://','').replace('http://','').strip('/')
            api_key=os.getenv('METERED_TURN_API_KEY','').strip()
            if domain and api_key:
                try:
                    async with httpx.AsyncClient(timeout=4.0) as client:
                        response=await client.get(f'https://{domain}/api/v1/turn/credentials',params={'apiKey':api_key})
                        response.raise_for_status()
                        parsed=response.json()
                        if isinstance(parsed,list) and parsed: servers=parsed
                except Exception as exc:
                    print(f'[LIVE_CALL_TURN] credential fetch failed: {type(exc).__name__}')
        servers=servers or _MAYA_STUN_FALLBACK
        _MAYA_TURN_CACHE.update({'expires':now+300,'servers':servers})
    has_turn=any('turn:' in str(server.get('urls','')) or 'turns:' in str(server.get('urls','')) for server in servers if isinstance(server,dict))
    return {'iceServers':servers,'turnAvailable':has_turn}


# Game-room events are stored in the existing persistent live_messages table.
# This avoids a new database migration and keeps rooms recoverable across app restarts.
GAME_EVENT_PREFIX='MAYA_GAME_EVT:'
# Keep the legacy room identifier accepted for existing room/leaderboard clients.
# The Games Zone launcher itself exposes only the new MAYA Royale experience.
GAME_IDS={'royale','gun'}
def _game_room_events(c,room_id):
    prefix=GAME_EVENT_PREFIX+room_id+':'; pattern=prefix.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
    rows=c.execute("SELECT id,sender_id,receiver_id,content,created FROM live_messages WHERE content LIKE ? ESCAPE '\\' AND content NOT LIKE ? ORDER BY id ASC",(pattern,'%"kind":"voice"%')).fetchall()
    out=[]
    for row in rows:
        try:
            raw=str(row['content']); data=json.loads(raw[len(GAME_EVENT_PREFIX+room_id+':'):])
            data.update({'actor':row['sender_id'],'target':row['receiver_id'],'created':row['created']})
            out.append(data)
        except Exception: pass
    return out

def _game_room_add(c,room_id,actor,target,kind,payload):
    prefix=GAME_EVENT_PREFIX+room_id+':'
    if kind=='state':
        pattern=prefix.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'+ '\"kind\":\"state\"' + '%'
        c.execute("DELETE FROM live_messages WHERE sender_id=? AND content LIKE ? ESCAPE '\\'",(actor,pattern))
    body=prefix+json.dumps({'kind':kind,'payload':payload},ensure_ascii=False,separators=(',',':'))
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(actor,target,body,time.time()))

def _game_room_state(c,room_id):
    events=_game_room_events(c,room_id)
    if not events or events[0]['kind']!='create': return None
    first=events[0]; p=first['payload']; members={first['actor']:{'id':first['actor'],'name':p.get('host_name','বন্ধু'),'host':True,'ready':True}}
    host_id=first['actor']; invitations={}
    started=None; seed=None
    for ev in events[1:]:
        kind=ev['kind']; payload=ev['payload']; actor=ev['actor']
        if kind=='invite': invitations[ev['target']]={'from':actor,'created':ev['created']}
        elif kind=='decline': invitations.pop(actor,None)
        elif kind=='join' and actor in invitations:
            members[actor]={'id':actor,'name':payload.get('name','বন্ধু'),'host':False,'ready':True}; invitations.pop(actor,None)
        elif kind=='leave':
            members.pop(actor,None)
            if actor==host_id and members:
                host_id=next(iter(members))
                for member in members.values(): member['host']=(member['id']==host_id)
        elif kind in ('start','restart') and actor==host_id: started=payload.get('started_at',ev['created']); seed=payload.get('seed')
    player_states={}; results={}
    finished=False
    for ev in events[1:]:
        kind=ev['kind']; actor=ev['actor']; payload=ev['payload']
        if kind=='state' and actor in members:
            previous=player_states.get(actor,{})
            player_states[actor]={'id':actor,'x':payload.get('x',360),'y':payload.get('y',220),'z':payload.get('z',payload.get('y',220)),'rot':payload.get('rot',0),'score':payload.get('score',0),'life':previous.get('life',payload.get('life',100)),'hp':previous.get('hp',payload.get('hp',payload.get('life',100))),'alive':previous.get('alive',payload.get('alive',True)),'kills':previous.get('kills',payload.get('kills',0)),'action':payload.get('action','move'),'updated':ev['created']}
        elif kind=='hit' and actor in members:
            target=player_states.get(payload.get('target_id'))
            if target and target.get('alive',True):
                target['hp']=max(0,int(target.get('hp',100))-34)
                target['life']=target['hp']
                if target['hp']<=0:
                    target['alive']=False
                    player_states[actor]['kills']=int(player_states.get(actor,{}).get('kills',0))+1
        elif kind=='result' and actor in members: results[actor]={'id':actor,'score':payload.get('score',0),'elapsed':payload.get('elapsed',0),'created':ev['created']}
        elif kind=='finish': finished=True
        elif kind=='restart': player_states={}; results={}; finished=False
    winner_id=None
    if started and len(player_states)>=2:
        survivors=[uid for uid,st in player_states.items() if st.get('alive',True) and int(st.get('hp',100))>0]
        if len(survivors)<=1:
            winner_id=survivors[0] if survivors else None
            finished=True
    invitations={uid:invite for uid,invite in invitations.items() if time.time()-float(invite.get('created',0))<1800}
    ranked=sorted([dict(m,score=results.get(m['id'],{}).get('score',player_states.get(m['id'],{}).get('score',0)),elapsed=results.get(m['id'],{}).get('elapsed',0)) for m in members.values()],key=lambda m:(-m['score'],m['elapsed'] if m['elapsed'] else 999999))
    return {'room_id':room_id,'game_id':p.get('game_id'),'host_id':host_id,'max_players':p.get('max_players',10),'members':list(members.values()),'pending_invites':list(invitations.keys()),'started_at':started,'seed':seed,'finished':finished,'winner_id':winner_id,'player_states':player_states,'results':results,'ranking':ranked,'events':[ev for ev in events if ev['kind']!='voice'][-30:]}

@app.post('/api/games/rooms')
def game_room_create(x:GameRoomCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.game_id not in GAME_IDS: raise HTTPException(400,'Invalid game')
    if x.max_players < 2 or x.max_players > 10: raise HTTPException(400,'২ থেকে ১০ জনের মধ্যে খেলোয়াড় বেছে নিন')
    c=db()
    row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    room_id=secrets.token_urlsafe(24)
    _game_room_add(c,room_id,me,me,'create',{'game_id':x.game_id,'max_players':x.max_players,'host_name':row['name'] or 'বন্ধু'})
    c.commit(); state=_game_room_state(c,room_id); c.close()
    return {'ok':True,'room':state}

@app.post('/api/games/rooms/invite')
def game_room_invite(x:GameRoomInvite,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(403,'রুমের সদস্য নন')
    if state['started_at'] or state['finished']: c.close(); raise HTTPException(409,'ম্যাচ শুরু হয়ে গেছে')
    if len(state['members'])+len(state['pending_invites'])>=state['max_players']: c.close(); raise HTTPException(409,'রুম পূর্ণ')
    target=c.execute('SELECT name FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
    if not target or x.receiver_id==me: c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    if x.receiver_id in [m['id'] for m in state['members']] or x.receiver_id in state['pending_invites']: c.close(); return {'ok':True,'already_invited':True}
    _game_room_add(c,x.room_id,me,x.receiver_id,'invite',{'game_id':state['game_id']})
    c.commit(); c.close()
    return {'ok':True}

@app.get('/api/games/incoming')
def game_room_incoming(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); rows=c.execute('SELECT sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND content LIKE ? AND created>? ORDER BY id DESC LIMIT 30',(me,GAME_EVENT_PREFIX+'%','%"kind":"invite"%',time.time()-1800)).fetchall()
    invites=[]
    for row in rows:
        try:
            raw=str(row['content']); ix=raw.index(':',len(GAME_EVENT_PREFIX)); room_id=raw[len(GAME_EVENT_PREFIX):ix]
            state=_game_room_state(c,room_id)
            if not state or me not in state['pending_invites']: continue
            inviter_id=row['sender_id']
            inviter=c.execute('SELECT name FROM users WHERE id=?',(inviter_id,)).fetchone()
            item={'room_id':room_id,'game_id':state['game_id'],'from_id':inviter_id,'from_name':(inviter['name'] if inviter else '') or 'বন্ধু','created':row['created']}
            if not any(x['room_id']==room_id for x in invites): invites.append(item)
        except Exception: continue
    c.close(); return {'invites':invites[:10]}

@app.post('/api/games/rooms/respond')
def game_room_respond(x:GameRoomRespond,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in state['pending_invites']: c.close(); raise HTTPException(404,'আমন্ত্রণ পাওয়া যায়নি')
    if x.accept and state['started_at']: c.close(); raise HTTPException(409,'ম্যাচ ইতিমধ্যে শুরু হয়েছে')
    if x.accept:
        # A concurrent invite race may leave more pending invitations than
        # free seats. Let the first valid acceptance fill the room; subsequent
        # acceptances are rejected by the member-count check.
        if len(state['members'])>=state['max_players']:
            c.close(); raise HTTPException(409,'রুম পূর্ণ')
        row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
        _game_room_add(c,x.room_id,me,state['host_id'],'join',{'name':(row['name'] if row else '') or 'বন্ধু'})
    else: _game_room_add(c,x.room_id,me,state['host_id'],'decline',{})
    c.commit(); state=_game_room_state(c,x.room_id); c.close()
    return {'ok':True,'room':state if x.accept else None}

@app.get('/api/games/rooms/{room_id}')
def game_room_state(room_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or (me not in [m['id'] for m in state['members']] and me not in state['pending_invites']):
        c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    c.close(); return {'room':state}

@app.post('/api/games/rooms/start')
def game_room_start(x:GameRoomStart,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or state['host_id']!=me: c.close(); raise HTTPException(403,'শুধু Host শুরু করতে পারবেন')
    if len(state['members'])<2: c.close(); raise HTTPException(409,'কমপক্ষে ২ জন খেলোয়াড় দরকার')
    if state['started_at']: c.close(); return {'ok':True,'room':state}
    for invited_id in state['pending_invites']:_game_room_add(c,x.room_id,invited_id,me,'decline',{})
    _game_room_add(c,x.room_id,me,me,'start',{'started_at':time.time(),'seed':secrets.randbelow(2147483647)})
    c.commit(); state=_game_room_state(c,x.room_id); c.close()
    return {'ok':True,'room':state}



@app.post('/api/games/rooms/restart')
def game_room_restart(x:GameRoomStart,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or state['host_id']!=me: c.close(); raise HTTPException(403,'শুধু Host আবার ম্যাচ শুরু করতে পারবেন')
    if len(state['members'])<2: c.close(); raise HTTPException(409,'কমপক্ষে ২ জন খেলোয়াড় দরকার')
    if not state['finished']: c.close(); raise HTTPException(409,'আগের ম্যাচ শেষ হয়নি')
    _game_room_add(c,x.room_id,me,me,'restart',{'started_at':time.time(),'seed':secrets.randbelow(2147483647)})
    c.commit(); state=_game_room_state(c,x.room_id); c.close(); return {'ok':True,'room':state}

@app.post('/api/games/rooms/state')
def game_room_update_state(x:GameRoomAction,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if not state['started_at'] or state['finished']: c.close(); raise HTTPException(409,'ম্যাচ চালু নেই')
    if x.action not in {'move','attack','jump','boost','hide','reveal','tag','collect','hit','shoot','reload','eliminate','heal'}: c.close(); raise HTTPException(400,'Invalid action')
    if x.action=='hit':
        target=state['player_states'].get(x.target_id or '')
        attacker=state['player_states'].get(me)
        if not target or x.target_id==me or not target.get('alive',True) or not attacker or not attacker.get('alive',True):
            c.close(); raise HTTPException(409,'টার্গেট আর ম্যাচে নেই')
        distance=((float(attacker.get('x',0))-float(target.get('x',0)))**2+(float(attacker.get('z',0))-float(target.get('z',0)))**2)**0.5
        if distance>65:
            c.close(); raise HTTPException(409,'গুলি করার দূরত্বের বাইরে')
        last_hit=c.execute("SELECT created FROM live_messages WHERE sender_id=? AND receiver_id=? AND content LIKE ? AND content LIKE ? ORDER BY id DESC LIMIT 1",(me,state['host_id'],GAME_EVENT_PREFIX+'%','%\"kind\":\"hit\"%')).fetchone()
        if last_hit:
            try:
                raw=str(last_hit['content']); pos=raw.index(':',len(GAME_EVENT_PREFIX)); event=json.loads(raw[pos+1:])
                if event.get('kind')=='hit' and time.time()-float(last_hit['created'])<0.35:
                    c.close(); raise HTTPException(429,'গুলি করার গতি বেশি')
            except HTTPException: raise
            except Exception: pass
    event_payload={'x':x.x,'y':x.y,'z':x.z,'rot':x.rot,'score':x.score,'life':x.life,'hp':x.hp,'alive':x.alive,'kills':x.kills,'action':x.action,'target_id':x.target_id}
    _game_room_add(c,x.room_id,me,state['host_id'],'hit' if x.action=='hit' else 'state',event_payload)
    c.commit(); c.close(); return {'ok':True}

@app.post('/api/games/rooms/result')
def game_room_submit_result(x:GameRoomResult,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,x.room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    if not state['started_at']: c.close(); raise HTTPException(409,'ম্যাচ শুরু হয়নি')
    if state['finished']: c.close(); raise HTTPException(409,'ম্যাচ ইতিমধ্যে শেষ হয়েছে')
    if me in state['results']:
        if state['members'] and len(state['results'])>=len(state['members']):
            _game_room_add(c,x.room_id,state['host_id'],state['host_id'],'finish',{})
            c.commit(); state=_game_room_state(c,x.room_id)
        c.close(); return {'ok':True,'already_submitted':True,'ranking':state['ranking'],'room':state}
    _game_room_add(c,x.room_id,me,state['host_id'],'result',{'score':x.score,'elapsed':x.elapsed,'game_id':state['game_id']})
    c.commit(); state=_game_room_state(c,x.room_id)
    if len(state['results'])>=len(state['members']):
        _game_room_add(c,x.room_id,state['host_id'],state['host_id'],'finish',{})
        c.commit(); state=_game_room_state(c,x.room_id)
    c.close(); return {'ok':True,'room':state}


@app.get('/api/games/leaderboard/{game_id}')
def game_leaderboard(game_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if game_id not in GAME_IDS: raise HTTPException(400,'Invalid game')
    c=db()
    rows=c.execute('SELECT sender_id,content,created FROM live_messages WHERE content LIKE ? ORDER BY id DESC LIMIT 12000',(GAME_EVENT_PREFIX+'%',)).fetchall()
    room_results={}; finished_rooms=set()
    for row in rows:
        try:
            raw=str(row['content']); pos=raw.index(':',len(GAME_EVENT_PREFIX)); rid=raw[len(GAME_EVENT_PREFIX):pos]
            event=json.loads(raw[pos+1:]); kind=event.get('kind')
            if kind=='finish': finished_rooms.add(rid)
            elif kind=='result' and event.get('payload',{}).get('game_id')==game_id:
                room_results.setdefault(rid,[]).append((row['sender_id'],int(event['payload'].get('score',0)),float(event['payload'].get('elapsed',0)),row['created']))
        except Exception: continue
    totals={}
    for rid in finished_rooms:
        results=room_results.get(rid,[])
        if not results: continue
        winner=sorted(results,key=lambda z:(-z[1],z[2] if z[2]>0 else 999999))[0][0]
        for uid,points,elapsed,created in results:
            item=totals.setdefault(uid,{'user_id':uid,'games':0,'wins':0,'score':0,'best_score':0,'last_played':created})
            item['games']+=1; item['score']+=points; item['best_score']=max(item['best_score'],points); item['last_played']=max(item['last_played'],created)
            if uid==winner:item['wins']+=1
    board=[]
    for item in totals.values():
        row=c.execute('SELECT name FROM users WHERE id=?',(item['user_id'],)).fetchone()
        item['name']=(row['name'] if row else 'বন্ধু')
        item['avatar_url']=_public_profile_avatar_url(item['user_id'])
        board.append(item)
    board.sort(key=lambda x:(-x['wins'],-x['best_score'],-x['score']))
    my_rank=next((i+1 for i,x in enumerate(board) if x['user_id']==me),None)
    c.close(); return {'game_id':game_id,'top':board[:200],'my_rank':my_rank,'total_players':len(board)}

@app.get('/api/games/rooms/voice/ice-servers')
def game_voice_ice_servers(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    raw=os.getenv('TURN_ICE_SERVERS_JSON','').strip()
    if raw:
        try:
            servers=json.loads(raw)
            if isinstance(servers,list) and servers:return {'iceServers':servers,'turn_configured':True}
        except Exception: pass
    return {'iceServers':[{'urls':'stun:stun.l.google.com:19302'},{'urls':'stun:stun.cloudflare.com:3478'}],'turn_configured':False}

@app.post('/api/games/rooms/voice/signal')
def game_voice_signal(x:GameVoiceSignal,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.kind not in {'offer','answer','ice','leave','hello'} or x.receiver_id==me: raise HTTPException(400,'Invalid voice signal')
    if len(json.dumps(x.payload,ensure_ascii=False))>24000: raise HTTPException(413,'Voice signal too large')
    c=db(); state=_game_room_state(c,x.room_id)
    members=[m['id'] for m in state['members']] if state else []
    if me not in members or x.receiver_id not in members: c.close(); raise HTTPException(403,'ভয়েস চ্যাটের সদস্য নন')
    _game_room_add(c,x.room_id,me,x.receiver_id,'voice',{'signal_type':x.kind,'data':x.payload})
    c.commit(); c.close(); return {'ok':True}

@app.get('/api/games/rooms/voice/events')
def game_voice_events(room_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(403,'ভয়েস চ্যাটের সদস্য নন')
    prefix=GAME_EVENT_PREFIX+room_id+':'
    rows=c.execute("SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND substr(content,1,?)=? AND content LIKE ? AND id>? ORDER BY id ASC LIMIT 100",(me,len(prefix),prefix,'%' + '"kind":"voice"' + '%',max(0,after))).fetchall()
    # Advance only to the last row actually returned. MAX(id) can skip events
    # when more than 100 signaling rows accumulated between polls.
    cursor=int(rows[-1]['id']) if rows else max(0,after)
    c.close(); out=[]
    for row in rows:
        try:
            raw=str(row['content']); event=json.loads(raw[len(GAME_EVENT_PREFIX+room_id+':'):])
            if event.get('kind')=='voice': out.append({'id':row['id'],'from':row['sender_id'],'kind':event['payload'].get('signal_type'),'data':event['payload'].get('data',{})})
        except Exception: continue
    return {'events':out,'cursor':cursor}

@app.post('/api/games/rooms/{room_id}/leave')
def game_room_leave(room_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db(); state=_game_room_state(c,room_id)
    if not state or me not in [m['id'] for m in state['members']]: c.close(); raise HTTPException(404,'রুম পাওয়া যায়নি')
    _game_room_add(c,room_id,me,state['host_id'],'leave',{})
    c.commit()
    # If a player leaves after submitting a result, re-evaluate completion
    # against the remaining members so the room cannot get stuck unfinished.
    updated=_game_room_state(c,room_id)
    if updated and updated['started_at'] and not updated['finished'] and updated['members'] and len(updated['results'])>=len(updated['members']):
        _game_room_add(c,room_id,updated['host_id'],updated['host_id'],'finish',{})
        c.commit()
    c.close(); return {'ok':True}

@app.websocket('/ws/live/calls')
async def live_call_signal_socket(websocket:WebSocket,call_id:str):
    me=_auth_session(websocket)
    if not me or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id):
        await websocket.close(code=4401);return
    c=db()
    try:
        member=c.execute("SELECT 1 FROM live_messages WHERE content LIKE ? AND (sender_id=? OR receiver_id=?) LIMIT 1",(CALL_EVENT_PREFIX+call_id+':%',me,me)).fetchone()
    finally: c.close()
    if not member:
        await websocket.close(code=4403);return
    await websocket.accept()
    key=(me,call_id)
    async with _LIVE_CALL_SOCKET_LOCK: _LIVE_CALL_SOCKETS.setdefault(key,set()).add(websocket)
    try:
        await websocket.send_json({'type':'ready'})
        while True:
            try:
                message=await asyncio.wait_for(websocket.receive_text(),timeout=25)
                if message=='ping': await websocket.send_json({'type':'pong'})
            except asyncio.TimeoutError:
                await websocket.send_json({'type':'ping'})
    except WebSocketDisconnect: pass
    except Exception: pass
    finally:
        async with _LIVE_CALL_SOCKET_LOCK:
            sockets=_LIVE_CALL_SOCKETS.get(key,set());sockets.discard(websocket)
            if not sockets: _LIVE_CALL_SOCKETS.pop(key,None)

@app.post('/api/live/calls/events')
async def send_live_call_event(x:LiveCallEventCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if x.kind not in CALL_EVENT_KINDS: raise HTTPException(400,'Invalid call event')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',x.call_id): raise HTTPException(400,'Invalid call ID')
    if x.receiver_id==me or x.receiver_id==OFFICIAL_LIVE_ID: raise HTTPException(400,'Invalid call participant')
    c=db()
    target=c.execute('SELECT u.id,p.last_seen FROM users u LEFT JOIN live_presence p ON p.user_id=u.id WHERE u.id=? AND u.id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    if x.kind=='invite' and not (target['last_seen'] and target['last_seen']>time.time()-90):
        c.close()
        return {'ok':True,'delivered':False,'recipient_online':False}
    call_pattern=CALL_EVENT_PREFIX+x.call_id+':%'
    membership=c.execute(
        "SELECT EXISTS(SELECT 1 FROM live_messages WHERE content LIKE ? AND (sender_id=? OR receiver_id=?)) AS is_member, "
        "EXISTS(SELECT 1 FROM live_messages WHERE content LIKE ?) AS call_exists",
        (call_pattern,me,me,call_pattern),
    ).fetchone()
    if x.kind!='invite' and not membership['is_member']:
        c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    if x.kind=='invite' and not membership['is_member'] and membership['call_exists']:
        c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    body=json.dumps({'call_id':x.call_id,'kind':x.kind,'payload':x.payload,'from':me},ensure_ascii=False,separators=(',',':'))
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,x.receiver_id,CALL_EVENT_PREFIX+x.call_id+':'+body,time.time()))
    event={'id':cur.lastrowid,'call_id':x.call_id,'kind':x.kind,'payload':x.payload,'from':me}
    c.commit();c.close()
    await _publish_live_call_event(x.receiver_id,x.call_id,event)
    return {'ok':True}

@app.get('/api/live/calls/incoming')
def get_live_call_invites(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    rows=c.execute("SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND created>? ORDER BY id DESC LIMIT 10",(me,CALL_EVENT_PREFIX+'%"kind":"invite"%',time.time()-180)).fetchall()
    out=[]
    for row in rows:
        try:
            raw=str(row['content']);payload=json.loads(raw[raw.index('{'):])
            if payload.get('kind')=='invite':
                responded=c.execute("SELECT 1 FROM live_messages WHERE sender_id=? AND content LIKE ? AND created>? LIMIT 1",(me,CALL_EVENT_PREFIX+payload.get('call_id','')+':%',row['created'])).fetchone()
                if responded: continue
                payload.update({'id':row['id'],'created':row['created']});out.append(payload)
        except Exception:continue
    c.close()
    return {'invites':out}

@app.get('/api/live/calls/events')
def get_live_call_events(request:Request,call_id:str,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id): raise HTTPException(400,'Invalid call ID')
    c=db()
    rows=c.execute('SELECT id,sender_id,content,created FROM live_messages WHERE receiver_id=? AND content LIKE ? AND id>? AND created>? ORDER BY id ASC LIMIT 100',(me,CALL_EVENT_PREFIX+call_id+':%',max(0,after),time.time()-7200)).fetchall()
    c.close();events=[]
    for row in rows:
        try:
            item=json.loads(str(row['content'])[len(CALL_EVENT_PREFIX+call_id+':'):])
            item.update({'id':row['id'],'created':row['created']})
            events.append(item)
        except Exception: continue
    return {'events':events}

@app.post('/api/live/calls/log')
def save_live_call_log(request:Request,receiver_id:str,kind:str,duration:int,call_id:str,outcome:str='completed',started_at:float=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if receiver_id==me or receiver_id==OFFICIAL_LIVE_ID or kind not in ('audio','video','group') or outcome not in ('completed','declined','missed'):
        raise HTTPException(400,'Invalid call log')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',call_id): raise HTTPException(400,'Invalid call ID')
    c=db()
    target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(receiver_id,)).fetchone()
    if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    membership=c.execute("SELECT 1 FROM live_messages WHERE content LIKE ? AND ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) LIMIT 1",(CALL_EVENT_PREFIX+call_id+':%',me,receiver_id,receiver_id,me)).fetchone()
    if not membership and outcome!='missed': c.close();raise HTTPException(403,'কলের অংশগ্রহণকারী নন')
    seconds=max(0,min(86400,int(duration)))
    called_at=max(0,min(time.time(),float(started_at or time.time())))
    content='MAYA_CALL_LOG:'+json.dumps({'kind':kind,'duration':seconds,'minutes':seconds//60,'ended':True,'outcome':outcome,'called_at':called_at},separators=(',',':'))
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,receiver_id,content,time.time()))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(receiver_id,me,content,time.time()))
    c.commit();c.close()
    return {'message':dict(row)}

@app.get('/api/live/unread')
def live_unread_count(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,time.time()))
    count=c.execute("SELECT count(*) FROM live_messages WHERE receiver_id=? AND read_at IS NULL AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(me,time.time()-CHAT_RETENTION_SECONDS)).fetchone()[0]
    c.close()
    return {'unread_count':int(count or 0)}

@app.get('/api/live/messages/{other_user_id}')
def live_messages(other_user_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if other_user_id==me: raise HTTPException(400,'নিজের সঙ্গে চ্যাট করা যাবে না')
    c=db()
    if other_user_id==OFFICIAL_LIVE_ID:
        other={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN'}
    else:
        other=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(other_user_id,)).fetchone()
        if not other: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=?",(now,now-1800))
    if other_user_id!=OFFICIAL_LIVE_ID:
        presence=c.execute('SELECT last_seen FROM live_presence WHERE user_id=?',(other_user_id,)).fetchone()
        if presence and presence['last_seen']>now-90:c.execute("UPDATE live_messages SET delivered_at=COALESCE(delivered_at,?) WHERE sender_id=? AND receiver_id=? AND delivered_at IS NULL AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(now,me,other_user_id))
    rows=c.execute("""SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages
      WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND id>? AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')
      ORDER BY id ASC LIMIT 200""",(me,other_user_id,other_user_id,me,max(0,after),now-CHAT_RETENTION_SECONDS)).fetchall()
    c.execute("UPDATE live_messages SET read_at=? WHERE sender_id=? AND receiver_id=? AND read_at IS NULL AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:')",(time.time(),other_user_id,me,now-CHAT_RETENTION_SECONDS))
    receipts=c.execute("SELECT id,read_at,delivered_at FROM live_messages WHERE sender_id=? AND receiver_id=? AND created>? AND (substr(content,1,14)!='MAYA_CALL_EVT:' AND substr(content,1,14)!='MAYA_GAME_EVT:') ORDER BY id DESC LIMIT 200",(me,other_user_id,now-CHAT_RETENTION_SECONDS)).fetchall()
    c.execute("UPDATE friend_requests SET status='expired',responded=? WHERE status='pending' AND created<=? AND ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?))",(now,now-1800,me,other_user_id,other_user_id,me))
    friend_requests=c.execute('SELECT id,status FROM friend_requests WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)',(me,other_user_id,other_user_id,me)).fetchall()
    for fr in friend_requests:
        if fr['status']=='expired':
            c.execute("UPDATE live_messages SET content=? WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND content LIKE ?",(_friend_request_message(fr['id'],'বন্ধু','expired'),me,other_user_id,other_user_id,me,'MAYA_FRIEND_REQUEST:%'))
    c.commit();c.close()
    return {'user':{'id':other['id'],'name':other['name'] or 'বন্ধু'},'messages':[dict(r) for r in rows],'receipts':[dict(r) for r in receipts],'friend_requests':[dict(r) for r in friend_requests]}

@app.post('/api/live/messages')
def send_live_message(x:LiveMessageCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=x.content.strip()
    if not content: raise HTTPException(400,'মেসেজ লিখুন')
    if content.startswith(('MAYA_CALL_EVT:','MAYA_CALL_LOG:','MAYA_GAME_EVT:')): raise HTTPException(400,'Invalid message type')
    if x.receiver_id==me: raise HTTPException(400,'নিজেকে মেসেজ পাঠানো যাবে না')
    c=db()
    if x.receiver_id!=OFFICIAL_LIVE_ID:
        target=c.execute('SELECT u.id,p.last_seen FROM users u LEFT JOIN live_presence p ON p.user_id=u.id WHERE u.id=? AND u.id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
        if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time();presence=c.execute('SELECT last_seen FROM live_presence WHERE user_id=?',(x.receiver_id,)).fetchone() if x.receiver_id!=OFFICIAL_LIVE_ID else None
    delivered=now if presence and presence['last_seen']>now-90 else None
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created,delivered_at) VALUES(?,?,?,?,?)',(me,x.receiver_id,content,now,delivered))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created,read_at,delivered_at FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'message':dict(row)}


@app.get('/api/live/status/{user_id}')
def get_live_status(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    if user_id==OFFICIAL_LIVE_ID:
        target={'id':OFFICIAL_LIVE_ID,'name':'MAYABANDHAN'}
    else:
        target=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
        if not target:
            c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    referral_badges=_referral_public_badges(c).get(str(user_id),{}) if user_id!=OFFICIAL_LIVE_ID else {'membership_tier':'Official','referral_verified':False,'referral_rank':None}
    rows=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC LIMIT 20',(user_id,now)).fetchall()
    c.close()
    return {'user':{'id':target['id'],'name':target['name'] or 'বন্ধু','avatar_url':_public_profile_avatar_url(user_id),**referral_badges},'statuses':[dict(r) for r in rows]}

@app.post('/api/live/status')
def create_live_status(x:UserStatusCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'স্ট্যাটাস লিখুন')
    now=time.time()
    c=db()
    c.execute('DELETE FROM user_statuses WHERE expires<=?',(now,))
    count=c.execute('SELECT count(*) FROM user_statuses WHERE user_id=? AND expires>?',(me,now)).fetchone()[0]
    if count>=20:
        c.close(); raise HTTPException(409,'একসঙ্গে সর্বোচ্চ ২০টি স্ট্যাটাস রাখা যাবে')
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(me,content,x.icon,x.theme,now,now+86400))
    row=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'ok':True,'status':dict(row),'count':count+1}

@app.delete('/api/live/status/item/{status_id}')
def delete_live_status(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    cur=c.execute('DELETE FROM user_statuses WHERE id=? AND user_id=?',(status_id,me))
    c.commit();c.close()
    if not cur.rowcount: raise HTTPException(404,'স্ট্যাটাস পাওয়া যায়নি')
    return {'ok':True}


def _story_ref_message(actor_name,kind,status,comment=''):
    payload={'type':'story_reference','action':kind,'actor':actor_name,'status_id':status['id'],'story':status['content'],'comment':comment,'created':time.time()}
    return 'MAYA_STORY_REF:'+json.dumps(payload,ensure_ascii=False,separators=(',',':'))

@app.get('/api/live/status/item/{status_id}/interactions')
def get_story_interactions(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    rows=c.execute("SELECT i.id,i.actor_id,i.kind,i.content,i.created,u.name FROM story_interactions i JOIN users u ON u.id=i.actor_id WHERE i.status_id=? ORDER BY i.id ASC",(status_id,)).fetchall()
    liked=any(r['actor_id']==me and r['kind']=='like' for r in rows)
    referral_badges=_referral_public_badges(c)
    result={'liked':liked,'like_count':sum(1 for r in rows if r['kind']=='like'),'comments':[{'id':r['id'],'user_id':r['actor_id'],'name':r['name'] or 'বন্ধু','content':r['content'],'created':r['created'],**referral_badges.get(str(r['actor_id']),{})} for r in rows if r['kind']=='comment']}
    c.close()
    return result

@app.post('/api/live/status/{status_id}/like')
def toggle_story_like(status_id:int,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    if story['user_id']==me: c.close(); raise HTTPException(400,'নিজের স্টোরিতে লাইক দেওয়া যাবে না')
    existing=c.execute("SELECT id FROM story_interactions WHERE status_id=? AND actor_id=? AND kind='like'",(status_id,me)).fetchone()
    if existing:
        c.execute("DELETE FROM story_interactions WHERE id=?",(existing['id'],)); liked=False
    else:
        c.execute("INSERT INTO story_interactions(status_id,actor_id,kind,content,created) VALUES(?,?,'like','',?)",(status_id,me,time.time())); liked=True
        actor=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
        c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,story['user_id'],_story_ref_message((actor['name'] if actor else '') or 'বন্ধু','like',dict(story)),time.time()))
    count=c.execute("SELECT count(*) FROM story_interactions WHERE status_id=? AND kind='like'",(status_id,)).fetchone()[0]
    c.commit();c.close()
    return {'ok':True,'liked':liked,'like_count':int(count)}

@app.post('/api/live/status/{status_id}/comment')
def comment_on_story(status_id:int,x:StoryCommentCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'কমেন্ট লিখুন')
    c=db()
    story=c.execute('SELECT id,user_id,content FROM user_statuses WHERE id=? AND expires>?',(status_id,time.time())).fetchone()
    if not story: c.close(); raise HTTPException(404,'স্টোরি পাওয়া যায়নি')
    if story['user_id']==me: c.close(); raise HTTPException(400,'নিজের স্টোরিতে কমেন্ট করা যাবে না')
    actor=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    cur=c.execute("INSERT INTO story_interactions(status_id,actor_id,kind,content,created) VALUES(?,?,'comment',?,?)",(status_id,me,content,time.time()))
    c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,story['user_id'],_story_ref_message((actor['name'] if actor else '') or 'বন্ধু','comment',dict(story),content),time.time()))
    row=c.execute('SELECT id,created FROM story_interactions WHERE id=?',(cur.lastrowid,)).fetchone()
    referral_badges=_referral_public_badges(c).get(str(me),{})
    c.commit();c.close()
    return {'ok':True,'comment':{'id':row['id'],'user_id':me,'name':(actor['name'] if actor else '') or 'বন্ধু','content':content,'created':row['created'],**referral_badges}}


def _public_uid_map(c):
    rows=c.execute('SELECT id FROM users WHERE id IN (SELECT user_id FROM auth_accounts) ORDER BY id').fetchall()
    used=set(); result={}
    for row in rows:
        user_id=str(row['id'])
        candidate=100000 + (int(hashlib.sha256(('maya-public-uid:'+user_id).encode()).hexdigest()[:12],16) % 900000)
        start=candidate
        while candidate in used:
            candidate=100000 + ((candidate-99999) % 900000)
            if candidate==start:
                raise RuntimeError('Six-digit UID space exhausted')
        used.add(candidate); result[user_id]=f'{candidate:06d}'
    return result


# Referral and Rewards foundation. Paid rewards are intentionally driven only by a
# verified payment event; screenshot uploads or link clicks never count as paid.
_REFERRAL_TIERS=((20,'Super Ultra'),(18,'Premium Ultra'),(15,'Ultra'),(12,'Diamond'),(8,'Gold'),(5,'Silver'),(3,'Superstar Member'),(1,'Light Member'),(0,'Starter Member'))

def _referral_tier(count):
    return next(label for threshold,label in _REFERRAL_TIERS if count>=threshold)

def _referral_public_badges(c):
    """Return referral-count tier and rolling Top-10 verification for public profiles."""
    rows=c.execute("""SELECT u.id,u.created,COUNT(DISTINCT r.referred_id) AS signup_count,
        SUM(CASE WHEN r.status='paid' AND r.paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND NOT b.active) AS admin_revoked
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN referrals r ON r.referrer_id=u.id GROUP BY u.id,u.created""").fetchall()
    ranked=sorted(rows,key=lambda x:(-int(x['signup_count'] or 0),float(x['created'] or 0),str(x['id'])))
    result={}
    for rank,row in enumerate(ranked,1):
        count=int(row['signup_count'] or 0)
        admin_verified=bool(row['admin_verified'])
        result[str(row['id'])]={'membership_tier':_referral_tier(count),
            'referral_rank':rank,
            'referral_verified':bool(admin_verified or (not bool(row['admin_revoked']) and count>0 and rank<=10)),
            'admin_verified':admin_verified,
            'referral_count':count,'paid_referrals':int(row['paid_count'] or 0)}
    _ensure_quiz_schema(c,seed_bank=False)
    quiz_rows=c.execute("""SELECT u.id,COALESCE(s.points,0) AS points
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN quiz_scores s ON s.user_id=u.id""").fetchall()
    quiz_ranked=sorted(quiz_rows,key=lambda x:(-int(x['points'] or 0),str(x['id'])))
    quiz_flags={str(row['id']):bool(int(row['points'] or 0)>=5 and rank<=10)
        for rank,row in enumerate(quiz_ranked,1)}
    for uid,item in result.items():
        item['quiz_verified']=quiz_flags.get(uid,False)
    return result

def _ensure_referral_profile(c,user_id):
    row=c.execute('SELECT token FROM referral_profiles WHERE user_id=?',(user_id,)).fetchone()
    if row: return row['token']
    token=secrets.token_urlsafe(18)
    c.execute('INSERT INTO referral_profiles(user_id,token,created) VALUES(?,?,?) ON CONFLICT(user_id) DO NOTHING',
              (user_id,token,time.time()))
    row=c.execute('SELECT token FROM referral_profiles WHERE user_id=?',(user_id,)).fetchone()
    return row['token']

def _sync_referral_reward_credits(c,user_id,paid_count):
    """Record each cumulative paid-referral milestone once: 5, 10 and 15."""
    for milestone in (5,10,15):
        if paid_count>=milestone:
            c.execute("""INSERT INTO referral_reward_ledger(user_id,milestone,months,created)
                VALUES(?,?,1,?) ON CONFLICT(user_id,milestone) DO NOTHING""",
                (user_id,milestone,time.time()))


@app.get('/api/referrals/{user_id}')
def get_referral_dashboard(user_id:str,request:Request,response:Response):
    require_user(request,user_id)
    c=db()
    token=_ensure_referral_profile(c,user_id)
    own=c.execute("""SELECT COUNT(DISTINCT referred_id) AS total,
        SUM(CASE WHEN status='paid' AND paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid
        FROM referrals WHERE referrer_id=?""",(user_id,)).fetchone()
    paid_count=int(own['paid'] or 0)
    _sync_referral_reward_credits(c,user_id,paid_count)
    c.commit()
    earned=c.execute('SELECT COALESCE(SUM(months),0) AS months FROM referral_reward_ledger WHERE user_id=?',(user_id,)).fetchone()
    avatar_map=_user_avatar_map(c)
    photo_versions=_profile_photo_versions(c)
    # Membership badges and leaderboard rank are based on verified signups.
    # Paid subscriptions only unlock the separate 5/10/15-month reward milestones.
    rows=c.execute("""SELECT u.id,u.name,u.created,COUNT(DISTINCT r.referred_id) AS signup_count,
        SUM(CASE WHEN r.status='paid' AND r.paid_at IS NOT NULL THEN 1 ELSE 0 END) AS paid_count,
        EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified,
        EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND NOT b.active) AS admin_revoked
        FROM users u JOIN auth_accounts a ON a.user_id=u.id
        LEFT JOIN referrals r ON r.referrer_id=u.id
        GROUP BY u.id,u.name,u.created""",(time.time(),)).fetchall()
    ranked=sorted(rows,key=lambda x:(-int(x['signup_count'] or 0),float(x['created'] or 0),str(x['id'])))
    quiz_flags=_quiz_verified_map(c)
    # Every registered account is ranked, including users with zero referrals.
    # Blue Tick requires at least one successful referral and an overall Top-10 rank.
    eligible=ranked
    rank=next((i+1 for i,x in enumerate(eligible) if x['id']==user_id),None)
    def _leader_avatar_url(uid):
        version=photo_versions.get(str(uid))
        if version is not None:
            return f"/api/public/profile/{uid}/avatar?v={int(version*1000000)}"
        folder,key=_profile_avatar_path(str(uid))
        photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
        return f"/api/public/profile/{uid}/avatar?v={photo.stat().st_mtime_ns}" if photo else ''
    leaderboard=[]
    for i,row in enumerate(eligible[:200],1):
        signup_count=int(row['signup_count'] or 0)
        paid=int(row['paid_count'] or 0)
        leaderboard.append({'user_id':row['id'],'rank':i,'name':row['name'] or 'বন্ধু',
            'referrals':signup_count,'paid_subscribers':paid,'successful_signups':signup_count,
            'tier':_referral_tier(signup_count),'has_status':bool(row['has_status']),'verified':bool(row['admin_verified'] or (not bool(row['admin_revoked']) and signup_count>0 and i<=10)),
            'admin_verified':bool(row['admin_verified']),'quiz_verified':quiz_flags.get(str(row['id']),False),
            'avatar':avatar_map.get(str(row['id'])) or _default_user_avatar(row['id']),'avatar_url':_leader_avatar_url(row['id'])})
    own_row=next((row for row in rows if row['id']==user_id),None)
    signup_count=int(own['total'] or 0)
    own_tier=_referral_tier(signup_count)
    own_profile={'user_id':user_id,'name':(own_row['name'] if own_row else '') or 'বন্ধু',
        'rank':rank,'paid_subscribers':paid_count,'successful_signups':signup_count,
        'tier':own_tier,'verified':bool((own_row and own_row['admin_verified']) or (not bool(own_row and own_row['admin_revoked']) and signup_count>0 and rank and rank<=10)),
        'admin_verified':bool(own_row and own_row['admin_verified']),'quiz_verified':quiz_flags.get(str(user_id),False),
        'avatar':avatar_map.get(str(user_id)) or _default_user_avatar(user_id),'avatar_url':_leader_avatar_url(user_id)}
    thresholds=[0,1,3,5,8,12,15,18,20]
    tier_names=['Starter Member','Light Member','Superstar Member','Silver','Gold','Diamond','Ultra','Premium Ultra','Super Ultra']
    badges=[{'level':i,'name':tier_names[i],'threshold':threshold,'earned':signup_count>=threshold,
             'key':tier_names[i].lower().replace(' ','-')}
            for i,threshold in enumerate(thresholds)]
    next_badge=next((threshold for threshold in thresholds if threshold>signup_count),None)
    result={'ok':True,'link':f"{str(request.base_url).rstrip('/')}/r/{token}",
            'total_referrals':signup_count,'successful_signups':signup_count,
            'paid_subscribers':paid_count,'reward_months':int(earned['months'] or 0),
            'rank':rank,'tier':own_tier,'verified':own_profile['verified'],
            'me':own_profile,'leaderboard':leaderboard,'own_rank':rank,'badges':badges,
            'next_badge_at':next_badge,'referrals_to_next_badge':max(0,next_badge-signup_count) if next_badge is not None else 0,
            'payment_rewards_ready':False,'reward_credit_only':True}
    c.close()
    # Names and avatar URLs are public leaderboard data; never let a client cache stale profile edits.
    response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']='no-cache'
    return result

@app.get('/api/user-avatars')
def get_user_avatars(request:Request):
    if not _auth_session(request):
        raise HTTPException(401,'লগইন করুন')
    c=db(); avatars=_user_avatar_map(c); c.close()
    return {'ok':True,'avatars':avatars}

@app.put('/api/profile/{user_id}/avatar-choice')
def update_profile_avatar_choice(user_id:str,x:UserAvatarChoice,request:Request):
    require_user(request,user_id)
    if x.avatar not in USER_AVATAR_CHOICES:
        raise HTTPException(400,'সঠিক অ্যাভাটার বেছে নিন')
    c=db(); _ensure_user_avatar_table(c)
    c.execute('''INSERT INTO user_avatar_choices(user_id,avatar,updated) VALUES(?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET avatar=excluded.avatar,updated=excluded.updated''',
        (user_id,x.avatar,time.time()))
    c.commit(); c.close()
    return {'ok':True,'avatar':x.avatar}

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT u.name,u.about,a.phone,a.email FROM users u LEFT JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone(); public_uid=_public_uid_map(c).get(user_id); referral_badges=_referral_public_badges(c).get(str(user_id),{}); avatar_choice=_user_avatar_map(c).get(str(user_id),''); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    avatar_url=_public_profile_avatar_url(user_id)
    return {'name':row['name'] or 'বন্ধু','about':row['about'] or '','user_id':user_id,'public_uid':public_uid,'phone':row['phone'] or '', 'email':row['email'] or '',**referral_badges,'avatar':avatar_choice,'avatar_url':avatar_url}

@app.get('/api/public/profile/{user_id}/avatar')
def get_public_profile_avatar(user_id:str,request:Request):
    # Profile photos are public leaderboard/profile identity assets. The route must
    # also work for ordinary <img src> requests, which cannot attach the remember header.
    c=db(); _ensure_profile_photo_table(c)
    row=c.execute('SELECT image_data,content_type FROM profile_photos WHERE user_id=?',(str(user_id),)).fetchone()
    c.close()
    if row:
        return Response(content=bytes(row['image_data']),media_type=row['content_type'] or 'image/jpeg',headers={'Cache-Control':'no-store'})
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'no-store'})
    raise HTTPException(404,'Profile photo not found')

@app.get('/api/profile/{user_id}/avatar')
def get_profile_avatar(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); _ensure_profile_photo_table(c)
    row=c.execute('SELECT image_data,content_type FROM profile_photos WHERE user_id=?',(str(user_id),)).fetchone()
    c.close()
    if row:
        return Response(content=bytes(row['image_data']),media_type=row['content_type'] or 'image/jpeg',headers={'Cache-Control':'no-store'})
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'private, max-age=300'})
    raise HTTPException(404,'Profile photo not found')

@app.post('/api/profile/{user_id}/avatar')
def upload_profile_avatar(user_id:str,x:ProfileAvatarUpload,request:Request):
    require_user(request,user_id)
    try:
        header,payload=x.data_url.split(',',1)
        raw=base64.b64decode(payload,validate=True)
    except Exception:
        raise HTTPException(400,'সঠিক ছবি আপলোড করুন')
    if len(raw)>2_500_000:
        raise HTTPException(413,'ছবির সাইজ ২.৫ MB-এর মধ্যে রাখুন')
    if header!='data:image/jpeg;base64' or not raw.startswith(b'\xff\xd8\xff'):
        raise HTTPException(400,'ছবিটি JPEG ফরম্যাটে পাঠানো যায়নি')
    now=time.time()
    c=db(); _ensure_profile_photo_table(c)
    c.execute("""INSERT INTO profile_photos(user_id,image_data,content_type,updated)
        VALUES(?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        image_data=excluded.image_data,content_type=excluded.content_type,updated=excluded.updated""",
        (str(user_id),raw,'image/jpeg',now))
    c.commit(); c.close()
    # Keep the legacy file copy when possible; the database copy is authoritative and persistent.
    folder,key=_profile_avatar_path(user_id)
    target=folder/(key+'.jpg')
    try: target.write_bytes(raw)
    except OSError: pass
    return {'ok':True,'avatar_url':f'/api/profile/{user_id}/avatar?v={int(now*1000000)}'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=?,about=? WHERE id=?',(name,' '.join(x.about.split()).strip(),user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_email():
    return (os.getenv('ADMIN_EMAIL','isimranyt@gmail.com').strip().lower())

def _admin_otp_db():
    c=db()
    c.execute("""CREATE TABLE IF NOT EXISTS admin_email_otp(
        id INTEGER PRIMARY KEY CHECK(id=1), email TEXT NOT NULL, code_hash TEXT NOT NULL,
        created REAL NOT NULL, expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
        verified_token_hash TEXT, verified_until REAL)""")
    c.commit()
    return c

def _admin_otp_hash(value):
    secret=os.getenv('AUTH_SECRET','mayabandhan-admin-otp-change-this')
    return hmac.new(secret.encode(),value.encode(),hashlib.sha256).hexdigest()

def _send_admin_otp(email, code):
    subject='MAYABANDHAN Admin verification code'
    body='Your MAYABANDHAN admin verification code is: '+code+'\\nThis code expires in 10 minutes. If you did not request it, ignore this email.'
    errors=[]

    # Try Resend first when configured.
    api_key=os.getenv('RESEND_API_KEY','').strip()
    sender=os.getenv('RESEND_FROM','onboarding@resend.dev').strip()
    if api_key:
        try:
            response=httpx.post(
                'https://api.resend.com/emails',
                headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},
                json={'from':sender,'to':[email],'subject':subject,'text':body},
                timeout=20
            )
            if response.status_code in (200,201):
                return
            errors.append('Resend HTTP '+str(response.status_code))
            print('ADMIN RESEND SEND FAILED:',response.status_code,response.text[:300],flush=True)
        except Exception as e:
            errors.append('Resend '+type(e).__name__)
            print('ADMIN RESEND SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)

    # Fall back to the SMTP credentials already configured on the Render service.
    smtp_host=os.getenv('SMTP_HOST','').strip()
    smtp_user=os.getenv('SMTP_USER','').strip()
    smtp_password=os.getenv('SMTP_APP_PASSWORD','').strip()
    smtp_port=int(os.getenv('SMTP_PORT','587') or 587)
    if smtp_host and smtp_user and smtp_password:
        try:
            import smtplib
            from email.message import EmailMessage
            message=EmailMessage()
            message['From']=os.getenv('SMTP_FROM','').strip() or smtp_user
            message['To']=email
            message['Subject']=subject
            message.set_content(body)
            if smtp_port==465:
                with smtplib.SMTP_SSL(smtp_host,smtp_port,timeout=20) as server:
                    server.login(smtp_user,smtp_password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(smtp_host,smtp_port,timeout=20) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(smtp_user,smtp_password)
                    server.send_message(message)
            return
        except Exception as e:
            errors.append('SMTP '+type(e).__name__)
            print('ADMIN SMTP SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)

    print('ADMIN OTP DELIVERY FAILED:',', '.join(errors) or 'No email provider configured',flush=True)
    raise HTTPException(503,'OTP পাঠানো যায়নি। Render-এর Resend sender অথবা SMTP সেটিংস যাচাই করুন')

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    email:Optional[str]=Field(default=None,max_length=254)
    password:str=Field(min_length=1,max_length=128)
class AdminOtpRequest(BaseModel):
    email:str=Field(min_length=3,max_length=254)
class AdminOtpVerify(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    otp:str=Field(min_length=6,max_length=6)
class AdminCreatePassword(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    return {'password_configured':admin_password_configured(),'email':_admin_email()}

@app.post('/api/admin/request-otp')
def admin_request_otp(x:AdminOtpRequest):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()):
        raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT created FROM admin_email_otp WHERE id=1').fetchone()
    if row and time.time()-row['created']<60:
        c.close()
        raise HTTPException(429,'এক মিনিট পরে আবার OTP চান')
    code=f'{secrets.randbelow(1000000):06d}'
    now=time.time()
    c.execute("""INSERT INTO admin_email_otp(id,email,code_hash,created,expires,attempts,verified_token_hash,verified_until)
        VALUES(1,?,?,?,?,0,NULL,NULL)
        ON CONFLICT(id) DO UPDATE SET email=excluded.email,code_hash=excluded.code_hash,created=excluded.created,
        expires=excluded.expires,attempts=0,verified_token_hash=NULL,verified_until=NULL""",
        (email,_admin_otp_hash(code),now,now+600))
    c.commit(); c.close()
    _send_admin_otp(email,code)
    return {'ok':True,'message':'আপনার ইমেইলে OTP পাঠানো হয়েছে'}

@app.post('/api/admin/verify-otp')
def admin_verify_otp(x:AdminOtpVerify):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT * FROM admin_email_otp WHERE id=1').fetchone()
    if not row or row['email']!=email or row['expires']<time.time() or row['attempts']>=5:
        c.close(); raise HTTPException(403,'OTP মেয়াদ শেষ। নতুন OTP নিন')
    if not hmac.compare_digest(row['code_hash'],_admin_otp_hash(x.otp)):
        c.execute('UPDATE admin_email_otp SET attempts=attempts+1 WHERE id=1'); c.commit(); c.close()
        raise HTTPException(403,'OTP সঠিক নয়')
    token=secrets.token_urlsafe(32)
    c.execute('UPDATE admin_email_otp SET verified_token_hash=?,verified_until=? WHERE id=1',
              (_admin_otp_hash(token),time.time()+600))
    c.commit(); c.close()
    return {'ok':True,'token':token}

@app.post('/api/admin/create-password')
def admin_create_password(x:AdminCreatePassword):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    c=_admin_otp_db()
    row=c.execute('SELECT verified_token_hash,verified_until FROM admin_email_otp WHERE id=1').fetchone()
    if not row or not row['verified_token_hash'] or row['verified_until']<time.time() or not hmac.compare_digest(row['verified_token_hash'],_admin_otp_hash(x.token)):
        c.close(); raise HTTPException(403,'ইমেইল যাচাই করুন, তারপর নতুন পাসওয়ার্ড দিন')
    hashed=_hash_admin_password(x.new_password)
    try:
        # Save the new credential and consume the verified OTP in one database
        # transaction so a successful response always means the password persisted.
        c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time()))
        c.execute('DELETE FROM admin_email_otp WHERE id=1')
        c.commit()
    except Exception:
        c.rollback()
        c.close()
        raise
    c.close()
    return {'ok':True,'message':'নতুন পাসওয়ার্ড তৈরি হয়েছে। এখন লগইন করুন'}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    email=(x.email or '').strip().lower()
    if email and not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    # One-time, expiring setup token; never accept a static default password.
    if admin_password_configured():
        raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires < time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db()
    c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time()))
    c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}

class AdminBroadcast(BaseModel):
    message:str=Field(min_length=1,max_length=2000)

@app.post('/api/admin/broadcast')
def admin_broadcast(x:AdminBroadcast,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'মেসেজ লিখুন')
    now=time.time();c=db()
    recipients=c.execute('SELECT user_id FROM auth_accounts').fetchall()
    for recipient in recipients:
        c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(OFFICIAL_LIVE_ID,recipient['user_id'],message,now))
    c.commit();c.close()
    return {'ok':True,'sent':len(recipients)}

@app.post('/api/admin/story')
def admin_publish_story(x:UserStatusCreate,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    content=' '.join(x.content.split()).strip()
    if not content: raise HTTPException(400,'স্টোরির লেখা লিখুন')
    now=time.time();c=db()
    c.execute('DELETE FROM user_statuses WHERE user_id=? AND expires<=?',(OFFICIAL_LIVE_ID,now))
    count=c.execute('SELECT count(*) FROM user_statuses WHERE user_id=? AND expires>?',(OFFICIAL_LIVE_ID,now)).fetchone()[0]
    if count>=20:
        c.close();raise HTTPException(409,'সর্বোচ্চ ২০টি সক্রিয় স্টোরি রাখা যাবে')
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(OFFICIAL_LIVE_ID,content,x.icon,x.theme,now,now+86400))
    row=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'ok':True,'story':dict(row)}

@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result

class AdminBlueTickGrant(BaseModel):
    user_id:str=Field(min_length=1,max_length=200)

@app.get('/api/admin/blue-tick/avatar/{user_id}')
def admin_blue_tick_avatar(user_id:str,request:Request):
    require_admin(request)
    folder,key=_profile_avatar_path(user_id)
    for ext,media in (('jpg','image/jpeg'),('png','image/png'),('webp','image/webp')):
        path=folder/(key+'.'+ext)
        if path.is_file():
            return FileResponse(path,media_type=media,headers={'Cache-Control':'private, max-age=300'})
    raise HTTPException(404,'Profile photo not found')


@app.get('/api/admin/blue-tick/search')
def admin_blue_tick_search(request:Request,uid:str):
    require_admin(request)
    public_uid=''.join(ch for ch in str(uid) if ch.isdigit())
    if len(public_uid)!=6: raise HTTPException(400,'৬ সংখ্যার UID লিখুন')
    c=db()
    uid_map=_public_uid_map(c)
    user_id=next((key for key,value in uid_map.items() if value==public_uid),None)
    if not user_id:
        c.close(); raise HTTPException(404,'এই UID-তে কোনো সদস্য পাওয়া যায়নি')
    row=c.execute('SELECT id,name FROM users WHERE id=?',(user_id,)).fetchone()
    active=bool(c.execute('SELECT 1 FROM admin_blue_ticks WHERE user_id=? AND active',(user_id,)).fetchone())
    c.close()
    if not row: raise HTTPException(404,'সদস্য পাওয়া যায়নি')
    folder,key=_profile_avatar_path(user_id)
    photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
    return {'ok':True,'user_id':user_id,'uid':public_uid,'name':row['name'] or 'বন্ধু',
            'avatar_url':f'/api/admin/blue-tick/avatar/{user_id}?v={photo.stat().st_mtime_ns}' if photo else '',
            'already_verified':active}

@app.post('/api/admin/blue-tick')
def admin_blue_tick_grant(x:AdminBlueTickGrant,request:Request):
    require_admin(request)
    c=db()
    row=c.execute('SELECT id FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'সদস্য পাওয়া যায়নি')
    c.execute('INSERT INTO admin_blue_ticks(user_id,granted_at,active) VALUES(?,?,TRUE) ON CONFLICT(user_id) DO UPDATE SET granted_at=excluded.granted_at,active=TRUE',(x.user_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'user_id':x.user_id,'verified':True}

@app.get('/api/admin/blue-tick')
def admin_blue_tick_status(request:Request):
    require_admin(request)
    c=db()
    rows=c.execute('SELECT b.user_id,b.granted_at,u.name FROM admin_blue_ticks b JOIN users u ON u.id=b.user_id WHERE b.active ORDER BY b.granted_at DESC').fetchall()
    uid_map=_public_uid_map(c)
    result=[]
    for row in rows:
        uid=str(row['user_id'])
        folder,key=_profile_avatar_path(uid)
        photo=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
        result.append({'user_id':uid,'uid':uid_map.get(uid,''),'name':row['name'] or 'বন্ধু',
            'granted_at':row['granted_at'],
            'avatar_url':f'/api/admin/blue-tick/avatar/{uid}?v={photo.stat().st_mtime_ns}' if photo else ''})
    c.close()
    return {'ok':True,'users':result}

@app.delete('/api/admin/blue-tick/{user_id}')
def admin_blue_tick_cancel(user_id:str,request:Request):
    require_admin(request)
    c=db()
    cur=c.execute('UPDATE admin_blue_ticks SET active=FALSE WHERE user_id=? AND active',(user_id,))
    c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'এই সদস্যের অ্যাডমিন ব্লু টিক নেই')
    return {'ok':True,'user_id':user_id,'verified':False}



@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    if not key:
        c.close(); raise HTTPException(400,'প্রশ্নটি লিখুন')
    answer=x.answer.strip()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    # Remove every user-owned record and both sides of social/live relationships.
    c.execute('DELETE FROM live_messages WHERE sender_id=? OR receiver_id=?',(user_id,user_id))
    c.execute('DELETE FROM friend_requests WHERE sender_id=? OR receiver_id=?',(user_id,user_id))
    c.execute('DELETE FROM friends WHERE user_id=? OR friend_id=?',(user_id,user_id))
    c.execute('DELETE FROM live_favorites WHERE user_id=? OR other_user_id=?',(user_id,user_id))
    c.execute('DELETE FROM story_interactions WHERE actor_id=? OR status_id IN (SELECT id FROM user_statuses WHERE user_id=?)',(user_id,user_id))
    c.execute('DELETE FROM live_presence WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM user_statuses WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute("""CREATE TABLE IF NOT EXISTS auth_registration_otps(
        identifier TEXT PRIMARY KEY, name TEXT NOT NULL, password_hash TEXT NOT NULL,
        language TEXT NOT NULL DEFAULT 'bn', otp_hash TEXT NOT NULL,
        expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)""")
    account=c.execute('SELECT email,phone FROM auth_accounts WHERE user_id=?',(user_id,)).fetchone()
    if account:
        # A permanent deletion releases the identifier and clears its registration
        # throttle, so the same phone/email can be used to create a fresh account.
        for identity in (account['email'],account['phone']):
            if identity:
                c.execute('DELETE FROM auth_attempts WHERE identity=?',(identity,))
                c.execute('DELETE FROM auth_attempts WHERE identity=?',('register:'+identity,))
                c.execute('DELETE FROM auth_registration_otps WHERE identifier=?',(identity,))
    c.execute('DELETE FROM auth_attempts WHERE identity=?',('forgot:'+user_id,))
    c.execute('DELETE FROM auth_remember_tokens WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_recovery_devices WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_password_resets WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM referrals WHERE referred_id=? OR referrer_id=?',(user_id,user_id))
    c.execute('DELETE FROM referral_profiles WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM referral_reward_ledger WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}
    try:
        value=json.loads(cleaned)
    except Exception:
        left=cleaned.find('['); right=cleaned.rfind(']')
        try: value=json.loads(cleaned[left:right+1]) if left>=0 and right>left else None
        except Exception: value=None
    if not isinstance(value,list) or len(value)!=expected or not all(isinstance(v,str) for v in value):
        return None
    return [v.strip() for v in value]

async def translate_selected_text(text, language):
    if not str(text or '').strip():
        return text
    # Local knowledge remains the source of every answer. Translation is only
    # a language-rendering step; Google Translate is tried before AI translation backup.
    localized=await google_translate_text(text,language)
    if localized:
        return localized
    payload=json.dumps([str(text)],ensure_ascii=False)
    try:
        translated,_=await ask_provider([{'role':'user','content':payload}],None,language=language,translation_only=True,max_tokens=1200)
        values=_parse_translation_array(translated,1)
        return values[0] if values and values[0] else None
    except Exception:
        return None

@app.post('/api/translate-ui')
async def translate_ui(x:TranslateUI,request:Request):
    require_user(request,x.user_id)
    if x.language not in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        raise HTTPException(400,'Unsupported translation language')
    if any(len(t)>1800 for t in x.texts):
        raise HTTPException(400,'Text too long')
    payload=json.dumps(x.texts,ensure_ascii=False)
    translated,_=await ask_provider([{'role':'user','content':payload}],None,language=x.language,translation_only=True,max_tokens=1800)
    if not translated:
        raise HTTPException(503,'Translation provider is unavailable')
    cleaned=translated.strip().replace(chr(96)*3+'json','').replace(chr(96)*3,'').strip()
    try:
        result=json.loads(cleaned)
    except Exception:
        left=cleaned.find('['); right=cleaned.rfind(']')
        try: result=json.loads(cleaned[left:right+1]) if left>=0 and right>left else None
        except Exception: result=None
    if not isinstance(result,list) or len(result)!=len(x.texts) or not all(isinstance(v,str) for v in result):
        raise HTTPException(502,'Translation response was incomplete')
    return {'translations':result}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
           'multilingual_qa_records':c.execute('SELECT count(*) FROM multilingual_qa').fetchone()[0],
           'romantic_prompts':c.execute('SELECT count(*) FROM romantic_qa').fetchone()[0],
           'characters':len(ALL_CHARS)}
    c.close()
    providers={
      'Gemini':bool(os.getenv('GEMINI_API_KEY','').strip()),
      'Groq':bool(os.getenv('GROQ_API_KEY','').strip()),
      'OpenRouter':bool((os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()),
      'SambaNova':bool((os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()),
      'Cohere':bool((os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip())}
    return {'ok':True,**stats,'profile_photos':50,
            'admin_password_set':admin_password_configured(),
            'persistent_storage':bool(os.path.ismount('/srv/data')),
            'ai_providers_configured':providers}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'city':x.get('city',''),'bio':(x.get('persona',{}).get('about') or [''])[0],'image':'/static/photos/profile-photos-50.webp'} for x in ALL_CHARS]

@app.post('/api/setup')
def setup(x:Setup,request:Request):
    require_user(request,x.user_id)
    if x.character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,character_id=excluded.character_id",(x.user_id,x.name.strip() or 'বন্ধু','friend',x.character_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'character_id':x.character_id}

async def chat_multilingual(x:Chat,request:Request):
    require_user(request,x.user_id)
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=photo_request_intent(text)
    latin_input=bool(re.search(r'[A-Za-z]',text)) and not re.search(r'[\u0980-\u09ff\u0900-\u097f]',text)
    english_tokens=set(re.findall(r'[a-z]+',text.lower()))
    english_hints={'what','how','why','when','where','who','which','can','could','would','should','do','does','did','is','are','am','the','you','your','my','me','we','i','it','this','that','please','hello','good','bad','friend','love','shop','neighbor','neighbour','help','tell','give','want','need','like','feel','have','has','was','were','will','thanks','thank','about','with','from','for','and'}
    romanized_hints={'ami','amar','tumi','tomar','mai','main','tu','tera','teri','tum','apko','mujhse','humko','humse','karein','kemon','kothay','keno','korbo','korbe','bhalo','achho','ache','hobe','ham','hum','tum','tumhara','tumhari','kya','kaise','kyun','hai','ho','kar','karo','mera','meri','mujhe','aap','apka','apni','ke','liye','mein','kaun','kab','kahan','tumse','tumko','tumhe','karna','karta','karte'}
    english_question=latin_input and (len(english_tokens & english_hints)>=2 or bool(english_tokens & {'hello','hi','hey','morning','afternoon','evening','goodbye','bye'})) and not (english_tokens & (romanized_hints | {'hi'}))
    english_qa_hit=None
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    session_id=x.session_id.strip() or 'legacy'
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,cid,'user',text,time.time(),session_id))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? AND created>? ORDER BY id DESC LIMIT 20',(x.user_id,cid,time.time()-CHAT_RETENTION_SECONDS)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Translated bot knowledge','Saved answer','Gemini','Groq','OpenRouter','SambaNova','Cohere')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif not bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|masturbation)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|যৌনবাহিত|ঘনিষ্ঠতা|সহবাস|হস্তমৈথুন|सेक्स|सहमति|कंडोम|गर्भनिरोध|यौन|करीबी|हस्तमैथुन)',text,re.I):
        answer='এই বিষয়গুলো নিয়ে বিস্তারিত আলোচনা শুধু প্রাপ্তবয়স্ক মোডে করা যাবে। নিরাপদ ও সম্মানজনক কথোপকথন বজায় রাখি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I) and not (bool(u['adult']) and re.search(r'(?:\b(?:sex|sexual|consent|condom|contraception|sti|std|intimacy|partner|pressure|pain|health|privacy)\b|যৌন|সম্মতি|কনডম|গর্ভনিরোধ|সংক্রমণ|ঘনিষ্ঠতা|হস্তমৈথুন|সঙ্গী|চাপ|ব্যথা|স্বাস্থ্য|গোপনীয়তা|सेक्स|सहमति|कंडोम|गर्भनिरोध|संक्रमण|करीबी|हस्तमैथुन|साथी|दबाव|दर्द|स्वास्थ्य|निजता)',text,re.I)):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। প্রাপ্তবয়স্কদের যৌনস্বাস্থ্য, সম্মতি ও নিরাপত্তা নিয়ে নির্ভরযোগ্য তথ্য চাইলে সে বিষয়ে সাহায্য করতে পারি।'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer='বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊'
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer='আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    else:
        uname=(u['name'] or {'bn':'বন্ধু','hi':'दोस्त','en':'friend'}[x.language]).strip(); answer=None; provider=None
        local=None
        # Offline conversational context: short acknowledgements inherit the last topic,
        # and ordinary statements receive a natural follow-up question.
        previous=list(reversed(hist))[:-1]
        last_user=next((str(r['content']) for r in reversed(previous) if r['role']=='user'), '')
        last_bot=next((str(r['content']) for r in reversed(previous) if r['role']=='assistant'), '')
        ack=key in {'o','oh','oo','hmm','hm','ok','okay','accha','acha','achha','ha','haa','yes','yeah','হ্যাঁ','হুম','ও','আচ্ছা','ঠিক আছে','হ্যাঁ গো','হ্যাঁ ঠিক'}
        if ack and previous:
            context=(last_user+' '+last_bot).lower()
            if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে)',context):
                local='হ্যাঁ গো, বুঝলাম—রাস্তাতেই আছো 😊 কোথায় যাচ্ছো?' if x.language=='bn' else ('हाँ, समझ गई—तुम रास्ते में ही हो 😊 कहाँ जा रहे हो?' if x.language=='hi' else 'Yes, got it—you are still on the road 😊 Where are you heading?')
            elif x.language=='bn': local='ও আচ্ছা 😊 বলো, তারপর কী হলো?'
            elif x.language=='hi': local='अच्छा 😊 फिर बताओ, उसके बाद क्या हुआ?'
            else: local='Oh, okay 😊 Tell me, what happened next?'
        elif re.search(r'(রাস্তায়|রাস্তায়|রাস্তা|road|street|বাড়িতে|বাড়িতে|বাসায়|বাসায়|বাজারে|অফিসে|স্কুলে|কলেজে|বাসে|ট্রেনে)',text,re.I):
            if x.language=='bn': local='ও আচ্ছা, তুমি রাস্তায় আছো! কোথায় যাচ্ছো বলো তো? 😊'
            elif x.language=='hi': local='अच्छा, तुम रास्ते में हो! कहाँ जा रहे हो? 😊'
            else: local='Oh, you are on the road! Where are you heading? 😊'
        elif cached:
            answer=cached['answer']; provider='Saved answer'
        name_patterns=[
            r'\bmy name is\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bcall me\s+([A-Za-z][A-Za-z ]{0,45})',
            r'\bamar nam(?:ta|ti)?(?: holo| hocche| is)?\s+([A-Za-z][A-Za-z ]{0,45})',
            r'আমার নাম(?:টা|টি)?(?: হলো| হচ্ছে| হল)?\s*([\u0980-\u09ff][\u0980-\u09ff ]{0,35})',
            r'আমাকে\s+([\u0980-\u09ff]{2,20})\s+বলে ডাক'
        ]
        saved_name=None
        for pattern in name_patterns:
            m=re.search(pattern,text,re.I)
            if m:
                saved_name=m.group(1).strip(' .!?')
                break
        if saved_name and not local and not answer:
            uname=' '.join(saved_name.split())[:50]
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local=f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊'
        elif not local and not answer and re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local=f'তোমার নাম {uname} 😊 মনে রেখেছি।'
        elif not local and not answer:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            legacy_question=_legacy_question(text) if x.language in ('hi','en') else None
            if legacy_question:
                match_text=legacy_question
            elif input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            # Latin-script input may be English, Romanized Bengali, or Romanized Hindi,
            # regardless of the UI language. Translate only for intent matching; keep
            # the reply in the user's selected language.
            if latin_input and not english_question and not (input_cached and input_cached['translation']):
                normalized=None  # Offline mode: no external AI translation request.
                if normalized and re.search(r'[\u0980-\u09ff]',normalized):
                    match_text=normalized
                    cache_db=db(); cache_db.execute('INSERT OR REPLACE INTO input_translation_cache(question,translation,created) VALUES(?,?,?)',(key,norm(normalized),time.time())); cache_db.commit(); cache_db.close()
            photo_requested=photo_request_intent(match_text)
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True,x.language) if bool(u['adult']) else profile_reply(match_text,cid,False,x.language)
                # Always look up the question in the app-selected language.
                # Input language/script must never override the selected reply language.
                selected_qa_hit=(multilingual_qa_answer(text,x.language) or multilingual_qa_answer(match_text,x.language))
                local=selected_qa_hit or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            if english_question and english_qa_hit:
                answer=local; provider='Original bot knowledge'
            elif english_question:
                answer=local; provider='Original bot knowledge'
            else:
                answer=local; provider='Original bot knowledge'
        if not answer:
            legacy_answer=_legacy_cached_answer('legacy_ai_cache',x.language,text)
            if legacy_answer:
                answer=legacy_answer; provider='Legacy AI cache'
        # For the ten additional app languages, use the configured AI provider as the
        # language-understanding and response layer. It receives the full recent context,
        # so existing character, safety, and conversation behavior is retained.
        if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as') and provider!='Safety':
            translated_messages=[{'role':r['role'],'content':str(r['content'])} for r in reversed(hist)]
            ai_reply,ai_provider=await ask_provider(translated_messages,p,romantic=bool(u['adult']),language=x.language)
            if ai_reply:
                answer=ai_reply
                provider=ai_provider or 'Multilingual AI'
        # Keep the established offline QA and contextual fallback for Bengali, Hindi,
        # English, and as a fallback whenever no configured AI provider is available.
        if not answer:
            answer=micro_conversation_reply(text, x.language, hist)
            provider='Short conversational fallback'
        if not answer:
            answer=category_unknown_reply(text, x.language, hist)
            provider='Romantic fallback'
        if not answer:
            answer='I’d like to understand you better 😊 Could you tell me a little more?' if english_question else 'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?'
            provider='Offline fallback'
    if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        script_patterns={'ta':r'[\u0B80-\u0BFF]','te':r'[\u0C00-\u0C7F]','mr':r'[\u0900-\u097F]','gu':r'[\u0A80-\u0AFF]','kn':r'[\u0C80-\u0CFF]','ml':r'[\u0D00-\u0D7F]','pa':r'[\u0A00-\u0A7F]','ur':r'[\u0600-\u06FF]','or':r'[\u0B00-\u0B7F]','as':r'[\u0980-\u09FF]'}
        ai_providers={'Gemini','Groq','OpenRouter','SambaNova','Cohere'}
        if provider not in ai_providers or x.language in ('mr','as') or not re.search(script_patterns[x.language],answer or ''):
            translated,_=await ask_provider([{'role':'user','content':'Translate this complete reply into the selected language. Return only the translation and preserve its meaning and emoji:\\n'+str(answer or '')}],None,language=x.language,translation_only=True,max_tokens=700)
            if translated:
                answer=translated.strip()
            else:
                fallback={'ta':'மன்னிக்கவும், இப்போது பதிலளிக்க முடியவில்லை. உங்கள் செய்தியை இன்னொரு முறை சொல்ல முடியுமா?','te':'క్షమించండి, ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. మీ మాటను మరోసారి చెప్పగలరా?','mr':'माफ करा, आत्ता उत्तर देता येत नाही. तुमचे म्हणणे पुन्हा सांगाल का?','gu':'માફ કરશો, અત્યારે જવાબ આપી શકતો નથી. તમે તમારી વાત ફરીથી કહેશો?','kn':'ಕ್ಷಮಿಸಿ, ಈಗ ಉತ್ತರಿಸಲು ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ನಿಮ್ಮ ಮಾತನ್ನು ಮತ್ತೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ?','ml':'ക്ഷമിക്കണം, ഇപ്പോൾ മറുപടി നൽകാൻ കഴിയുന്നില്ല. നിങ്ങളുടെ കാര്യം ഒരിക്കൽ കൂടി പറയാമോ?','pa':'ਮਾਫ਼ ਕਰਨਾ, ਹੁਣ ਜਵਾਬ ਨਹੀਂ ਦੇ ਸਕਦਾ/ਸਕਦੀ। ਆਪਣੀ ਗੱਲ ਇੱਕ ਵਾਰ ਫਿਰ ਦੱਸੋਗੇ?','ur':'معاف کیجیے، ابھی جواب نہیں دے پا رہا/رہی۔ کیا آپ اپنی بات دوبارہ بتائیں گے؟','or':'ଦୁଃଖିତ, ଏବେ ଉତ୍ତର ଦେଇପାରୁନି। ଆପଣଙ୍କ କଥା ଆଉଥରେ କହିବେ କି?','as':'ক্ষমা কৰিব, এতিয়া উত্তৰ দিব পৰা নাই। আপোনাৰ কথাটো আকৌ এবাৰ ক’বনে?'}
                answer=fallback[x.language]
                if provider!='Safety': provider='Localized fallback'
    out=db()
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index,session_id) VALUES(?,?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index,session_id))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer','Gemini','Groq','OpenRouter','SambaNova','Cohere'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider in ('Offline fallback','Romantic fallback'): out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request,session_id:str=''):
    require_user(request,user_id)
    # Conversation continuity is per user + character, not per app-open session.
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index,content_type,metadata_json FROM messages WHERE user_id=? AND character_id=? ORDER BY id',(user_id,character_id)).fetchall(); c.close(); result=[]
    for row in rows:
        item=dict(row)
        try: item['metadata']=json.loads(item.pop('metadata_json') or '{}')
        except (TypeError,ValueError): item['metadata']={}
        item['content_type']=item.get('content_type') or 'text'
        result.append(item)
    return result

class ProactiveChat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')

@app.post('/api/proactive')
async def proactive_chat(x:ProactiveChat,request:Request):
    require_user(request,x.user_id)
    c=db()
    rows=c.execute('SELECT role,content,created,session_id FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 12',(x.user_id,x.character_id)).fetchall()
    if not rows:
        c.close(); return {'message':None}
    latest=rows[0]
    if latest['role']!='assistant' or time.time()-float(latest['created'] or 0)<110:
        c.close(); return {'message':None}
    chronological=list(reversed(rows))
    last_user_index=max((i for i,r in enumerate(chronological) if r['role']=='user'),default=-1)
    if last_user_index<0 or sum(1 for r in chronological[last_user_index+1:] if r['role']=='assistant')>=2:
        c.close(); return {'message':None}
    user_text=str(chronological[last_user_index]['content'] or '').lower()
    # If the latest user turn is only a short acknowledgement, keep the earlier
    # substantive topic as the anchor for a natural, on-topic proactive follow-up.
    topic_text=next((str(r['content'] or '').strip() for r in reversed(chronological[:last_user_index+1]) if r['role']=='user' and len(str(r['content'] or '').strip())>12),str(chronological[last_user_index]['content'] or '').strip())
    topic_text=re.sub(r'\\s+',' ',topic_text)[:100]
    if re.search(r'(রাস্ত|রাস্তা|road|street|বাড়ি|বাড়ি|বাসা|home|বাজার|market|অফিস|office|স্কুল|school|কলেজ|college|বাসে|ট্রেনে|কোথায়|কোথায়|where)',user_text):
        msg={'bn':'আচ্ছা, তারপর কী হলো? যেখানে যাচ্ছিলে সেখানে পৌঁছেছো, নাকি এখনও পথে? 😊','hi':'अच्छा, फिर क्या हुआ? जहाँ जा रहे थे वहाँ पहुँच गए या अभी रास्ते में हो? 😊','en':'So, what happened next? Have you reached where you were going, or are you still on the way? 😊'}.get(x.language,'bn')
    elif re.search(r'(মন খারাপ|কষ্ট|দুঃখ|চিন্তা|খারাপ লাগ|sad|upset|worried|stress|মন ভালো নেই|परेशान|उदास)',user_text):
        msg={'bn':'তোমার কথা ভাবছিলাম—এখন একটু ভালো লাগছে তো? চাইলে আমাকে বলতে পারো। 💗','hi':'तुम्हारी बात याद आ रही थी—अब थोड़ा बेहतर महसूस कर रहे हो? चाहो तो मुझसे कह सकते हो। 💗','en':'I was thinking about what you told me. Are you feeling a little better now? You can talk to me. 💗'}.get(x.language,'bn')
    else:
        if topic_text and len(topic_text)>12:
            msg={
                'bn':f'তুমি একটু আগে “{topic_text}” বলছিলে—সেই বিষয়টা নিয়ে আরেকটু বলবে? এরপর কী হলো, বা এখন কোন দিকটা নিয়ে ভাবছো? 😊',
                'hi':f'तुम थोड़ी देर पहले “{topic_text}” के बारे में बता रहे थे—उस बारे में थोड़ा और बताओगे? फिर क्या हुआ, या अब किस बात पर सोच रहे हो? 😊',
                'en':f'You were telling me about “{topic_text}”. Would you like to tell me a little more? What happened next, or what part is on your mind now? 😊'
            }.get(x.language,'bn')
        else:
            msg={'bn':'এই যে, এখন কোন বিষয়টা নিয়ে কথা বলতে ইচ্ছে করছে? আমি শুনছি। 😊','hi':'बताओ, अभी किस बारे में बात करने का मन है? मैं सुन रहा/रही हूँ। 😊','en':'What would you like to talk about right now? I’m listening. 😊'}.get(x.language,'bn')
    if x.language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        translated,_=await ask_provider([{'role':'user','content':'Translate this complete proactive chat message into the selected language. Preserve the topic, meaning, and emoji. Return only the translation:\\n'+msg}],None,language=x.language,translation_only=True,max_tokens=350)
        if translated:
            msg=translated.strip()
        else:
            msg={'ta':'நான் இங்கே இருக்கிறேன். இன்னும் கொஞ்சம் பேசலாமா? 😊','te':'నేను ఇక్కడే ఉన్నాను. ఇంకొంచెం మాట్లాడుకుందామా? 😊','mr':'मी इथेच आहे. अजून थोडं बोलूया का? 😊','gu':'હું અહીં જ છું. થોડી વધુ વાત કરીએ? 😊','kn':'ನಾನು ಇಲ್ಲೇ ಇದ್ದೇನೆ. ಇನ್ನೂ ಸ್ವಲ್ಪ ಮಾತನಾಡೋಣವೇ? 😊','ml':'ഞാൻ ഇവിടെയുണ്ട്. കുറച്ചുകൂടി സംസാരിക്കാമോ? 😊','pa':'ਮੈਂ ਇੱਥੇ ਹੀ ਹਾਂ। ਕੀ ਅਸੀਂ ਹੋਰ ਥੋੜ੍ਹੀ ਗੱਲ ਕਰੀਏ? 😊','ur':'میں یہیں ہوں۔ کیا ہم کچھ اور بات کر سکتے ہیں؟ 😊','or':'ମୁଁ ଏଠାରେ ଅଛି। ଆଉ ଟିକେ କଥା ହେବା କି? 😊','as':'মই ইয়াতেই আছোঁ। আৰু অলপ কথা পাতোঁ আহা? 😊'}[x.language]
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id) VALUES(?,?,?,?,?,?)',(x.user_id,x.character_id,'assistant',msg,time.time(),str(latest['session_id'] or 'legacy')))
    c.commit(); c.close()
    return {'message':msg}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    elif language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        translated,_=await ask_provider([{'role':'user','content':'Translate this reminder into the selected language. Preserve the person name and emoji. Return only the translation:\\n'+line}],None,language=language,translation_only=True,max_tokens=350)
        if translated:
            line=translated.strip()
        else:
            line={'ta':'நீண்ட நாட்களாகப் பேசவில்லை. எப்படி இருக்கிறாய்? 😊','te':'చాలా రోజులైంది మాట్లాడి. ఎలా ఉన్నావు? 😊','mr':'खूप दिवस बोलणं झालं नाही. कसा/कशी आहेस? 😊','gu':'ઘણા દિવસથી વાત થઈ નથી. કેમ છો? 😊','kn':'ಬಹಳ ದಿನಗಳಿಂದ ಮಾತನಾಡಿಲ್ಲ. ಹೇಗಿದ್ದೀಯ? 😊','ml':'കുറേ നാളായി സംസാരിച്ചിട്ട്. സുഖമാണോ? 😊','pa':'ਕਾਫ਼ੀ ਦਿਨਾਂ ਤੋਂ ਗੱਲ ਨਹੀਂ ਹੋਈ। ਕਿਵੇਂ ਹੋ? 😊','ur':'کافی دنوں سے بات نہیں ہوئی۔ آپ کیسے ہیں؟ 😊','or':'ବହୁତ ଦିନ ହେଲା କଥା ହୋଇନି। କେମିତି ଅଛନ୍ତି? 😊','as':'বহুদিন কথা পতা হোৱা নাই। কেনে আছা? 😊'}[language]
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}

@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate,request:Request):
    require_user(request,user_id)
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,request:Request,language:str='bn'):
    require_user(request,user_id)
    if character_id not in range(20): raise HTTPException(400,'Invalid character')
    c=db(); row=c.execute('SELECT created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 1',(user_id,character_id)).fetchone()
    if not row: c.close(); return {'message':None}
    now=time.time(); age=now-float(row['created'])
    if age<3600 or age>86400: c.close(); return {'message':None}
    sent=c.execute('SELECT sent_at FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)).fetchone()
    if sent and now-float(sent['sent_at'])<86400: c.close(); return {'message':None}
    u=c.execute('SELECT name,adult FROM users WHERE id=?',(user_id,)).fetchone()
    if not u: c.close(); return {'message':None}
    lines=(V18.get('nudge_romantic') if u['adult'] else V18.get('nudge_friend')) or ['অনেকক্ষণ কথা হয়নি, কেমন আছো? 😊']
    line=random.choice(lines).format(name=(u['name'] or 'বন্ধু'))
    c.execute('INSERT INTO reminder_state(user_id,character_id,sent_at) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET sent_at=excluded.sent_at',(user_id,character_id,now))
    c.commit(); c.close()
    if language in ('hi','en'):
        target='Hindi in Devanagari' if language=='hi' else 'English'
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\n{line}'}],profile_context(character_id))
        if translated: line=translated
    return {'message':line}

class ProfileUpdate(BaseModel):
    name:str=Field(min_length=1,max_length=60)

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate,request:Request):
    require_user(request,user_id)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    c=db(); cur=c.execute('UPDATE users SET name=? WHERE id=?',(name,user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'name':name}

def _admin_hash_row():
    c=db(); row=c.execute('SELECT password_hash FROM admin_auth WHERE id=1').fetchone(); c.close()
    return row['password_hash'] if row else None

def admin_password_configured():
    return bool(_admin_hash_row() or os.getenv('ADMIN_PASSWORD','').strip())

def _hash_admin_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode('utf-8'),salt=salt,n=16384,r=8,p=1,dklen=32)
    return salt.hex()+'$'+digest.hex()

def _verify_admin_password(password):
    stored=_admin_hash_row()
    if stored:
        try:
            salt_hex,digest_hex=stored.split('$',1)
            digest=hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt_hex),n=16384,r=8,p=1,dklen=32)
            return hmac.compare_digest(digest.hex(),digest_hex)
        except Exception: return False
    env=os.getenv('ADMIN_PASSWORD','')
    return bool(env) and hmac.compare_digest(password,env)

def _admin_fingerprint():
    return _admin_hash_row() or os.getenv('ADMIN_PASSWORD','')

def _issue_admin_session(response):
    exp=int(time.time())+12*60*60
    key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
    sig=hmac.new(key,str(exp).encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_admin_session',str(exp)+'.'+sig,max_age=12*60*60,httponly=True,secure=True,samesite='strict',path='/api/admin')

def _valid_admin_session(request):
    raw=request.cookies.get('maya_admin_session','')
    try:
        exp_s,sig=raw.split('.',1); exp=int(exp_s)
        if exp<time.time() or not _admin_fingerprint(): return False
        key=hashlib.sha256(('mayabandhan-admin:'+_admin_fingerprint()).encode()).digest()
        expected=hmac.new(key,exp_s.encode(),hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig,expected)
    except Exception: return False

def require_admin(request,x_admin_key=None):
    if x_admin_key and _verify_admin_password(x_admin_key): return
    if _valid_admin_session(request): return
    raise HTTPException(403,'Admin authentication failed')

class AdminLogin(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class AdminSetupPassword(BaseModel):
    token:str=Field(min_length=20,max_length=200)
    new_password:str=Field(min_length=10,max_length=128)
class AdminPasswordChange(BaseModel):
    new_password:str=Field(min_length=10,max_length=128)
class AdminImport(BaseModel):
    text:str=Field(min_length=1,max_length=1500000)
class AdminAnnouncement(BaseModel):
    message:str=Field(min_length=1,max_length=1000)

@app.get('/api/admin/config')
def admin_config():
    setup_exp=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    setup_available=bool(os.getenv('ADMIN_SETUP_TOKEN')) and setup_exp>time.time() and not admin_password_configured()
    return {'password_configured':admin_password_configured(),'setup_available':setup_available}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    if not _verify_admin_password(x.password): raise HTTPException(403,'পাসওয়ার্ড সঠিক নয়')
    _issue_admin_session(response)
    return {'ok':True}

@app.get('/api/admin/session')
def admin_session(request:Request):
    return {'authenticated':_valid_admin_session(request)}

@app.post('/api/admin/logout')
def admin_logout(response:Response):
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True}

@app.post('/api/admin/setup-password')
def admin_setup_password(x:AdminSetupPassword,response:Response):
    if admin_password_configured(): raise HTTPException(409,'অ্যাডমিন পাসওয়ার্ড ইতিমধ্যে সেট করা আছে')
    expected=os.getenv('ADMIN_SETUP_TOKEN','')
    expires=float(os.getenv('ADMIN_SETUP_EXPIRES','0') or 0)
    if not expected or expires<time.time() or not hmac.compare_digest(x.token,expected):
        raise HTTPException(403,'সেটআপ লিঙ্কের মেয়াদ শেষ বা টোকেন ভুল')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?)',(hashed,time.time())); c.commit(); c.close()
    _issue_admin_session(response)
    return {'ok':True,'message':'অ্যাডমিন পাসওয়ার্ড সেট হয়েছে'}

@app.post('/api/admin/password')
def admin_change_password(x:AdminPasswordChange,request:Request,response:Response):
    if not _valid_admin_session(request): raise HTTPException(403,'আগে অ্যাডমিন হিসেবে লগইন করুন')
    hashed=_hash_admin_password(x.new_password)
    c=db(); c.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time())); c.commit(); c.close()
    response.delete_cookie('maya_admin_session',path='/api/admin',secure=True,httponly=True,samesite='strict')
    return {'ok':True,'message':'পাসওয়ার্ড পরিবর্তন হয়েছে। নতুন পাসওয়ার্ড দিয়ে আবার লগইন করুন'}


@app.get('/api/announcement')
def get_announcement():
    c=db(); row=c.execute('SELECT message,created FROM announcements WHERE active=1 ORDER BY id DESC LIMIT 1').fetchone(); c.close()
    return {'message':row['message'],'created':row['created']} if row else {'message':''}

@app.post('/api/admin/announcement')
def publish_announcement(x:AdminAnnouncement,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    message=' '.join(x.message.split()).strip()
    if not message: raise HTTPException(400,'ঘোষণার লেখা দিন')
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.execute('INSERT INTO announcements(message,active,created) VALUES(?,1,?)',(message,time.time())); c.commit(); c.close()
    return {'ok':True,'message':message}

@app.delete('/api/admin/announcement')
def clear_announcement(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); c.execute('UPDATE announcements SET active=0 WHERE active=1'); c.commit(); c.close()
    return {'ok':True}

@app.get('/api/admin/stats')
def stats(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(request:Request,limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':count}
class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db()
    row=c.execute('SELECT id,content FROM unknown WHERE id=?',(item_id,)).fetchone()
    if not row:
        c.close(); raise HTTPException(404,'Unknown question not found')
    key=norm(row['content'])
    if not key:
        c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
        raise HTTPException(400,'Question is empty')
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.execute('DELETE FROM unknown WHERE id=?',(item_id,))
    c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}


def _parse_qa_import(raw):
    records=[]; current=None
    def add(q,a):
        q=norm(re.sub(r'\(.*?\)','',q or '')); a=(a or '').strip()
        if q and a: records.append((q,a))
    for line in raw.splitlines():
        s=line.strip()
        if not s: continue
        if '||' in s:
            q,a=s.split('||',1); add(q,a); continue
        m=re.match(r'^\s*\d+\s*[.।]\s*(?:ইউজার\s*:\s*)?(.+)$',s)
        if m:
            current=norm(re.sub(r'\(.*?\)','',m.group(1))); continue
        if s.lower().startswith(('question:','q:','প্রশ্ন:')):
            current=norm(re.sub(r'^(?:question:|q:|প্রশ্ন:)','',s,flags=re.I)); continue
        if s.lower().startswith(('answer:','a:','উত্তর:')) and current:
            add(current,re.sub(r'^(?:answer:|a:|উত্তর:)','',s,flags=re.I).strip()); continue
        if s.startswith('-') and current: add(current,s.lstrip('-').strip())
    return records[:20000]

@app.post('/api/admin/import')
def admin_import(x:AdminImport,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    records=_parse_qa_import(x.text)
    if not records: raise HTTPException(400,'প্রশ্ন–উত্তর পাওয়া যায়নি। Q||A বা পুরোনো numbered format ব্যবহার করুন।')
    c=db(); added=0; duplicate=0; new_keys=set()
    for key,answer in records:
        if c.execute('SELECT 1 FROM qa WHERE key=? AND answer=? LIMIT 1',(key,answer)).fetchone():
            duplicate+=1; continue
        c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,answer)); added+=1
        c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
        if key not in new_keys:
            new_keys.add(key)
            for feature in _smart_features(key):
                c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
                c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    c.commit(); c.close(); qa_keys.cache_clear()
    return {'ok':True,'added':added,'duplicates':duplicate,'parsed':len(records)}

@app.get('/api/admin/backup')
def admin_backup(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    path,media_type,filename=create_backup_file(DB)
    return FileResponse(path,media_type=media_type,filename=filename,background=BackgroundTask(os.unlink,path))

@app.get('/api/admin/drafts')
def admin_drafts(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); rows=c.execute('SELECT id,unknown_id,question,answer,provider,created FROM admin_drafts ORDER BY id DESC LIMIT 100').fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post('/api/admin/drafts/generate')
async def generate_admin_drafts(request:Request,limit:int=20,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    limit=max(1,min(limit,20))
    c=db(); rows=c.execute('SELECT id,content FROM unknown ORDER BY id ASC LIMIT ?',(limit,)).fetchall(); c.close()
    created=0; skipped=0
    for row in rows:
        question=row['content']
        if re.search(r'(suicide|kill myself|want to die|আত্মহত্যা|মরে যেতে চাই|sex|nude|porn|সেক্স|নগ্ন)',question,re.I):
            skipped+=1; continue
        answer,provider=await ask_provider([{'role':'user','content':'একটি বন্ধুত্বপূর্ণ বাংলা চ্যাট অ্যাপের জন্য এই প্রশ্নের সংক্ষিপ্ত, স্বাভাবিক, নিরাপদ উত্তর লেখো। ১–২ বাক্য। রোমান্টিক বা যৌন উত্তর নয়। প্রশ্ন: '+question}],None)
        if not answer: skipped+=1; continue
        c=db(); c.execute('INSERT INTO admin_drafts(unknown_id,question,answer,provider,created) VALUES(?,?,?,?,?)',(row['id'],question,answer,provider,time.time())); c.commit(); c.close(); created+=1
    return {'ok':True,'created':created,'skipped':skipped}

@app.post('/api/admin/drafts/{draft_id}/approve')
def approve_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); row=c.execute('SELECT * FROM admin_drafts WHERE id=?',(draft_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Draft not found')
    key=norm(row['question'])
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,row['answer']))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    for feature in _smart_features(key):
        c.execute('INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)',(feature,key))
        c.execute('INSERT INTO qa_feature_df(feature,n) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET n=n+1',(feature,))
    if row['unknown_id'] is not None: c.execute('DELETE FROM unknown WHERE id=?',(row['unknown_id'],))
    c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit()
    total=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]; c.close(); qa_keys.cache_clear()
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/drafts/{draft_id}')
def reject_admin_draft(draft_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM admin_drafts WHERE id=?',(draft_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Draft not found')
    return {'ok':True}

@app.post('/api/admin/providers/test')
async def test_ai_providers(request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    async def probe(name,key,kind,url,model):
        if not key: return {'provider':name,'configured':False,'ok':False,'status':'missing_key'}
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                if kind=='gemini':
                    r=await client.post(url.format(model=model),headers={'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'Reply with the single word OK.'}]}],'generationConfig':{'maxOutputTokens':8}})
                    out=''.join(p.get('text','') for p in r.json().get('candidates',[{}])[0].get('content',{}).get('parts',[])).strip() if r.status_code==200 else ''
                elif kind=='cohere':
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8})
                    out=''.join(p.get('text','') for p in r.json().get('message',{}).get('content',[])).strip() if r.status_code==200 else ''
                else:
                    r=await client.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json={'model':model,'messages':[{'role':'user','content':'Reply with the single word OK.'}],'max_tokens':8,'temperature':0})
                    out=r.json().get('choices',[{}])[0].get('message',{}).get('content','').strip() if r.status_code==200 else ''
                return {'provider':name,'configured':True,'ok':bool(out),'status':'ok' if out else 'http_'+str(r.status_code)}
        except Exception as e:
            return {'provider':name,'configured':True,'ok':False,'status':type(e).__name__}
    gem=os.getenv('GEMINI_API_KEY','').strip(); groq=os.getenv('GROQ_API_KEY','').strip()
    router=(os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENROUTER_KEY') or '').strip()
    samba=(os.getenv('SAMBANOVA_API_KEY') or os.getenv('SAMBANOVA_KEY') or '').strip()
    cohere=(os.getenv('COHERE_API_KEY') or os.getenv('COHERE_KEY') or '').strip()
    jobs=[
      probe('Gemini',gem,'gemini','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',os.getenv('GEMINI_MODELS','gemini-2.5-flash').split(',')[0].strip()),
      probe('Groq',groq,'openai','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile')),
      probe('OpenRouter',router,'openai','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini')),
      probe('SambaNova',samba,'openai','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct')),
      probe('Cohere',cohere,'cohere','https://api.cohere.com/v2/chat',os.getenv('COHERE_MODEL','command-r-plus'))]
    results=await asyncio.gather(*jobs)
    return {'results':results,'working':sum(1 for x in results if x['ok']),'configured':sum(1 for x in results if x['configured'])}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,request:Request,x_admin_key:Optional[str]=Header(default=None)):
    require_admin(request,x_admin_key)
    c=db(); cur=c.execute('DELETE FROM unknown WHERE id=?',(item_id,)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Unknown question not found')
    return {'ok':True,'rejected':item_id}

@app.delete('/api/account/{user_id}')
def delete_account(user_id:str,request:Request):
    require_user(request,user_id)
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM auth_accounts WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}


@app.post('/api/chat/events')
def save_chat_event(x:ChatEvent,request:Request):
    require_user(request,x.user_id)
    event_type=x.event_type.strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{1,40}',event_type):
        raise HTTPException(400,'Invalid chat event type')
    if x.role not in ('user','assistant'):
        raise HTTPException(400,'Invalid chat event role')
    try:
        metadata_json=json.dumps(x.metadata,ensure_ascii=False,separators=(',',':'))
    except (TypeError,ValueError):
        raise HTTPException(400,'Invalid chat event metadata')
    if len(metadata_json.encode('utf-8'))>32768:
        raise HTTPException(413,'Chat event metadata is too large')
    c=db()
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created,session_id,content_type,metadata_json) VALUES(?,?,?,?,?,?,?,?)',
              (x.user_id,x.character_id,x.role,x.content,time.time(),x.session_id.strip() or 'legacy',event_type,metadata_json))
    event_id=c.execute('SELECT last_insert_rowid()').fetchone()[0]
    c.commit(); c.close()
    return {'ok':True,'id':event_id,'event_type':event_type}


# Keep the first registered handler for each HTTP path/method pair. Some historical
# feature additions duplicated route declarations; FastAPI would otherwise retain
# unreachable duplicate routes and expose misleading OpenAPI entries.
# MAYABANDHAN synchronized Quiz system. Questions rotate globally in 5-minute UTC buckets.
_QUIZ_SEED_QUESTIONS = [
('romance','তোমার প্রিয় মানুষ হঠাৎ বলল “তোমাকে মিস করছি”—সবচেয়ে মিষ্টি উত্তর কোনটি?','तुम्हारा पसंदीदा इंसान अचानक कहे “तुम्हारी याद आ रही है”—सबसे प्यारा जवाब क्या होगा?','Your special person suddenly says “I miss you”—what is the sweetest reply?',['তুমিও আমার মনে আছো','আচ্ছা','কেন?','পরে কথা বলি'],['तुम भी मेरे ख़यालों में हो','अच्छा','क्यों?','बाद में बात करते हैं'],['You are on my mind too','Okay','Why?','Talk later'],0),
('fun','বন্ধু বলে “আমি পাঁচ মিনিটে আসছি”—সাধারণত এর মানে কী?','दोस्त कहे “पाँच मिनट में आता हूँ”—आमतौर पर इसका मतलब?','A friend says “I’ll be there in five minutes”—what does it usually mean?',['আরও একটু অপেক্ষা','সে পৌঁছে গেছে','সে দৌড়াচ্ছে','সে ভুলে গেছে'],['थोड़ा और इंतज़ार','वह पहुँच गया','वह दौड़ रहा है','वह भूल गया'],['Wait a little longer','They have arrived','They are running','They forgot'],0),
('fun','চায়ের সঙ্গে সবচেয়ে জমে কোনটি?','चाय के साथ सबसे अच्छा क्या लगता है?','What pairs best with a cup of tea?',['বন্ধুর গল্প','হোমওয়ার্ক','অ্যালার্ম','ট্রাফিক'],['दोस्तों की बातें','होमवर्क','अलार्म','ट्रैफ़िक'],['A friend’s stories','Homework','An alarm','Traffic'],0),
('romance','প্রিয় মানুষ রাগ করলে প্রথমে কী করা ভালো?','पसंदीदा इंसान नाराज़ हो तो पहले क्या करना अच्छा है?','When someone you love is upset, what is best to do first?',['মন দিয়ে শোনা','তর্ক বাড়ানো','উপেক্ষা করা','হাসাহাসি করা'],['ध्यान से सुनना','बहस बढ़ाना','अनदेखा करना','मज़ाक उड़ाना'],['Listen carefully','Argue more','Ignore them','Make fun of them'],0),
('fun','ঘুম থেকে উঠে ফোনে প্রথমে কী খোঁজো?','नींद से उठकर फ़ोन में सबसे पहले क्या देखते हो?','What do you usually check first on your phone after waking up?',['মেসেজ','আবহাওয়া','ক্যালকুলেটর','টর্চ'],['मैसेज','मौसम','कैलकुलेटर','टॉर्च'],['Messages','Weather','Calculator','Flashlight'],0),
('romance','একটি সুন্দর সম্পর্কের সবচেয়ে জরুরি বিষয় কী?','एक अच्छे रिश्ते की सबसे ज़रूरी बात क्या है?','What matters most in a healthy relationship?',['বিশ্বাস ও সম্মান','দামি উপহার','সব সময় একমত হওয়া','শুধু ছবি তোলা'],['भरोसा और सम्मान','महँगे तोहफ़े','हर बात पर सहमत होना','सिर्फ़ तस्वीरें लेना'],['Trust and respect','Expensive gifts','Always agreeing','Taking photos'],0),
('fun','বৃষ্টি শুরু হলে জানালার পাশে বসে কী করতে ভালো লাগে?','बारिश शुरू हो तो खिड़की के पास बैठकर क्या करना अच्छा लगता है?','When it starts raining, what is nice to do by the window?',['চা আর গান','জুতো পালিশ','দৌড় প্রতিযোগিতা','বিল জমা'],['चाय और गाने','जूते पॉलिश','दौड़ प्रतियोगिता','बिल जमा करना'],['Tea and music','Polish shoes','A race','Pay bills'],0),
('romance','কেউ তোমার ছোট্ট পছন্দ মনে রাখলে সেটা কী বোঝায়?','कोई तुम्हारी छोटी पसंद याद रखे तो इसका क्या मतलब है?','What does it mean when someone remembers your little preferences?',['সে মনোযোগ দেয়','সে বিরক্ত','সে ভুলে গেছে','কিছুই না'],['वह ध्यान देता है','वह परेशान है','वह भूल गया','कुछ नहीं'],['They pay attention','They are annoyed','They forgot','Nothing'],0),
('fun','বন্ধুদের গ্রুপে “আমি আসছি” মেসেজের পর কী হয়?','दोस्तों के ग्रुप में “मैं आ रहा हूँ” के बाद क्या होता है?','What often happens after someone texts “I’m coming” in a group chat?',['সবাই অপেক্ষা করে','সবাই বাড়ি যায়','চ্যাট বন্ধ হয়','বৃষ্টি থামে'],['सब इंतज़ार करते हैं','सब घर चले जाते हैं','चैट बंद हो जाती है','बारिश रुक जाती है'],['Everyone waits','Everyone goes home','The chat closes','The rain stops'],0),
('romance','ভালোবাসা প্রকাশের সুন্দর উপায় কোনটি?','प्यार जताने का अच्छा तरीका क्या है?','What is a thoughtful way to show affection?',['সময় ও যত্ন দেওয়া','শুধু দামি জিনিস কেনা','কথা না বলা','প্রতিশ্রুতি ভোলা'],['समय और परवाह देना','सिर्फ़ महँगी चीज़ें ख़रीदना','बात न करना','वादे भूलना'],['Giving time and care','Buying only expensive things','Staying silent','Forgetting promises'],0),
('fun','ফোনের ব্যাটারি ১% হলে সবচেয়ে জরুরি কাজ কী?','फ़ोन की बैटरी 1% हो तो सबसे ज़रूरी काम क्या है?','What is the most urgent thing when your phone battery hits 1%?',['চার্জার খোঁজা','সেলফি তোলা','গেম খোলা','ভিডিও চালানো'],['चार्जर ढूँढना','सेल्फ़ी लेना','गेम खोलना','वीडियो चलाना'],['Find a charger','Take a selfie','Open a game','Play a video'],0),
('romance','প্রিয় মানুষের দিন খারাপ গেলে কী পাঠানো ভালো?','पसंदीदा इंसान का दिन खराब हो तो क्या भेजना अच्छा है?','What is kind to send when your special person has a rough day?',['সহানুভূতির বার্তা','আরও চাপ','অভিযোগ','নীরবতা'],['सहानुभूति भरा संदेश','और दबाव','शिकायत','चुप्पी'],['A caring message','More pressure','A complaint','Silence'],0),
('fun','সপ্তাহান্তে সবচেয়ে আনন্দের পরিকল্পনা কী হতে পারে?','वीकेंड पर सबसे मज़ेदार योजना क्या हो सकती है?','What could make a weekend especially enjoyable?',['বন্ধুদের সঙ্গে সময়','অকারণে দুশ্চিন্তা','অ্যালার্মের সঙ্গে ঝগড়া','কাজ জমিয়ে রাখা'],['दोस्तों के साथ समय','बेकार की चिंता','अलार्म से लड़ाई','काम जमा करना'],['Time with friends','Worrying for no reason','Arguing with an alarm','Saving up chores'],0),
('romance','ক্ষমা চাওয়ার সময় কোনটি সবচেয়ে গুরুত্বপূর্ণ?','माफ़ी माँगते समय सबसे ज़रूरी क्या है?','What matters most when apologizing?',['ভুল স্বীকার করা','অজুহাত বানানো','দোষ চাপানো','বিষয় বদলানো'],['गलती स्वीकार करना','बहाने बनाना','दोष देना','बात बदलना'],['Admit the mistake','Make excuses','Blame others','Change the subject'],0),
('fun','বন্ধু তোমার খাবার থেকে এক কামড় চাইল—তারপর?','दोस्त तुम्हारे खाने से एक निवाला माँगे—फिर?','A friend asks for one bite of your food—then what?',['আরেক কামড়ও চাইবে','নিজের খাবার আনবে','চলে যাবে','রেসিপি লিখবে'],['एक और निवाला माँगेगा','अपना खाना लाएगा','चला जाएगा','रेसिपी लिखेगा'],['They ask for another bite','They bring their own food','They leave','They write the recipe'],0),
('romance','দূরে থেকেও সম্পর্ক ভালো রাখতে কী দরকার?','दूर रहकर भी रिश्ता अच्छा रखने के लिए क्या चाहिए?','What helps keep a relationship strong across distance?',['নিয়মিত যোগাযোগ ও বিশ্বাস','শুধু অনলাইন থাকা','সব কথা লুকানো','অকারণে সন্দেহ'],['नियमित बातचीत और भरोसा','सिर्फ़ ऑनलाइन रहना','सब छिपाना','बेवजह शक'],['Regular communication and trust','Just being online','Hiding everything','Unneeded suspicion'],0),
('fun','সকালে অ্যালার্ম বন্ধ করে “আর পাঁচ মিনিট” বললে কী হয়?','सुबह अलार्म बंद करके “बस पाँच मिनट” कहने पर क्या होता है?','What happens after turning off an alarm and saying “five more minutes”?',['দেরি হয়ে যায়','দিন বড় হয়','ঘড়ি থেমে যায়','ছুটি হয়ে যায়'],['देर हो जाती है','दिन बड़ा हो जाता है','घड़ी रुक जाती है','छुट्टी हो जाती है'],['You run late','The day gets longer','The clock stops','It becomes a holiday'],0),
('romance','কারও কথা মন দিয়ে শোনা কেন জরুরি?','किसी की बात ध्यान से सुनना क्यों ज़रूरी है?','Why is listening carefully to someone important?',['তাকে গুরুত্ব দেওয়া হয়','সময় নষ্ট হয়','সব সমস্যা মুছে যায়','কথা কমে যায়'],['उसे महत्व मिलता है','समय बर्बाद होता है','सारी समस्या मिटती है','बात कम होती है'],['It shows they matter','It wastes time','It erases every problem','It reduces words'],0),
('fun','বন্ধুর জন্মদিনে সবচেয়ে মনে রাখার মতো উপহার কী?','दोस्त के जन्मदिन पर सबसे यादगार तोहफ़ा क्या है?','What can be the most memorable birthday gift for a friend?',['মন থেকে দেওয়া কিছু','দাম লেখা বাক্স','খালি ব্যাগ','পুরোনো বিল'],['दिल से दिया हुआ कुछ','कीमत वाला डिब्बा','खाली बैग','पुराना बिल'],['Something heartfelt','A box with the price tag','An empty bag','An old bill'],0),
('romance','সুস্থ সম্পর্কে ব্যক্তিগত সময়ের গুরুত্ব কী?','स्वस्थ रिश्ते में निजी समय क्यों ज़रूरी है?','Why is personal space important in a healthy relationship?',['দুজনের স্বাধীনতা থাকে','ভালোবাসা কমে যায়','কথা বলা নিষেধ','বিশ্বাস শেষ হয়'],['दोनों की आज़ादी बनी रहती है','प्यार कम हो जाता है','बात करना मना है','भरोसा खत्म होता है'],['Both keep their individuality','Love decreases','Talking is forbidden','Trust ends'],0)
]

def _generated_quiz_questions():
    """Create a deterministic multilingual bank of 7,200 distinct scenario questions."""
    moments = [
      ('সকালের শুরুতে','सुबह की शुरुआत में','at the start of the morning'),
      ('দুপুরের বিরতিতে','दोपहर के ब्रेक में','during the afternoon break'),
      ('বিকেলের আড্ডায়','शाम की गपशप में','during an evening hangout'),
      ('রাতের গল্পের সময়','रात की बातों के समय','during late-night chats'),
      ('ছুটির দিনে','छुट्टी के दिन','on a day off'),
      ('সপ্তাহান্তে','वीकेंड पर','at the weekend')
    ]
    places = [
      ('বন্ধুদের আড্ডায়','दोस्तों की महफ़िल में','at a friends’ hangout'),
      ('ক্যাম্পাসের পথে','कैंपस के रास्ते में','on the way across campus'),
      ('বাড়ির ছাদে','घर की छत पर','on the rooftop at home'),
      ('ক্যাফেতে বসে','कैफ़े में बैठकर','while sitting in a café'),
      ('বাসের অপেক্ষায়','बस का इंतज़ार करते हुए','while waiting for a bus'),
      ('অনলাইন গ্রুপে','ऑनलाइन ग्रुप में','in an online group')
    ]
    moods = [
      ('হালকা মজার','हल्के-फुल्के मज़ेदार','light-hearted and funny'),
      ('রোমান্টিক','रोमांटिक','romantic'),
      ('হাসিখুশি','खुशमिज़ाज','cheerful'),
      ('কল্পনাপ্রবণ','कल्पनाशील','imaginative'),
      ('বন্ধুত্বপূর্ণ','दोस्ताना','friendly'),
      ('দুষ্টুমিভরা','शरारती','playful'),
      ('শান্ত','शांत','relaxed'),
      ('উৎসবমুখর','जश्न भरा','festive'),
      ('স্বপ্নময়','सपनों जैसा','dreamy'),
      ('চমকপ্রদ','दिलचस्प','surprising')
    ]
    result=[]
    for base in _QUIZ_SEED_QUESTIONS:
        category,bn,hi,en,ob,oh,oe,correct=base
        for moment,place,mood in ((m,p,v) for m in moments for p in places for v in moods):
            text_bn=f"{moment[0]} {place[0]} {mood[0]} পরিবেশে ভাবো: {bn}"
            text_hi=f"{moment[1]} {place[1]} {mood[1]} माहौल में सोचो: {hi}"
            text_en=f"Imagine this {mood[2]} moment {moment[2]} {place[2]}: {en}"
            result.append((category,text_bn,text_hi,text_en,ob,oh,oe,correct))
    return result


def _ensure_quiz_schema(c,seed_bank=True):
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_questions(
      id TEXT PRIMARY KEY, category TEXT NOT NULL, text_bn TEXT NOT NULL, text_hi TEXT NOT NULL, text_en TEXT NOT NULL,
      options_bn TEXT NOT NULL, options_hi TEXT NOT NULL, options_en TEXT NOT NULL, correct_index INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_scores(user_id TEXT PRIMARY KEY, points INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_answers(user_id TEXT NOT NULL, cycle_id INTEGER NOT NULL, question_id TEXT NOT NULL, choice INTEGER NOT NULL, correct INTEGER NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,cycle_id,question_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_rounds(cycle_id INTEGER PRIMARY KEY, question_ids TEXT NOT NULL, created REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_question_usage(question_id TEXT PRIMARY KEY, last_used REAL NOT NULL, cycle_id INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_migrations(name TEXT PRIMARY KEY, applied REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS quiz_question_fingerprints(fingerprint TEXT PRIMARY KEY, question_id TEXT NOT NULL)""")
    fingerprint_marker=c.execute("SELECT name FROM quiz_migrations WHERE name='question_fingerprints_v1'").fetchone()
    if not fingerprint_marker:
        existing_questions=c.execute('SELECT id,text_en FROM quiz_questions').fetchall()
        for existing_question in existing_questions:
            fingerprint=hashlib.sha256(norm(existing_question['text_en']).encode('utf-8')).hexdigest()
            c.execute('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',(fingerprint,str(existing_question['id'])))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('question_fingerprints_v1',?)",(time.time(),))
    if not seed_bank:
        c.commit()
        return
    count=c.execute('SELECT COUNT(*) AS n FROM quiz_questions').fetchone()['n']
    marker=c.execute("SELECT name FROM quiz_migrations WHERE name='seed_options_randomized_v1'").fetchone()
    if int(count or 0)==0:
        for i,q in enumerate(_QUIZ_SEED_QUESTIONS,1):
            order=list(range(4))
            random.Random('mayabandhan-quiz-seed-'+str(i)).shuffle(order)
            opts=[[items[j] for j in order] for items in (q[4],q[5],q[6])]
            correct=order.index(int(q[7]))
            qid='q%04d'%i
            c.execute('INSERT INTO quiz_questions(id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en,correct_index,active) VALUES(?,?,?,?,?,?,?,?,?,1)',
              (qid,q[0],q[1],q[2],q[3],json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),correct))
            fingerprint=hashlib.sha256(norm(q[3]).encode('utf-8')).hexdigest()
            c.execute('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',(fingerprint,qid))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('seed_options_randomized_v1',?)",(time.time(),))
    elif not marker:
        # Existing first-run seed had every correct answer in slot zero; shuffle it once.
        for i in range(1,len(_QUIZ_SEED_QUESTIONS)+1):
            qid='q%04d'%i
            row=c.execute('SELECT options_bn,options_hi,options_en,correct_index FROM quiz_questions WHERE id=?',(qid,)).fetchone()
            if not row: continue
            order=list(range(4))
            random.Random('mayabandhan-quiz-seed-'+str(i)).shuffle(order)
            opts=[[json.loads(row[col])[j] for j in order] for col in ('options_bn','options_hi','options_en')]
            correct=order.index(int(row['correct_index']))
            c.execute('UPDATE quiz_questions SET options_bn=?,options_hi=?,options_en=?,correct_index=? WHERE id=?',
              (json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),correct,qid))
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('seed_options_randomized_v1',?)",(time.time(),))
    generated_marker=c.execute("SELECT name FROM quiz_migrations WHERE name='generated_bank_7200_v1'").fetchone()
    if not generated_marker:
        # Keep the original 20 curated seeds and add 7,180 distinct localized scenario variants.
        generated=_generated_quiz_questions()[20:]
        fingerprint_rows=[]
        question_rows=[]
        for index,q in enumerate(generated,21):
            category,text_bn,text_hi,text_en,ob,oh,oe,correct=q
            fingerprint=hashlib.sha256(norm(text_en).encode('utf-8')).hexdigest()
            qid='qg'+fingerprint[:24]
            fingerprint_rows.append((fingerprint,qid))
            order=list(range(4))
            random.Random('mayabandhan-quiz-generated-'+str(index)).shuffle(order)
            opts=[[items[j] for j in order] for items in (ob,oh,oe)]
            randomized_correct=order.index(int(correct))
            question_rows.append((qid,category,text_bn,text_hi,text_en,json.dumps(opts[0],ensure_ascii=False),json.dumps(opts[1],ensure_ascii=False),json.dumps(opts[2],ensure_ascii=False),randomized_correct))
        # Bulk insert avoids thousands of individual database round trips on first startup.
        c.executemany('INSERT INTO quiz_question_fingerprints(fingerprint,question_id) VALUES(?,?) ON CONFLICT(fingerprint) DO NOTHING',fingerprint_rows)
        c.executemany('INSERT INTO quiz_questions(id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en,correct_index,active) VALUES(?,?,?,?,?,?,?,?,?,1) ON CONFLICT(id) DO NOTHING',question_rows)
        c.execute("INSERT INTO quiz_migrations(name,applied) VALUES('generated_bank_7200_v1',?)",(time.time(),))
    c.commit()

def _quiz_cycle(now=None):
    stamp=int(time.time() if now is None else now)
    cycle=stamp//600
    return cycle,(cycle+1)*600-stamp

def _quiz_round_question_ids(c,cycle,now=None):
    """Persist one global five-question set per 10-minute cycle; never reuse within 10 days.

    Serialize round creation across app workers so two simultaneous requests cannot
    reserve the same question for different cycles inside the 10-day cooldown.
    """
    if postgres_enabled():
        c.execute('SELECT pg_advisory_xact_lock(2026122501)')
    else:
        c.execute('BEGIN IMMEDIATE')
    existing=c.execute('SELECT question_ids FROM quiz_rounds WHERE cycle_id=?',(cycle,)).fetchone()
    if existing:
        try:
            result=[str(x) for x in json.loads(existing['question_ids'])]
        except Exception:
            result=[]
        c.commit()
        return result
    stamp=float(time.time() if now is None else now)
    cutoff=stamp-(10*24*60*60)
    eligible=c.execute("""SELECT q.id FROM quiz_questions q
        LEFT JOIN quiz_question_usage u ON u.question_id=q.id
        WHERE q.active=1 AND (u.question_id IS NULL OR u.last_used<=?)
        ORDER BY q.id""",(cutoff,)).fetchall()
    ids=[str(x['id']) for x in eligible]
    if len(ids)>=5:
        chosen=sorted(random.Random(cycle).sample(ids,5))
    else:
        chosen=[]
    payload=json.dumps(chosen,separators=(',',':'))
    c.execute('INSERT INTO quiz_rounds(cycle_id,question_ids,created) VALUES(?,?,?) ON CONFLICT(cycle_id) DO NOTHING',(cycle,payload,stamp))
    saved=c.execute('SELECT question_ids FROM quiz_rounds WHERE cycle_id=?',(cycle,)).fetchone()
    try:chosen=[str(x) for x in json.loads(saved['question_ids'])] if saved else []
    except Exception:chosen=[]
    if chosen:
        for qid in chosen:
            c.execute("""INSERT INTO quiz_question_usage(question_id,last_used,cycle_id) VALUES(?,?,?)
                ON CONFLICT(question_id) DO UPDATE SET last_used=excluded.last_used,cycle_id=excluded.cycle_id""",(qid,stamp,cycle))
    c.commit()
    return chosen

def _quiz_public_rankings(c):
    rows=c.execute("""SELECT u.id,u.name,u.created,COALESCE(s.points,0) AS points,
      EXISTS(SELECT 1 FROM user_statuses st WHERE st.user_id=u.id AND st.expires>?) AS has_status,
      EXISTS(SELECT 1 FROM admin_blue_ticks b WHERE b.user_id=u.id AND b.active) AS admin_verified
      FROM users u JOIN auth_accounts a ON a.user_id=u.id LEFT JOIN quiz_scores s ON s.user_id=u.id""",(time.time(),)).fetchall()
    rows=sorted(rows,key=lambda x:(-int(x['points'] or 0),float(x['created'] or 0),str(x['id'])))
    return rows
def _quiz_verified_map(c):
    rows=_quiz_public_rankings(c)
    # Admin/referral verification must not grant the separate Quiz green tick.
    return {str(row['id']):bool(int(row['points'] or 0)>=5 and rank<=10) for rank,row in enumerate(rows,1)}
@app.get('/api/quiz/{user_id}')
def get_quiz_questions(user_id:str,request:Request):
    require_user(request,user_id)
    lang=request.query_params.get('language','en');lang=lang if lang in ('bn','hi','en') else 'en'
    c=db();_ensure_quiz_schema(c);cycle,remaining=_quiz_cycle()
    chosen_ids=_quiz_round_question_ids(c,cycle)
    if not chosen_ids:
        available=c.execute("""SELECT COUNT(*) AS n FROM quiz_questions q
            LEFT JOIN quiz_question_usage u ON u.question_id=q.id
            WHERE q.active=1 AND (u.question_id IS NULL OR u.last_used<=?)""",(time.time()-10*24*60*60,)).fetchone()['n']
        score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
        c.close()
        return {'questions':[],'points':int(score['points'] or 0) if score else 0,'cycle_id':cycle,
            'seconds_remaining':remaining,'next_index':0,'bank_shortage':True,'available_question_count':int(available or 0)}
    marks=','.join(['?']*len(chosen_ids))
    rows=c.execute('SELECT id,category,text_bn,text_hi,text_en,options_bn,options_hi,options_en FROM quiz_questions WHERE active=1 AND id IN ('+marks+')',(tuple(chosen_ids))).fetchall()
    row_map={str(x['id']):x for x in rows}
    ordered=[row_map[qid] for qid in chosen_ids if qid in row_map]
    score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
    answers=c.execute('SELECT question_id,choice,correct FROM quiz_answers WHERE user_id=? AND cycle_id=?',(user_id,cycle)).fetchall()
    answer_map={x['question_id']:x for x in answers}
    langcol={'bn':('text_bn','options_bn'),'hi':('text_hi','options_hi'),'en':('text_en','options_en')}[lang]
    questions=[]
    for row in ordered:
        a=answer_map.get(row['id'])
        questions.append({'id':row['id'],'text':row[langcol[0]],'options':json.loads(row[langcol[1]]),
            'answered':bool(a),'was_correct':bool(a['correct']) if a else False,'correct_answer':None})
    next_index=next((i for i,q in enumerate(questions) if not q['answered']),len(questions))
    c.close()
    return {'questions':questions,'points':int(score['points'] or 0) if score else 0,'cycle_id':cycle,
        'seconds_remaining':remaining,'next_index':next_index,'bank_shortage':False}

@app.post('/api/quiz/{user_id}/answer')
async def submit_quiz_answer(user_id:str,request:Request):
    require_user(request,user_id)
    try:
        x=await request.json()
        qid=x.get('question_id','')
        raw_choice=x.get('choice',-1)
        raw_cycle=x.get('cycle_id',-1)
        lang=x.get('language','en')
    except Exception:
        raise HTTPException(400,'Invalid answer')
    if not isinstance(qid,str) or not qid or isinstance(raw_choice,bool) or not isinstance(raw_choice,int) or isinstance(raw_cycle,bool) or not isinstance(raw_cycle,int):
        raise HTTPException(400,'Invalid answer')
    choice=raw_choice
    cycle_id=raw_cycle
    if lang not in ('bn','hi','en'):lang='en'
    current,remaining=_quiz_cycle()
    if cycle_id!=current:raise HTTPException(409,'This quiz round has ended. New questions are ready.')
    c=db();_ensure_quiz_schema(c)
    allowed=set(_quiz_round_question_ids(c,current))
    if not allowed:c.close();raise HTTPException(409,'This round has no questions available yet.')
    if qid not in allowed:c.close();raise HTTPException(403,'Question is not in the current round.')
    row=c.execute('SELECT id,correct_index,text_bn,text_hi,text_en,options_bn,options_hi,options_en FROM quiz_questions WHERE id=? AND active=1',(qid,)).fetchone()
    if not row:c.close();raise HTTPException(404,'Question not found')
    options=json.loads(row[{'bn':'options_bn','hi':'options_hi','en':'options_en'}[lang]])
    if choice<0 or choice>=len(options):c.close();raise HTTPException(400,'Invalid option')
    existing=c.execute('SELECT correct FROM quiz_answers WHERE user_id=? AND cycle_id=? AND question_id=?',(user_id,current,qid)).fetchone()
    if existing:c.close();raise HTTPException(409,'You have already answered this question.')
    correct=choice==int(row['correct_index']);now=time.time()
    inserted=c.execute('INSERT INTO quiz_answers(user_id,cycle_id,question_id,choice,correct,created) VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,cycle_id,question_id) DO NOTHING',(user_id,current,qid,choice,int(correct),now))
    if inserted.rowcount != 1:
        c.close()
        raise HTTPException(409,'You have already answered this question.')
    c.execute('INSERT INTO quiz_scores(user_id,points,updated) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET points=quiz_scores.points+excluded.points,updated=excluded.updated',(user_id,5 if correct else 0,now))
    c.commit();score=c.execute('SELECT points FROM quiz_scores WHERE user_id=?',(user_id,)).fetchone()
    correct_answer=options[int(row['correct_index'])]
    c.close()
    return {'ok':True,'correct':correct,'correct_index':int(row['correct_index']),'correct_answer':correct_answer,'points':int(score['points'] or 0),'seconds_remaining':remaining}
@app.get('/api/quiz/{user_id}/leaderboard')
def get_quiz_leaderboard(user_id:str,request:Request):
    require_user(request,user_id)
    c=db();_ensure_quiz_schema(c);rows=_quiz_public_rankings(c);avatars=_user_avatar_map(c);photos=_profile_photo_versions(c)
    verified=_quiz_verified_map(c);ref_badges=_referral_public_badges(c);rank=next((i+1 for i,r in enumerate(rows) if str(r['id'])==user_id),None)
    def avatar_url(uid):
        version=photos.get(str(uid))
        if version is not None:return f"/api/public/profile/{uid}/avatar?v={int(version*1000000)}"
        folder,key=_profile_avatar_path(str(uid))
        for ext in ('jpg','png','webp'):
            p=folder/(key+'.'+ext)
            if p.is_file():return f"/api/public/profile/{uid}/avatar?v={p.stat().st_mtime_ns}"
        return ''
    board=[{'user_id':r['id'],'rank':i+1,'name':r['name'] or 'বন্ধু','points':int(r['points'] or 0),'has_status':bool(r['has_status']),'quiz_verified':verified.get(str(r['id']),False),'referral_verified':ref_badges.get(str(r['id']),{}).get('referral_verified',False),'membership_tier':ref_badges.get(str(r['id']),{}).get('membership_tier','Starter Member'),'avatar':avatars.get(str(r['id'])) or _default_user_avatar(r['id']),'avatar_url':avatar_url(r['id'])} for i,r in enumerate(rows[:200])]
    own=next((r for r in rows if str(r['id'])==user_id),None)
    me={'rank':rank,'points':int(own['points'] or 0) if own else 0,'quiz_verified':verified.get(user_id,False),'referral_verified':ref_badges.get(user_id,{}).get('referral_verified',False)}
    c.close();return {'ok':True,'me':me,'leaderboard':board}

_seen_route_keys = set()
_unique_routes = []
for _route in app.router.routes:
    _path = getattr(_route, 'path', None)
    _methods = getattr(_route, 'methods', None)
    if _path is not None and _methods:
        _key = (_path, tuple(sorted(_methods)))
        if _key in _seen_route_keys:
            continue
        _seen_route_keys.add(_key)
    _unique_routes.append(_route)
app.router.routes = _unique_routes


@app.get('/health')
def health():
    return {'ok': True}

# Games Zone backend syntax validation checkpoint.
