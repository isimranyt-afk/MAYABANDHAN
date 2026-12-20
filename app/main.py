import os, re, json, random, sqlite3, time, unicodedata, hashlib, hmac, secrets, tempfile, asyncio, shutil, gzip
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
BOYS=['আরিয়ান','রোহান','অর্ণব','সায়ন','রাহুল']
ALL_CHARS=CHARS

app=FastAPI(title='মায়াবন্ধন', version='1.0.0')
app.mount('/static',StaticFiles(directory=str(BASE/'static')),name='static')

@app.on_event('startup')
def configure_data_dir():
    global DB
    DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'
    DB.parent.mkdir(parents=True,exist_ok=True)
    init_db()

def norm(s):
    s=unicodedata.normalize('NFC',s.lower())
    s=re.sub(r"[?!.,;:।'\"()…*~\-_/\\]+",' ',s)
    return ' '.join(s.split())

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
    con.execute('CREATE TABLE IF NOT EXISTS auth_attempts (identity TEXT NOT NULL, attempted REAL NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_auth_attempts_time ON auth_attempts(identity,attempted)')
    con.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, character_id INTEGER NOT NULL DEFAULT 0, role TEXT, content TEXT, created REAL, image_character INTEGER, image_index INTEGER)')
    cols=[r[1] for r in con.execute('PRAGMA table_info(messages)').fetchall()]
    if 'character_id' not in cols: con.execute('ALTER TABLE messages ADD COLUMN character_id INTEGER NOT NULL DEFAULT 0')
    if 'image_character' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_character INTEGER')
    if 'image_index' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_index INTEGER')
    con.execute('CREATE TABLE IF NOT EXISTS photo_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, next_index INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS unknown (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, content TEXT, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS answer_cache (character_id INTEGER NOT NULL, language TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL, PRIMARY KEY(character_id,language,question))')
    con.execute('CREATE TABLE IF NOT EXISTS romantic_qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_romantic_key ON romantic_qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS reminder_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, sent_at REAL NOT NULL, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS input_translation_cache (question TEXT PRIMARY KEY, translation TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS learned_match (question TEXT PRIMARY KEY, qa_key TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_auth (id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL, updated REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_drafts (id INTEGER PRIMARY KEY AUTOINCREMENT, unknown_id INTEGER, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL)')
    count=con.execute('SELECT count(*) FROM qa').fetchone()[0]
    if count==0:
        for fn in ('list.txt','list_extra.txt'):
            p=BASE/fn
            if not p.exists(): continue
            keys=[]
            for raw in p.read_text(encoding='utf-8',errors='ignore').splitlines():
                s=unicodedata.normalize('NFC',raw.strip())
                m=re.match(r'^\d+\s*[.।]\s*ইউজার\s*:\s*(.+)$',s)
                if m:
                    keys=[norm(re.sub(r'\(.*?\)','',x)) for x in m.group(1).split('/') if norm(x)]
                elif s.startswith('-') and keys:
                    ans=s.lstrip('-').strip()
                    if ans:
                        con.executemany('INSERT INTO qa(key,answer) VALUES(?,?)',[(k,ans) for k in keys])
        con.commit()
    if con.execute('SELECT count(*) FROM romantic_qa').fetchone()[0]==0:
        rp=BASE/'romantic100.txt.gz'
        if rp.exists():
            try:
                with gzip.open(rp,'rt',encoding='utf-8') as rf:
                    for raw in rf:
                        if '||' in raw:
                            q,a=raw.split('||',1)
                            if norm(q) and a.strip(): con.execute('INSERT INTO romantic_qa(key,answer) VALUES(?,?)',(norm(q),a.strip()))
                con.commit()
            except Exception as exc: print('Romantic dataset load failed:',type(exc).__name__)
    # Lexical candidate index ported from the original smart_hook.py.
    con.execute('CREATE TABLE IF NOT EXISTS qa_features (feature TEXT NOT NULL, qa_key TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_features_feature ON qa_features(feature)')
    con.execute('CREATE TABLE IF NOT EXISTS qa_feature_df (feature TEXT PRIMARY KEY, n INTEGER NOT NULL)')
    indexed=con.execute('SELECT count(*) FROM qa_features').fetchone()[0]
    if indexed==0:
        keys=[r[0] for r in con.execute('SELECT DISTINCT key FROM qa').fetchall()]
        batch=[]
        for key in keys:
            for feature in _smart_features(key): batch.append((feature,key))
            if len(batch)>=12000:
                con.executemany('INSERT INTO qa_features(feature,qa_key) VALUES(?,?)',batch); batch=[]
        if batch: con.executemany('INSERT INTO qa_features(feature,qa_key) VALUES(?,?)',batch)
        con.execute('INSERT OR REPLACE INTO qa_feature_df(feature,n) SELECT feature,count(*) FROM qa_features GROUP BY feature')
        con.commit()
    con.close()
init_db()

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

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
        if not re.fullmatch(r'[^\\s@]+@[^\\s@]+\\.[^\\s@]+',value): raise HTTPException(400,'সঠিক ইমেইল ঠিকানা লিখুন')
        return 'email',value
    phone=re.sub(r'[\\s().-]','',value)
    if not re.fullmatch(r'\\+?[0-9]{8,15}',phone): raise HTTPException(400,'সঠিক মোবাইল নম্বর বা ইমেইল লিখুন')
    return 'phone',phone

def _auth_issue(response,uid):
    exp=int(time.time())+30*24*60*60
    body=uid+'.'+str(exp)
    sig=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_session',body+'.'+sig,max_age=30*24*60*60,httponly=True,secure=True,samesite='lax',path='/')

