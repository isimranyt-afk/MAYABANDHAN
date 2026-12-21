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
BOYS=['আরফাজ','ফিরদৌস','রফিজুল','আলিম','শামিম','রিপন','শাহিন','ইমরান','ব্যঙ্গোল','আকরাম']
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
    con.execute('CREATE TABLE IF NOT EXISTS auth_attempts (identity TEXT NOT NULL, attempted REAL NOT NULL)')
    con.execute('CREATE INDEX IF NOT EXISTS idx_auth_attempts_time ON auth_attempts(identity,attempted)')
    con.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, character_id INTEGER NOT NULL DEFAULT 0, role TEXT, content TEXT, created REAL, image_character INTEGER, image_index INTEGER, session_id TEXT NOT NULL DEFAULT "")')
    cols=[r[1] for r in con.execute('PRAGMA table_info(messages)').fetchall()]
    if 'session_id' not in cols: con.execute("ALTER TABLE messages ADD COLUMN session_id TEXT NOT NULL DEFAULT ''")
    if 'character_id' not in cols: con.execute('ALTER TABLE messages ADD COLUMN character_id INTEGER NOT NULL DEFAULT 0')
    if 'image_character' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_character INTEGER')
    if 'image_index' not in cols: con.execute('ALTER TABLE messages ADD COLUMN image_index INTEGER')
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
    seed=BASE/'multilingual_qa_2500.jsonl'
    if seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',('multilingual_qa_2500',)).fetchone():
        batch=[]
        for raw in seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                if q and lang in ('bn','hi','en') and answer: batch.append((lang,q,answer))
            except Exception: continue
        con.executemany('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',batch)
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',('multilingual_qa_2500',time.time()))
        con.commit()
    # Add-on conversational pack: imported once and deduplicated against all existing
    # multilingual rows so redeploys never create duplicate question entries.
    extra_seed=BASE/'multilingual_qa_additional.jsonl'
    if extra_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',('multilingual_qa_additional',)).fetchone():
        extra_batch=[]; extra_seen=set()
        for raw in extra_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if q and lang in ('bn','hi','en') and answer and marker not in extra_seen:
                    extra_seen.add(marker); extra_batch.append((lang,q,answer))
            except Exception: continue
        for lang,q,answer in extra_batch:
            con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?)',(lang,q,answer,lang,q))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',('multilingual_qa_additional',time.time()))
        con.commit()
    # Second expansion: romance, adult sexual-health education, and food Q&A.
    expansion_seed=BASE/'multilingual_qa_expansion_02.jsonl'
    if expansion_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',('multilingual_qa_expansion_02',)).fetchone():
        expansion_batch=[]; expansion_seen=set()
        for raw in expansion_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if q and lang in ('bn','hi','en') and answer and marker not in expansion_seen:
                    expansion_seen.add(marker); expansion_batch.append((lang,q,answer))
            except Exception: continue
        for lang,q,answer in expansion_batch:
            con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?)',(lang,q,answer,lang,q))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',('multilingual_qa_expansion_02',time.time()))
        con.commit()
    # Third expansion: adult relationship, consent, and sexual-wellness Q&A.
    expansion_seed_03=BASE/'multilingual_qa_expansion_03.jsonl'
    if expansion_seed_03.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',('multilingual_qa_expansion_03',)).fetchone():
        expansion_batch_03=[]; expansion_seen_03=set()
        for raw in expansion_seed_03.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if q and lang in ('bn','hi','en') and answer and marker not in expansion_seen_03:
                    expansion_seen_03.add(marker); expansion_batch_03.append((lang,q,answer))
            except Exception: continue
        for lang,q,answer in expansion_batch_03:
            con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?)',(lang,q,answer,lang,q))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',('multilingual_qa_expansion_03',time.time()))
        con.commit()
    # Fourth expansion: additional multilingual, adult-only consensual relationship conversation pack.
    expansion_seed_04=BASE/'multilingual_qa_expansion_04.jsonl'
    if expansion_seed_04.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',('multilingual_qa_expansion_04',)).fetchone():
        expansion_batch_04=[]; expansion_seen_04=set()
        for raw in expansion_seed_04.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if q and lang in ('bn','hi','en') and answer and marker not in expansion_seen_04:
                    expansion_seen_04.add(marker); expansion_batch_04.append((lang,q,answer))
            except Exception: continue
        for lang,q,answer in expansion_batch_04:
            con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',('multilingual_qa_expansion_04',time.time()))
        con.commit()
    con.execute('CREATE INDEX IF NOT EXISTS idx_romantic_key ON romantic_qa(key)')
    con.execute('CREATE TABLE IF NOT EXISTS reminder_state (user_id TEXT NOT NULL, character_id INTEGER NOT NULL, sent_at REAL NOT NULL, PRIMARY KEY(user_id,character_id))')
    con.execute('CREATE TABLE IF NOT EXISTS input_translation_cache (question TEXT PRIMARY KEY, translation TEXT NOT NULL, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS learned_match (question TEXT PRIMARY KEY, qa_key TEXT NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_auth (id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL, updated REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS admin_drafts (id INTEGER PRIMARY KEY AUTOINCREMENT, unknown_id INTEGER, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT, created REAL NOT NULL)')
    con.execute('CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL)')
    # Import the bundled legacy Q&A files once even when the QA table already
    # contains older rows. Keep existing records and skip normalized duplicates.
    legacy_seed_name='legacy_list_files_v2'
    if not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(legacy_seed_name,)).fetchone():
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
                        for k in keys:
                            con.execute('INSERT INTO qa(key,answer) SELECT ?,? WHERE NOT EXISTS (SELECT 1 FROM qa WHERE key=? AND answer=?)',(k,ans,k,ans))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(legacy_seed_name,time.time()))
        con.commit()
    # Third expansion: Bengali, Romanized Bengali, Romanized Hindi, and English prompts.
    # Import once and skip exact duplicates already present in either QA table.
    expansion3_name='multilingual_qa_expansion_03'
    if not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(expansion3_name,)).fetchone():
        expansion3_seen=set(); expansion3_added=0
        for part in range(1,9):
            expansion3_seed=BASE/f'multilingual_qa_expansion_03_{part}.jsonl'
            if not expansion3_seed.exists(): continue
            batch=[]
            for raw in expansion3_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in expansion3_seen: continue
                    expansion3_seen.add(marker)
                    if con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,q)).fetchone(): continue
                    if con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(q,)).fetchone(): continue
                    batch.append((lang,q,answer))
                except Exception: continue
            for lang,q,answer in batch:
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                expansion3_added+=cur.rowcount
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(expansion3_name,time.time()))
        con.commit()
        print('Imported multilingual expansion 03:',expansion3_added)
    # Reconcile the expansion once more after legacy QA has been loaded.
    # This repairs databases that performed the first import before legacy rows existed.
    expansion3_reconcile='multilingual_qa_expansion_03_reconcile'
    if not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(expansion3_reconcile,)).fetchone():
        reconcile_added=0; reconcile_removed=0; reconcile_seen=set()
        for part in range(1,9):
            expansion3_seed=BASE/f'multilingual_qa_expansion_03_{part}.jsonl'
            if not expansion3_seed.exists(): continue
            for raw in expansion3_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in reconcile_seen: continue
                    reconcile_seen.add(marker)
                    if lang=='bn' and con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(q,)).fetchone():
                        cur=con.execute('DELETE FROM multilingual_qa WHERE language=? AND key=?',(lang,q))
                        reconcile_removed+=cur.rowcount
                        continue
                    if not con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,q)).fetchone():
                        con.execute('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',(lang,q,answer))
                        reconcile_added+=1
                except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(expansion3_reconcile,time.time()))
        con.commit()
        print('Reconciled multilingual expansion 03:',reconcile_added,'added,',reconcile_removed,'duplicates removed')
    # Fifth expansion: 5,000 everyday romantic partner conversations in Bengali,
    # Romanized Bengali, Hindi, and English. Import once and skip existing keys.
    daily_seed=BASE/'multilingual_qa_daily_romance_5000.jsonl'
    daily_name='multilingual_qa_daily_romance_5000'
    if daily_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(daily_name,)).fetchone():
        daily_seen=set(); daily_added=0
        for raw in daily_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if not q or lang not in ('bn','hi','en') or not answer or marker in daily_seen: continue
                daily_seen.add(marker)
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                daily_added+=cur.rowcount
            except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(daily_name,time.time()))
        con.commit()
        print('Imported daily romantic conversation pack:',daily_added)

    # Sixth expansion: 5,000 additional multilingual conversational examples.
    # Includes Bengali script, Romanized Bengali, Hindi script, Romanized Hindi, and English.
    conversation_seed=BASE/'multilingual_qa_conversation_expansion_5000.jsonl'
    conversation_name='multilingual_qa_conversation_expansion_5000'
    if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(conversation_name,)).fetchone():
        conversation_seen=set(); conversation_added=0
        for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                conversation_seen.add(marker)
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                conversation_added+=cur.rowcount
            except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(conversation_name,time.time()))
        con.commit()
        print('Imported multilingual conversation expansion:',conversation_added)

    # Seventh expansion: 10,000 additional multilingual conversation examples.
    # Bengali script, Roman Bangla, Hindi script, Roman Hindi, and English.
    for conversation_file, migration_key in (
        ('multilingual_conversation_expansion_10000_part1.jsonl','multilingual_conversation_expansion_10000_part1'),
        ('multilingual_conversation_expansion_10000_part2.jsonl','multilingual_conversation_expansion_10000_part2'),
        ('multilingual_conversation_expansion_10000_part3.jsonl','multilingual_conversation_expansion_10000_part3'),
        ('multilingual_conversation_expansion_10000_part4.jsonl','multilingual_conversation_expansion_10000_part4'),
        ('multilingual_conversation_expansion_10000_part5.jsonl','multilingual_conversation_expansion_10000_part5'),
        ('multilingual_conversation_expansion_10000_part6.jsonl','multilingual_conversation_expansion_10000_part6'),
        ('multilingual_conversation_expansion_10000_part7.jsonl','multilingual_conversation_expansion_10000_part7'),
        ('multilingual_conversation_expansion_10000_part8.jsonl','multilingual_conversation_expansion_10000_part8'),
        ('multilingual_conversation_expansion_10000_part9.jsonl','multilingual_conversation_expansion_10000_part9'),
        ('multilingual_conversation_expansion_10000_part10.jsonl','multilingual_conversation_expansion_10000_part10'),
        ('multilingual_conversation_expansion_10000_part11.jsonl','multilingual_conversation_expansion_10000_part11'),
        ('multilingual_conversation_expansion_10000_part12.jsonl','multilingual_conversation_expansion_10000_part12'),
    ):
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Eighth expansion: 10,000 new contextual multilingual conversation examples.
    # Each part is imported once; normalized duplicate keys already in either QA table are skipped.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v2_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v2_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Ninth expansion: another 10,000 fresh contextual conversations across everyday topics.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v3_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v3_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Tenth expansion: fresh 10,000 everyday, learning, social and personal conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v4_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v4_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Eleventh expansion: 10,000 fresh practical-life and skill-building conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v5_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v5_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Twelfth expansion: 10,000 fresh finance, lifestyle, community and learning conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v6_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v6_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Thirteenth expansion: 10,000 fresh wellbeing, safety, work and daily-life conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v7_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v7_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Fourteenth expansion: 10,000 fresh civic, professional, science and practical-life conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v8_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v8_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Fifteenth expansion: 10,000 fresh multilingual adult relationship and emotional conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v9_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v9_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Sixteenth expansion: 10,000 fresh boyfriend-girlfriend conversations in five language/script styles.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v10_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v10_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Seventeenth expansion: 10,000 additional, newly generated contextual multilingual conversations.
    # This is additive only; existing datasets and migrations are left unchanged.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v11_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v11_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)

    # Eighteenth expansion: 10,000 additional contextual conversations in five language/script styles.
    # Additive-only import; normalized duplicates in either existing QA table are skipped.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v12_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v12_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)

    # Additive multilingual mini-pack: 10 fresh questions per active language,
    # with Romanized aliases and two distinct saved answers per question.
    addon_path=BASE/'multilingual_addon_qa_romance_300.json'
    addon_migration='multilingual_addon_qa_romance_300_v1'
    if addon_path.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(addon_migration,)).fetchone():
        try:
            addon=json.loads(addon_path.read_text(encoding='utf-8'))
            addon_added=0
            for item in addon.get('qa',[]):
                lang=item.get('l'); questions=[item.get('q','')]+list(item.get('aliases',[]))
                answers=[item.get('a','').strip(),item.get('alternate_answer','').strip()]
                if lang not in ('bn','hi','en') or not all(answers): continue
                for question in questions:
                    key=norm(question)
                    if not key or con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,key)).fetchone() or con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(key,)).fetchone():
                        continue
                    for answer in answers:
                        con.execute('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',(lang,key,answer))
                        addon_added+=1
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(addon_migration,time.time()))
            con.commit()
            print('[ADDON_QA] imported answer rows:',addon_added)
        except Exception as exc:
            print('[ADDON_QA] import failed:',type(exc).__name__)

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
    exp=int(time.time())+365*24*60*60
    body=uid+'.'+str(exp)
    sig=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_session',body+'.'+sig,max_age=365*24*60*60,httponly=True,secure=True,samesite='lax',path='/')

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
    if not row:
        raise HTTPException(401,'এই মোবাইল নম্বর/ইমেইলে কোনো অ্যাকাউন্ট নেই। নতুন অ্যাকাউন্ট তৈরি করুন।')
    if not _auth_password_verify(x.password,row['password_hash']):
        raise HTTPException(401,'ভুল পাসওয়ার্ড। আগে যে পাসওয়ার্ড দিয়ে অ্যাকাউন্ট খুলেছিলেন, সেটি লিখুন। পাসওয়ার্ড রিসেটের অপশন নেই।')
    _auth_issue(response,row['user_id'])
    return {'ok':True,'user_id':row['user_id'],'name':row['name'] or 'বন্ধু'}

