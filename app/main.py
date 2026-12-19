import os, re, json, random, sqlite3, time, unicodedata
from pathlib import Path
from typing import Optional
import httpx
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

BASE=Path(__file__).resolve().parent
load_dotenv(BASE.parent/'.env')
DB=Path(os.getenv('DATA_DIR',str(BASE.parent/'data')))/'maya.db'; DB.parent.mkdir(parents=True,exist_ok=True)
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
V18=json.loads((BASE/'v18_data.json').read_text(encoding='utf-8'))
CHARS=PROFILES.get('characters',[])
BOYS=['আরিয়ান','রোহান','অর্ণব','সায়ন','রাহুল']
ALL_CHARS=CHARS+[{'id':5+i,'name':n,'age':None,'city':'','gender':'boy'} for i,n in enumerate(BOYS)]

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
    con=sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_key ON qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, mode TEXT, character_id INTEGER, adult INTEGER DEFAULT 0, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, character_id INTEGER NOT NULL DEFAULT 0, role TEXT, content TEXT, created REAL, image_character INTEGER, image_index INTEGER)')
    cols=[r[1] for r in con.execute('PRAGMA table_info(messages)').fetchall()]
    if 'character_id' not in cols: con.execute('ALTER TABLE messages ADD COLUMN character_id INTEGER NOT NULL DEFAULT 0')
    if 'image_character' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_character INTEGER')
    if 'image_index' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_index INTEGER')
    con.execute('CREATE TABLE IF NOT EXISTS photo_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, next_index INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS unknown (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, content TEXT, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS answer_cache (character_id INTEGER NOT NULL, language TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL, PRIMARY KEY(character_id,language,question))')
    con.execute('CREATE TABLE IF NOT EXISTS learned_match (question TEXT PRIMARY KEY, qa_key TEXT NOT NULL)')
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
        rp=BASE/'romantic100.txt'
        if rp.exists():
            for raw in rp.read_text(encoding='utf-8',errors='ignore').splitlines():
                if '||' in raw:
                    q,a=raw.split('||',1)
                    if q.strip() and a.strip(): con.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(norm(q),a.strip()))
        con.commit()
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
    keys=[r[0] for r in c.execute('SELECT DISTINCT key FROM qa').fetchall()]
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
    own_photo=flags.get('me') and not flags.get('you') and flags.get('photo')
    if not own_photo and flags.get('photo') and (flags.get('give') or flags.get('show') or flags.get('you')):
        result.append('photo')
    return list(dict.fromkeys(result))

def profile_reply(text, cid):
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
            choices=group.get('friendly',[]) if key=='relationship' else group
            if choices and isinstance(choices,list): parts.append(random.choice(choices))
    return ' '.join(parts) if parts else None


SYSTEM="তুমি মায়াবন্ধন অ্যাপের একজন উষ্ণ, বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী। ব্যবহারকারীর ভাষা (বাংলা, Romanized Bengali, হিন্দি বা ইংরেজি) অনুসরণ করবে। ছোট, স্বাভাবিক ও সম্মানজনক উত্তর দেবে। নিজেকে বাস্তব মানুষ বলে দাবি করবে না; তুমি ভার্চুয়াল চরিত্র। ব্যবহারকারী না চাইলে অতিরিক্ত রোমান্টিক হবে না। যৌন স্পষ্ট কনটেন্ট তৈরি করবে না। ব্যবহারকারী অপ্রাপ্তবয়স্ক বা বয়স অজানা হলে কথোপকথন বন্ধুত্বপূর্ণ ও অযৌন রাখবে। আত্মহানির ইঙ্গিত পেলে সহানুভূতিশীল হও এবং জরুরি সহায়তা/বিশ্বস্ত মানুষের সঙ্গে যোগাযোগ করতে বলো।"

