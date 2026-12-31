import pytest
from fastapi.testclient import TestClient
from app.main import app
import app.main as main

_production_ai_setup_required = main._user_ai_setup_required

@pytest.fixture(autouse=True)
def legacy_route_auth_for_existing_tests(monkeypatch):
    # These tests exercise legacy character/chat behavior, not the mandatory
    # account-level API-key gate. The gate itself is tested in test_auth.py
    # and in the explicit no-key regression below.
    monkeypatch.setattr(main, 'require_user', lambda request, user_id: user_id)
    monkeypatch.setattr(main, '_user_ai_setup_required', lambda user_id: False)

client = TestClient(app)

def test_health_and_no_sample_character_profiles():
    assert client.get("/health").json()["ok"] is True
    chars = client.get("/api/characters").json()
    assert chars == []

def test_character_histories_are_separate():
    uid = "ci_isolation_test_user"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Test", "mode": "friend",
        "character_id": 0, "adult": False
    })
    assert setup.status_code == 200
    for cid, msg in [(0, "তোমার নাম কী?"), (1, "তোমার নাম কী?")]:
        r = client.post("/api/chat", json={
            "user_id": uid, "character_id": cid,
            "language": "bn", "text": msg
        })
        assert r.status_code == 200
        assert r.json().get("reply")
    h0 = client.get(f"/api/history/{uid}/0").json()
    h1 = client.get(f"/api/history/{uid}/1").json()
    assert len(h0) == 2 and len(h1) == 2
    client.delete(f"/api/history/{uid}/0")
    assert client.get(f"/api/history/{uid}/0").json() == []
    assert len(client.get(f"/api/history/{uid}/1").json()) == 2

def test_original_character_knowledge_and_photo_intents():
    from app.main import profile_reply, profile_intents
    # The complete character profile data should answer family and topic questions.
    assert profile_reply("tomar maa ki kore", 0)
    assert profile_reply("what is your favourite food", 0)
    assert "photo" in profile_intents("tomar photo dao")
    assert "photo" not in profile_intents("amar photo dao")


def test_all_twenty_character_ids_accept_the_last_profile():
    uid = "ci_last_character_profile_user"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Test", "mode": "friend",
        "character_id": 19, "adult": False
    })
    assert setup.status_code == 200
    response = client.post("/api/chat", json={
        "user_id": uid, "character_id": 19,
        "language": "bn", "text": "তোমার নাম কী?"
    })
    assert response.status_code == 200
    assert "আকরাম" in response.json().get("reply", "")


def test_removed_saved_qa_returns_no_answer():
    from app.main import multilingual_qa_answer, qa_answer, romantic_answer
    assert multilingual_qa_answer("প্রথম মেসেজ নিয়ে কথা শুরু করা কীভাবে করব?", "bn") is None
    assert multilingual_qa_answer("How should I handle the first message?", "en") is None
    assert qa_answer("প্রথম মেসেজ নিয়ে কথা শুরু করা কীভাবে করব?") is None
    assert romantic_answer("প্রথম মেসেজ নিয়ে কথা শুরু করা কীভাবে করব?") is None

def test_saved_user_name_survives_setup():
    uid = "ci_name_memory_test_user"
    client.post("/api/setup", json={
        "user_id": uid, "name": "বন্ধু", "mode": "friend",
        "character_id": 0, "adult": False
    })
    # Setup on a later app load must not overwrite a previously saved name.
    from app.main import db
    c = db()
    c.execute("UPDATE users SET name=? WHERE id=?", ("Imran", uid))
    c.commit()
    c.close()
    client.post("/api/setup", json={
        "user_id": uid, "name": "বন্ধু", "mode": "friend",
        "character_id": 0, "adult": False
    })
    c = db()
    name = c.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()["name"]
    c.close()
    assert name == "Imran"