@app.get('/api/auth/session')
def auth_session(request:Request,response:Response):
    response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']='no-cache'
    uid=_auth_session(request)
    if not uid: return {'authenticated':False}
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone(); c.close()
    return {'authenticated':bool(row),'user_id':uid,'name':row['name'] if row else 'বন্ধু'}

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

def profile_reply(text, cid, adult=False):
    p=profile_context(cid)
    if not p or cid<0 or cid>=20: return None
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
    has_hi = bool(re.search(r'[\u0900-\u097f]', value))
    has_latin = bool(re.search(r'[A-Za-z]', value))
    if language == 'en':
        return has_latin and not has_bn and not has_hi
    if language == 'hi':
        return has_hi and not has_bn
    if language == 'bn':
        return has_bn and not has_hi
    return False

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
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')
    session_id:str=Field(default='',max_length=100)
    text:str=Field(min_length=1,max_length=4000)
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 120',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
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
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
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
            # Offline-only matching: no network translation call, so replies stay fast.
            # Keep saved legacy Romanized aliases and the selected-language Q&A index.
            photo_requested=photo_request_intent(match_text)
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
                if english_question:
                    english_qa_hit=multilingual_qa_answer(text,x.language)
                    local=english_qa_hit or profile_local or qa_answer(match_text)
                else:
                    saved_local=multilingual_qa_answer(text,x.language)
                    if not saved_local and norm(match_text)!=key: saved_local=multilingual_qa_answer(match_text,x.language)
                    local=saved_local or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            answer=local; provider='Original bot knowledge'
        # Unknown questions go directly to the built-in romantic conversation pool.
        if not answer:
            answer=romantic_unknown_reply(x.language, hist)
            provider='Romantic fallback'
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
    print(f'[CHAT_LATENCY] provider={provider} ms={(time.perf_counter()-chat_started)*1000:.1f}')
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request,session_id:str=''):
    require_user(request,user_id)
    # Conversation continuity is per user + character, not per app-open session.
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 200',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))

