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
DB=BASE.parent/'data'/'maya.db'; DB.parent.mkdir(exist_ok=True)
PROFILES=json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))
V18=json.loads((BASE/'v18_data.json').read_text(encoding='utf-8'))
CHARS=PROFILES.get('characters',[])
BOYS=['আরিয়ান','রোহান','অর্ণব','সায়ন','রাহুল']
ALL_CHARS=CHARS+[{'id':5+i,'name':n,'age':None,'city':'','gender':'boy'} for i,n in enumerate(BOYS)]

app=FastAPI(title='মায়াবন্ধন', version='1.0.0')
app.mount('/static',StaticFiles(directory=str(BASE/'static')),name='static')

def norm(s):
    s=unicodedata.normalize('NFC',s.lower())
    s=re.sub(r"[?!.,;:।'\"()…*~\-_/\\]+",' ',s)
    return ' '.join(s.split())

def init_db():
    con=sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS qa (key TEXT NOT NULL, answer TEXT NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_qa_key ON qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, mode TEXT, character_id INTEGER, adult INTEGER DEFAULT 0, created REAL)')
    con.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, role TEXT, content TEXT, created REAL)')
    cols=[r[1] for r in con.execute('PRAGMA table_info(messages)').fetchall()]
    if 'character_id' not in cols: con.execute('ALTER TABLE messages ADD COLUMN character_id INTEGER NOT NULL DEFAULT 0')
    con.execute('CREATE TABLE IF NOT EXISTS unknown (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, content TEXT, created REAL)')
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
    con.close()
init_db()

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def qa_answer(text):
    key=norm(text)
    if not key: return None
    c=db(); rows=c.execute('SELECT answer FROM qa WHERE key=? ORDER BY random() LIMIT 1',(key,)).fetchall(); c.close()
    if rows: return rows[0]['answer']
    # conservative fuzzy fallback for common short keys; avoid costly scans
    if len(key)>3:
        c=db(); rows=c.execute('SELECT key,answer FROM qa WHERE key LIKE ? LIMIT 25',('%'+key[:max(3,min(8,len(key))) ]+'%',)).fetchall(); c.close()
        if rows: return random.choice(rows)['answer']
    return None

def profile_context(cid):
    return next((x for x in ALL_CHARS if x.get('id')==cid),None)

def profile_reply(text, cid):
    p=profile_context(cid)
    if not p: return None
    t=norm(text)
    # Find the best matching profile facts and return one of its original answers.
    topics=p.get('topics',{}); persona=p.get('persona',{}); family=p.get('family',{})
    groups={**topics,**persona,**family}
    rules={
      'name':['তোমার নাম','তোর নাম','your name','who are you','তুমি কে'],
      'age':['বয়স','boyos','age'], 'city':['কোথায় থাকো','কোথায় বাড়ি','where do you live','বাসা কোথায়'],
      'family':['পরিবার','বাড়িতে কারা','family'], 'father':['বাবা','father'], 'mother':['মা','mother'],
      'brother':['ভাই','brother'], 'sister':['দিদি','বোন','sister'], 'job':['কি করো','পড়াশোনা','study','কাজ করো'],
      'hobby':['শখ','hobby'], 'food':['প্রিয় খাবার','খাবার','food'], 'color':['প্রিয় রং','color'],
      'song':['গান','song'], 'birthday':['জন্মদিন','birthday'], 'pet':['পোষা','বিড়াল','pet'],
      'marriage':['বিয়ে','marriage'], 'partner':['পছন্দের ছেলে','পছন্দের মানুষ','partner']}
    for k,words in rules.items():
        if any(norm(w) in t for w in words):
            if k=='name': return f'আমি {p.get("name","")} 😊'
            if k=='age': return f'আমার বয়স {p.get("age","?")} বছর 😊'
            if k=='city': return f'আমি {p.get("city","")} থাকি 😊'
            arr=groups.get(k)
            if isinstance(arr,list) and arr: return random.choice(arr)
    return None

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
            if not k: continue
            try:
                msgs=[{'role':'system','content':prompt}]+messages[-12:]
                r=await client.post(url,headers={'Authorization':'Bearer '+k,'Content-Type':'application/json'},json={'model':model,'messages':msgs,'temperature':0.8,'max_tokens':350})
                if r.status_code==200:
                    out=r.json()['choices'][0]['message']['content'].strip()
                    if out:return out,label
            except Exception: pass
        key=os.getenv('COHERE_API_KEY','').strip()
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
    character_id:int=0
    adult:bool=False
