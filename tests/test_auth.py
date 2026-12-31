import uuid
import asyncio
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
    monkeypatch.delenv('MAYA_TEST_MODE',raising=False)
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
        # Every newly registered account must complete the mandatory BYOK setup.
        setup_status=client.get("/api/ai-setup/status")
        assert setup_status.status_code==200
        assert setup_status.json()["required"] is True
        blocked=client.get(f"/api/profile/{user_id}")
        assert blocked.status_code==423,blocked.text
        assert blocked.json().get("setup_required") is True
        # Exercise the real setup endpoint without contacting Google's live API.
        async def accept_test_key(_api_key):
            return True,None
        monkeypatch.setattr(main,'_validate_gemini_key',accept_test_key)
        test_key='AIza'+'x'*32
        completed=client.post('/api/ai-setup/complete',json={'api_key':test_key})
        assert completed.status_code==200,completed.text
        assert client.get('/api/ai-setup/status').json()['required'] is False
        credential=main.db()
        saved=credential.execute('SELECT encrypted_key,setup_complete FROM user_ai_credentials WHERE user_id=?',(user_id,)).fetchone()
        credential.close()
        assert saved and saved['setup_complete']
        assert saved['encrypted_key']!=test_key
        assert main._user_ai_fernet().decrypt(saved['encrypted_key'].encode()).decode()==test_key
        assert client.get(f"/api/profile/{user_id}").status_code==200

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



def test_user_ai_encryption_key_is_stable_for_same_auth_secret(monkeypatch):
    from cryptography.fernet import InvalidToken

    monkeypatch.setenv('AUTH_SECRET','stable-ci-auth-secret-value-at-least-32-bytes')
    encrypted = main._user_ai_fernet().encrypt(b'AIza-test-key-material')
    # A newly-created Fernet instance (as after a process restart) must decrypt it.
    assert main._user_ai_fernet().decrypt(encrypted) == b'AIza-test-key-material'

    monkeypatch.setenv('AUTH_SECRET','different-ci-auth-secret-value-at-least-32')
    with pytest.raises(InvalidToken):
        main._user_ai_fernet().decrypt(encrypted)


def test_shared_qa_filter_keeps_general_questions_and_rejects_personal_data():
    assert main._shared_qa_allowed(
        'What is photosynthesis?',
        'Photosynthesis is the process by which plants convert light energy into chemical energy.'
    )
    assert not main._shared_qa_allowed(
        'What is my phone number?',
        'Your phone number is private.'
    )
    assert not main._shared_qa_allowed(
        'What is the capital of India?',
        'Contact support at person@example.com for more information.'
    )
    assert not main._shared_qa_allowed(
        'How do I reset my password?',
        'Use the password reset page.'
    )
    # Even a general question must not be shared if the generated answer
    # unexpectedly incorporates personal chat history.
    assert not main._shared_qa_allowed(
        'What is photosynthesis?',
        'Since you told me your home address, I will explain it using your location.'
    )
    assert not main._shared_qa_allowed(
        'What is photosynthesis?',
        'I remember that you shared a private detail earlier.'
    )



def test_guest_account_requires_ai_setup(monkeypatch):
    monkeypatch.delenv('MAYA_TEST_MODE',raising=False)
    monkeypatch.setenv('AUTH_SECRET','ci-auth-secret-value-at-least-32-bytes-long')
    client=TestClient(main.app,base_url="https://testserver")
    guest_id=None
    try:
        created=client.post('/api/auth/guest')
        assert created.status_code==200,created.text
        guest_id=created.json()['user_id']
        assert guest_id.startswith('guest_')
        status=client.get('/api/ai-setup/status')
        assert status.status_code==200
        assert status.json()['required'] is True
        blocked=client.get(f'/api/profile/{guest_id}')
        assert blocked.status_code==423,blocked.text
        assert blocked.json().get('setup_required') is True
    finally:
        if guest_id:
            c=main.db()
            c.execute("DELETE FROM user_ai_credentials WHERE user_id=?",(guest_id,))
            c.execute("DELETE FROM messages WHERE user_id=?",(guest_id,))
            c.execute("DELETE FROM users WHERE id=?",(guest_id,))
            c.commit()
            c.close()
        client.close()



def test_gemini_validation_fails_over_to_next_model(monkeypatch):
    attempted=[]
    class FakeResponse:
        def __init__(self,status_code):
            self.status_code=status_code
        def json(self):
            return {'error':{'status':'NOT_FOUND','message':'Model unavailable'}}
    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self,*args):
            return False
        async def post(self,url,**kwargs):
            attempted.append(url.rsplit('/models/',1)[1].split(':',1)[0])
            return FakeResponse(404 if len(attempted)==1 else 200)
    monkeypatch.setattr(main.httpx,'AsyncClient',lambda **kwargs:FakeClient())
    valid,error=asyncio.run(main._validate_gemini_key('AIza'+'x'*32))
    assert valid is True
    assert error is None
    assert attempted==['gemini-3.8-flash','gemini-3.6-flash']