class ProactiveChat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')

@app.post('/api/proactive')
async def proactive_chat(x:ProactiveChat,request:Request):
    require_user(request,x.user_id)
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
                'bn':f'তুমি একটু আগে “{topic_text}” বলছিলে—সেই বিষয়টা নিয়ে আরেকটু বলবে? এরপর কী হলো, বা এখন কোন দিকটা নিয়ে ভাবছো? 😊',
                'hi':f'तुम थोड़ी देर पहले “{topic_text}” के बारे में बता रहे थे—उस बारे में थोड़ा और बताओगे? फिर क्या हुआ, या अब किस बात पर सोच रहे हो? 😊',
                'en':f'You were telling me about “{topic_text}”. Would you like to tell me a little more? What happened next, or what part is on your mind now? 😊'
            }.get(x.language,'bn')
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
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\\n{line}'}],profile_context(character_id))
        if translated: line=translated
    elif language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        try:
            localized=await translate_selected_text(line,language)
        except Exception:
            localized=None
        if localized:
            line=localized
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
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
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
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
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
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 200',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))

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
,s)
                if m:
                    keys=[norm(re.sub(r'\(.*?\)','',x)) for x in m.group(1).split('/') if norm(x)]
                elif s.startswith('-') and keys:
                    ans=s.lstrip('-').strip()
                    if ans:
                        for k in keys:
                            con.execute('INSERT INTO qa(key,answer) SELECT ?,? WHERE NOT EXISTS (SELECT 1 FROM qa WHERE key=? AND answer=?)',(k,ans,k,ans))
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(legacy_seed_name,time.time()))
        con.commit()
    # Third expansion: Bengali, Romanized Bengali, Romanized Hindi, and English prompts.
    # Import once and skip exact duplicates already present in either QA table.
    expansion3_name='multilingual_qa_expansion_03'
    if not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(expansion3_name,)).fetchone():
        expansion3_seen=set(); expansion3_added=0
        for part in range(1,9):
            expansion3_seed=BASE/f'multilingual_qa_expansion_03_{part}.jsonl'
            if not expansion3_seed.exists(): continue
            batch=[]
            for raw in expansion3_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in expansion3_seen: continue
                    expansion3_seen.add(marker)
                    if con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,q)).fetchone(): continue
                    if con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(q,)).fetchone(): continue
                    batch.append((lang,q,answer))
                except Exception: continue
            for lang,q,answer in batch:
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                expansion3_added+=cur.rowcount
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(expansion3_name,time.time()))
        con.commit()
        print('Imported multilingual expansion 03:',expansion3_added)
    # Reconcile the expansion once more after legacy QA has been loaded.
    # This repairs databases that performed the first import before legacy rows existed.
    expansion3_reconcile='multilingual_qa_expansion_03_reconcile'
    if not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(expansion3_reconcile,)).fetchone():
        reconcile_added=0; reconcile_removed=0; reconcile_seen=set()
        for part in range(1,9):
            expansion3_seed=BASE/f'multilingual_qa_expansion_03_{part}.jsonl'
            if not expansion3_seed.exists(): continue
            for raw in expansion3_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in reconcile_seen: continue
                    reconcile_seen.add(marker)
                    if lang=='bn' and con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(q,)).fetchone():
                        cur=con.execute('DELETE FROM multilingual_qa WHERE language=? AND key=?',(lang,q))
                        reconcile_removed+=cur.rowcount
                        continue
                    if not con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,q)).fetchone():
                        con.execute('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',(lang,q,answer))
                        reconcile_added+=1
                except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(expansion3_reconcile,time.time()))
        con.commit()
        print('Reconciled multilingual expansion 03:',reconcile_added,'added,',reconcile_removed,'duplicates removed')
    # Fifth expansion: 5,000 everyday romantic partner conversations in Bengali,
    # Romanized Bengali, Hindi, and English. Import once and skip existing keys.
    daily_seed=BASE/'multilingual_qa_daily_romance_5000.jsonl'
    daily_name='multilingual_qa_daily_romance_5000'
    if daily_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(daily_name,)).fetchone():
        daily_seen=set(); daily_added=0
        for raw in daily_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if not q or lang not in ('bn','hi','en') or not answer or marker in daily_seen: continue
                daily_seen.add(marker)
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                daily_added+=cur.rowcount
            except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(daily_name,time.time()))
        con.commit()
        print('Imported daily romantic conversation pack:',daily_added)

    # Sixth expansion: 5,000 additional multilingual conversational examples.
    # Includes Bengali script, Romanized Bengali, Hindi script, Romanized Hindi, and English.
    conversation_seed=BASE/'multilingual_qa_conversation_expansion_5000.jsonl'
    conversation_name='multilingual_qa_conversation_expansion_5000'
    if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(conversation_name,)).fetchone():
        conversation_seen=set(); conversation_added=0
        for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
            try:
                item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                marker=(lang,q)
                if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                conversation_seen.add(marker)
                cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                conversation_added+=cur.rowcount
            except Exception: continue
        con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(conversation_name,time.time()))
        con.commit()
        print('Imported multilingual conversation expansion:',conversation_added)

    # Seventh expansion: 10,000 additional multilingual conversation examples.
    # Bengali script, Roman Bangla, Hindi script, Roman Hindi, and English.
    for conversation_file, migration_key in (
        ('multilingual_conversation_expansion_10000_part1.jsonl','multilingual_conversation_expansion_10000_part1'),
        ('multilingual_conversation_expansion_10000_part2.jsonl','multilingual_conversation_expansion_10000_part2'),
        ('multilingual_conversation_expansion_10000_part3.jsonl','multilingual_conversation_expansion_10000_part3'),
        ('multilingual_conversation_expansion_10000_part4.jsonl','multilingual_conversation_expansion_10000_part4'),
        ('multilingual_conversation_expansion_10000_part5.jsonl','multilingual_conversation_expansion_10000_part5'),
        ('multilingual_conversation_expansion_10000_part6.jsonl','multilingual_conversation_expansion_10000_part6'),
        ('multilingual_conversation_expansion_10000_part7.jsonl','multilingual_conversation_expansion_10000_part7'),
        ('multilingual_conversation_expansion_10000_part8.jsonl','multilingual_conversation_expansion_10000_part8'),
        ('multilingual_conversation_expansion_10000_part9.jsonl','multilingual_conversation_expansion_10000_part9'),
        ('multilingual_conversation_expansion_10000_part10.jsonl','multilingual_conversation_expansion_10000_part10'),
        ('multilingual_conversation_expansion_10000_part11.jsonl','multilingual_conversation_expansion_10000_part11'),
        ('multilingual_conversation_expansion_10000_part12.jsonl','multilingual_conversation_expansion_10000_part12'),
    ):
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Eighth expansion: 10,000 new contextual multilingual conversation examples.
    # Each part is imported once; normalized duplicate keys already in either QA table are skipped.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v2_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v2_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Ninth expansion: another 10,000 fresh contextual conversations across everyday topics.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v3_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v3_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Tenth expansion: fresh 10,000 everyday, learning, social and personal conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v4_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v4_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Eleventh expansion: 10,000 fresh practical-life and skill-building conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v5_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v5_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Twelfth expansion: 10,000 fresh finance, lifestyle, community and learning conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v6_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v6_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Thirteenth expansion: 10,000 fresh wellbeing, safety, work and daily-life conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v7_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v7_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Fourteenth expansion: 10,000 fresh civic, professional, science and practical-life conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v8_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v8_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Fifteenth expansion: 10,000 fresh multilingual adult relationship and emotional conversations.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v9_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v9_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Sixteenth expansion: 10,000 fresh boyfriend-girlfriend conversations in five language/script styles.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v10_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v10_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)


    # Seventeenth expansion: 10,000 additional, newly generated contextual multilingual conversations.
    # This is additive only; existing datasets and migrations are left unchanged.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v11_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v11_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)

    # Eighteenth expansion: 10,000 additional contextual conversations in five language/script styles.
    # Additive-only import; normalized duplicates in either existing QA table are skipped.
    for part in range(1,11):
        conversation_file=f'multilingual_conversation_expansion_10000_v12_part{part}.jsonl'
        migration_key=f'multilingual_conversation_expansion_10000_v12_part{part}'
        conversation_seed=BASE/conversation_file
        if conversation_seed.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(migration_key,)).fetchone():
            conversation_seen=set(); conversation_added=0
            for raw in conversation_seed.read_text(encoding='utf-8').splitlines():
                try:
                    item=json.loads(raw); q=norm(item.get('q','')); lang=item.get('l'); answer=item.get('a','').strip()
                    marker=(lang,q)
                    if not q or lang not in ('bn','hi','en') or not answer or marker in conversation_seen: continue
                    conversation_seen.add(marker)
                    cur=con.execute('INSERT INTO multilingual_qa(language,key,answer) SELECT ?,?,? WHERE NOT EXISTS (SELECT 1 FROM multilingual_qa WHERE language=? AND key=?) AND NOT EXISTS (SELECT 1 FROM qa WHERE key=?)',(lang,q,answer,lang,q,q))
                    conversation_added+=cur.rowcount
                except Exception: continue
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(migration_key,time.time()))
            con.commit()
            print('Imported',conversation_file,conversation_added)

    # Additive multilingual mini-pack: 10 fresh questions per active language,
    # with Romanized aliases and two distinct saved answers per question.
    addon_path=BASE/'multilingual_addon_qa_romance_300.json'
    addon_migration='multilingual_addon_qa_romance_300_v1'
    if addon_path.exists() and not con.execute('SELECT 1 FROM dataset_migrations WHERE name=?',(addon_migration,)).fetchone():
        try:
            addon=json.loads(addon_path.read_text(encoding='utf-8'))
            addon_added=0
            for item in addon.get('qa',[]):
                lang=item.get('l'); questions=[item.get('q','')]+list(item.get('aliases',[]))
                answers=[item.get('a','').strip(),item.get('alternate_answer','').strip()]
                if lang not in ('bn','hi','en') or not all(answers): continue
                for question in questions:
                    key=norm(question)
                    if not key or con.execute('SELECT 1 FROM multilingual_qa WHERE language=? AND key=? LIMIT 1',(lang,key)).fetchone() or con.execute('SELECT 1 FROM qa WHERE key=? LIMIT 1',(key,)).fetchone():
                        continue
                    for answer in answers:
                        con.execute('INSERT INTO multilingual_qa(language,key,answer) VALUES(?,?,?)',(lang,key,answer))
                        addon_added+=1
            con.execute('INSERT INTO dataset_migrations(name,applied) VALUES(?,?)',(addon_migration,time.time()))
            con.commit()
            print('[ADDON_QA] imported answer rows:',addon_added)
        except Exception as exc:
            print('[ADDON_QA] import failed:',type(exc).__name__)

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
    exp=int(time.time())+365*24*60*60
    body=uid+'.'+str(exp)
    sig=hmac.new(_auth_secret(),body.encode(),hashlib.sha256).hexdigest()
    response.set_cookie('maya_session',body+'.'+sig,max_age=365*24*60*60,httponly=True,secure=True,samesite='lax',path='/')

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
    if not row:
        raise HTTPException(401,'এই মোবাইল নম্বর/ইমেইলে কোনো অ্যাকাউন্ট নেই। নতুন অ্যাকাউন্ট তৈরি করুন।')
    if not _auth_password_verify(x.password,row['password_hash']):
        raise HTTPException(401,'ভুল পাসওয়ার্ড। আগে যে পাসওয়ার্ড দিয়ে অ্যাকাউন্ট খুলেছিলেন, সেটি লিখুন। পাসওয়ার্ড রিসেটের অপশন নেই।')
    _auth_issue(response,row['user_id'])
    return {'ok':True,'user_id':row['user_id'],'name':row['name'] or 'বন্ধু'}