class Chat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=4)
    language:str=Field(default='bn',pattern=r'^(bn|hi|en)$')
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'age':x.get('age'),'city':x.get('city',''),'gender':'girl','image':'/static/photos/avatars.webp'} for x in CHARS]
@app.post('/api/setup')
def setup(x:Setup):
    mode='romantic' if x.mode=='romantic' and x.adult else 'friend'
    c=db(); c.execute('INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,mode=excluded.mode,character_id=excluded.character_id,adult=excluded.adult',(x.user_id,x.name.strip() or 'বন্ধু',mode,x.character_id,int(x.adult),time.time())); c.commit(); c.close()
    return {'ok':True,'mode':mode}
@app.post('/api/chat')
async def chat(x:Chat):
    c=db(); u=c.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u:
        c.close()
        raise HTTPException(400,'প্রথমে অ্যাপটি খুলে আবার চেষ্টা করো।')
    cid=x.character_id
    p=profile_context(cid)
    text=x.text.strip()
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'user',text,time.time()))
    hist=c.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 12',(x.user_id,cid)).fetchall()
    c.commit(); c.close()
    if re.search(r'\b(suicide|kill myself|want to die|মরে যেতে চাই|আত্মহত্যা)\b',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। তুমি একা নও—এখনই কাছের বিশ্বস্ত কাউকে জানাও। যদি নিজেকে আঘাত করার আশঙ্কা থাকে, স্থানীয় জরুরি পরিষেবা বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি তোমার কথা শুনছি।'
        provider='Safety'
    else:
        uname=(u['name'] or 'বন্ধু').strip()
        answer=None
        provider=None
        if x.language=='bn':
            if re.search(r'(আমার নাম|amar nam|my name is|what is my name|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
                answer=f'তোমার নাম {uname} 😊 মনে রাখলাম।'
                provider='Local memory'
            else:
                answer=profile_reply(text,cid) or qa_answer(text)
                provider='Local knowledge' if answer else None
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs:
                msgs[-1]['content']=f"[User name: {uname}; mode: {u['mode']}]\n"+msgs[-1]['content']
            msgs.insert(0,{'role':'user','content':'[Reply entirely in '+{'bn':'Bengali','hi':'Hindi','en':'English'}[x.language]+'.]'})
            answer,provider=await ask_provider(msgs,p)
        if not answer:
            answer={'bn':'হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?','hi':'हम्म, मैं तुम्हारी बात समझना चाहती हूँ 😊 थोड़ा और बताओ?','en':'I’d like to understand you better 😊 Could you tell me a little more?'}[x.language]
            provider='Offline fallback'
    c=db()
    c.execute('INSERT INTO messages(user_id,character_id,role,content,created) VALUES(?,?,?,?,?)',(x.user_id,cid,'assistant',answer,time.time()))
    if provider=='Offline fallback':
        c.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    c.commit(); c.close()
    return {'reply':answer,'provider':provider}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int):
    c=db(); rows=c.execute('SELECT role,content,created FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 100',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}/{character_id}')
def clear_history(user_id:str,character_id:int):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=? AND character_id=?',(user_id,character_id)); c.commit(); c.close(); return {'ok':True}
@app.get('/api/admin/stats')
def stats(x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'): raise HTTPException(403,'Admin authentication failed')
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result
)
    text:str=Field(min_length=1,max_length=4000)

@app.get('/health')
def health():
    return {'ok': True, 'app': 'Mayabandhan'}

@app.get('/')
def home(): return FileResponse(BASE/'static'/'index.html')
@app.get('/api/characters')
def characters():
    return [{'id':x['id'],'name':x['name'],'age':x.get('age'),'city':x.get('city',''),'gender':x.get('gender','girl'),'image':f"/static/photos/{'b' if x['id']>=5 else 'g'}{x['id'] if x['id']<5 else x['id']-5}.webp"} for x in ALL_CHARS]
@app.post('/api/setup')
def setup(x:Setup):
    mode='romantic' if x.mode=='romantic' and x.adult else 'friend'
    c=db(); c.execute('INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,mode=excluded.mode,character_id=excluded.character_id,adult=excluded.adult',(x.user_id,x.name.strip() or 'বন্ধু',mode,x.character_id,int(x.adult),time.time())); c.commit(); c.close()
    return {'ok':True,'mode':mode}
@app.post('/api/chat')
async def chat(x:Chat):
    c=db(); u=c.execute('SELECT * FROM users WHERE id=?',(x.user_id,)).fetchone()
    if not u: c.close(); raise HTTPException(400,'প্রথমে প্রোফাইল সেটআপ করো।')
    text=x.text.strip(); c.execute('INSERT INTO messages(user_id,role,content,created) VALUES(?,?,?,?)',(x.user_id,'user',text,time.time()))
    hist=c.execute('SELECT role,content FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 12',(x.user_id,)).fetchall(); c.commit(); c.close()
    cid=u['character_id']; p=profile_context(cid)
    if re.search(r'\b(suicide|kill myself|want to die|মরে যেতে চাই|আত্মহত্যা)\b',text,re.I):
        answer='তোমার কথা শুনে খারাপ লাগছে। তুমি একা নও—এখনই কাছের বিশ্বস্ত কাউকে জানাও। যদি নিজেকে আঘাত করার আশঙ্কা থাকে, স্থানীয় জরুরি পরিষেবা বা নিকটস্থ হাসপাতালে যোগাযোগ করো। আমি তোমার কথা শুনছি।'; provider='Safety'
    else:
        # User-name memory and selected character mode are applied before general matching.
        uname=(u['name'] or 'বন্ধু').strip()
        if re.search(r'(আমার নাম|amar nam|my name is|what is my name|আমাকে কী নামে ডাকবে|আমাকে কি নামে ডাকবে)',text,re.I):
            answer=f'তোমার নাম {uname} 😊 মনে রাখলাম।'; provider='Local memory'
        else:
            answer=profile_reply(text,cid) or qa_answer(text); provider='Local knowledge' if answer else None
        if not answer:
            msgs=[{'role':r['role'],'content':r['content']} for r in reversed(hist)]
            if msgs: msgs[-1]['content']=f"[ব্যবহারকারীর নাম: {uname}; কথোপকথন মোড: {u['mode']}]\n"+msgs[-1]['content']
            answer,provider=await ask_provider(msgs,p)
        if not answer:
            answer='হুম, তোমার কথাটা বুঝতে চাইছি 😊 আরেকটু খুলে বলবে?'
            provider='Offline fallback'
    c=db(); c.execute('INSERT INTO messages(user_id,role,content,created) VALUES(?,?,?,?)',(x.user_id,'assistant',answer,time.time()))
    if provider=='Offline fallback': c.execute('INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)',(x.user_id,text,time.time()))
    c.commit(); c.close()
    return {'reply':answer,'provider':provider}
@app.get('/api/history/{user_id}')
def history(user_id:str):
    c=db(); rows=c.execute('SELECT role,content,created FROM messages WHERE user_id=? ORDER BY id DESC LIMIT 60',(user_id,)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))
@app.delete('/api/history/{user_id}')
def clear_history(user_id:str):
    c=db(); c.execute('DELETE FROM messages WHERE user_id=?',(user_id,)); c.commit(); c.close(); return {'ok':True}
@app.get('/api/admin/stats')
def stats(x_admin_key:Optional[str]=Header(default=None)):
    if not os.getenv('ADMIN_PASSWORD') or x_admin_key!=os.getenv('ADMIN_PASSWORD'): raise HTTPException(403,'Admin authentication failed')
    c=db(); result={'users':c.execute('SELECT count(*) FROM users').fetchone()[0],'messages':c.execute('SELECT count(*) FROM messages').fetchone()[0],'unknown':c.execute('SELECT count(*) FROM unknown').fetchone()[0],'qa_records':c.execute('SELECT count(*) FROM qa').fetchone()[0]}; c.close(); return result