def _auth_session(request):
    raw=request.cookies.get('maya_session','')
    try:
        uid,exp_s,sig=raw.rsplit('.',2); exp=int(exp_s)
        if exp<time.time(): return None
        body=uid+'.'+exp_s
        expected=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
        return uid if hmac.compare_digest(sig,expected) else None
    except Exception: return None

def require_user(request,user_id):
    session_uid=_auth_session(request)
    if not session_uid or not hmac.compare_digest(session_uid,user_id):
        raise HTTPException(401,'লগইন করুন')
    return session_uid

class AuthRegister(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)
class AuthLogin(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=1,max_length=128)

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
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback(); c.close(); raise HTTPException(409,'এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে। লগইন করুন')
    c.close(); _auth_issue(response,uid)
    return {'ok':True,'user_id':uid,'name':name}

@app.post('/api/auth/login')
def auth_login(x:AuthLogin,response:Response):
    kind,ident=_auth_identifier(x.identifier)
    c=db()
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>?',(ident,time.time()-900)).fetchone()[0]
    if recent>=8: c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',(ident,time.time()))
    col='email' if kind=='email' else 'phone'
    row=c.execute(f'SELECT a.user_id,a.password_hash,u.name FROM auth_accounts a JOIN users u ON u.id=a.user_id WHERE a.{col}=?',(ident,)).fetchone()
    c.commit(); c.close()
    if not row or not _auth_password_verify(x.password,row['password_hash']):
        raise HTTPException(401,'মোবাইল/ইমেইল অথবা পাসওয়ার্ড সঠিক নয়')
    _auth_issue(response,row['user_id'])
    return {'ok':True,'user_id':row['user_id'],'name':row['name'] or 'বন্ধু'}

@app.get('/api/auth/session')
def auth_session(request:Request):
    uid=_auth_session(request)
    if not uid: return {'authenticated':False}
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone(); c.close()
    return {'authenticated':bool(row),'user_id':uid,'name':row['name'] if row else 'বন্ধু'}

@app.post('/api/auth/logout')
def auth_logout(response:Response):
    response.delete_cookie('maya_session',path='/',secure=True,httponly=True,samesite='lax')
    return {'ok':True}

@lru_cache(maxsize=1)
def qa_keys():
    c=db()
    keys=tuple(r[0] for r in c.execute('SELECT DISTINCT key FROM qa').fetchall())
    c.close()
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

def qa_answer(text):
    key=norm(text)
    if not key: return None
    import difflib
    c=db()
    learned=c.execute('SELECT qa_key FROM learned_match WHERE question=?',(key,)).fetchone()
    if learned:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(learned['qa_key'],)).fetchone()
        if row:
            c.close(); return row['answer']
    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if row:
        c.close()
        return row['answer']
    keys=qa_keys()
    # Port of the original Telegram bot's Romanized-Bengali phonetic matcher.
    if not re.search(r'[\u0980-\u09ff]',key) and len(key)>=3:
        p=plain(key); sk=skeleton(p); compact=p.replace(" ",""); best=(0,None)
        for candidate in keys:
            if re.search(r'[a-z]',candidate) and not re.search(r'[\u0980-\u09ff]',candidate) and skeleton(plain(candidate))==sk:
                ratio=difflib.SequenceMatcher(None,compact,plain(candidate).replace(" ","")).ratio()
                if ratio>best[0]: best=(ratio,candidate)
        if best[0]>=0.75:
            row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
            if row:
                c.close()
                return row['answer']
    match=difflib.get_close_matches(key,keys,n=1,cutoff=0.85 if re.search(r'[\u0980-\u09ff]',key) else 0.88)
    if match:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
        c.close()
        return row['answer'] if row else None
    # Semantic candidate rescue ported from smart_hook.py.
    features=list(_smart_features(key))[:40]
    if len(_smart_tokens(key))>=2 and features:
        ph=','.join('?' for _ in features)
        df=c.execute(f'SELECT feature,n FROM qa_feature_df WHERE feature IN ({ph})',features).fetchall()
        use=[r['feature'] for r in df if r['n']<=1500]
        if not use: use=[r['feature'] for r in sorted(df,key=lambda z:z['n'])[:3]]
        if use:
            ph=','.join('?' for _ in use)
            got=c.execute(f'SELECT qa_key,count(*) AS hits FROM qa_features WHERE feature IN ({ph}) GROUP BY qa_key ORDER BY hits DESC LIMIT 60',use).fetchall()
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
                    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,best[1]))
                    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
                    if row:
                        c.commit(); c.close(); return row['answer']
    c.close()
    return None

def romantic_answer(text):
    key=norm(text)
    if not key: return None
    c=db()
    row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if not row and len(key)>=5:
        import difflib
        keys=[r[0] for r in c.execute('SELECT DISTINCT key FROM romantic_qa').fetchall()]
        match=difflib.get_close_matches(key,keys,n=1,cutoff=.88)
        if match: row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
    c.close()
    return row['answer'] if row else None

def profile_context(cid):
    return next((x for x in ALL_CHARS if x.get('id')==cid),None)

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

def profile_reply(text, cid, adult=False):
    p=profile_context(cid)
    if not p or cid<0 or cid>=5: return None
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