@app.get('/api/auth/session')
def auth_session(request:Request,response:Response):
    response.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma']='no-cache'
    uid=_auth_session(request)
    if not uid: return {'authenticated':False}
    c=db(); row=c.execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone(); c.close()
    return {'authenticated':bool(row),'user_id':uid,'name':row['name'] if row else 'বন্ধু'}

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

def profile_reply(text, cid, adult=False):
    p=profile_context(cid)
    if not p or cid<0 or cid>=20: return None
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
    has_hi = bool(re.search(r'[\u0900-\u097f]', value))
    has_latin = bool(re.search(r'[A-Za-z]', value))
    if language == 'en':
        return has_latin and not has_bn and not has_hi
    if language == 'hi':
        return has_hi and not has_bn
    if language == 'bn':
        return has_bn and not has_hi
    return False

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
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')
    session_id:str=Field(default='',max_length=100)
    text:str=Field(min_length=1,max_length=4000)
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
    hist=user_db.execute('SELECT role,content FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 120',(x.user_id,cid)).fetchall()
    cached=user_db.execute("SELECT answer,provider FROM answer_cache WHERE character_id=? AND language=? AND question=? AND provider IN ('Original bot knowledge','Saved answer')",(cid,x.language,key)).fetchone()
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
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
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
            # Offline-only matching: no network translation call, so replies stay fast.
            # Keep saved legacy Romanized aliases and the selected-language Q&A index.
            photo_requested=photo_request_intent(match_text)
            if photo_requested:
                local=random.choice(PROFILE_REPLIES.get('photo') or ['এই নাও আমার ছবি 😊'])
            else:
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
                if english_question:
                    english_qa_hit=multilingual_qa_answer(text,x.language)
                    local=english_qa_hit or profile_local or qa_answer(match_text)
                else:
                    saved_local=multilingual_qa_answer(text,x.language)
                    if not saved_local and norm(match_text)!=key: saved_local=multilingual_qa_answer(match_text,x.language)
                    local=saved_local or (romantic_answer(match_text) if bool(u['adult']) else None) or profile_local or qa_answer(match_text)
        if local:
            answer=local; provider='Original bot knowledge'
        # Unknown questions go directly to the built-in romantic conversation pool.
        if not answer:
            answer=romantic_unknown_reply(x.language, hist)
            provider='Romantic fallback'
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
    print(f'[CHAT_LATENCY] provider={provider} ms={(time.perf_counter()-chat_started)*1000:.1f}')
    return {'reply':answer,'provider':provider,'image_character':cid if image_index is not None else None,'image_index':image_index}
