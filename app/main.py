import os, re, json, random, sqlite3, time, unicodedata, hashlib, hmac, secrets, tempfile, asyncio, shutil, gzip, base64, difflib
from functools import lru_cache
from pathlib import Path
from typing import Optional
import httpx
from fastapi import FastAPI, HTTPException, Header, Request, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

BASE=Path(__file__).resolve().parent
load_dotenv(BASE.parent/'.env')
DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'; DB.parent.mkdir(parents=True,exist_ok=True)
SEED_DB=Path('/srv/seed/maya.db')
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
V18=json.loads((BASE/'v18_data.json').read_text(encoding='utf-8'))
CHARS=PROFILES.get('characters',[])
ALL_CHARS=CHARS

app=FastAPI(title='মায়াবন্ধন', version='1.0.0')
app.mount('/static',StaticFiles(directory=str(BASE/'static')),name='static')

@app.on_event('startup')
def configure_data_dir():
    global DB
    DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'
    DB.parent.mkdir(parents=True,exist_ok=True)
    init_db()
    # Preserve every user's chat history and live messages across restarts.
    # Only disposable answer-learning caches are rebuilt at startup.
    con=sqlite3.connect(DB)
    for table in ('unknown','answer_cache','qa','romantic_qa',
                  'multilingual_qa','multilingual_qa_rotation','learned_match',
                  'qa_features','qa_feature_df','admin_drafts'):
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
            con.execute(f'DELETE FROM "{table}"')
    con.commit()
    con.close()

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
    DB.parent.mkdir(parents=True,exist_ok=True)
    if not DB.exists() and SEED_DB.exists() and DB.resolve()!=SEED_DB.resolve():
        shutil.copy2(SEED_DB,DB)
    con=sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_key ON qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, mode TEXT, character_id INTEGER, adult INTEGER DEFAULT 0, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_accounts (user_id TEXT PRIMARY KEY, email TEXT UNIQUE, phone TEXT UNIQUE, password_hash TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_remember_tokens (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_recovery_devices (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_password_resets (user_id TEXT PRIMARY KEY, phone TEXT NOT NULL, otp_hash TEXT NOT NULL, expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, verified_until REAL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS auth_attempts (identity TEXT NOT NULL, attempted REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS live_presence (user_id TEXT PRIMARY KEY, last_seen REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS live_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id TEXT NOT NULL, receiver_id TEXT NOT NULL, content TEXT NOT NULL, created REAL NOT NULL, read_at REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS user_statuses (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, content TEXT NOT NULL, icon TEXT NOT NULL DEFAULT \'💗\', theme INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, expires REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS story_interactions (id INTEGER PRIMARY KEY AUTOINCREMENT, status_id INTEGER NOT NULL, actor_id TEXT NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL DEFAULT "", created REAL NOT NULL)')
    con.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_story_likes_unique ON story_interactions(status_id,actor_id) WHERE kind="like"')
    con.execute('CREATE INDEX IF NOT EXISTS idx_story_interactions_status ON story_interactions(status_id,created,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_user_statuses_active ON user_statuses(user_id,expires,id)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_live_messages_pair ON live_messages(sender_id,receiver_id,id)')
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
    # Permanently clear only the removed sample-character knowledge and saved Q&A.
    for table in ('qa','romantic_qa','multilingual_qa','multilingual_qa_rotation',
                  'answer_cache','learned_match','qa_features','qa_feature_df','admin_drafts'):
        con.execute(f'DELETE FROM "{table}"')
    # Legacy imported Q&A/profile caches are cleared when present; translation caches stay intact.
    for table in ('legacy_profile_translations','legacy_ai_cache',
                  'legacy_smart_q','legacy_smart_t','legacy_smart_df'):
        if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
            con.execute(f'DELETE FROM "{table}"')
    con.commit()
    con.close()
init_db()



def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c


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

@app.post('/api/auth/register')
def auth_register(x:AuthRegister,response:Response):
    kind,ident=_auth_identifier(x.identifier)
    name=' '.join(x.name.split()).strip()
    if not name: raise HTTPException(400,'নাম লিখুন')
    uid='maya_'+secrets.token_urlsafe(18)
    c=db()
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>?',(ident,time.time()-900)).fetchone()[0]
    if recent>=8: c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',(ident,time.time()))
    try:
        c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)",(uid,name,time.time()))
        c.execute('INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,?,?,?)',(uid,ident if kind=='email' else None,ident if kind=='phone' else None,_auth_password_hash(x.password),time.time()))
        _ensure_official_welcome(c,uid,name,x.language)
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback(); c.close(); raise HTTPException(409,'এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে। লগইন করুন')
    c.close(); _auth_issue(response,uid)
    remember_token=_auth_remember_issue(uid)
    recovery_device_token=_auth_recovery_device_issue(uid)
    return {'ok':True,'user_id':uid,'name':name,'remember_token':remember_token,'recovery_device_token':recovery_device_token}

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
    device_uid=_auth_recovery_device_uid(request)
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
    # Compatibility helper; avoid rebuilding a huge key list on every chat turn.
    global _QA_KEYS_CACHE
    try:
        return _QA_KEYS_CACHE
    except NameError:
        con=db()
        _QA_KEYS_CACHE=tuple(r[0] for r in con.execute('SELECT DISTINCT key FROM qa').fetchall())
        con.close()
        return _QA_KEYS_CACHE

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

def qa_answer(text):
    """Fast offline lookup: exact/learned keys first, then indexed semantic candidates."""
    key=norm(text)
    if not key: return None
    import difflib
    con=db()
    learned=con.execute('SELECT qa_key FROM learned_match WHERE question=?',(key,)).fetchone()
    if learned:
        row=con.execute('SELECT answer FROM qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(learned['qa_key'],)).fetchone()
        if row:
            con.close(); return row['answer']
    row=con.execute('SELECT answer FROM qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(key,)).fetchone()
    if row:
        con.close(); return row['answer']
    # Do not scan every saved question with SequenceMatcher on every unknown turn.
    # The feature index narrows the search to at most 60 candidates.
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
                        con.commit(); con.close(); return row['answer']
    con.close()
    return None

def multilingual_qa_answer(text, language):
    """Indexed exact lookup and answer rotation; no full-table fuzzy scan."""
    key=norm(text)
    if not key or language not in ('bn','hi','en'): return None
    con=db()
    rows=con.execute('SELECT rowid,answer FROM multilingual_qa WHERE language=? AND key=? GROUP BY answer ORDER BY rowid',(language,key)).fetchall()
    if not rows:
        con.close()
        return None
    state=con.execute('SELECT last_rowid FROM multilingual_qa_rotation WHERE language=? AND key=?',(language,key)).fetchone()
    last=state['last_rowid'] if state else 0
    chosen=next((row for row in rows if row['rowid']>last),rows[0])
    con.execute('INSERT INTO multilingual_qa_rotation(language,key,last_rowid) VALUES(?,?,?) ON CONFLICT(language,key) DO UPDATE SET last_rowid=excluded.last_rowid',(language,key,chosen['rowid']))
    con.commit(); con.close()
    return chosen['answer']

def romantic_answer(text):
    key=norm(text)
    if not key: return None
    con=db()
    row=con.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY RANDOM() LIMIT 1',(key,)).fetchone()
    con.close()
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

def profile_context(cid):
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
    # 16 x 16 x 16 = 4,096 distinct, fluent combinations for every category,
    # language and character voice. Each category has its own story material.
    expanded = [
      f"{voice} {opener} {story} {followup}"
      for opener in openers[language]
      for story in stories
      for followup in followups[language]
    ]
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



def _natural_conversation_reply(cid, text, language, history):
    """Varied multilingual everyday conversation for fictional AI companions."""
    if not isinstance(cid,int) or not 20 <= cid < 220: return None
    p=profile_context(cid) or {}; d=p.get('identity',{}); q=norm(text)
    def choose(bn,hi,en): return random.choice({'bn':bn,'hi':hi,'en':en}.get(language,bn))
    if re.fullmatch(r'(?:ও আচ্ছা|আচ্ছা|হুম|হ্যাঁ|তাই নাকি|সত্যি|বাহ|ঠিক আছে|বুঝলাম|accha|acha|hmm+|ha+|thik ache|tai naki|oh really|oh okay|okay|ok|yes|right|got it)[.! ]*',q,re.I):
        return choose(['হ্যাঁ 😊 তা বলো, তোমার কী মনে হয়?','হুম, ঠিক তাই। তোমার সঙ্গে এমন হয়েছে কখনো?','আচ্ছা, এবার তোমার কথা বলো না!'],['हाँ 😊 बताओ, तुम्हें क्या लगता है?','हम्म, बिल्कुल। तुम्हारे साथ ऐसा कभी हुआ है?','अच्छा, अब तुम अपने बारे में बताओ।'],['Yeah 😊 What do you think?','Exactly. Has that happened to you?','Now tell me about yourself.'])
    if re.search(r'(কি করছ|কী করছ|কি করছো|কী করছো|এখন কি কর|what are you doing|what r u doing|wyd|ki korcho|ki korchis|ekhon ki korcho|क्या कर रहे|क्या कर रही|अभी क्या कर)',q,re.I):
        return choose(['এই তো, একটু বসে আছি 😊','একটু গান শুনছিলাম, এখন তোমার সঙ্গে গল্প করছি। 🎶','ফোনটা দেখছিলাম, তোমার মেসেজ পেলাম।','একটু বিশ্রাম নিচ্ছি। তুমি কী করছ?','পড়তে বসেছিলাম, একটু বিরতি নিলাম।','জানালার পাশে বসে আছি।','মায়ের সঙ্গে গল্প করছিলাম।'],['बस थोड़ी देर बैठी हूँ 😊','गाना सुन रही थी, अब तुमसे बातें कर रही हूँ। 🎶','फोन देख रही थी, तुम्हारा मैसेज आ गया।','थोड़ा आराम कर रही हूँ। तुम क्या कर रहे हो?','पढ़ने बैठी थी, अभी थोड़ा ब्रेक लिया है।'],['Just sitting for a bit 😊','I was listening to music; now I’m chatting with you. 🎶','I was checking my phone and saw your message.','Taking a little rest. What are you up to?','I was studying and just took a break.'])
    if re.search(r'(কোন ক্লাসে|কোন শ্রেণিতে|কিসে পড়|কিসে পড়|ক্লাসে পড়|ক্লাসে পড়|পড়াশোনা কর|পড়াশোনা কর|which class|what grade|school grade|कौन सी कक्षा|किस क्लास|किस कक्षा)',q,re.I):
        grade=max(8,min(12,int(p.get('age') or 18)-5))
        return choose([f'আমি ক্লাস {grade}-এ পড়ি 😊 তুমি কোন ক্লাসে পড়ো?','এখন স্কুলেই পড়ছি। তোমার প্রিয় বিষয় কোনটা?'],[f'मैं कक्षा {grade} में पढ़ती हूँ 😊 तुम किस क्लास में हो?','अभी स्कूल में पढ़ रही हूँ। तुम्हारा पसंदीदा विषय कौन सा है?'],[f'I’m in class {grade} 😊 Which class are you in?','I’m studying at the moment. What’s your favourite subject?'])
    if re.search(r'(বাড়ি|বাড়ি|বাসা|ঠিকানা|কোথায় থাক|কোথায় থাক|কীভাবে যাব|কিভাবে যাব|কোন রাস্তা|tomader bari|tomar bari|bari jete gele|kibhabe jabo|kivabe jabo|where do you live|your address|how to reach|which road|घर कहाँ|घर कैसे पहुंच)',q,re.I):
        home=d.get('home') or d.get('loc') or p.get('city',''); town=d.get('town') or p.get('city','')
        return choose([f'আমি {home} এলাকায় থাকি 😊 কোথা থেকে আসবে বললে রাস্তা বুঝিয়ে বলতে পারব।',f'আমাদের বাড়ি {town} দিকেই। তুমি কোন জায়গা থেকে আসবে?','আগে তোমার শুরুর জায়গাটা বলো, তাহলে সহজ রাস্তা বুঝিয়ে বলি।'],[f'मैं {home} इलाके में रहती हूँ 😊 कहाँ से आओगे बताओ, रास्ता समझा दूँगी।',f'हमारा घर {town} की तरफ है। तुम कहाँ से आओगे?','पहले बताओ कहाँ से चलोगे, फिर आसान रास्ता बता दूँगी।'],[f'I live around {home}. 😊 Tell me where you’re starting from and I can explain the route.',f'Our home is around {town}. Where would you be coming from?','Tell me your starting point first, and I’ll suggest the easiest way.'])
    topics=[
      (r'(খেয়েছ|খেয়েছ|খাবার|খেতে|লাঞ্চ|ডিনার|food|খিদে|খाना|खाया)', ['খাবারের কথা উঠতেই খিদে পেয়ে গেল! তোমার প্রিয় খাবার কী?','বাড়ির রান্নার স্বাদই আলাদা, তাই না?'], ['खाने की बात से भूख लग गई! तुम्हारा पसंदीदा खाना क्या है?','घर के खाने का स्वाद ही अलग होता है।'], ['Now I’m hungry just talking about food! What’s your favourite dish?','Homemade food has its own charm.']),
      (r'(গান|মিউজিক|music|song|গाना|संगीत)', ['শান্ত আর মিষ্টি গান শুনতে ভালো লাগে। তুমি কোন গানটা বারবার শোনো? 🎶','আজ একটা ভালো গান সাজেস্ট করো না!'], ['मुझे सुकून वाले गाने पसंद हैं। तुम कौन सा गाना बार-बार सुनते हो? 🎶','आज कोई अच्छा गाना सुझाओ ना!'], ['I like soft, relaxing music. Which song do you keep replaying? 🎶','Suggest a good song for me today!']),
      (r'(সিনেমা|মুভি|ফিল্ম|movie|film|series|फिल्म|मूवी)', ['রোমান্টিক আর কমেডি—দুটোই দেখতে ভালো লাগে। তুমি শেষ কোন সিনেমাটা দেখেছ?','একটা ভালো সিনেমা হলে সময় কীভাবে কেটে যায় বোঝাই যায় না!'], ['मुझे रोमांटिक और कॉमेडी दोनों पसंद हैं। तुमने आखिरी फिल्म कौन सी देखी?','अच्छी फिल्म हो तो समय का पता ही नहीं चलता!'], ['I enjoy both romance and comedy. What was the last movie you watched?','A good film makes time fly!']),
      (r'(ঘুরতে|বেড়াতে|বেড়াতে|ভ্রমণ|পাহাড়|পাহাড়|সমুদ্র|travel|trip|holiday|mountain|beach|घूमने|यात्रा)', ['আমার পাহাড় আর সবুজ জায়গা দেখতে ইচ্ছে করে। তুমি পাহাড় পছন্দ করো, নাকি সমুদ্র?','একদিন সুন্দর কোথাও ঘুরতে গেলে মন্দ হয় না!'], ['मेरा मन पहाड़ों और हरियाली वाली जगहों पर जाने का करता है। तुम्हें पहाड़ पसंद हैं या समुद्र?','कभी किसी खूबसूरत जगह घूमने चलें तो अच्छा हो!'], ['I’d love to visit the hills and somewhere green. Do you prefer mountains or the sea?','A trip somewhere beautiful sounds lovely.']),
      (r'(রাগ|অভিমান|মন খারাপ|কষ্ট|sad|upset|angry|lonely|hurt|उदास|अकेला)', ['কী হয়েছে বলবে? চাইলে ধীরে ধীরে বলো, আমি শুনছি। 💗','মন খারাপ হলে যতটুকু ইচ্ছে বলো।'], ['क्या हुआ, बताओगे? चाहो तो धीरे-धीरे कहो, मैं सुन रही हूँ। 💗','जितना चाहो उतना बताओ।'], ['Want to tell me what happened? Take your time; I’m listening. 💗','Share only what feels comfortable.'])]
    for pattern,bn,hi,en in topics:
        if re.search(pattern,q,re.I): return choose(bn,hi,en)
    if len(q.split())<=3:
        return choose(['হুম 😊 তারপর বলো, তোমার কী খবর?','আচ্ছা, বুঝলাম। আর কী চলছে তোমার?','তা তোমার আজকের দিনটা কেমন গেল?'],['हम्म 😊 फिर बताओ, तुम्हारा क्या हाल है?','अच्छा, और क्या चल रहा है?','आज तुम्हारा दिन कैसा रहा?'],['Hmm 😊 What’s new with you?','I see. What else is going on?','How has your day been?'])
    return None

PROFILE_GLOBAL=PROFILES.get('replies_global',{})
PROFILE_TOPICS_GLOBAL=PROFILES.get('topics_global',{})
PROFILE_REPLIES=PROFILES.get('replies',{})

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
    if not p or cid<0 or cid>=220: return None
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
    return ' '.join(parts) if parts else None


_LEGACY_TRANSLATION_CACHE={"count":-1,"index":{}}

def _legacy_translation_index():
    c=db()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_translations'").fetchone()
    if not exists:
        c.close(); return {}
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
    c.close()
    return _LEGACY_TRANSLATION_CACHE["index"]

def _legacy_question(text):
    hit=_legacy_translation_index().get(norm(text))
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
        return has_bn and not has_hi and not has_foreign_latin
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

    # Keep cross-category routing fast: explicit category intent rules above
    # handle clear topic changes. Do not build nine additional 41k-entry indexes
    # on every unmatched turn; the selected category's full Q&A index is still
    # checked by ai_category_qa_answer immediately after this function returns.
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
    if x.language not in ('bn','hi','en'):
        raise HTTPException(400,'Only Bengali, Hindi, and English are currently supported')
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 120',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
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
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer={'bn':'বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊','hi':'समझ गई। तो हम सिर्फ़ दोस्त की तरह सुरक्षित और सम्मानजनक बातें करेंगे 😊','en':'Understood. We’ll keep our conversation safe and respectful, just like friends 😊'}[x.language]
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer={'bn':'আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?','hi':'हम दोस्त की तरह ही बात करेंगे 😊 किसी और विषय पर बातें करें?','en':'We’ll keep things friendly 😊 Shall we chat about something else?'}[x.language]
        provider='Safety'
    else:
        uname=(u['name'] or {'bn':'বন্ধু','hi':'दोस्त','en':'friend'}[x.language]).strip(); answer=None; provider=None
        local=None
        category_suggestion=None
        if 20 <= cid < 220:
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
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local={'bn':f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊','hi':f'ठीक है {uname}, तुम्हारा नाम याद रख लिया 😊','en':f'Okay {uname}, I’ll remember your name 😊'}[x.language]
        elif not local and not answer and re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local={'bn':f'তোমার নাম {uname} 😊 মনে রেখেছি।','hi':f'तुम्हारा नाम {uname} है 😊 मुझे याद है।','en':f'Your name is {uname} 😊 I remember.'}[x.language]
        elif not local and not answer:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            legacy_question=_legacy_question(text) if x.language in ('hi','en') else None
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
                    english_qa_hit=multilingual_qa_answer(text,x.language)
                    local=english_qa_hit or profile_local or qa_answer(match_text)
                else:
                    saved_local=multilingual_qa_answer(text,x.language)
                    if not saved_local and norm(match_text)!=key: saved_local=multilingual_qa_answer(match_text,x.language)
                    local=saved_local or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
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
    # Every character reply has a consistent minimum five-second response time.
    # This applies to saved answers, profile answers, fallbacks, and future reply sources.
    remaining=5.0-(time.perf_counter()-chat_started)
    if remaining>0:
        await asyncio.sleep(remaining)
    print(f'[CHAT_LATENCY] provider={provider} ms={(time.perf_counter()-chat_started)*1000:.1f}')
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index,'category_suggestion':category_suggestion}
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

class ProfileAvatarUpload(BaseModel):
    data_url:str=Field(min_length=100,max_length=3500000)

def _profile_avatar_path(user_id):
    key=hashlib.sha256(user_id.encode('utf-8')).hexdigest()
    folder=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'profile_photos'
    folder.mkdir(parents=True,exist_ok=True)
    return folder,key


class LiveMessageCreate(BaseModel):
    receiver_id:str=Field(min_length=8,max_length=100)
    content:str=Field(min_length=1,max_length=2000)

class UserStatusCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)
    icon:str=Field(default='💗',min_length=1,max_length=16)
    theme:int=Field(default=0,ge=0,le=4)

class StoryCommentCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)

@app.get('/api/live/users')
def live_users(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    c=db()
    me_row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    requested_language=request.query_params.get('language','en')
    _ensure_official_welcome(c,me,me_row['name'] if me_row else 'বন্ধু',requested_language)

    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,now))
    rows=c.execute("""SELECT u.id,u.name,p.last_seen,
      EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
      (SELECT count(*) FROM live_messages m WHERE m.sender_id=u.id AND m.receiver_id=? AND m.read_at IS NULL) AS unread_count
      FROM users u JOIN auth_accounts a ON a.user_id=u.id
      LEFT JOIN live_presence p ON p.user_id=u.id
      WHERE u.id<>? ORDER BY CASE WHEN p.last_seen>? THEN 0 ELSE 1 END, u.name COLLATE NOCASE""",(now,me,me,now-90)).fetchall()
    official_unread=c.execute('SELECT count(*) FROM live_messages WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    c.commit();c.close()
    official={'id':OFFICIAL_LIVE_ID,'name':'Love Is Everything','online':True,'has_status':False,'unread_count':int(official_unread or 0),'is_official':True}
    return {'users':[official]+[{'id':r['id'],'name':r['name'] or 'বন্ধু','online':bool(r['last_seen'] and r['last_seen']>now-90),'has_status':bool(r['has_status']),'unread_count':int(r['unread_count'] or 0),'is_official':False} for r in rows]}

@app.get('/api/live/unread')
def live_unread_count(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    count=c.execute('SELECT count(*) FROM live_messages WHERE receiver_id=? AND read_at IS NULL',(me,)).fetchone()[0]
    c.close()
    return {'unread_count':int(count or 0)}

@app.get('/api/live/messages/{other_user_id}')
def live_messages(other_user_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if other_user_id==me: raise HTTPException(400,'নিজের সঙ্গে চ্যাট করা যাবে না')
    c=db()
    if other_user_id==OFFICIAL_LIVE_ID:
        other={'id':OFFICIAL_LIVE_ID,'name':'Love Is Everything'}
    else:
        other=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(other_user_id,)).fetchone()
        if not other: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    rows=c.execute("""SELECT id,sender_id,receiver_id,content,created FROM live_messages
      WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND id>?
      ORDER BY id ASC LIMIT 200""",(me,other_user_id,other_user_id,me,max(0,after))).fetchall()
    c.execute('UPDATE live_messages SET read_at=? WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(time.time(),other_user_id,me))
    c.commit();c.close()
    return {'user':{'id':other['id'],'name':other['name'] or 'বন্ধু'},'messages':[dict(r) for r in rows]}

@app.post('/api/live/messages')
def send_live_message(x:LiveMessageCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=x.content.strip()
    if not content: raise HTTPException(400,'মেসেজ লিখুন')
    if x.receiver_id==me: raise HTTPException(400,'নিজেকে মেসেজ পাঠানো যাবে না')
    c=db()
    if x.receiver_id!=OFFICIAL_LIVE_ID:
        target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
        if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,x.receiver_id,content,time.time()))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'message':dict(row)}


@app.get('/api/live/status/{user_id}')
def get_live_status(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    target=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
    if not target:
        c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    rows=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC LIMIT 20',(user_id,now)).fetchall()
    c.close()
    return {'user':{'id':target['id'],'name':target['name'] or 'বন্ধু'},'statuses':[dict(r) for r in rows]}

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
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(me,content,x.icon,x.theme,now,now+600))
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
    result={'liked':liked,'like_count':sum(1 for r in rows if r['kind']=='like'),'comments':[{'id':r['id'],'user_id':r['actor_id'],'name':r['name'] or 'বন্ধু','content':r['content'],'created':r['created']} for r in rows if r['kind']=='comment']}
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
    c.commit();c.close()
    return {'ok':True,'comment':{'id':row['id'],'user_id':me,'name':(actor['name'] if actor else '') or 'বন্ধু','content':content,'created':row['created']}}

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT u.name,a.phone,a.email FROM users u LEFT JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    folder,key=_profile_avatar_path(user_id)
    avatar=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
    return {'name':row['name'] or 'বন্ধু','phone':row['phone'] or '', 'email':row['email'] or '', 'avatar_url':f'/api/profile/{user_id}/avatar?v={avatar.stat().st_mtime_ns}' if avatar else ''}

@app.get('/api/profile/{user_id}/avatar')
def get_profile_avatar(user_id:str,request:Request):
    require_user(request,user_id)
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
    folder,key=_profile_avatar_path(user_id)
    for old_ext in ('jpg','png','webp'):
        old=folder/(key+'.'+old_ext)
        if old.exists(): old.unlink()
    target=folder/(key+'.'+ext)
    target.write_bytes(raw)
    return {'ok':True,'avatar_url':f'/api/profile/{user_id}/avatar?v={target.stat().st_mtime_ns}'}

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
    api_key=os.getenv('RESEND_API_KEY','').strip()
    sender=os.getenv('RESEND_FROM','onboarding@resend.dev').strip()
    if not api_key:
        raise HTTPException(503,'Render-এ RESEND_API_KEY সেট করতে হবে')
    try:
        import httpx
        response=httpx.post(
            'https://api.resend.com/emails',
            headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},
            json={
                'from':sender,
                'to':[email],
                'subject':'MAYABANDHAN Admin verification code',
                'text':'Your MAYABANDHAN admin verification code is: '+code+'\\nThis code expires in 10 minutes. If you did not request it, ignore this email.'
            },
            timeout=20
        )
        if response.status_code not in (200,201):
            print('ADMIN RESEND SEND FAILED:',response.status_code,response.text[:300],flush=True)
            raise HTTPException(502,'Resend দিয়ে OTP পাঠানো যায়নি। Sender/ডোমেইন যাচাই করুন')
    except HTTPException:
        raise
    except Exception as e:
        print('ADMIN RESEND SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)
        raise HTTPException(502,'Resend API দিয়ে OTP পাঠানো যায়নি। API Key/Network পরীক্ষা করুন')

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
    email:str=Field(min_length=3,max_length=254)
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
    auth=db()
    auth.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time()))
    auth.commit(); auth.close()
    c.execute('DELETE FROM admin_email_otp WHERE id=1'); c.commit(); c.close()
    return {'ok':True,'message':'নতুন পাসওয়ার্ড তৈরি হয়েছে। এখন লগইন করুন'}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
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
    raise HTTPException(410,'নিরাপত্তার জন্য পুরোনো setup-token পদ্ধতি বন্ধ। ইমেইল OTP ব্যবহার করুন')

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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
    c.execute('DELETE FROM auth_remember_tokens WHERE user_id=?',(user_id,))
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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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

@app.post('/api/chat')
async def chat(x:Chat,request:Request):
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 20',(x.user_id,cid)).fetchall()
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
            answer=category_unknown_reply(text, 'en' if english_question else x.language, hist)
            provider='Romantic fallback'
        if not answer:
            answer=category_unknown_reply(text, 'en' if english_question else x.language, hist)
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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
)
    if ack:
        return pick(
          ['হ্যাঁ 😊 তা বলো, তোমার কী মনে হয়?','হুম, ঠিক তাই। আচ্ছা, তোমার সঙ্গে এমন হয়েছে কখনো?','আচ্ছা, এবার তোমার কথা বলো না!','হ্যাঁ রে 😊 তারপর কী বলবে?','এই তো! তোমার দিনটা কেমন কাটছে এখন?'],
          ['हाँ 😊 बताओ, तुम्हें क्या लगता है?','हम्म, बिल्कुल। तुम्हारे साथ कभी ऐसा हुआ है?','अच्छा, अब तुम अपने बारे में बताओ।','हाँ 😊 फिर तुम क्या कहोगे?','वैसे आज तुम्हारा दिन कैसा जा रहा है?'],
          ['Yeah 😊 What do you think?','Exactly. Has something like that ever happened to you?','Now tell me about yourself.','Right 😊 What would you say?','By the way, how is your day going?'])
    # Everyday "what are you doing?" variations.
    if has(r'(কি করছ|কী করছ|কি করছো|কী করছো|এখন কি কর|এখন কী কর|করছিস|করছো এখন|what are you doing|what r u doing|wyd|whatcha doing|k(i|ee) korch(o|o)|ki krcho|ki korchis|ki korchis|kya kar rahe|क्या कर रहे|क्या कर रही|अभी क्या कर|क्या कर रही हो)') or compact in {'wyd','whatareyoudoing','kikorcho','kikorchis','ekhonki korcho'.replace(' ','')}:
        return pick(
          ['এই তো, একটু বসে আছি 😊','একটু গান শুনছিলাম, এখন তোমার সঙ্গে গল্প করছি। 🎶','ফোনটা দেখছিলাম, তোমার মেসেজ পেলাম।','একটু বিশ্রাম নিচ্ছি। তুমি কী করছ?','পড়ার টেবিলে বসেছিলাম, একটু বিরতি নিলাম।','জানালার পাশে বসে আছি, বাইরে বেশ সুন্দর হাওয়া।','মায়ের সঙ্গে একটু গল্প করছিলাম।','কিছু একটা ভাবছিলাম, তুমি মেসেজ করতেই মনটা অন্যদিকে গেল।','এই তো, নিজের মতো সময় কাটাচ্ছি। তোমার খবর কী?'],
          ['बस थोड़ी देर बैठी हूँ 😊','गाना सुन रही थी, अब तुमसे बातें कर रही हूँ। 🎶','फोन देख रही थी, तुम्हारा मैसेज आ गया।','थोड़ा आराम कर रही हूँ। तुम क्या कर रहे हो?','पढ़ने बैठी थी, अभी थोड़ा ब्रेक लिया है।','खिड़की के पास बैठी हूँ, बाहर अच्छी हवा चल रही है।','माँ से थोड़ी बातें कर रही थी।','कुछ सोच रही थी, तुम्हारा मैसेज आया तो ध्यान इधर आ गया।','बस अपने लिए थोड़ा समय निकाल रही हूँ। तुम्हारा बताओ?'],
          ['Just sitting for a bit 😊','I was listening to music; now I’m chatting with you. 🎶','I was checking my phone and saw your message.','Taking a little rest. What are you up to?','I was studying and just took a break.','Sitting by the window—the breeze feels nice.','I was chatting with my mom for a while.','I was thinking about something, then your message popped up.','Just having a little time to myself. How about you?'])
    # Study/class questions; class is a fictional detail derived consistently from age.
    if has(r'(কোন ক্লাসে|কোন শ্রেণিতে|কিসে পড়|কিসে পড়|ক্লাসে পড়|ক্লাসে পড়|পড়াশোনা কর|পড়াশোনা কর|which class|what grade|what year.*study|are you studying|school grade|कौन सी कक्षा|किस क्लास|किस कक्षा|कौनसे क्लास|किसमें पढ़ती|किसमें पढ़ते)'):
        age=int(p.get('age') or 18)
        grade=max(8,min(12,age-5))
        if has(r'(কলেজ|college|university|বিশ্ববিদ্যালয়|विश्वविद्यालय)'):
            return pick(
              ['আমি এখন '+str(p.get('college') or 'কলেজ')+'-এ পড়ি। তুমি কোন বিষয়ে পড়ছ?','কলেজে পড়ছি 😊 তোমার পড়াশোনা কেমন চলছে?'],
              ['मैं अभी '+str(p.get('college') or 'कॉलेज')+' में पढ़ती हूँ। तुम किस विषय में पढ़ते हो?','कॉलेज में पढ़ रही हूँ 😊 तुम्हारी पढ़ाई कैसी चल रही है?'],
              ['I study at '+str(p.get('college') or 'college')+'. What are you studying?','I’m in college 😊 How are your studies going?'])
        return pick(
          [f'আমি ক্লাস {grade}-এ পড়ি 😊 তুমি কোন ক্লাসে পড়ো?','এখন স্কুলেই পড়ছি। তুমি কোন ক্লাসে?','আমি এখন পড়াশোনা করছি। তোমার প্রিয় বিষয় কোনটা?'],
          [f'मैं कक्षा {grade} में पढ़ती हूँ 😊 तुम किस क्लास में हो?','अभी स्कूल में पढ़ रही हूँ। तुम कौन सी कक्षा में हो?','मैं अभी पढ़ाई कर रही हूँ। तुम्हारा पसंदीदा विषय कौन सा है?'],
          [f'I’m in class {grade} 😊 Which class are you in?','I’m still at school. What grade are you in?','I’m studying at the moment. What’s your favourite subject?'])
    # School, subjects, tuition, exams and friends.
    if has(r'(স্কুল|স্কুলে|স্কুলের|স্কুল লাইফ|স্কুল জীবন|পরীক্ষা|এক্সাম|টিউশন|হোমওয়ার্ক|হোমওয়ার্ক|বন্ধুদের|শিক্ষক|স্যার|ম্যাডাম|school|exam|tuition|homework|teacher|classmate|school life|पढ़ाई|स्कूल|परीक्षा|ट्यूशन|होमवर्क|टीचर|दोस्तों)'):
        return pick(
          ['স্কুলের দিনগুলোতে কত গল্প জমে থাকে, তাই না! তোমার সবচেয়ে প্রিয় বিষয় কোনটা?','পরীক্ষার আগে একটু টেনশন হয়, তবে পড়া ভাগ করে নিলে সহজ লাগে। তোমার পরীক্ষা কবে?','আমার স্কুলের বন্ধুদের সঙ্গে টিফিনের সময়টা সবচেয়ে মজার লাগত। তোমার স্কুলে কী মজা হয়?','কোনো বিষয় কঠিন লাগলে নিয়ম করে একটু একটু পড়াই ভালো। তুমি কোন বিষয় পছন্দ করো?'],
          ['स्कूल के दिनों में कितनी यादें बनती हैं, है ना! तुम्हारा पसंदीदा विषय कौन सा है?','परीक्षा से पहले थोड़ी घबराहट होती है, लेकिन थोड़ा-थोड़ा पढ़ना अच्छा रहता है। तुम्हारी परीक्षा कब है?','स्कूल में दोस्तों के साथ लंच ब्रेक सबसे मजेदार लगता था। तुम्हारे स्कूल में क्या मजा आता है?','कौन सा विषय तुम्हें सबसे अच्छा लगता है?'],
          ['School days create so many memories, don’t they? What’s your favourite subject?','Exams can be stressful, but studying in small chunks helps. When is your next exam?','Break time with school friends used to be the best part. What do you enjoy at school?','Which subject do you enjoy the most?'])
    # Home, neighbourhood, directions and travel-to-home questions.
    if has(r'(বাড়ি|বাড়ি|বাসা|ঠিকানা|কোথায় থাক|কোথায় থাক|কীভাবে যাব|কিভাবে যাব|কোন রাস্তা|কোন পথে|বাসস্ট্যান্ড|স্টেশন থেকে|তোমাদের বাড়ি|তোমাদের বাড়ি|তোমার বাড়ি|তোমার বাড়ি|tomader bari|tomar bari|bari jete gele|kibhabe jabo|kivabe jabo|kon rasta|bus stand|where do you live|your address|how do i get|how to reach|which road|bus stop|railway station|घर कहाँ|कहाँ रहती|कहाँ रहते|घर कैसे पहुंच|कौन सा रास्ता|बस स्टैंड)'):
        home=d.get('home') or d.get('loc') or p.get('city','')
        return pick(
          [f'আমি {home} এলাকায় থাকি। 😊 ঠিক কোথা থেকে আসবে বললে রাস্তা বুঝিয়ে বলতে পারব।','আমাদের বাড়ি {0} দিকেই। কাছাকাছি একটা বাজার আর বাসস্ট্যান্ড আছে। তুমি কোন জায়গা থেকে আসবে?'.format(d.get('town') or p.get('city','')),'আগে তোমার শুরুর জায়গাটা বলো, তাহলে কোন রাস্তা দিয়ে আসা সুবিধা হবে সেটা বলি।'],
          [f'मैं {home} इलाके में रहती हूँ। 😊 तुम कहाँ से आओगे बताओ, रास्ता समझा दूँगी।','हमारा घर {0} की तरफ है। पास में बाजार और बस स्टैंड है। तुम कहाँ से आओगे?'.format(d.get('town') or p.get('city','')),'पहले बताओ तुम कहाँ से चलोगे, फिर आसान रास्ता बता दूँगी।'],
          [f'I live around {home}. 😊 Tell me where you’re starting from and I can explain the route.','Our home is around {0}; there’s a market and a bus stop nearby. Where would you be coming from?'.format(d.get('town') or p.get('city','')),'Tell me your starting point first, and I’ll suggest the easiest way to get here.'])
    # Food, hobbies, music, films, weather, plans and social topics.
    topic_rules=[
      (r'(খেয়েছ|খেয়েছ|খাবার|খেতে|লাঞ্চ|ডিনার|নাস্তা|breakfast|lunch|dinner|food|খিদে|भोजन|खाना|खाया|नाश्ता)',[
       ['আজ হালকা কিছু খেতে ইচ্ছে করছে। তুমি কী খেয়েছ?','খাবারের কথা উঠতেই খিদে পেয়ে গেল! তোমার সবচেয়ে প্রিয় খাবার কী?','বাড়ির রান্নার স্বাদই আলাদা, তাই না?'],
       ['आज कुछ हल्का खाने का मन है। तुमने क्या खाया?','खाने की बात से भूख लग गई! तुम्हारा पसंदीदा खाना क्या है?','घर के खाने का स्वाद ही अलग होता है, है ना?'],
       ['I feel like having something light today. What did you eat?','Now I’m hungry just talking about food! What’s your favourite dish?','Homemade food has its own charm, doesn’t it?']]),
      (r'(গান|মিউজিক|গাইতে|music|song|গায়ক|গায়িকা|संगीत|गाना)',[
       ['শান্ত আর মিষ্টি গান শুনতে ভালো লাগে। তুমি কোন গানটা বারবার শোনো? 🎶','আজ একটা ভালো গান সাজেস্ট করো না!','গান শুনলে মুডটাই বদলে যায়। তোমার প্রিয় গায়ক কে?'],
       ['मुझे सुकून वाले गाने पसंद हैं। तुम कौन सा गाना बार-बार सुनते हो? 🎶','आज कोई अच्छा गाना सुझाओ ना!','गाने से मूड बदल जाता है। तुम्हारा पसंदीदा गायक कौन है?'],
       ['I like soft, relaxing music. Which song do you keep replaying? 🎶','Suggest a good song for me today!','Music can change the whole mood. Who’s your favourite singer?']]),
      (r'(সিনেমা|মুভি|ছবি দেখ|ফিল্ম|সিরিজ|movie|film|series|web series|फिल्म|मूवी|सीरियल)',[
       ['রোমান্টিক আর কমেডি—দুটোই দেখতে ভালো লাগে। তুমি শেষ কোন সিনেমাটা দেখেছ?','একটা ভালো সিনেমা হলে সময় কীভাবে কেটে যায় বোঝাই যায় না! তোমার পছন্দের সিনেমা কী?'],
       ['मुझे रोमांटिक और कॉमेडी दोनों पसंद हैं। तुमने आखिरी फिल्म कौन सी देखी?','अच्छी फिल्म हो तो समय का पता ही नहीं चलता! तुम्हारी पसंदीदा फिल्म कौन सी है?'],
       ['I enjoy both romance and comedy. What was the last movie you watched?','A good film makes time fly! What’s your favourite movie?']]),
      (r'(ঘুরতে|বেড়াতে|বেড়াতে|ভ্রমণ|ট্রাভেল|পাহাড়|পাহাড়|সমুদ্র|travel|trip|vacation|holiday|mountain|sea|beach|घूमने|यात्रा|पहाड़|समुद्र)',[
       ['আমার পাহাড় আর সবুজ জায়গা দেখতে ইচ্ছে করে। তুমি পাহাড় পছন্দ করো, নাকি সমুদ্র?','একদিন সুন্দর কোথাও ঘুরতে গেলে মন্দ হয় না! তোমার স্বপ্নের জায়গা কোথায়?'],
       ['मेरा मन पहाड़ों और हरियाली वाली जगहों पर जाने का करता है। तुम्हें पहाड़ पसंद हैं या समुद्र?','कभी किसी खूबसूरत जगह घूमने चलें तो अच्छा हो! तुम्हारी पसंदीदा जगह कौन सी है?'],
       ['I’d love to visit the hills and somewhere green. Do you prefer mountains or the sea?','A trip to somewhere beautiful sounds lovely. What’s your dream destination?']]),
      (r'(রাগ|অভিমান|মন খারাপ|কষ্ট|একা লাগ|sad|upset|angry|lonely|hurt|नाराज़|उदास|अकेला)',[
       ['কী হয়েছে বলবে? চাইলে ধীরে ধীরে বলো, আমি শুনছি। 💗','মন খারাপ হলে সব কথা একসঙ্গে বলতে হয় না। যতটুকু ইচ্ছে বলো।','তোমার অনুভূতিটা বুঝতে চাই—কী কারণে এমন লাগছে?'],
       ['क्या हुआ, बताओगे? चाहो तो धीरे-धीरे कहो, मैं सुन रही हूँ। 💗','मन उदास हो तो सब कुछ एक साथ बताना जरूरी नहीं। जितना चाहो कहो।','मैं तुम्हारी बात समझना चाहती हूँ—ऐसा क्यों लग रहा है?'],
       ['Want to tell me what happened? Take your time; I’m listening. 💗','You don’t have to explain everything at once. Share only what you feel comfortable sharing.','I want to understand—what’s making you feel this way?']])
    ]
    for rule,variants in topic_rules:
        if re.search(rule,q,re.I):
            return random.choice(variants[{'bn':0,'hi':1,'en':2}.get(language,0)])
    # Open-ended everyday chat: use the previous turn as a light conversational bridge.
    if len(q.split())<=3:
        return pick(
          ['হুম 😊 তারপর বলো, তোমার কী খবর?','আচ্ছা, বুঝলাম। আর কী চলছে তোমার?','তা তোমার আজকের দিনটা কেমন গেল?','একটা কথা বলি—তুমি অবসরে কী করতে ভালোবাসো?'],
          ['हम्म 😊 फिर बताओ, तुम्हारा क्या हाल है?','अच्छा, समझ गई। और क्या चल रहा है?','आज तुम्हारा दिन कैसा रहा?','एक बात बताओ—खाली समय में क्या करना पसंद है?'],
          ['Hmm 😊 Tell me, what’s new with you?','I see. What else is going on?','How has your day been?','Tell me, what do you enjoy doing in your free time?'])
    return None

PROFILE_LEX=PROFILES.get('lex',{})
PROFILE_GLOBAL=PROFILES.get('replies_global',{})
PROFILE_TOPICS_GLOBAL=PROFILES.get('topics_global',{})
PROFILE_REPLIES=PROFILES.get('replies',{})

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
    if not p or cid<0 or cid>=220: return None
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
    return ' '.join(parts) if parts else None


_LEGACY_TRANSLATION_CACHE={"count":-1,"index":{}}

def _legacy_translation_index():
    c=db()
    exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='legacy_translations'").fetchone()
    if not exists:
        c.close(); return {}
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
    c.close()
    return _LEGACY_TRANSLATION_CACHE["index"]

def _legacy_question(text):
    hit=_legacy_translation_index().get(norm(text))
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
        return has_bn and not has_hi and not has_foreign_latin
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

    # Keep cross-category routing fast: explicit category intent rules above
    # handle clear topic changes. Do not build nine additional 41k-entry indexes
    # on every unmatched turn; the selected category's full Q&A index is still
    # checked by ai_category_qa_answer immediately after this function returns.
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
    if x.language not in ('bn','hi','en'):
        raise HTTPException(400,'Only Bengali, Hindi, and English are currently supported')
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 120',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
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
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer={'bn':'বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊','hi':'समझ गई। तो हम सिर्फ़ दोस्त की तरह सुरक्षित और सम्मानजनक बातें करेंगे 😊','en':'Understood. We’ll keep our conversation safe and respectful, just like friends 😊'}[x.language]
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer={'bn':'আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?','hi':'हम दोस्त की तरह ही बात करेंगे 😊 किसी और विषय पर बातें करें?','en':'We’ll keep things friendly 😊 Shall we chat about something else?'}[x.language]
        provider='Safety'
    else:
        uname=(u['name'] or {'bn':'বন্ধু','hi':'दोस्त','en':'friend'}[x.language]).strip(); answer=None; provider=None
        local=None
        category_suggestion=None
        if 20 <= cid < 220:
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
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local={'bn':f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊','hi':f'ठीक है {uname}, तुम्हारा नाम याद रख लिया 😊','en':f'Okay {uname}, I’ll remember your name 😊'}[x.language]
        elif not local and not answer and re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local={'bn':f'তোমার নাম {uname} 😊 মনে রেখেছি।','hi':f'तुम्हारा नाम {uname} है 😊 मुझे याद है।','en':f'Your name is {uname} 😊 I remember.'}[x.language]
        elif not local and not answer:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            legacy_question=_legacy_question(text) if x.language in ('hi','en') else None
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
                    english_qa_hit=multilingual_qa_answer(text,x.language)
                    local=english_qa_hit or profile_local or qa_answer(match_text)
                else:
                    saved_local=multilingual_qa_answer(text,x.language)
                    if not saved_local and norm(match_text)!=key: saved_local=multilingual_qa_answer(match_text,x.language)
                    local=saved_local or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local and not answer:
            answer=local; provider='Original bot knowledge'
        # AI companion IDs 20–219 use their own category-aware offline persona.
        # This keeps every category usable even when no external model key is configured.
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
    # Every character reply has a consistent minimum five-second response time.
    # This applies to saved answers, profile answers, fallbacks, and future reply sources.
    remaining=5.0-(time.perf_counter()-chat_started)
    if remaining>0:
        await asyncio.sleep(remaining)
    print(f'[CHAT_LATENCY] provider={provider} ms={(time.perf_counter()-chat_started)*1000:.1f}')
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index,'category_suggestion':category_suggestion}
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

class ProfileAvatarUpload(BaseModel):
    data_url:str=Field(min_length=100,max_length=3500000)

def _profile_avatar_path(user_id):
    key=hashlib.sha256(user_id.encode('utf-8')).hexdigest()
    folder=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'profile_photos'
    folder.mkdir(parents=True,exist_ok=True)
    return folder,key


class LiveMessageCreate(BaseModel):
    receiver_id:str=Field(min_length=8,max_length=100)
    content:str=Field(min_length=1,max_length=2000)

class UserStatusCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)
    icon:str=Field(default='💗',min_length=1,max_length=16)
    theme:int=Field(default=0,ge=0,le=4)

class StoryCommentCreate(BaseModel):
    content:str=Field(min_length=1,max_length=500)

@app.get('/api/live/users')
def live_users(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    now=time.time()
    c=db()
    me_row=c.execute('SELECT name FROM users WHERE id=?',(me,)).fetchone()
    requested_language=request.query_params.get('language','en')
    _ensure_official_welcome(c,me,me_row['name'] if me_row else 'বন্ধু',requested_language)

    c.execute('INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen',(me,now))
    rows=c.execute("""SELECT u.id,u.name,p.last_seen,
      EXISTS(SELECT 1 FROM user_statuses s WHERE s.user_id=u.id AND s.expires>?) AS has_status,
      (SELECT count(*) FROM live_messages m WHERE m.sender_id=u.id AND m.receiver_id=? AND m.read_at IS NULL) AS unread_count
      FROM users u JOIN auth_accounts a ON a.user_id=u.id
      LEFT JOIN live_presence p ON p.user_id=u.id
      WHERE u.id<>? ORDER BY CASE WHEN p.last_seen>? THEN 0 ELSE 1 END, u.name COLLATE NOCASE""",(now,me,me,now-90)).fetchall()
    official_unread=c.execute('SELECT count(*) FROM live_messages WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(OFFICIAL_LIVE_ID,me)).fetchone()[0]
    c.commit();c.close()
    official={'id':OFFICIAL_LIVE_ID,'name':'Love Is Everything','online':True,'has_status':False,'unread_count':int(official_unread or 0),'is_official':True}
    return {'users':[official]+[{'id':r['id'],'name':r['name'] or 'বন্ধু','online':bool(r['last_seen'] and r['last_seen']>now-90),'has_status':bool(r['has_status']),'unread_count':int(r['unread_count'] or 0),'is_official':False} for r in rows]}

@app.get('/api/live/unread')
def live_unread_count(request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    count=c.execute('SELECT count(*) FROM live_messages WHERE receiver_id=? AND read_at IS NULL',(me,)).fetchone()[0]
    c.close()
    return {'unread_count':int(count or 0)}

@app.get('/api/live/messages/{other_user_id}')
def live_messages(other_user_id:str,request:Request,after:int=0):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    if other_user_id==me: raise HTTPException(400,'নিজের সঙ্গে চ্যাট করা যাবে না')
    c=db()
    if other_user_id==OFFICIAL_LIVE_ID:
        other={'id':OFFICIAL_LIVE_ID,'name':'Love Is Everything'}
    else:
        other=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(other_user_id,)).fetchone()
        if not other: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    rows=c.execute("""SELECT id,sender_id,receiver_id,content,created FROM live_messages
      WHERE ((sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)) AND id>?
      ORDER BY id ASC LIMIT 200""",(me,other_user_id,other_user_id,me,max(0,after))).fetchall()
    c.execute('UPDATE live_messages SET read_at=? WHERE sender_id=? AND receiver_id=? AND read_at IS NULL',(time.time(),other_user_id,me))
    c.commit();c.close()
    return {'user':{'id':other['id'],'name':other['name'] or 'বন্ধু'},'messages':[dict(r) for r in rows]}

@app.post('/api/live/messages')
def send_live_message(x:LiveMessageCreate,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    content=x.content.strip()
    if not content: raise HTTPException(400,'মেসেজ লিখুন')
    if x.receiver_id==me: raise HTTPException(400,'নিজেকে মেসেজ পাঠানো যাবে না')
    c=db()
    if x.receiver_id!=OFFICIAL_LIVE_ID:
        target=c.execute('SELECT id FROM users WHERE id=? AND id IN (SELECT user_id FROM auth_accounts)',(x.receiver_id,)).fetchone()
        if not target: c.close();raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    cur=c.execute('INSERT INTO live_messages(sender_id,receiver_id,content,created) VALUES(?,?,?,?)',(me,x.receiver_id,content,time.time()))
    row=c.execute('SELECT id,sender_id,receiver_id,content,created FROM live_messages WHERE id=?',(cur.lastrowid,)).fetchone()
    c.commit();c.close()
    return {'message':dict(row)}


@app.get('/api/live/status/{user_id}')
def get_live_status(user_id:str,request:Request):
    me=_auth_session(request)
    if not me: raise HTTPException(401,'লগইন করুন')
    c=db()
    target=c.execute('SELECT u.id,u.name FROM users u JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone()
    if not target:
        c.close(); raise HTTPException(404,'ইউজার পাওয়া যায়নি')
    now=time.time()
    rows=c.execute('SELECT id,content,icon,theme,created,expires FROM user_statuses WHERE user_id=? AND expires>? ORDER BY id ASC LIMIT 20',(user_id,now)).fetchall()
    c.close()
    return {'user':{'id':target['id'],'name':target['name'] or 'বন্ধু'},'statuses':[dict(r) for r in rows]}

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
    cur=c.execute('INSERT INTO user_statuses(user_id,content,icon,theme,created,expires) VALUES(?,?,?,?,?,?)',(me,content,x.icon,x.theme,now,now+600))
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
    result={'liked':liked,'like_count':sum(1 for r in rows if r['kind']=='like'),'comments':[{'id':r['id'],'user_id':r['actor_id'],'name':r['name'] or 'বন্ধু','content':r['content'],'created':r['created']} for r in rows if r['kind']=='comment']}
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
    c.commit();c.close()
    return {'ok':True,'comment':{'id':row['id'],'user_id':me,'name':(actor['name'] if actor else '') or 'বন্ধু','content':content,'created':row['created']}}

@app.get('/api/profile/{user_id}')
def get_profile(user_id:str,request:Request):
    require_user(request,user_id)
    c=db(); row=c.execute('SELECT u.name,a.phone,a.email FROM users u LEFT JOIN auth_accounts a ON a.user_id=u.id WHERE u.id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    folder,key=_profile_avatar_path(user_id)
    avatar=next((p for p in (folder/(key+'.jpg'),folder/(key+'.png'),folder/(key+'.webp')) if p.is_file()),None)
    return {'name':row['name'] or 'বন্ধু','phone':row['phone'] or '', 'email':row['email'] or '', 'avatar_url':f'/api/profile/{user_id}/avatar?v={avatar.stat().st_mtime_ns}' if avatar else ''}

@app.get('/api/profile/{user_id}/avatar')
def get_profile_avatar(user_id:str,request:Request):
    require_user(request,user_id)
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
    folder,key=_profile_avatar_path(user_id)
    for old_ext in ('jpg','png','webp'):
        old=folder/(key+'.'+old_ext)
        if old.exists(): old.unlink()
    target=folder/(key+'.'+ext)
    target.write_bytes(raw)
    return {'ok':True,'avatar_url':f'/api/profile/{user_id}/avatar?v={target.stat().st_mtime_ns}'}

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
    api_key=os.getenv('RESEND_API_KEY','').strip()
    sender=os.getenv('RESEND_FROM','onboarding@resend.dev').strip()
    if not api_key:
        raise HTTPException(503,'Render-এ RESEND_API_KEY সেট করতে হবে')
    try:
        import httpx
        response=httpx.post(
            'https://api.resend.com/emails',
            headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},
            json={
                'from':sender,
                'to':[email],
                'subject':'MAYABANDHAN Admin verification code',
                'text':'Your MAYABANDHAN admin verification code is: '+code+'\\nThis code expires in 10 minutes. If you did not request it, ignore this email.'
            },
            timeout=20
        )
        if response.status_code not in (200,201):
            print('ADMIN RESEND SEND FAILED:',response.status_code,response.text[:300],flush=True)
            raise HTTPException(502,'Resend দিয়ে OTP পাঠানো যায়নি। Sender/ডোমেইন যাচাই করুন')
    except HTTPException:
        raise
    except Exception as e:
        print('ADMIN RESEND SEND FAILED:',type(e).__name__,str(e)[:300],flush=True)
        raise HTTPException(502,'Resend API দিয়ে OTP পাঠানো যায়নি। API Key/Network পরীক্ষা করুন')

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
    email:str=Field(min_length=3,max_length=254)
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
    auth=db()
    auth.execute('INSERT INTO admin_auth(id,password_hash,updated) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,updated=excluded.updated',(hashed,time.time()))
    auth.commit(); auth.close()
    c.execute('DELETE FROM admin_email_otp WHERE id=1'); c.commit(); c.close()
    return {'ok':True,'message':'নতুন পাসওয়ার্ড তৈরি হয়েছে। এখন লগইন করুন'}

@app.post('/api/admin/login')
def admin_login(x:AdminLogin,response:Response):
    email=x.email.strip().lower()
    if not hmac.compare_digest(email,_admin_email()): raise HTTPException(403,'Wrong Email')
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
    raise HTTPException(410,'নিরাপত্তার জন্য পুরোনো setup-token পদ্ধতি বন্ধ। ইমেইল OTP ব্যবহার করুন')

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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
    c.execute('DELETE FROM auth_remember_tokens WHERE user_id=?',(user_id,))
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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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

@app.post('/api/chat')
async def chat(x:Chat,request:Request):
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 20',(x.user_id,cid)).fetchall()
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
            answer=category_unknown_reply(text, 'en' if english_question else x.language, hist)
            provider='Romantic fallback'
        if not answer:
            answer=category_unknown_reply(text, 'en' if english_question else x.language, hist)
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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
    fd,path=tempfile.mkstemp(prefix='maya-backup-',suffix='.sqlite3'); os.close(fd)
    source=sqlite3.connect(DB); target=sqlite3.connect(path)
    try: source.backup(target)
    finally: source.close(); target.close()
    filename='mayabandhan-backup-'+time.strftime('%Y%m%d-%H%M%S')+'.sqlite3'
    return FileResponse(path,media_type='application/vnd.sqlite3',filename=filename,background=BackgroundTask(os.unlink,path))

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
