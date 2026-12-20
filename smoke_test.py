from fastapi.testclient import TestClient
from app.main import app

def test_app():
    c=TestClient(app)
    assert c.get('/').status_code==200
    chars=c.get('/api/characters').json()
    assert len(chars)==5
    assert [ch['id'] for ch in chars]==list(range(5))
    assert all('gender' not in ch and 'age' not in ch for ch in chars)
    for ch in chars:
        assert c.get(ch['image']).status_code==200
    assert c.post('/api/setup',json={'user_id':'smoke-user','name':'পরীক্ষা','character_id':0}).status_code==200
    assert c.post('/api/chat',json={'user_id':'smoke-user','character_id':0,'language':'bn','text':'তোমার নাম কী?'}).status_code==200
    assert len(c.get('/api/history/smoke-user/0').json())>=2
    assert c.get('/api/admin/stats').status_code==403
    print('SMOKE TEST PASSED')

if __name__=='__main__': test_app()
