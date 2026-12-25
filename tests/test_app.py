import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(autouse=True)
def legacy_route_auth_for_existing_tests(monkeypatch):
    # Existing route behavior tests predate account sessions; auth is covered
    # separately in tests/test_auth.py.
    import app.main as main
    monkeypatch.setattr(main, 'require_user', lambda request, user_id: user_id)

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
    paths = [route.path for route in app.routes]
    assert paths.count("/api/chat") == 1
    assert paths.count("/api/setup") == 1
    assert paths.count("/health") == 1



def test_disabled_external_ai_does_not_generate_or_share_personalized_replies(monkeypatch):
    import app.main as main
    calls = []
    async def fake_provider(messages, character):
        calls.append(1)
        return f"personalized AI reply {len(calls)}", "Gemini"
    monkeypatch.setattr(main, "qa_answer", lambda text, *args, **kwargs: None)
    monkeypatch.setattr(main, "profile_reply", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "ask_provider", fake_provider)
    question = "unique cross-user cache isolation phrase zqv 20261220"
    responses = []
    for uid, name in [("ci_cache_user_one", "Asha"), ("ci_cache_user_two", "Ravi")]:
        client.post("/api/setup", json={"user_id": uid, "name": name, "character_id": 0})
        response = client.post("/api/chat", json={"user_id": uid, "character_id": 0, "language": "bn", "text": question})
        assert response.status_code == 200
        responses.append(response.json())
    # The app is configured for offline-only replies; an injected provider must not run.
    assert calls == []
    assert all(item.get("provider") != "Gemini" for item in responses)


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
    routes=[(r.path,getattr(r,'methods',set()) or set()) for r in app.routes]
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


def test_game_room_finishes_when_unfinished_player_leaves_after_result(monkeypatch):
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    room_id = "ci_game_room_" + token
    host_id = "ci_game_host_" + token
    guest_id = "ci_game_guest_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "gun", "max_players": 2, "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "gun"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest"})
    main._game_room_add(c, room_id, host_id, host_id, "start", {
        "started_at": 1000.0, "seed": 123
    })
    # Host has submitted, but guest exits before submitting.
    main._game_room_add(c, room_id, host_id, host_id, "result", {
        "score": 10, "elapsed": 30, "game_id": "gun"
    })
    c.commit()
    c.close()

    monkeypatch.setattr(main, "_auth_session", lambda request: guest_id)
    response = client.post(f"/api/games/rooms/{room_id}/leave")
    assert response.status_code == 200

    c = main.db()
    state = main._game_room_state(c, room_id)
    c.close()
    assert state["finished"] is True
    assert [member["id"] for member in state["members"]] == [host_id]


def test_game_invite_popup_names_actual_inviting_member(monkeypatch):
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    host_id = "ci_game_host_" + token
    inviter_id = "ci_game_inviter_" + token
    target_id = "ci_game_target_" + token
    room_id = "ci_game_invite_" + token
    for uid, name in [(host_id, "Room Host"), (inviter_id, "Actual Inviter"), (target_id, "Invite Target")]:
        client.post("/api/setup", json={"user_id": uid, "name": name, "character_id": 0})
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "gun", "max_players": 10, "host_name": "Room Host"
    })
    main._game_room_add(c, room_id, host_id, inviter_id, "invite", {"game_id": "gun"})
    main._game_room_add(c, room_id, inviter_id, host_id, "join", {"name": "Actual Inviter"})
    main._game_room_add(c, room_id, inviter_id, target_id, "invite", {"game_id": "gun"})
    c.commit()
    c.close()

    monkeypatch.setattr(main, "_auth_session", lambda request: target_id)
    response = client.get("/api/games/incoming")
    assert response.status_code == 200
    invite = next(item for item in response.json()["invites"] if item["room_id"] == room_id)
    assert invite["from_id"] == inviter_id
    assert invite["from_name"] == "Actual Inviter"


def test_game_voice_event_cursor_does_not_skip_batches_over_100(monkeypatch):
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    host_id = "ci_voice_host_" + token
    guest_id = "ci_voice_guest_" + token
    room_id = "ci_voice_room_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "gun", "max_players": 2, "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "gun"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest"})
    for n in range(105):
        main._game_room_add(c, room_id, host_id, guest_id, "voice", {
            "signal_type": "hello", "data": {"sequence": n}
        })
    c.commit()
    c.close()

    monkeypatch.setattr(main, "_auth_session", lambda request: guest_id)
    first = client.get(f"/api/games/rooms/voice/events?room_id={room_id}&after=0")
    assert first.status_code == 200
    assert len(first.json()["events"]) == 100
    cursor = first.json()["cursor"]
    second = client.get(f"/api/games/rooms/voice/events?room_id={room_id}&after={cursor}")
    assert second.status_code == 200
    assert len(second.json()["events"]) == 5
    assert [e["data"]["sequence"] for e in first.json()["events"] + second.json()["events"]] == list(range(105))