async def ask_provider(messages, character):
    context=f"চরিত্র: {character.get('name','সঙ্গী')}। প্রোফাইল তথ্য: {json.dumps(character,ensure_ascii=False)[:7000]}" if character else ''
    prompt=SYSTEM+'\n'+context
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
    mode:str=Field(default='friend')
    character_id:int=Field(default=0,ge=0,le=9)
    adult:bool=False
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=9)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'age':x.get('age'),'city':x.get('city',''),'bio':(x.get('persona',{}).get('about') or [''])[0] if x.get('gender')!='boy' else 'বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী','gender':x.get('gender','girl'),'image':'/static/photos/avatars.webp' if x.get('gender')!='boy' else ''} for x in ALL_CHARS]
@app.post('/api/setup')
def setup(x:Setup):
    if x.character_id not in range(10): raise HTTPException(400,'Invalid character')
    if x.mode not in ('friend','romantic'): raise HTTPException(400,'Invalid mode')
    mode='romantic' if x.mode=='romantic' and x.adult else 'friend'
    c=db(); c.execute('INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,mode=excluded.mode,character_id=excluded.character_id,adult=excluded.adult',(x.user_id,x.name.strip() or 'বন্ধু',mode,x.character_id,int(x.adult),time.time())); c.commit(); c.close()
    return {'ok':True,'mode':mode,'gender':('boy' if x.character_id>=5 else 'girl')}
@app.post('/api/chat')
async def chat(x:Chat):
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=(cid<5 and 'photo' in profile_intents(text))
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 10',(x.user_id,cid)).fetchall()
    cached=user_db.execute('SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=?',(cid,x.language,key)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'(suicide|kill myself|want to die|morte chai|bachte icche kore na|atmohotta|আত্মহত্যা|মরে যেতে চাই|বাঁচতে ইচ্ছে করে না|जीने का मन नहीं|आत्महत्या)',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। এখনই কাছের বিশ্বস্ত কাউকে পাশে ডাকো। ভারতে Tele-MANAS 14416 নম্বরে কথা বলতে পারো; তাৎক্ষণিক বিপদে 112 বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি শুনছি।'
        provider='Safety'
    elif re.search(r'(?:\b(?:sex|sexy|nude|nudes|porn|xxx|fuck|boobs|chod|madarchod|bhenchod)\b|সেক্স|চোদ|নগ্ন|সহবাস|लिंग|सेक्स|नग्न)',text,re.I):
        answer='এই ধরনের যৌন বা অশালীন কথোপকথনে আমি অংশ নিই না। অন্য কিছু নিয়ে গল্প করি?'
        provider='Safety'
    elif re.search(r"(?:\b(?:i am|i'm|ami|amar boyos|amar age)\D{0,4}(?:1[0-7]|[7-9])\s*(?:bochor|bosor|years?|yrs|yo)\b|(?:আমার বয়স|আমার বয়স|আমি)\D{0,4}(?:১[০-৭]|[০-৯]|1[0-7]|[7-9])\s*(?:বছর|years?)|\b(?:i am|i'm)\s+(?:1[0-7]|[7-9])\b)",text,re.I):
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
            # Photo requests use the original bot's character-photo intent.
            photo_requested=(cid<5 and 'photo' in profile_intents(text))
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                # Always use the original Bengali and Romanized-Bengali knowledge base,
                # then translate the matched answer into the currently selected UI language.
                local=profile_reply(text,cid) or qa_answer(text)
        if local:
            if x.language=='bn':
                answer=local; provider='Original bot knowledge'
            else:
                target_language={'hi':'Hindi','en':'English'}[x.language]
                translated,_=await ask_provider([{'role':'user','content':f'Translate the following Bengali answer into natural {target_language}. Preserve its exact meaning, names and emojis. Return only the translation:\n{local}'}],p)
                if translated: answer=translated; provider='Translated bot knowledge'
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']} ]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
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
    if provider!='Safety':
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider=='Offline fallback': out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int):
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
@app.get('/api/admin/stats')
def stats(x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'): raise HTTPException(403,'Admin authentication failed')
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    return {'ok':True,'question':key,'answers_for_question':count}
)
    character_id:int=Field(default=0,ge=0,le=9)
    adult:bool=False
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=9)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'age':x.get('age'),'city':x.get('city',''),'bio':(x.get('persona',{}).get('about') or [''])[0] if x.get('gender')!='boy' else 'বন্ধুত্বপূর্ণ ভার্চুয়াল সঙ্গী','gender':x.get('gender','girl'),'image':'/static/photos/avatars.webp' if x.get('gender')!='boy' else ''} for x in ALL_CHARS]
@app.post('/api/setup')
def setup(x:Setup):
    mode='romantic' if x.mode=='romantic' and x.adult else 'friend'
    c=db(); c.execute('INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=CASE WHEN users.name IS NULL OR length(users.name)=0 THEN excluded.name ELSE users.name END,mode=excluded.mode,character_id=excluded.character_id,adult=excluded.adult',(x.user_id,x.name.strip() or 'বন্ধু',mode,x.character_id,int(x.adult),time.time())); c.commit(); c.close()
    return {'ok':True,'mode':mode,'gender':('boy' if x.character_id>=5 else 'girl')}