def test_gemini_validation_accepts_recognized_key_when_all_models_are_quota_limited(monkeypatch):
    attempted=[]
    class FakeResponse:
        status_code=429
        def json(self):
            return {'error':{'status':'RESOURCE_EXHAUSTED','message':'Quota exceeded'}}
    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self,*args):
            return False
        async def post(self,url,**kwargs):
            attempted.append(url.rsplit('/models/',1)[1].split(':',1)[0])
            return FakeResponse()
    monkeypatch.setattr(main.httpx,'AsyncClient',lambda **kwargs:FakeClient())
    valid,error=asyncio.run(main._validate_gemini_key('AIza'+'x'*32))
    assert valid is True
    assert error is None
    assert attempted==['gemini-3.8-flash','gemini-3.6-flash','gemini-3.5-flash-lite']



def test_shared_qa_is_global_but_isolated_by_language_and_character():
    question_key='test-shared-global-'+uuid.uuid4().hex
    question='What is photosynthesis?'
    answer='Photosynthesis converts light energy into chemical energy.'
    connection=main.db()
    try:
        # Simulate user A writing a safe answer to the shared table.
        connection.execute(
            'INSERT INTO shared_qa(language,character_id,question_key,question,answer,provider,created) VALUES(?,?,?,?,?,?,?)',
            ('en',7,question_key,question,answer,'Gemini',time.time()),
        )
        connection.commit()
        # User B has no user_id filter: the exact same language/character key is reusable.
        from_other_user=connection.execute(
            'SELECT answer FROM shared_qa WHERE language=? AND character_id=? AND question_key=?',
            ('en',7,question_key),
        ).fetchone()
        assert from_other_user and from_other_user['answer']==answer
        assert connection.execute(
            'SELECT 1 FROM shared_qa WHERE language=? AND character_id=? AND question_key=?',
            ('bn',7,question_key),
        ).fetchone() is None
        assert connection.execute(
            'SELECT 1 FROM shared_qa WHERE language=? AND character_id=? AND question_key=?',
            ('en',8,question_key),
        ).fetchone() is None
    finally:
        connection.execute('DELETE FROM shared_qa WHERE question_key=?',(question_key,))
        connection.commit()
        connection.close()



def test_gemini_system_instruction_keeps_global_rules_and_selected_character_persona():
    system_text=main._gemini_system_instruction(
        {'persona':{'traits':'kind and cheerful'}},
        translation_only=False,
    )
    assert 'MAYABANDHAN' in system_text
    assert 'kind and cheerful' in system_text
    translation_text=main._gemini_system_instruction(None,translation_only=True)
    assert translation_text==''


def test_ai_setup_boolean_reset_sql_is_postgres_compatible():
    from app.database import _rewrite_sql

    rewritten, params = _rewrite_sql(
        'UPDATE user_ai_credentials SET setup_complete=FALSE WHERE user_id=?',
        ('test-user',),
    )
    assert rewritten == 'UPDATE app_user_ai_credentials SET setup_complete=FALSE WHERE user_id=%s'
    assert params == ('test-user',)


def test_new_aq_key_retries_after_google_activation_window(monkeypatch):
    attempted=[]
    slept=[]

    class FakeResponse:
        def __init__(self,status_code):
            self.status_code=status_code
        def json(self):
            return {'error':{'status':'UNAUTHENTICATED','message':'Request had invalid authentication credentials.'}}

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self,*args):
            return False
        async def post(self,url,**kwargs):
            attempted.append(url.rsplit('/models/',1)[1].split(':',1)[0])
            return FakeResponse(401 if len(attempted)<=3 else 200)

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr(main.httpx,'AsyncClient',lambda **kwargs:FakeClient())
    monkeypatch.setattr(main.asyncio,'sleep',fake_sleep)
    valid,error=asyncio.run(main._validate_gemini_key('AQ.'+'x'*40))
    assert valid is True
    assert error is None
    assert slept==[60]
    assert attempted==['gemini-3.8-flash','gemini-3.6-flash','gemini-3.5-flash-lite','gemini-3.8-flash']


def test_new_aq_key_retries_after_temporary_api_key_invalid_response(monkeypatch):
    attempted=[]
    slept=[]

    class FakeResponse:
        def __init__(self,status_code):
            self.status_code=status_code
        def json(self):
            return {'error':{'status':'INVALID_ARGUMENT','message':'API key not valid. Please pass a valid API key.'}}

    class FakeClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self,*args):
            return False
        async def post(self,url,**kwargs):
            attempted.append(url.rsplit('/models/',1)[1].split(':',1)[0])
            return FakeResponse(400 if len(attempted)<=3 else 200)

    async def fake_sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr(main.httpx,'AsyncClient',lambda **kwargs:FakeClient())
    monkeypatch.setattr(main.asyncio,'sleep',fake_sleep)
    valid,error=asyncio.run(main._validate_gemini_key('AQ.'+'x'*40))
    assert valid is True
    assert error is None
    assert slept==[60]
    assert len(attempted)==4
