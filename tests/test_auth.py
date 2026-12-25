import uuid
import pytest
from fastapi.testclient import TestClient
import app.main as main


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



def test_games_duo_room_invite_match_voice_and_leaderboard(monkeypatch):
    monkeypatch.setenv('AUTH_SECRET','ci-games-auth-secret-value-at-least-32-bytes-long')
    client_a=TestClient(main.app,base_url='https://testserver')
    client_b=TestClient(main.app,base_url='https://testserver')
    token=uuid.uuid4().hex[:10]
    identity_a=f'maya-game-a-{token}@example.com'
    identity_b=f'maya-game-b-{token}@example.com'
    user_a=user_b=room_id=None

    def register(client,identity,name):
        requested=client.post('/api/auth/register/request-otp',json={
            'identifier':identity,'password':'secure-game-password','name':name
        })
        assert requested.status_code==200,requested.text
        verified=client.post('/api/auth/register/verify-otp',json={
            'identifier':identity,'otp':requested.json()['otp']
        })
        assert verified.status_code==200,verified.text
        return verified.json()['user_id']

    try:
        user_a=register(client_a,identity_a,'Game Host')
        user_b=register(client_b,identity_b,'Game Guest')
        setup_a=client_a.post('/api/setup',json={'user_id':user_a,'name':'Game Host','character_id':0})
        setup_b=client_b.post('/api/setup',json={'user_id':user_b,'name':'Game Guest','character_id':0})
        assert setup_a.status_code==200 and setup_b.status_code==200

        created=client_a.post('/api/games/rooms',json={'game_id':'gun','max_players':2})
        assert created.status_code==200,created.text
        room_id=created.json()['room']['room_id']
        assert len(created.json()['room']['members'])==1

        invite=client_a.post('/api/games/rooms/invite',json={
            'room_id':room_id,'receiver_id':user_b
        })
        assert invite.status_code==200,invite.text
        incoming=client_b.get('/api/games/incoming')
        assert incoming.status_code==200
        assert any(item['room_id']==room_id for item in incoming.json()['invites'])

        accepted=client_b.post('/api/games/rooms/respond',json={
            'room_id':room_id,'accept':True
        })
        assert accepted.status_code==200,accepted.text
        assert len(accepted.json()['room']['members'])==2

        started=client_a.post('/api/games/rooms/start',json={'room_id':room_id})
        assert started.status_code==200,started.text
        assert started.json()['room']['started_at']
        assert client_b.post('/api/games/rooms/state',json={
            'room_id':room_id,'x':555,'y':318,'score':5,'life':3,'action':'collect'
        }).status_code==200

        signal=client_a.post('/api/games/rooms/voice/signal',json={
            'room_id':room_id,'receiver_id':user_b,'kind':'offer',
            'payload':{'type':'offer','sdp':'test-sdp'}
        })
        assert signal.status_code==200,signal.text
        events=client_b.get('/api/games/rooms/voice/events',params={'room_id':room_id,'after':0})
        assert events.status_code==200
        assert any(item['kind']=='offer' and item['from']==user_a for item in events.json()['events'])

        first=client_a.post('/api/games/rooms/result',json={
            'room_id':room_id,'score':10,'elapsed':30
        })
        second=client_b.post('/api/games/rooms/result',json={
            'room_id':room_id,'score':15,'elapsed':28
        })
        assert first.status_code==200 and second.status_code==200
        assert second.json()['room']['finished'] is True
        board=client_a.get('/api/games/leaderboard/gun')
        assert board.status_code==200
        assert {item['user_id'] for item in board.json()['top']} >= {user_a,user_b}
    finally:
        if room_id:
            c=main.db()
            c.execute('DELETE FROM live_messages WHERE content LIKE ?',('MAYA_GAME_EVT:'+room_id+':%',))
            c.commit(); c.close()
        for uid,identity in ((user_a,identity_a),(user_b,identity_b)):
            if uid:
                c=main.db()
                c.execute('DELETE FROM live_messages WHERE sender_id=? OR receiver_id=?',(uid,uid))
                c.execute('DELETE FROM auth_accounts WHERE user_id=?',(uid,))
                c.execute('DELETE FROM users WHERE id=?',(uid,))
                c.execute('DELETE FROM auth_attempts WHERE identity=?',(identity,))
                c.commit(); c.close()
        client_a.close(); client_b.close()
