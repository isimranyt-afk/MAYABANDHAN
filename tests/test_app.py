from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_and_ten_gendered_characters():
    assert client.get("/health").json()["ok"] is True
    chars = client.get("/api/characters").json()
    assert len(chars) == 10
    assert [c["id"] for c in chars] == list(range(10))
    assert all(c["gender"] == "girl" for c in chars[:5])
    assert all(c["gender"] == "boy" for c in chars[5:])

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


def test_boy_character_chat_and_history():
    uid = "ci_boy_character_user"
    client.post("/api/setup", json={"user_id": uid, "name": "Test", "mode": "friend", "character_id": 5, "adult": False})
    r = client.post("/api/chat", json={"user_id": uid, "character_id": 5, "language": "bn", "text": "হ্যালো"})
    assert r.status_code == 200
    assert r.json().get("reply")
    h = client.get(f"/api/history/{uid}/5")
    assert h.status_code == 200 and len(h.json()) == 2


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
    assert result.json() == {"password_configured": False}
    monkeypatch.setenv("ADMIN_PASSWORD", "ci-test-secret")
    assert client.get("/api/admin/config").json() == {"password_configured": True}


def test_core_routes_are_registered_once():
    from app.main import app
    paths = [route.path for route in app.routes]
    assert paths.count("/api/chat") == 1
    assert paths.count("/api/setup") == 1
    assert paths.count("/health") == 1



def test_ai_personalized_replies_are_not_shared_between_users(monkeypatch):
    import app.main as main
    calls = []
    async def fake_provider(messages, character):
        calls.append(1)
        return f"personalized AI reply {len(calls)}", "Gemini"
    monkeypatch.setattr(main, "qa_answer", lambda text: None)
    monkeypatch.setattr(main, "profile_reply", lambda text, cid: None)
    monkeypatch.setattr(main, "ask_provider", fake_provider)
    question = "unique cross-user cache isolation phrase zqv 20261220"
    for uid, name in [("ci_cache_user_one", "Asha"), ("ci_cache_user_two", "Ravi")]:
        client.post("/api/setup", json={"user_id": uid, "name": name, "character_id": 0})
        response = client.post("/api/chat", json={"user_id": uid, "character_id": 0, "language": "bn", "text": question})
        assert response.status_code == 200
    assert len(calls) == 2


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