def test_game_room_pending_invites_reserve_capacity_on_accept(monkeypatch):
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    host_id = "ci_capacity_host_" + token
    guest_id = "ci_capacity_guest_" + token
    other_id = "ci_capacity_other_" + token
    room_id = "ci_capacity_room_" + token
    client.post("/api/setup", json={"user_id": guest_id, "name": "Guest", "character_id": 0})

    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "gun", "max_players": 2, "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "gun"})
    # Simulate a second pending invite already recorded before this acceptance.
    main._game_room_add(c, room_id, host_id, other_id, "invite", {"game_id": "gun"})
    c.commit()
    c.close()

    monkeypatch.setattr(main, "_auth_session", lambda request: guest_id)
    response = client.post("/api/games/rooms/respond", json={
        "room_id": room_id, "accept": True
    })
    assert response.status_code == 200
    assert len(response.json()["room"]["members"]) == 2

    monkeypatch.setattr(main, "_auth_session", lambda request: other_id)
    rejected = client.post("/api/games/rooms/respond", json={
        "room_id": room_id, "accept": True
    })
    assert rejected.status_code == 409
    assert rejected.json()["detail"] == "রুম পূর্ণ"


def test_game_room_events_are_replayed_in_database_order():
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    room_id = "ci_order_room_" + token
    host_id = "ci_order_host_" + token
    guest_id = "ci_order_guest_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "gun", "max_players": 2, "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "gun"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest"})
    main._game_room_add(c, room_id, host_id, host_id, "start", {
        "started_at": 1234.0, "seed": 99
    })
    c.commit()
    events = main._game_room_events(c, room_id)
    state = main._game_room_state(c, room_id)
    c.close()

    assert [event["kind"] for event in events] == ["create", "invite", "join", "start"]
    assert state["host_id"] == host_id
    assert {member["id"] for member in state["members"]} == {host_id, guest_id}
    assert state["started_at"] == 1234.0



def test_royale_duo_two_player_room_has_opposing_teams_and_no_early_winner():
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    room_id = "ci_royale_duo_" + token
    host_id = "ci_royale_host_" + token
    guest_id = "ci_royale_guest_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "royale", "max_players": 2, "mode": "duo", "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "royale"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest", "team_id": 2})
    main._game_room_add(c, room_id, host_id, host_id, "start", {
        "started_at": 1234.0, "seed": 7
    })
    c.commit()
    state = main._game_room_state(c, room_id)
    assert state["finished"] is False
    assert state["winner_team_id"] is None

    for _ in range(3):
        main._game_room_add(c, room_id, host_id, host_id, "hit", {"target_id": guest_id})
    c.commit()
    state = main._game_room_state(c, room_id)
    c.close()

    assert state["finished"] is True
    assert state["winner_team_id"] == 1
    assert state["winner_id"] == host_id
    assert state["player_states"][guest_id]["alive"] is False


def test_royale_solo_winner_is_derived_from_server_hit_events():
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    room_id = "ci_royale_solo_" + token
    host_id = "ci_royale_solo_host_" + token
    guest_id = "ci_royale_solo_guest_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "royale", "max_players": 2, "mode": "solo", "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "royale"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest", "team_id": 2})
    main._game_room_add(c, room_id, host_id, host_id, "start", {
        "started_at": 1234.0, "seed": 8
    })
    for _ in range(3):
        main._game_room_add(c, room_id, host_id, host_id, "hit", {"target_id": guest_id})
    c.commit()
    state = main._game_room_state(c, room_id)
    c.close()

    assert state["finished"] is True
    assert state["winner_id"] == host_id



def test_royale_duo_two_slot_lobby_assigns_guests_to_opposing_teams(monkeypatch):
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    host_id = "ci_duo_host_" + token
    guest_id = "ci_duo_guest_" + token
    for uid, name in [(host_id, "DUO Host"), (guest_id, "DUO Guest")]:
        client.post("/api/setup", json={"user_id": uid, "name": name, "character_id": 0})

    monkeypatch.setattr(main, "_auth_session", lambda request: host_id)
    created = client.post("/api/games/rooms", json={
        "game_id": "royale", "max_players": 2, "mode": "duo"
    })
    assert created.status_code == 200
    room_id = created.json()["room"]["room_id"]

    invited = client.post("/api/games/rooms/invite", json={
        "room_id": room_id, "receiver_id": guest_id
    })
    assert invited.status_code == 200

    monkeypatch.setattr(main, "_auth_session", lambda request: guest_id)
    accepted = client.post("/api/games/rooms/respond", json={
        "room_id": room_id, "accept": True
    })
    assert accepted.status_code == 200
    teams = {member["id"]: member["team_id"] for member in accepted.json()["room"]["members"]}
    assert teams[host_id] != teams[guest_id]



def test_royale_duo_leaving_opponent_finishes_match_for_remaining_team():
    import uuid
    import app.main as main

    token = uuid.uuid4().hex
    room_id = "ci_royale_leave_" + token
    host_id = "ci_royale_leave_host_" + token
    guest_id = "ci_royale_leave_guest_" + token
    c = main.db()
    main._game_room_add(c, room_id, host_id, host_id, "create", {
        "game_id": "royale", "max_players": 2, "mode": "duo", "host_name": "Host"
    })
    main._game_room_add(c, room_id, host_id, guest_id, "invite", {"game_id": "royale"})
    main._game_room_add(c, room_id, guest_id, host_id, "join", {"name": "Guest", "team_id": 2})
    main._game_room_add(c, room_id, host_id, host_id, "start", {
        "started_at": 1234.0, "seed": 9
    })
    main._game_room_add(c, room_id, guest_id, host_id, "leave", {})
    c.commit()
    state = main._game_room_state(c, room_id)
    c.close()

    assert state["finished"] is True
    assert state["winner_id"] == host_id
    assert state["winner_team_id"] == 1
