import uuid
import time
import pytest
from fastapi.testclient import TestClient
import app.main as main


def _mark_ai_setup_complete(user_id):
    connection = main.db()
    encrypted = main._user_ai_fernet().encrypt(b'AIza' + b'x' * 32).decode()
    connection.execute(
        'INSERT INTO user_ai_credentials(user_id,encrypted_key,setup_complete,updated) VALUES(?,?,1,?)',
        (user_id, encrypted, time.time()),
    )
    connection.commit()
    connection.close()


@pytest.mark.parametrize("identifier", [
    lambda token: f"maya-{token}@example.com",
    lambda token: f"+9198{token[:8]}",
])
def test_register_login_session_and_logout(identifier,monkeypatch):
    monkeypatch.setenv('AUTH_SECRET','ci-auth-secret-value-at-least-32-bytes-long')
    token=uuid.uuid4().hex[:8]
    identity=identifier(token) if "@" in identifier(token) else f"+9198{int(token,16):08d}"
    client=TestClient(main.app,base_url="https://testserver")
    user_id=None
    try:
        # Protected app routes must not accept a caller-supplied user id alone.
        denied=client.post("/api/setup",json={
            "user_id":"forged-user","name":"Test","character_id":0
        })
        assert denied.status_code==401

        otp_request=client.post("/api/auth/register/request-otp",json={
            "identifier":identity,"password":"secure-test-password","name":"Auth Test"
        })
        assert otp_request.status_code==200,otp_request.text
        created=client.post("/api/auth/register/verify-otp",json={
            "identifier":identity,"otp":otp_request.json()["otp"]
        })
        assert created.status_code==200,created.text
        user_id=created.json()["user_id"]
        assert client.get("/api/auth/session").json()["authenticated"] is True
        # This test exercises account/session behavior, not live Gemini validation.
        _mark_ai_setup_complete(user_id)

        setup=client.post("/api/setup",json={
            "user_id":user_id,"name":"Auth Test","character_id":0
        })
        assert setup.status_code==200,setup.text

        duplicate=client.post("/api/auth/register/request-otp",json={
            "identifier":identity,"password":"secure-test-password","name":"Duplicate"
        })
        assert duplicate.status_code==409

        client.cookies.clear()
        wrong=client.post("/api/auth/login",json={
            "identifier":identity,"password":"wrong-password"
        })
        assert wrong.status_code==401

        login=client.post("/api/auth/login",json={
            "identifier":identity,"password":"secure-test-password"
        })
        assert login.status_code==200,login.text
        assert client.get("/api/auth/session").json()["user_id"]==user_id
        assert client.get(f"/api/profile/{user_id}").status_code==200

        assert client.post("/api/auth/logout").status_code==200
        client.cookies.clear()
        assert client.get("/api/auth/session").json()["authenticated"] is False
        assert client.get(f"/api/profile/{user_id}").status_code==401
    finally:
        if user_id:
            c=main.db()
            c.execute("DELETE FROM messages WHERE user_id=?",(user_id,))
            c.execute("DELETE FROM auth_accounts WHERE user_id=?",(user_id,))
            c.execute("DELETE FROM users WHERE id=?",(user_id,))
            c.execute("DELETE FROM auth_attempts WHERE identity=?",(identity,))
            c.commit()
            c.close()
        client.close()



def test_gemini_invalid_key_detection_does_not_confuse_model_errors():
    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
        def json(self):
            return self._payload

    assert main._gemini_key_is_invalid(FakeResponse(400, {
        "error": {"status": "INVALID_ARGUMENT", "message": "API key not valid. Please pass a valid API key."}
    }))
    assert main._gemini_key_is_invalid(FakeResponse(401, {"error": {"message": "Unauthorized"}}))
    assert not main._gemini_key_is_invalid(FakeResponse(403, {
        "error": {"status": "PERMISSION_DENIED", "message": "This model is not enabled for this project."}
    }))
    assert not main._gemini_key_is_invalid(FakeResponse(429, {
        "error": {"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded."}
    }))
