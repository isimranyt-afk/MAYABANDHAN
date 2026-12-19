from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_and_five_girls():
    assert client.get("/health").json()["ok"] is True
    chars = client.get("/api/characters").json()
    assert len(chars) == 5
    assert [c["id"] for c in chars] == [0, 1, 2, 3, 4]
    assert all(c["gender"] == "girl" for c in chars)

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