SYSTEM="তুমি মায়াবন্ধন অ্যাপের একজন উষ্ণ, বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী। সব কথোপকথন সম্মানজনক ও নিরাপদ রাখবে; ১৮+ মোড চালু থাকলে হালকা, অযৌন ও সম্মতিপূর্ণ রোমান্টিক আলাপ করা যাবে। বাংলা, Romanized Bengali, হিন্দি বা ইংরেজিতে ব্যবহারকারীর ভাষা অনুসরণ করবে। নিজেকে বাস্তব মানুষ বলে দাবি করবে না; তুমি AI-চালিত ভার্চুয়াল চরিত্র। যৌন স্পষ্ট কনটেন্ট, ব্যক্তিগত যোগাযোগের ঠিকানা বা বিপজ্জনক নির্দেশনা দেবে না। আত্মহানির ইঙ্গিত পেলে সহানুভূতিশীল হও এবং বিশ্বস্ত মানুষ ও স্থানীয় জরুরি সহায়তার সঙ্গে যোগাযোগ করতে বলো।"

async def ask_provider(messages, character, romantic=False):
    context=f"চরিত্র: {character.get('name','সঙ্গী')}। প্রোফাইল তথ্য: {json.dumps(character,ensure_ascii=False)[:7000]}" if character else ''
    prompt=SYSTEM+'\n'+context
    if romantic:
        prompt+='\nThe user explicitly enabled the 18+ mode. Keep the conversation affectionate and gently romantic but non-explicit, consensual, respectful, and never sexual. Do not claim to be a real person.'
    # keys remain server-side; providers tried in this order
    async with httpx.AsyncClient(timeout=30) as client:
        key=os.getenv('GEMINI_API_KEY','').strip()
        if key:
            for model in os.getenv('GEMINI_MODELS','gemini-2.5-flash,gemini-2.0-flash').split(','):
                try:
                    contents=[{'role':'user' if m['role']=='user' else 'model','parts':[{'text':m['content']}]} for m in messages[-12:]]
                    r=await client.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model.strip()}:generateContent',headers={'x-goog-api-key':key},json={'systemInstruction':{'parts':[{'text':prompt}]},'contents':contents})
                    if r.status_code==200:
                        parts=r.json()['candidates'][0]['content']['parts']; out=''.join(x.get('text','') for x in parts).strip()
                        if out:return out,'Gemini'
                except Exception: pass
        providers=[('GROQ_API_KEY','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile'),'Groq'),('OPENROUTER_API_KEY','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini'),'OpenRouter'),('SAMBANOVA_API_KEY','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct'),'SambaNova')]
        for env,url,model,label in providers:
            k=os.getenv(env,'').strip()
            # Keep compatibility with the legacy Render variable names already configured.
            if not k and env=='OPENROUTER_API_KEY': k=os.getenv('OPENROUTER_KEY','').strip()
            if not k and env=='SAMBANOVA_API_KEY': k=os.getenv('SAMBANOVA_KEY','').strip()
            if not k: continue
            try:
                msgs=[{'role':'system','content':prompt}]+messages[-12:]
                r=await client.post(url,headers={'Authorization':'Bearer '+k,'Content-Type':'application/json'},json={'model':model,'messages':msgs,'temperature':0.8,'max_tokens':350})
                if r.status_code==200:
                    out=r.json()['choices'][0]['message']['content'].strip()
                    if out:return out,label
            except Exception: pass
        key=os.getenv('COHERE_API_KEY',os.getenv('COHERE_KEY','')).strip()
        if key:
            try:
                r=await client.post('https://api.cohere.com/v2/chat',headers={'Authorization':'Bearer '+key},json={'model':os.getenv('COHERE_MODEL','command-r-plus'),'preamble':prompt,'messages':[{'role':m['role'],'content':m['content']} for m in messages[-12:]]})
                if r.status_code==200:
                    out=''.join(x.get('text','') for x in r.json().get('message',{}).get('content',[])).strip()
                    if out:return out,'Cohere'
            except Exception: pass
    return None,None

class Setup(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    name:str=Field(default='বন্ধু',max_length=60)
    character_id:int=Field(default=0,ge=0,le=4)
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=4)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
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
    if x.character_id not in range(5): raise HTTPException(400,'Invalid character')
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
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=('photo' in profile_intents(text))
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 10',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Translated bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer='বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊'
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer='আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif cached:
        answer=cached['answer']; provider='Saved answer'
    else:
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
        local=None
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
        if saved_name:
            uname=' '.join(saved_name.split())[:50]
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local=f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊'
        elif re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local=f'তোমার নাম {uname} 😊 মনে রেখেছি।'
        else:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            if input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            if x.language in ('hi','en') and not re.search(r'[\u0980-\u09ff]',text) and not (input_cached and input_cached['translation']):
                hint={'hi':'Hindi, including Romanized Hindi','en':'English or Romanized text'}[x.language] if x.language in ('hi','en') else 'Hindi, English or Romanized Bengali'
                normalized,_=await ask_provider([{'role':'user','content':f'Translate this message into natural Bengali script for intent matching. Input may be {hint}. Preserve names. Do not answer; return only the Bengali translation:\n{text}'}],p)
                if normalized and re.search(r'[\u0980-\u09ff]',normalized):
                    match_text=normalized
                    cache_db=db(); cache_db.execute('INSERT OR REPLACE INTO input_translation_cache(question,translation,created) VALUES(?,?,?)',(key,norm(normalized),time.time())); cache_db.commit(); cache_db.close()
            photo_requested=('photo' in profile_intents(match_text))
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
                local=(romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            if x.language=='bn':
                answer=local; provider='Original bot knowledge'
            else:
                target_language={'hi':'Hindi in Devanagari script','en':'simple natural English'}[x.language]
                translated,_=await ask_provider([{'role':'user','content':f'Translate the following Bengali answer into natural {target_language}. Preserve its exact meaning, names and emojis. Return only the translation:\n{local}'}],p)
                if translated: answer=translated; provider='Translated bot knowledge'
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']} ]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
            if bool(u['adult']):
                answer,provider=await ask_provider(msgs,p,romantic=True)
            else:
                answer,provider=await ask_provider(msgs,p)
        if not answer:
            answer={'bn':'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?','hi':'हम्म, मैं तुम्हारी बात समझना चाहती हूँ 😊 थोड़ा और बताओ?','en':'I’d like to understand you better 😊 Could you tell me a little more?'}[x.language]
            provider='Offline fallback'
    out=db()
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index) VALUES(?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider=='Offline fallback': out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request):
    require_user(request,user_id)
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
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
    if character_id not in range(5): raise HTTPException(400,'Invalid character')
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
+digest.hex()