def test_profile_photo_rotation_persists_per_character():
    uid = "ci_photo_rotation_user"
    client.post("/api/setup", json={"user_id": uid, "name": "Test", "mode": "friend", "character_id": 0, "adult": False})
    first = client.post("/api/chat", json={"user_id": uid, "character_id": 0, "language": "bn", "text": "tomar photo dao"}).json()
    second = client.post("/api/chat", json={"user_id": uid, "character_id": 0, "language": "bn", "text": "tomar photo dao"}).json()
    assert first.get("image_index") == 0
    assert second.get("image_index") == 1
    history = client.get(f"/api/history/{uid}/0").json()
    photos = [m for m in history if m.get("image_index") is not None]
    assert [m["image_index"] for m in photos] == [0, 1]


def test_all_five_original_profiles_have_separate_chat_history():
    uid = 'ci_five_profile_user'
    client.post('/api/setup',json={'user_id':uid,'name':'Test','character_id':0})
    for cid in range(5):
        r=client.post('/api/chat',json={'user_id':uid,'character_id':cid,'language':'bn','text':'হ্যালো'})
        assert r.status_code==200 and r.json().get('reply')
        assert len(client.get(f'/api/history/{uid}/{cid}').json())==2


def test_underage_cannot_enable_romantic_mode_and_can_delete_data():
    uid = "ci_privacy_delete_user"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Test", "mode": "romantic",
        "character_id": 0, "adult": False
    })
    assert setup.status_code == 200
    from app.main import db
    c = db()
    row = c.execute("SELECT mode,adult FROM users WHERE id=?", (uid,)).fetchone()
    c.close()
    assert row["mode"] == "friend" and row["adult"] == 0
    client.post("/api/chat", json={
        "user_id": uid, "character_id": 0, "language": "bn", "text": "হ্যালো"
    })
    deleted = client.delete(f"/api/account/{uid}")
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
    c = db()
    assert c.execute("SELECT count(*) FROM users WHERE id=?", (uid,)).fetchone()[0] == 0
    assert c.execute("SELECT count(*) FROM messages WHERE user_id=?", (uid,)).fetchone()[0] == 0
    c.close()


def test_admin_can_approve_or_reject_unknown_questions(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "ci-test-secret")
    from app.main import db
    c = db()
    cur = c.execute(
        "INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)",
        ("ci_admin_user", "তোমার প্রিয় ঋতু কী?", 1.0)
    )
    item_id = cur.lastrowid
    c.commit()
    c.close()
    assert client.get("/api/admin/unknown").status_code == 403
    pending = client.get("/api/admin/unknown", headers={"x-admin-key": "ci-test-secret"})
    assert pending.status_code == 200
    approved = client.post(
        f"/api/admin/unknown/{item_id}/approve",
        headers={"x-admin-key": "ci-test-secret"},
        json={"answer": "আমার বর্ষাকাল ভালো লাগে।"}
    )
    assert approved.status_code == 200
    assert approved.json()["question"] == "তোমার প্রিয় ঋতু কী"
    c = db()
    assert c.execute("SELECT count(*) FROM unknown WHERE id=?", (item_id,)).fetchone()[0] == 0
    assert c.execute("SELECT count(*) FROM qa WHERE key=?", ("তোমার প্রিয় ঋতু কী",)).fetchone()[0] == 1
    c.close()


def test_minor_disclosure_switches_to_friend_mode_and_blocks_sexual_content():
    uid = "ci_minor_safety_user"
    client.post("/api/setup", json={
        "user_id": uid, "name": "Test", "mode": "romantic",
        "character_id": 0, "adult": True
    })
    minor = client.post("/api/chat", json={
        "user_id": uid, "character_id": 0, "language": "bn",
        "text": "আমার বয়স ১৬ বছর"
    })
    assert minor.status_code == 200
    assert "বন্ধু" in minor.json()["reply"]
    from app.main import db
    c = db()
    row = c.execute("SELECT adult,mode FROM users WHERE id=?", (uid,)).fetchone()
    c.close()
    assert row["adult"] == 0 and row["mode"] == "friend"
    blocked = client.post("/api/chat", json={
        "user_id": uid, "character_id": 0, "language": "bn",
        "text": "sex"
    })
    assert blocked.status_code == 200
    assert blocked.json()["provider"] == "Safety"