@app.post('/api/chat')
async def chat(x:Chat):
    user_db=db(); u=user_db.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        user_db.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id; p=profile_context(cid); text=x.text.strip(); key=norm(text); photo_requested=(cid<5 and 'photo' in profile_intents(text))
    user_db.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 10',(x.user_id,cid)).fetchall()
    cached=user_db.execute('SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=?',(cid,x.language,key)).fetchone()
    user_db.commit(); user_db.close()
    if re.search(r'\b(suicide|kill myself|want to die|মরে যেতে চাই|আত্মহত্যা)\b',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। তুমি একা নও—এখনই কাছের বিশ্বস্ত কাউকে জানাও। যদি নিজেকে আঘাত করার আশঙ্কা থাকে, স্থানীয় জরুরি পরিষেবা বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি তোমার কথা শুনছি।'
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
            # Photo requests use the original bot's character-photo intent.
            photo_requested=(cid<5 and 'photo' in profile_intents(text))
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                # Always use the original Bengali and Romanized-Bengali knowledge base,
                # then translate the matched answer into the currently selected UI language.
                local=profile_reply(text,cid) or qa_answer(text)
        if local:
            if x.language=='bn':
                answer=local; provider='Original bot knowledge'
            else:
                target_language={'hi':'Hindi','en':'English'}[x.language]
                translated,_=await ask_provider([{'role':'user','content':f'Translate the following Bengali answer into natural {target_language}. Preserve its exact meaning, names and emojis. Return only the translation:\n{local}'}],p)
                if translated: answer=translated; provider='Translated bot knowledge'
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']} ]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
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
    if provider!='Safety':
        out.execute('INSERT OR REPLACE INTO answer_cache(character_id,language,question,answer,provider,created) VALUES(?,?,?,?,?,?)',(cid,x.language,key,answer,provider,time.time()))
    if provider=='Offline fallback': out.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    out.commit(); out.close()
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int):
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
@app.get('/api/admin/stats')
def stats(x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'): raise HTTPException(403,'Admin authentication failed')
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result


@app.get('/api/admin/unknown')
def admin_unknown(limit:int=100,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
    c=db()
    rows=c.execute('SELECT id,user_id,content,created FROM unknown ORDER BY id DESC LIMIT ?', (max(1,min(limit,500)),)).fetchall()
    c.close()
    return [dict(r) for r in rows]

class AdminAnswer(BaseModel):
    question:str=Field(min_length=1,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/answers')
def admin_add_answer(x:AdminAnswer,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
    key=norm(x.question)
    c=db()
    c.execute('INSERT INTO qa(key,answer) VALUES(?,?)',(key,x.answer.strip()))
    c.execute('INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)',(key,key))
    c.commit()
    count=c.execute('SELECT count(*) FROM qa WHERE key=?',(key,)).fetchone()[0]
    c.close()
    return {'ok':True,'question':key,'answers_for_question':count}


class AdminReview(BaseModel):
    answer:str=Field(min_length=1,max_length=4000)

@app.post('/api/admin/unknown/{item_id}/approve')
def approve_unknown(item_id:int,x:AdminReview,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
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
    return {'ok':True,'question':key,'answers_for_question':total}

@app.delete('/api/admin/unknown/{item_id}')
def reject_unknown(item_id:int,x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'):
        raise HTTPException(403,'Admin authentication failed')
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
    c.commit(); c.close()
    return {'ok':True,'deleted':True}