def _auth_password_verify(password,stored):
    try:
        salt_hex,digest_hex=stored.split('
@lru_cache(maxsize=1)
def qa_keys():
    c=db()
    keys=tuple(r[0] for r in c.execute('SELECT DISTINCT key FROM qa').fetchall())
    c.close()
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

def qa_answer(text):
    key=norm(text)
    if not key: return None
    import difflib
    c=db()
    learned=c.execute('SELECT qa_key FROM learned_match WHERE question=?',(key,)).fetchone()
    if learned:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(learned['qa_key'],)).fetchone()
        if row:
            c.close(); return row['answer']
    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if row:
        c.close()
        return row['answer']
    keys=qa_keys()
    # Port of the original Telegram bot's Romanized-Bengali phonetic matcher.
    if not re.search(r'[\u0980-\u09ff]',key) and len(key)>=3:
        p=plain(key); sk=skeleton(p); compact=p.replace(" ",""); best=(0,None)
        for candidate in keys:
            if re.search(r'[a-z]',candidate) and not re.search(r'[\u0980-\u09ff]',candidate) and skeleton(plain(candidate))==sk:
                ratio=difflib.SequenceMatcher(None,compact,plain(candidate).replace(" ","")).ratio()
                if ratio>best[0]: best=(ratio,candidate)
        if best[0]>=0.75:
            row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
            if row:
                c.close()
                return row['answer']
    match=difflib.get_close_matches(key,keys,n=1,cutoff=0.85 if re.search(r'[\u0980-\u09ff]',key) else 0.88)
    if match:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
        c.close()
        return row['answer'] if row else None
    # Semantic candidate rescue ported from smart_hook.py.
    features=list(_smart_features(key))[:40]
    if len(_smart_tokens(key))>=2 and features:
        ph=','.join('?' for _ in features)
        df=c.execute(f'SELECT feature,n FROM qa_feature_df WHERE feature IN ({ph})',features).fetchall()
        use=[r['feature'] for r in df if r['n']<=1500]
        if not use: use=[r['feature'] for r in sorted(df,key=lambda z:z['n'])[:3]]
        if use:
            ph=','.join('?' for _ in use)
            got=c.execute(f'SELECT qa_key,count(*) AS hits FROM qa_features WHERE feature IN ({ph}) GROUP BY qa_key ORDER BY hits DESC LIMIT 60',use).fetchall()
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
                    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,best[1]))
                    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
                    if row:
                        c.commit(); c.close(); return row['answer']
    c.close()
    return None

def romantic_answer(text):
    key=norm(text)
    if not key: return None
    c=db()
    row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if not row and len(key)>=5:
        import difflib
        keys=[r[0] for r in c.execute('SELECT DISTINCT key FROM romantic_qa').fetchall()]
        match=difflib.get_close_matches(key,keys,n=1,cutoff=.88)
        if match: row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
    c.close()
    return row['answer'] if row else None

def profile_context(cid):
    return next((x for x in ALL_CHARS if x.get('id')==cid),None)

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

def profile_reply(text, cid, adult=False):
    p=profile_context(cid)
    if not p or cid<0 or cid>=5: return None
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


SYSTEM="তুমি মায়াবন্ধন অ্যাপের একজন উষ্ণ, বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী। সব কথোপকথন সম্মানজনক ও নিরাপদ রাখবে; ১৮+ মোড চালু থাকলে হালকা, অযৌন ও সম্মতিপূর্ণ রোমান্টিক আলাপ করা যাবে। বাংলা, Romanized Bengali, হিন্দি বা ইংরেজিতে ব্যবহারকারীর ভাষা অনুসরণ করবে। নিজেকে বাস্তব মানুষ বলে দাবি করবে না; তুমি AI-চালিত ভার্চুয়াল চরিত্র। যৌন স্পষ্ট কনটেন্ট, ব্যক্তিগত যোগাযোগের ঠিকানা বা বিপজ্জনক নির্দেশনা দেবে না। আত্মহানির ইঙ্গিত পেলে সহানুভূতিশীল হও এবং বিশ্বস্ত মানুষ ও স্থানীয় জরুরি সহায়তার সঙ্গে যোগাযোগ করতে বলো।"