@app.get('/api/history/{user_id}/{character_id}')
def history(user_id:str,character_id:int,request:Request,session_id:str=''):
    require_user(request,user_id)
    # Conversation continuity is per user + character, not per app-open session.
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 200',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))

class ProactiveChat(BaseModel):
    user_id:str=Field(min_length=1,max_length=80)
    character_id:int=Field(ge=0,le=19)
    language:str=Field(default='bn')

@app.post('/api/proactive')
async def proactive_chat(x:ProactiveChat,request:Request):
    require_user(request,x.user_id)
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
                'bn':f'তুমি একটু আগে “{topic_text}” বলছিলে—সেই বিষয়টা নিয়ে আরেকটু বলবে? এরপর কী হলো, বা এখন কোন দিকটা নিয়ে ভাবছো? 😊',
                'hi':f'तुम थोड़ी देर पहले “{topic_text}” के बारे में बता रहे थे—उस बारे में थोड़ा और बताओगे? फिर क्या हुआ, या अब किस बात पर सोच रहे हो? 😊',
                'en':f'You were telling me about “{topic_text}”. Would you like to tell me a little more? What happened next, or what part is on your mind now? 😊'
            }.get(x.language,'bn')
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
        translated,_=await ask_provider([{'role':'user','content':f'Translate this Bengali reminder into natural {target}. Return only the translation and preserve the name and emoji:\\n{line}'}],profile_context(character_id))
        if translated: line=translated
    elif language in ('ta','te','mr','gu','kn','ml','pa','ur','or','as'):
        try:
            localized=await translate_selected_text(line,language)
        except Exception:
            localized=None
        if localized:
            line=localized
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
        uname=(u['name'] or 'বন্ধু').strip(); answer=None; provider=None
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
                profile_local=profile_reply(match_text,cid,True) if bool(u['adult']) else profile_reply(match_text,cid)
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
    c=db(); rows=c.execute('SELECT role,content,created,image_character,image_index FROM messages WHERE user_id=? AND character_id=? ORDER BY id DESC LIMIT 200',(user_id,character_id)).fetchall(); c.close(); return list(reversed([dict(r) for r in rows]))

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
