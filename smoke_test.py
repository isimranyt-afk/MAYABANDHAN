import os
import uuid
os.environ.setdefault("AUTH_SECRET","ci-smoke-auth-secret-value-at-least-32-bytes")
from fastapi.testclient import TestClient
from app.main import app


def test_app():
    c=TestClient(app,base_url="https://testserver")
    assert c.get('/').status_code==200
    chars=c.get('/api/characters').json()
    assert chars==[]
    identifier=f"smoke-{uuid.uuid4().hex}@example.com"
    otp=c.post('/api/auth/register/request-otp',json={
        'identifier':identifier,'password':'smoke-test-password',
        'name':'পরীক্ষা','language':'bn'
    })
    assert otp.status_code==200,otp.text
    created=c.post('/api/auth/register/verify-otp',json={
        'identifier':identifier,'otp':otp.json()['otp']
    })
    assert created.status_code==200,created.text
    uid=created.json()['user_id']
    assert c.post('/api/setup',json={'user_id':uid,'name':'পরীক্ষা','character_id':0}).status_code==200
    assert c.post('/api/chat',json={'user_id':uid,'character_id':0,'language':'bn','text':'তোমার নাম কী?'}).status_code==200
    assert len(c.get(f'/api/history/{uid}/0').json())>=2
    assert c.get('/api/admin/stats').status_code==403
    print('SMOKE TEST PASSED')


if __name__=='__main__': test_app()