async def ask_provider(messages, character, romantic=False):
    context=f"চরিত্র: {character.get('name','সঙ্গী')}। প্রোফাইল তথ্য: {json.dumps(character,ensure_ascii=False)[:7000]}" if character else ''
    prompt=SYSTEM+'\n'+context
    if romantic:
        prompt+='\nThe user explicitly enabled the 18+ mode. Keep the conversation affectionate and gently romantic but non-explicit, consensual, respectful, and never sexual. Do not claim to be a real person.'
    # keys remain server-side; providers tried in this order
    async with httpx.AsyncClient(timeout=30) as client:
        key=os.getenv('GEMINI_API_KEY','').strip()
        if key:
            for model in os.getenv('GEMINI_MODELS','gemini-2.5-flash,gemini-2.0-flash').split(','):
                try:
                    contents=[{'role':'user' if m['role']=='user' else 'model','parts':[{'text':m['content']}]} for m in messages[-12:]]
                    r=await client.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model.strip()}:generateContent',headers={'x-goog-api-key':key},json={'systemInstruction':{'parts':[{'text':prompt}]},'contents':contents})
                    if r.status_code==200:
                        parts=r.json()['candidates'][0]['content']['parts']; out=''.join(x.get('text','') for x in parts).strip()
                        if out:return out,'Gemini'
                except Exception: pass
        providers=[('GROQ_API_KEY','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile'),'Groq'),('OPENROUTER_API_KEY','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini'),'OpenRouter'),('SAMBANOVA_API_KEY','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct'),'SambaNova')]
        for env,url,model,label in providers:
            k=os.getenv(env,'').strip()
            # Keep compatibility with the legacy Render variable names already configured.
            if not k and env=='OPENROUTER_API_KEY': k=os.getenv('OPENROUTER_KEY','').strip()
            if not k and env=='SAMBANOVA_API_KEY': k=os.getenv('SAMBANOVA_KEY','').strip()
            if not k: continue
            try:
                msgs=[{'role':'system','content':prompt}]+messages[-12:]
                r=await client.post(url,headers={'Authorization':'Bearer '+k,'Content-Type':'application/json'},json={'model':model,'messages':msgs,'temperature':0.8,'max_tokens':350})
                if r.status_code==200:
                    out=r.json()['choices'][0]['message']['content'].strip()
                    if out:return out,label
            except Exception: pass
        key=os.getenv('COHERE_API_KEY',os.getenv('COHERE_KEY','')).strip()
        if key:
            try:
                r=await client.post('https://api.cohere.com/v2/chat',headers={'Authorization':'Bearer '+key},json={'model':os.getenv('COHERE_MODEL','command-r-plus'),'preamble':prompt,'messages':[{'role':m['role'],'content':m['content']} for m in messages[-12:]]})
                if r.status_code==200:
                    out=''.join(x.get('text','') for x in r.json().get('message',{}).get('content',[])).strip()
                    if out:return out,'Cohere'
            except Exception: pass
    return None,None

class Setup(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    name:str=Field(default='বন্ধু',max_length=60)
    character_id:int=Field(default=0,ge=0,le=4)
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=4)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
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
def setup(x:Setup):
    if x.character_id not in range(5): raise HTTPException(400,'Invalid character')
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,character_id=excluded.character_id",(x.user_id,x.name.strip() or 'বন্ধু','friend',x.character_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'character_id':x.character_id}

@app.post('/api/chat')
async def chat(x:Chat):
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=('photo' in profile_intents(text))
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 10',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Translated bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer='বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊'
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer='আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif cached:
        answer=cached['answer']; provider='Saved answer'
    else:
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
        local=None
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
        if saved_name:
            uname=' '.join(saved_name.split())[:50]
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local=f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊'
        elif re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local=f'তোমার নাম {uname} 😊 মনে রেখেছি।'
        else:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            if input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            if x.language in ('hi','en') and not re.search(r'[\u0980-\u09ff]',text) and not (input_cached and input_cached['translation']):
                hint={'hi':'Hindi, including Romanized Hindi','en':'English or Romanized text'}[x.language] if x.language in ('hi','en') else 'Hindi, English or Romanized Bengali'
                normalized,_=await ask_provider([{'role':'user','content':f'Translate this message into natural Bengali script for intent matching. Input may be {hint}. Preserve names. Do not answer; return only the Bengali translation:\n{text}'}],p)
                if normalized and re.search(r'[\u0980-\u09ff]',normalized):
                    match_text=normalized
                    cache_db=db(); cache_db.execute('INSERT OR REPLACE INTO input_translation_cache(question,translation,created) VALUES(?,?,?)',(key,norm(normalized),time.time())); cache_db.commit(); cache_db.close()
            photo_requested=('photo' in profile_intents(match_text))
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
                local=(romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            if x.language=='bn':
                answer=local; provider='Original bot knowledge'
            else:
                target_language={'hi':'Hindi in Devanagari script','en':'simple natural English'}[x.language]
                translated,_=await ask_provider([{'role':'user','content':f'Translate the following Bengali answer into natural {target_language}. Preserve its exact meaning, names and emojis. Return only the translation:\n{local}'}],p)
                if translated: answer=translated; provider='Translated bot knowledge'
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']} ]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
            if bool(u['adult']):
                answer,provider=await ask_provider(msgs,p,romantic=True)
            else:
                answer,provider=await ask_provider(msgs,p)
        if not answer:
            answer={'bn':'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?','hi':'हम्म, मैं तुम्हारी बात समझना चाहती हूँ 😊 थोड़ा और बताओ?','en':'I’d like to understand you better 😊 Could you tell me a little more?'}[x.language]
            provider='Offline fallback'
    out=db()
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index) VALUES(?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider=='Offline fallback': out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int):
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str):
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate):
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,language:str='bn'):
    if character_id not in range(5): raise HTTPException(400,'Invalid character')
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
def get_profile(user_id:str):
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate):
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
def delete_account(user_id:str):
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}
,1)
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
    exp=int(time.time())+30*24*60*60
    body=uid+'.'+str(exp)
    sig=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_session',body+'.'+sig,max_age=30*24*60*60,httponly=True,secure=True,samesite='lax',path='/')

def _auth_session(request):
    raw=request.cookies.get('maya_session','')
    try:
        uid,exp_s,sig=raw.rsplit('.',2); exp=int(exp_s)
        if exp<time.time(): return None
        body=uid+'.'+exp_s
        expected=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
        return uid if hmac.compare_digest(sig,expected) else None
    except Exception: return None