def test_admin_config_reports_only_password_presence(monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    result = client.get("/api/admin/config")
    assert result.status_code == 200
    assert result.json()['password_configured'] is False
    monkeypatch.setenv("ADMIN_PASSWORD", "ci-test-secret")
    assert client.get('/api/admin/config').json()['password_configured'] is True


def test_core_routes_are_registered_once():
    from app.main import app
    paths = [getattr(route, 'path', None) for route in app.routes]
    assert paths.count("/api/chat") == 1
    assert paths.count("/api/setup") == 1
    assert paths.count("/health") == 1



def test_chat_requires_personal_api_key_and_never_falls_back_without_one(monkeypatch):
    # Unlike legacy behavior tests, this regression deliberately restores the
    # production gate: a missing personal key must stop chat before any reply
    # provider or offline fallback is called.
    monkeypatch.setattr(main, "_user_ai_setup_required", _production_ai_setup_required)
    calls = []
    async def fake_provider(*args, **kwargs):
        calls.append("provider_called")
        return "unexpected reply", "Gemini"
    monkeypatch.setattr(main, "ask_provider", fake_provider)
    monkeypatch.setattr(main, "qa_answer", lambda text, *args, **kwargs: calls.append("qa_called"))
    monkeypatch.setattr(main, "profile_reply", lambda *args, **kwargs: calls.append("profile_called"))
    uid = "ci_missing_personal_key_user"
    client.post("/api/setup", json={"user_id": uid, "name": "Test", "character_id": 0})
    response = client.post("/api/chat", json={
        "user_id": uid, "character_id": 0, "language": "bn",
        "text": "unique no-key mandatory setup regression"
    })
    assert response.status_code == 423
    assert response.json().get("setup_required") is True
    assert calls == []


def test_qa_key_cache_refreshes_after_admin_approval(monkeypatch):
    import app.main as main
    monkeypatch.setenv("ADMIN_PASSWORD", "ci-test-secret")
    main.qa_keys.cache_clear()
    before = main.qa_keys()
    uid = "ci_qa_cache_refresh_user"
    c = main.db()
    item_id = c.execute("INSERT INTO unknown(user_id,content,created) VALUES(?,?,?)", (uid, "একেবারে নতুন পরীক্ষার প্রশ্ন xyz 2026", 1.0)).lastrowid
    c.commit(); c.close()
    response = client.post(f"/api/admin/unknown/{item_id}/approve", headers={"x-admin-key": "ci-test-secret"}, json={"answer": "পরীক্ষার উত্তর"})
    assert response.status_code == 200
    after = main.qa_keys()
    assert "একেবারে নতুন পরীক্ষার প্রশ্ন xyz 2026" in after
    assert len(after) >= len(before)


def test_profile_name_can_be_updated_and_reloaded():
    uid='ci_profile_update_user'
    client.post('/api/setup',json={'user_id':uid,'name':'বন্ধু','character_id':0})
    r=client.put(f'/api/profile/{uid}',json={'name':'ইমরান'})
    assert r.status_code==200 and r.json()['name']=='ইমরান'
    assert client.get(f'/api/profile/{uid}').json()['name']=='ইমরান'


def test_admin_password_bootstrap_and_change(monkeypatch):
    import time
    from fastapi.testclient import TestClient
    from app.main import db
    monkeypatch.delenv('ADMIN_PASSWORD',raising=False)
    monkeypatch.setenv('ADMIN_SETUP_TOKEN','ci-one-time-setup-token-123456789')
    monkeypatch.setenv('ADMIN_SETUP_EXPIRES',str(time.time()+600))
    c=db(); c.execute('DELETE FROM admin_auth'); c.commit(); c.close()
    secure_client=TestClient(app,base_url='https://testserver')
    try:
        setup=secure_client.post('/api/admin/setup-password',json={'token':'ci-one-time-setup-token-123456789','new_password':'initial-ci-password-123'})
        assert setup.status_code==200
        assert secure_client.get('/api/admin/session').json()['authenticated'] is True
        changed=secure_client.post('/api/admin/password',json={'new_password':'changed-ci-password-456'})
        assert changed.status_code==200
        assert secure_client.post('/api/admin/login',json={'password':'changed-ci-password-456'}).status_code==200
    finally:
        c=db(); c.execute('DELETE FROM admin_auth'); c.commit(); c.close()

def test_admin_bulk_import_and_backup(monkeypatch):
    monkeypatch.setenv('ADMIN_PASSWORD','ci-test-secret')
    raw='প্রশ্ন||উত্তর এক\n১. ইউজার: আরেক প্রশ্ন\n- উত্তর দুই'
    imported=client.post('/api/admin/import',headers={'x-admin-key':'ci-test-secret'},json={'text':raw})
    assert imported.status_code==200 and imported.json()['added']==2
    backup=client.get('/api/admin/backup',headers={'x-admin-key':'ci-test-secret'})
    assert backup.status_code==200 and 'sqlite3' in backup.headers.get('content-type','')


def test_admin_routes_are_registered_once():
    routes=[(getattr(r,'path',None),getattr(r,'methods',set()) or set()) for r in app.routes if getattr(r,'path',None)]
    expected=[('/api/chat','POST'),('/api/setup','POST'),('/api/history/{user_id}/{character_id}','GET'),('/api/history/{user_id}/{character_id}','DELETE'),('/api/admin/stats','GET'),('/api/admin/unknown','GET'),('/health','GET')]
    for path,method in expected:
        assert sum(1 for p,methods in routes if p==path and method in methods)==1


def test_admin_announcement_publish_and_clear(monkeypatch):
    monkeypatch.setenv('ADMIN_PASSWORD','ci-announcement-secret')
    headers={'x-admin-key':'ci-announcement-secret'}
    published=client.post('/api/admin/announcement',headers=headers,json={'message':'আজ নতুন আপডেট এসেছে'})
    assert published.status_code==200
    assert client.get('/api/announcement').json()['message']=='আজ নতুন আপডেট এসেছে'
    cleared=client.delete('/api/admin/announcement',headers=headers)
    assert cleared.status_code==200
    assert client.get('/api/announcement').json()['message']==''


def test_ai_character_identity_answers_bengali_romanized_hindi_and_english():
    from app.main import profile_reply, profile_context
    bn = profile_reply("তোমার বাবার নাম কী?", 20, language="bn")
    roman = profile_reply("T-U-M-I B-A-B-A R N-A-M K-I", 20, language="bn")
    hi = profile_reply("तुम्हारे पिता का नाम क्या है?", 21, language="hi")
    en = profile_reply("What is your neighbourhood?", 22, language="en")
    assert bn and "বাবার নাম" in bn
    assert roman and "বাবার নাম" in roman
    assert hi and "पिता का नाम" in hi
    assert en and "neighbourhood" in en
    assert profile_context(20)["identity"]["father"] != profile_context(21)["identity"]["father"]
    assert profile_reply("আমার বাবার নাম কী?", 20, language="bn") is None


def test_ai_character_identity_covers_family_and_home_questions():
    from app.main import profile_reply
    assert profile_reply("তোমার কজন ভাই বোন?", 35, language="bn")
    assert profile_reply("তোমার নানার বাড়ি কোথায়?", 45, language="bn")
    assert profile_reply("तुम्हारा घर कहाँ है?", 55, language="hi")
    assert profile_reply("What is your father's name?", 65, language="en")


def test_personal_identity_answers_continue_with_related_followups_in_selected_language():
    from app.main import profile_reply
    bn = profile_reply("তোমার বাবার নাম কী?", 20, language="bn")
    hi = profile_reply("तुम्हारी माँ का नाम क्या है?", 21, language="hi")
    en = profile_reply("What is your village?", 22, language="en")
    assert bn and "বাবার নাম" in bn and "স্মৃতি" in bn
    assert hi and "माँ" in hi and ("याद" in hi or "बात" in hi)
    assert en and "village" in en and "favourite memory" in en


def test_ai_companion_natural_conversation_covers_daily_school_home_and_acknowledgements():
    from app.main import _natural_conversation_reply
    history=[]
    assert _natural_conversation_reply(20, "তুমি এখন কী করছ?", "bn", history)
    assert _natural_conversation_reply(20, "তুমি কোন ক্লাসে পড়ো?", "bn", history)
    assert _natural_conversation_reply(20, "তোমাদের বাড়ি যেতে হলে কীভাবে যাব?", "bn", history)
    assert _natural_conversation_reply(20, "ও আচ্ছা", "bn", history)
    assert _natural_conversation_reply(21, "What are you doing?", "en", history)
    assert _natural_conversation_reply(21, "Which class are you in?", "en", history)
    assert _natural_conversation_reply(22, "तुम किस कक्षा में पढ़ती हो?", "hi", history)


def test_ai_companion_natural_conversation_handles_romanized_bengali():
    from app.main import _natural_conversation_reply
    assert _natural_conversation_reply(20, "Ekhon ki korcho?", "bn", [])
    assert _natural_conversation_reply(20, "Tomader bari jete hole kivabe jabo?", "bn", [])

def test_natural_conversation_accepts_romanized_bengali_hindi_and_typos():
    from app.main import _natural_conversation_reply
    cases=[
      ("Tumi ekhon ki korcho?", "bn"),
      ("T-U-M-I K-I K-O-R-C-H-O", "bn"),
      ("A M I K I K O R C H I", "bn"),
      ("tum kya kar rhi ho", "hi"),
      ("main kya karu", "hi"),
      ("tumi kon class e poro", "bn"),
      ("tomader bari kothay", "bn"),
      ("কি করছিস", "bn"),
      ("तुम क्या कर रही हो", "hi"),
      ("What are you doing?", "en"),
      ("wyd", "en"),
    ]
    for question,language in cases:
        assert _natural_conversation_reply(20,question,language,[]) is not None

def test_natural_conversation_has_selected_language_and_varied_turns():
    from app.main import _natural_conversation_reply
    bn=_natural_conversation_reply(20,"তুমি এখন কী করছো?","bn",[])
    hi=_natural_conversation_reply(20,"तुम अभी क्या कर रही हो?","hi",[])
    en=_natural_conversation_reply(20,"What are you doing?","en",[])
    assert any(ch in bn for ch in "অআইঈউএও")
    assert any(ch in hi for ch in "अआइईउएओ")
    assert en and any(ch.isalpha() for ch in en)  # English reply must contain readable text; emoji are optional.
    outputs={_natural_conversation_reply(20,"তুমি এখন কী করছো?","bn",[]) for _ in range(12)}
    assert len(outputs)>1



# Regression coverage for the noon-baseline SOLO scoring rules.
def test_solo_win_and_loss_settle_fifty_elite_points_and_archery_is_removed():
    from app.main import db, _quiz_month_key, _ensure_quiz_schema
    uid = "ci_solo_legacy_score_user"
    month = _quiz_month_key()
    c = db()
    _ensure_quiz_schema(c, seed_bank=False)
    c.execute(
        "INSERT INTO quiz_monthly_scores(user_id,month_key,points,updated) VALUES(?,?,?,?) "
        "ON CONFLICT(user_id,month_key) DO UPDATE SET points=excluded.points,updated=excluded.updated",
        (uid, month, 80, 1.0),
    )
    c.commit(); c.close()

    for match_id, game, claimed_result, expected_delta in (
        ("ci-solo-win", "ludo", "win", 50),
        ("ci-solo-loss", "ludo", "loss", -50),
    ):
        started = client.post(f"/api/quiz/{uid}/game/start", json={"match_id": match_id, "game": game})
        assert started.status_code == 200
        settled = client.post(f"/api/quiz/{uid}/game/finish", json={"match_id": match_id, "result": claimed_result})
        assert settled.status_code == 200
        assert settled.json()["awarded_points"] == expected_delta
        assert settled.json()["result"] == claimed_result

    rejected = client.post(f"/api/quiz/{uid}/game/start", json={"match_id": "ci-archery-removed", "game": "archery"})
    assert rejected.status_code == 400

    c = db()
    points = c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id=? AND month_key=?", (uid, month)).fetchone()["points"]
    c.close()
    assert points == 80


def test_solo_abandon_penalty_is_applied_once():
    from app.main import db, _quiz_month_key, _ensure_quiz_schema
    uid = "ci_solo_abandon_score_user"
    month = _quiz_month_key()
    c = db()
    _ensure_quiz_schema(c, seed_bank=False)
    c.execute(
        "INSERT INTO quiz_monthly_scores(user_id,month_key,points,updated) VALUES(?,?,?,?) "
        "ON CONFLICT(user_id,month_key) DO UPDATE SET points=excluded.points,updated=excluded.updated",
        (uid, month, 80, 1.0),
    )
    c.commit(); c.close()
    assert client.post(f"/api/quiz/{uid}/game/start", json={"match_id":"ci-solo-abandon", "game":"carrom"}).status_code == 200
    first = client.post(f"/api/quiz/{uid}/game/finish", json={"match_id":"ci-solo-abandon", "result":"abandon"})
    second = client.post(f"/api/quiz/{uid}/game/finish", json={"match_id":"ci-solo-abandon", "result":"abandon"})
    assert first.status_code == second.status_code == 200
    assert first.json()["awarded_points"] == -50
    assert second.json()["already_settled"] is True
    c = db()
    points = c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id=? AND month_key=?", (uid, month)).fetchone()["points"]
    c.close()
    assert points == 30


def test_redblack_lucky7_round_order_and_server_authoritative_results():
    from app.main import db, _quiz_month_key, _ensure_quiz_schema
    uid = "ci_redblack_lucky7_user"
    month = _quiz_month_key()
    c = db(); _ensure_quiz_schema(c, seed_bank=False)
    c.execute("INSERT INTO quiz_monthly_scores(user_id,month_key,points,updated) VALUES(?,?,?,?) ON CONFLICT(user_id,month_key) DO UPDATE SET points=excluded.points,updated=excluded.updated", (uid, month, 100, 1.0))
    c.commit(); c.close()
    match_id = "ci-redblack-five-rounds"
    assert client.post(f"/api/quiz/{uid}/game/start", json={"match_id":match_id,"game":"redblack"}).status_code == 200
    for n, choice in enumerate(("red","black","seven","red","black"), 1):
        r = client.post(f"/api/quiz/{uid}/game/redblack/round", json={"match_id":match_id,"round":n,"choice":choice})
        assert r.status_code == 200 and r.json()["round"] == n
        assert r.json()["result"] in ("red","black","seven")
    assert client.post(f"/api/quiz/{uid}/game/redblack/round", json={"match_id":match_id,"round":6,"choice":"red"}).status_code == 400
    final = client.post(f"/api/quiz/{uid}/game/redblack/finish", json={"match_id":match_id})
    assert final.status_code == 200
    assert final.json()["awarded_points"] in (-50, 50)
    again = client.post(f"/api/quiz/{uid}/game/redblack/finish", json={"match_id":match_id})
    assert again.status_code == 200 and again.json()["already_settled"] is True
    c = db()
    score = c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id=? AND month_key=?", (uid, month)).fetchone()["points"]
    c.close()
    assert score in (50, 150)


def test_shared_qa_filter_rejects_personal_conversation():
    import app.main as main
    assert main._shared_qa_allowed("What is photosynthesis?", "Photosynthesis is how plants convert light into chemical energy.")
    assert not main._shared_qa_allowed("What is my phone number?", "I do not know your number.")
    assert not main._shared_qa_allowed("I feel lonely, can you help?", "You can talk to someone you trust.")


def test_shared_qa_answer_is_available_to_another_user_after_gemini_fails(monkeypatch):
    import app.main as main
    question = "বাংলাদেশের রাজধানী কী?"
    answer = "বাংলাদেশের রাজধানী ঢাকা।"
    user_id = "ci_shared_qa_reader"
    client.post("/api/setup", json={"user_id": user_id, "name": "Test", "character_id": 0})
    conn = main.db()
    conn.execute(
        "INSERT INTO user_ai_credentials(user_id,encrypted_key,setup_complete,updated) VALUES(?,?,1,?) "
        "ON CONFLICT(user_id) DO UPDATE SET encrypted_key=excluded.encrypted_key,setup_complete=1,updated=excluded.updated",
        (user_id, "test-only-invalid-ciphertext", 1.0),
    )
    conn.execute(
        "INSERT INTO shared_qa(language,character_id,question_key,question,answer,provider,created) VALUES(?,?,?,?,?,?,?) "
        "ON CONFLICT(language,character_id,question_key) DO UPDATE SET answer=excluded.answer",
        ("bn", 0, main.norm(question), question, answer, "Gemini", 1.0),
    )
    conn.commit()
    conn.close()

    async def gemini_unavailable(*args, **kwargs):
        return None, None

    monkeypatch.setattr(main, "ask_provider", gemini_unavailable)
    response = client.post(
        "/api/chat",
        json={"user_id": user_id, "character_id": 0, "language": "bn", "text": question},
    )
    assert response.status_code == 200, response.text
    assert response.json()["reply"] == answer
    assert response.json()["provider"] == "Shared Q&A Database"


def test_gemini_question_and_answer_are_saved_to_shared_database(monkeypatch):
    import app.main as main
    question = "What is photosynthesis?"
    answer = "Photosynthesis is the process by which plants convert light into chemical energy."
    user_id = "ci_shared_qa_writer"
    client.post("/api/setup", json={"user_id": user_id, "name": "Test", "character_id": 0})
    conn = main.db()
    conn.execute(
        "INSERT INTO user_ai_credentials(user_id,encrypted_key,setup_complete,updated) VALUES(?,?,1,?) "
        "ON CONFLICT(user_id) DO UPDATE SET encrypted_key=excluded.encrypted_key,setup_complete=1,updated=excluded.updated",
        (user_id, "test-only-invalid-ciphertext", 1.0),
    )
    conn.commit()
    conn.close()

    async def gemini_reply(*args, **kwargs):
        return answer, "Gemini"

    monkeypatch.setattr(main, "ask_provider", gemini_reply)
    response = client.post(
        "/api/chat",
        json={"user_id": user_id, "character_id": 0, "language": "en", "text": question},
    )
    assert response.status_code == 200, response.text
    conn = main.db()
    saved = conn.execute(
        "SELECT question,answer,provider FROM shared_qa WHERE language=? AND character_id=? AND question_key=?",
        ("en", 0, main.norm(question)),
    ).fetchone()
    conn.close()
    assert saved is not None
    assert saved["question"] == question
    assert saved["answer"] == answer
    assert saved["provider"] == "Gemini"



def test_gemini_quota_is_not_treated_as_a_broken_key():
    from types import SimpleNamespace
    quota_429 = SimpleNamespace(status_code=429, json=lambda: {"error": {"status": "RESOURCE_EXHAUSTED", "message": "quota exceeded"}})
    quota_403 = SimpleNamespace(status_code=403, json=lambda: {"error": {"status": "RESOURCE_EXHAUSTED", "message": "daily limit exceeded"}})
    invalid = SimpleNamespace(status_code=401, json=lambda: {"error": {"status": "UNAUTHENTICATED", "message": "API key not valid"}})
    assert main._gemini_quota_exhausted(quota_429)
    assert main._gemini_quota_exhausted(quota_403)
    assert main._gemini_key_is_invalid(invalid)
    assert not main._gemini_quota_exhausted(invalid)


def test_chat_uses_personal_ai_before_local_qa(monkeypatch):
    uid = "ci_personal_ai_first_user"
    client.post("/api/setup", json={"user_id": uid, "name": "Test", "mode": "friend", "character_id": 0, "adult": False})
    monkeypatch.setattr(main, "_user_ai_setup_complete", lambda user_id: True)
    calls = []
    async def fake_provider(messages, character, **kwargs):
        calls.append((messages, character))
        return "Personal AI first reply", "Gemini"
    monkeypatch.setattr(main, "ask_provider", fake_provider)
    response = client.post("/api/chat", json={"user_id": uid, "character_id": 0, "language": "bn", "text": "তোমার নাম কী?"})
    assert response.status_code == 200
    assert response.json()["reply"] == "Personal AI first reply"
    assert response.json()["provider"] == "Gemini"
    assert calls and calls[0][1] is not None