def require_user(request,user_id):
    session_uid=_auth_session(request)
    if not session_uid or not hmac.compare_digest(session_uid,user_id):
        raise HTTPException(401,'লগইন করুন')
    return session_uid

class AuthRegister(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)
class AuthLogin(BaseModel):
    identifier:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=1,max_length=128)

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
        c.commit()
    except sqlite3.IntegrityError:
        c.rollback(); c.close(); raise HTTPException(409,'এই ইমেইল বা মোবাইল নম্বরে অ্যাকাউন্ট আছে। লগইন করুন')
    c.close(); _auth_issue(response,uid)
    return {'ok':True,'user_id':uid,'name':name}

@app.post('/api/auth/login')
def auth_login(x:AuthLogin,response:Response):
    kind,ident=_auth_identifier(x.identifier)
    c=db()
    recent=c.execute('SELECT count(*) FROM auth_attempts WHERE identity=? AND attempted>?',(ident,time.time()-900)).fetchone()[0]
    if recent>=8: c.close(); raise HTTPException(429,'অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে চেষ্টা করুন')
    c.execute('INSERT INTO auth_attempts(identity,attempted) VALUES(?,?)',(ident,time.time()))
    col='email' if kind=='email' else 'phone'
    row=c.execute(f'SELECT a.user_id,a.password_hash,u.name FROM auth_accounts a JOIN users u ON u.id=a.user_id WHERE a.{col}=?',(ident,)).fetchone()
    c.commit(); c.close()
    if not row or not _auth_password_verify(x.password,row['password_hash']):
        raise HTTPException(401,'মোবাইল/ইমেইল অথবা পাসওয়ার্ড সঠিক নয়')
    _auth_issue(response,row['user_id'])
    return {'ok':True,'user_id':row['user_id'],'name':row['name'] or 'বন্ধু'}

@app.get('/api/auth/session')
def auth_session(request:Request):
    uid=_auth_session(request)
    if not uid: return {'authenticated':False}
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone(); c.close()
    return {'authenticated':bool(row),'user_id':uid,'name':row['name'] if row else 'বন্ধু'}

@app.post('/api/auth/logout')
def auth_logout(response:Response):
    response.delete_cookie('maya_session',path='/',secure=True,httponly=True,samesite='lax')
    return {'ok':True}

@lru_cache(maxsize=1)
def qa_keys():
    c=db()
    keys=tuple(r[0] for r in c.execute('SELECT DISTINCT key FROM qa').fetchall())
    c.close()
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

def qa_answer(text):
    key=norm(text)
    if not key: return None
    import difflib
    c=db()
    learned=c.execute('SELECT qa_key FROM learned_match WHERE question=?',(key,)).fetchone()
    if learned:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(learned['qa_key'],)).fetchone()
        if row:
            c.close(); return row['answer']
    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if row:
        c.close()
        return row['answer']
    keys=qa_keys()
    # Port of the original Telegram bot's Romanized-Bengali phonetic matcher.
    if not re.search(r'[\u0980-\u09ff]',key) and len(key)>=3:
        p=plain(key); sk=skeleton(p); compact=p.replace(" ",""); best=(0,None)
        for candidate in keys:
            if re.search(r'[a-z]',candidate) and not re.search(r'[\u0980-\u09ff]',candidate) and skeleton(plain(candidate))==sk:
                ratio=difflib.SequenceMatcher(None,compact,plain(candidate).replace(" ","")).ratio()
                if ratio>best[0]: best=(ratio,candidate)
        if best[0]>=0.75:
            row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
            if row:
                c.close()
                return row['answer']
    match=difflib.get_close_matches(key,keys,n=1,cutoff=0.85 if re.search(r'[\u0980-\u09ff]',key) else 0.88)
    if match:
        row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
        c.close()
        return row['answer'] if row else None
    # Semantic candidate rescue ported from smart_hook.py.
    features=list(_smart_features(key))[:40]
    if len(_smart_tokens(key))>=2 and features:
        ph=','.join('?' for _ in features)
        df=c.execute(f'SELECT feature,n FROM qa_feature_df WHERE feature IN ({ph})',features).fetchall()
        use=[r['feature'] for r in df if r['n']<=1500]
        if not use: use=[r['feature'] for r in sorted(df,key=lambda z:z['n'])[:3]]
        if use:
            ph=','.join('?' for _ in use)
            got=c.execute(f'SELECT qa_key,count(*) AS hits FROM qa_features WHERE feature IN ({ph}) GROUP BY qa_key ORDER BY hits DESC LIMIT 60',use).fetchall()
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
                    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,best[1]))
                    row=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(best[1],)).fetchone()
                    if row:
                        c.commit(); c.close(); return row['answer']
    c.close()
    return None

def romantic_answer(text):
    key=norm(text)
    if not key: return None
    c=db()
    row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchone()
    if not row and len(key)>=5:
        import difflib
        keys=[r[0] for r in c.execute('SELECT DISTINCT key FROM romantic_qa').fetchall()]
        match=difflib.get_close_matches(key,keys,n=1,cutoff=.88)
        if match: row=c.execute('SELECT answer FROM romantic_qa WHERE key=? ORDER BY random() LIMIT 1',(match[0],)).fetchone()
    c.close()
    return row['answer'] if row else None

def profile_context(cid):
    return next((x for x in ALL_CHARS if x.get('id')==cid),None)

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

def profile_reply(text, cid, adult=False):
    p=profile_context(cid)
    if not p or cid<0 or cid>=5: return None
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


SYSTEM="তুমি মায়াবন্ধন অ্যাপের একজন উষ্ণ, বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী। সব কথোপকথন সম্মানজনক ও নিরাপদ রাখবে; ১৮+ মোড চালু থাকলে হালকা, অযৌন ও সম্মতিপূর্ণ রোমান্টিক আলাপ করা যাবে। বাংলা, Romanized Bengali, হিন্দি বা ইংরেজিতে ব্যবহারকারীর ভাষা অনুসরণ করবে। নিজেকে বাস্তব মানুষ বলে দাবি করবে না; তুমি AI-চালিত ভার্চুয়াল চরিত্র। যৌন স্পষ্ট কনটেন্ট, ব্যক্তিগত যোগাযোগের ঠিকানা বা বিপজ্জনক নির্দেশনা দেবে না। আত্মহানির ইঙ্গিত পেলে সহানুভূতিশীল হও এবং বিশ্বস্ত মানুষ ও স্থানীয় জরুরি সহায়তার সঙ্গে যোগাযোগ করতে বলো।"

async def ask_provider(messages, character, romantic=False):
    context=f"চরিত্র: {character.get('name','সঙ্গী')}। প্রোফাইল তথ্য: {json.dumps(character,ensure_ascii=False)[:7000]}" if character else ''
    prompt=SYSTEM+'\n'+context
    if romantic:
        prompt+='\nThe user explicitly enabled the 18+ mode. Keep the conversation affectionate and gently romantic but non-explicit, consensual, respectful, and never sexual. Do not claim to be a real person.'
    # keys remain server-side; providers tried in this order
    async with httpx.AsyncClient(timeout=30) as client:
        key=os.getenv('GEMINI_API_KEY','').strip()
        if key:
            for model in os.getenv('GEMINI_MODELS','gemini-2.5-flash,gemini-2.0-flash').split(','):
                try:
                    contents=[{'role':'user' if m['role']=='user' else 'model','parts':[{'text':m['content']}]} for m in messages[-12:]]
                    r=await client.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model.strip()}:generateContent',headers={'x-goog-api-key':key},json={'systemInstruction':{'parts':[{'text':prompt}]},'contents':contents})
                    if r.status_code==200:
                        parts=r.json()['candidates'][0]['content']['parts']; out=''.join(x.get('text','') for x in parts).strip()
                        if out:return out,'Gemini'
                except Exception: pass
        providers=[('GROQ_API_KEY','https://api.groq.com/openai/v1/chat/completions',os.getenv('GROQ_MODEL','llama-3.3-70b-versatile'),'Groq'),('OPENROUTER_API_KEY','https://openrouter.ai/api/v1/chat/completions',os.getenv('OPENROUTER_MODEL','openai/gpt-4o-mini'),'OpenRouter'),('SAMBANOVA_API_KEY','https://api.sambanova.ai/v1/chat/completions',os.getenv('SAMBANOVA_MODEL','Meta-Llama-3.3-70B-Instruct'),'SambaNova')]
        for env,url,model,label in providers:
            k=os.getenv(env,'').strip()
            # Keep compatibility with the legacy Render variable names already configured.
            if not k and env=='OPENROUTER_API_KEY': k=os.getenv('OPENROUTER_KEY','').strip()
            if not k and env=='SAMBANOVA_API_KEY': k=os.getenv('SAMBANOVA_KEY','').strip()
            if not k: continue
            try:
                msgs=[{'role':'system','content':prompt}]+messages[-12:]
                r=await client.post(url,headers={'Authorization':'Bearer '+k,'Content-Type':'application/json'},json={'model':model,'messages':msgs,'temperature':0.8,'max_tokens':350})
                if r.status_code==200:
                    out=r.json()['choices'][0]['message']['content'].strip()
                    if out:return out,label
            except Exception: pass
        key=os.getenv('COHERE_API_KEY',os.getenv('COHERE_KEY','')).strip()
        if key:
            try:
                r=await client.post('https://api.cohere.com/v2/chat',headers={'Authorization':'Bearer '+key},json={'model':os.getenv('COHERE_MODEL','command-r-plus'),'preamble':prompt,'messages':[{'role':m['role'],'content':m['content']} for m in messages[-12:]]})
                if r.status_code==200:
                    out=''.join(x.get('text','') for x in r.json().get('message',{}).get('content',[])).strip()
                    if out:return out,'Cohere'
            except Exception: pass
    return None,None

class Setup(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    name:str=Field(default='বন্ধু',max_length=60)
    character_id:int=Field(default=0,ge=0,le=4)
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=4)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/api/status')
def public_status():
    c=db()
    stats={'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0],
           'unique_questions':c.execute('SELECT count(DISTINCT key) FROM qa').fetchone()[0],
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
def setup(x:Setup):
    if x.character_id not in range(5): raise HTTPException(400,'Invalid character')
    c=db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,0,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,character_id=excluded.character_id",(x.user_id,x.name.strip() or 'বন্ধু','friend',x.character_id,time.time()))
    c.commit(); c.close()
    return {'ok':True,'character_id':x.character_id}

@app.post('/api/chat')
async def chat(x:Chat):
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=('photo' in profile_intents(text))
    # Immediately revoke 18+ mode as soon as a user discloses being under 18,
    # even if the same message also triggers another safety branch.
    minor_disclosed=bool(re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I))
    if minor_disclosed:
        user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,))
        u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 10',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Translated bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
    input_cached=user_db.execute('SELECT translation FROM input_translation_cache WHERE question=?',(key,)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b|(?:मेरी उम्र|मैं)\D{0,4}(?:1[0-7]|[7-9])\s*(?:साल|वर्ष))",text,re.I):
        user_db=db(); user_db.execute("UPDATE users SET adult=0,mode='friend' WHERE id=?",(x.user_id,)); user_db.commit(); user_db.close()
        answer='বুঝেছি। তাহলে আমরা শুধু বন্ধুর মতো নিরাপদ ও সম্মানজনকভাবে গল্প করব 😊'
        provider='Safety'
    elif (not bool(u['adult'])) and re.search(r'(love|kiss|chum|hug|romance|girlfriend|boyfriend|প্রেম|ভালোবাস|চুমু|রোমান্টিক|प्यार|चुम्बन|रोमांस)',text,re.I):
        answer='আমরা বন্ধুর মতোই কথা বলব 😊 অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif cached:
        answer=cached['answer']; provider='Saved answer'
    else:
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
        local=None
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
        if saved_name:
            uname=' '.join(saved_name.split())[:50]
            c=db(); c.execute('UPDATE users SET name=? WHERE id=?',(uname,x.user_id)); c.commit(); c.close()
            local=f'ঠিক আছে {uname}, নামটা মনে রাখলাম 😊'
        elif re.search(r'(আমার নাম|amar nam|my name|what is my name|who am i|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            local=f'তোমার নাম {uname} 😊 মনে রেখেছি।'
        else:
            # Normalize English, Hindi and Romanized text to Bengali for the original matchers.
            match_text=text
            if input_cached and input_cached['translation']:
                match_text=input_cached['translation']
            if x.language in ('hi','en') and not re.search(r'[\u0980-\u09ff]',text) and not (input_cached and input_cached['translation']):
                hint={'hi':'Hindi, including Romanized Hindi','en':'English or Romanized text'}[x.language] if x.language in ('hi','en') else 'Hindi, English or Romanized Bengali'
                normalized,_=await ask_provider([{'role':'user','content':f'Translate this message into natural Bengali script for intent matching. Input may be {hint}. Preserve names. Do not answer; return only the Bengali translation:\n{text}'}],p)
                if normalized and re.search(r'[\u0980-\u09ff]',normalized):
                    match_text=normalized
                    cache_db=db(); cache_db.execute('INSERT OR REPLACE INTO input_translation_cache(question,translation,created) VALUES(?,?,?)',(key,norm(normalized),time.time())); cache_db.commit(); cache_db.close()
            photo_requested=('photo' in profile_intents(match_text))
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
                local=(romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            if x.language=='bn':
                answer=local; provider='Original bot knowledge'
            else:
                target_language={'hi':'Hindi in Devanagari script','en':'simple natural English'}[x.language]
                translated,_=await ask_provider([{'role':'user','content':f'Translate the following Bengali answer into natural {target_language}. Preserve its exact meaning, names and emojis. Return only the translation:\n{local}'}],p)
                if translated: answer=translated; provider='Translated bot knowledge'
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']} ]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
            if bool(u['adult']):
                answer,provider=await ask_provider(msgs,p,romantic=True)
            else:
                answer,provider=await ask_provider(msgs,p)
        if not answer:
            answer={'bn':'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?','hi':'हम्म, मैं तुम्हारी बात समझना चाहती हूँ 😊 थोड़ा और बताओ?','en':'I’d like to understand you better 😊 Could you tell me a little more?'}[x.language]
            provider='Offline fallback'
    out=db()
    image_index=None
    if photo_requested and provider!='Safety':
        state=out.execute('SELECT next_index FROM photo_state WHERE user_id=? AND character_id=?',(x.user_id,cid)).fetchone()
        image_index=int(state['next_index'])%10 if state else 0
        out.execute('INSERT INTO photo_state(user_id,character_id,next_index) VALUES(?,?,?) ON CONFLICT(user_id,character_id) DO UPDATE SET next_index=excluded.next_index',(x.user_id,cid,(image_index+1)%10))
    out.execute('INSERT INTO messages(user_id,character_id,role,content,created,image_character,image_index) VALUES(?,?,?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time(),cid if image_index is not None else None,image_index))
    if provider in ('Original bot knowledge','Translated bot knowledge','Saved answer'):
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider=='Offline fallback': out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int):
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.execute('DELETE FROM reminder_state WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
class ModeUpdate(BaseModel):
    adult:bool

@app.get('/api/mode/{user_id}')
def get_mode(user_id:str):
    c=db(); row=c.execute('SELECT adult FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'adult_mode':bool(row['adult'])}

@app.put('/api/mode/{user_id}')
def update_mode(user_id:str,x:ModeUpdate):
    c=db(); cur=c.execute("UPDATE users SET adult=?,mode=? WHERE id=?",(1 if x.adult else 0,'adult' if x.adult else 'friend',user_id)); c.commit(); c.close()
    if not cur.rowcount: raise HTTPException(404,'Profile not found')
    return {'ok':True,'adult_mode':x.adult}

@app.get('/api/reminder/{user_id}/{character_id}')
async def get_reminder(user_id:str,character_id:int,language:str='bn'):
    if character_id not in range(5): raise HTTPException(400,'Invalid character')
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
def get_profile(user_id:str):
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(user_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'Profile not found')
    return {'name':row['name'] or 'বন্ধু'}

@app.put('/api/profile/{user_id}')
def update_profile(user_id:str,x:ProfileUpdate):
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
def delete_account(user_id:str):
    c=db()
    c.execute('DELETE FROM messages WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM users WHERE id=?',(user_id,))
    c.execute('DELETE FROM photo_state WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM unknown WHERE user_id=?',(user_id,))
    c.execute('DELETE FROM reminder_state WHERE user_id=?',(user_id,))
    c.commit(); c.close()
    return {'ok':True,'deleted':True}
