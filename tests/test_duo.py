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


def _register_test_account(client, identity):
    requested = client.post("/api/auth/register/request-otp", json={
        "identifier": identity,
        "password": "secure-duo-test-password",
        "name": "DUO Test",
    })
    assert requested.status_code == 200, requested.text
    verified = client.post("/api/auth/register/verify-otp", json={
        "identifier": identity,
        "otp": requested.json()["otp"],
    })
    assert verified.status_code == 200, verified.text
    user_id = verified.json()["user_id"]
    # DUO tests validate game APIs; provide a test-only completed setup state.
    _mark_ai_setup_complete(user_id)
    return user_id


def test_duo_invite_accept_room_sync_and_alternating_turns(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", "ci-duo-secret-value-at-least-32-bytes-long")
    # Make Snakes & Ladders deterministic: a roll of 3 ends the turn.
    monkeypatch.setattr(main.random, "randint", lambda low, high: 3)
    token = uuid.uuid4().hex
    identity_one = f"duo-one-{token}@example.com"
    identity_two = f"duo-two-{token}@example.com"
    one = TestClient(main.app, base_url="https://testserver")
    two = TestClient(main.app, base_url="https://testserver")
    user_one = user_two = room_id = invite_id = None
    try:
        user_one = _register_test_account(one, identity_one)
        user_two = _register_test_account(two, identity_two)

        # Seed a real friendship and online presence, as the app does for friends.
        c = main.db()
        now = time.time()
        c.execute("INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?)", (user_one, user_two, now))
        c.execute("INSERT INTO friends(user_id,friend_id,created) VALUES(?,?,?)", (user_two, user_one, now))
        c.execute("INSERT INTO live_presence(user_id,last_seen) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen", (user_two, now))
        c.commit()
        c.close()

        friends = one.get("/api/games/duo/friends")
        assert friends.status_code == 200
        assert any(friend["id"] == user_two for friend in friends.json()["friends"])

        sent = one.post("/api/games/duo/invite", json={"receiver_id": user_two, "game": "snakes"})
        assert sent.status_code == 200, sent.text
        invite_id = sent.json()["invite_id"]
        incoming = two.get("/api/games/duo/invites")
        assert incoming.status_code == 200
        assert any(invite["id"] == invite_id for invite in incoming.json()["invites"])

        accepted = two.post(f"/api/games/duo/invites/{invite_id}/respond", json={"accept": True})
        assert accepted.status_code == 200, accepted.text
        room_id = accepted.json()["room_id"]
        assert accepted.json()["game"] == "snakes"

        # Both independently authenticated accounts can read the same room.
        room_one = one.get(f"/api/games/duo/rooms/{room_id}")
        room_two = two.get(f"/api/games/duo/rooms/{room_id}")
        assert room_one.status_code == room_two.status_code == 200
        assert room_one.json()["room"]["player_one"] == user_one
        assert room_two.json()["room"]["player_two"] == user_two

        started = one.post(f"/api/games/duo/rooms/{room_id}/start")
        assert started.status_code == 200
        assert started.json()["turn_user"] == user_one

        # The receiver cannot move before the sender's turn.
        wrong_turn = two.post(f"/api/games/duo/rooms/{room_id}/move", json={"version": 0})
        assert wrong_turn.status_code == 403

        first_move = one.post(f"/api/games/duo/rooms/{room_id}/move", json={"version": 0})
        assert first_move.status_code == 200, first_move.text
        assert first_move.json()["version"] == 1
        assert first_move.json()["turn_user"] == user_two

        # The second account sees the committed state and can make its own turn.
        synced = two.get(f"/api/games/duo/rooms/{room_id}")
        assert synced.status_code == 200
        assert synced.json()["room"]["version"] == 1
        assert synced.json()["room"]["turn_user"] == user_two
        assert synced.json()["room"]["state"]["positions"] == [0, 0]

        second_move = two.post(f"/api/games/duo/rooms/{room_id}/move", json={"version": 1})
        assert second_move.status_code == 200, second_move.text
        assert second_move.json()["version"] == 2
        assert second_move.json()["turn_user"] == user_one

        final_sync = one.get(f"/api/games/duo/rooms/{room_id}")
        assert final_sync.status_code == 200
        assert final_sync.json()["room"]["version"] == 2
        assert final_sync.json()["room"]["turn_user"] == user_one
    finally:
        if room_id or invite_id or user_one or user_two:
            c = main.db()
            if room_id:
                c.execute("DELETE FROM game_duo_rooms WHERE id=?", (room_id,))
            if invite_id:
                c.execute("DELETE FROM game_duo_invites WHERE id=?", (invite_id,))
            if user_one and user_two:
                c.execute("DELETE FROM friends WHERE (user_id=? AND friend_id=?) OR (user_id=? AND friend_id=?)", (user_one, user_two, user_two, user_one))
            for uid in (user_one, user_two):
                if uid:
                    c.execute("DELETE FROM notifications WHERE user_id=? AND unique_key LIKE 'game-invite%'", (uid,))
            for uid in (user_one, user_two):
                if uid:
                    c.execute("DELETE FROM live_presence WHERE user_id=?", (uid,))
                    c.execute("DELETE FROM auth_accounts WHERE user_id=?", (uid,))
                    c.execute("DELETE FROM users WHERE id=?", (uid,))
            for identity in (identity_one, identity_two):
                c.execute("DELETE FROM auth_attempts WHERE identity=?", (identity,))
            c.commit()
            c.close()
        one.close()
        two.close()



def test_duo_quick_match_pairs_two_online_players_without_invites(monkeypatch):
    import uuid
    import time
    from fastapi.testclient import TestClient
    import app.main as main

    monkeypatch.setenv("AUTH_SECRET", "ci-duo-secret-value-at-least-32-bytes-long")
    token = uuid.uuid4().hex
    identity_one = f"quick-one-{token}@example.com"
    identity_two = f"quick-two-{token}@example.com"
    one = TestClient(main.app, base_url="https://testserver")
    two = TestClient(main.app, base_url="https://testserver")
    user_one = user_two = room_id = None
    try:
        user_one = _register_test_account(one, identity_one)
        user_two = _register_test_account(two, identity_two)
        # No Live Chat presence is seeded: pressing Quick Match must heartbeat both players.
        waiting = one.post("/api/games/duo/quick-match", json={"game": "snakes"})
        assert waiting.status_code == 200, waiting.text
        assert waiting.json()["status"] == "waiting"

        matched = two.post("/api/games/duo/quick-match", json={"game": "snakes"})
        assert matched.status_code == 200, matched.text
        assert matched.json()["status"] == "matched"
        room_id = matched.json()["room_id"]

        first_poll = one.post("/api/games/duo/quick-match", json={"game": "snakes"})
        assert first_poll.status_code == 200, first_poll.text
        assert first_poll.json()["status"] == "matched"
        assert first_poll.json()["room_id"] == room_id

        room_one = one.get(f"/api/games/duo/rooms/{room_id}")
        room_two = two.get(f"/api/games/duo/rooms/{room_id}")
        assert room_one.status_code == room_two.status_code == 200
        assert room_one.json()["room"]["status"] == "playing"
        assert room_one.json()["room"]["player_one"] == user_one
        assert room_one.json()["room"]["player_two"] == user_two
        assert room_two.json()["room"]["id"] == room_id
    finally:
        c = main.db()
        if room_id:
            c.execute("DELETE FROM game_duo_rooms WHERE id=?", (room_id,))
        if user_one and user_two:
            c.execute("DELETE FROM game_duo_queue WHERE user_id IN (?,?)", (user_one, user_two))
            c.execute("DELETE FROM live_presence WHERE user_id IN (?,?)", (user_one, user_two))
            c.execute("DELETE FROM auth_accounts WHERE user_id IN (?,?)", (user_one, user_two))
            c.execute("DELETE FROM users WHERE id IN (?,?)", (user_one, user_two))
        for identity in (identity_one, identity_two):
            c.execute("DELETE FROM auth_attempts WHERE identity=?", (identity,))
        c.commit()
        c.close()
        one.close()
        two.close()


def test_duo_missed_turn_is_passed_to_opponent_without_ending_match(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", "ci-duo-timeout-secret-value-at-least-32-bytes")
    token = uuid.uuid4().hex
    one = TestClient(main.app, base_url="https://testserver")
    two = TestClient(main.app, base_url="https://testserver")
    user_one = user_two = room_id = None
    try:
        user_one = _register_test_account(one, f"timeout-one-{token}@example.com")
        user_two = _register_test_account(two, f"timeout-two-{token}@example.com")
        room_id = "timeout-" + token
        c = main.db()
        c.execute(
            "INSERT INTO game_duo_rooms(id,game,player_one,player_two,status,state_json,version,turn_user,updated) VALUES(?,?,?,?,'playing','{}',0,?,?)",
            (room_id, "carrom", user_one, user_two, user_one, time.time() - 11),
        )
        c.commit()
        c.close()

        room = one.get(f"/api/games/duo/rooms/{room_id}")
        assert room.status_code == 200, room.text
        data = room.json()["room"]
        assert data["status"] == "playing"
        assert data["turn_user"] == user_two
        assert data["version"] == 1
        assert data["turn_seconds"] == 10
        assert 0 <= data["turn_remaining"] <= 10

        # The player whose turn was missed cannot submit a late move.
        late_move = one.post(f"/api/games/duo/rooms/{room_id}/move", json={"version": 0})
        assert late_move.status_code == 409
        opponent_view = two.get(f"/api/games/duo/rooms/{room_id}")
        assert opponent_view.status_code == 200
        assert opponent_view.json()["room"]["turn_user"] == user_two
    finally:
        c = main.db()
        if room_id:
            c.execute("DELETE FROM game_duo_rooms WHERE id=?", (room_id,))
        for uid in (user_one, user_two):
            if uid:
                c.execute("DELETE FROM auth_accounts WHERE user_id=?", (uid,))
                c.execute("DELETE FROM users WHERE id=?", (uid,))
        c.execute("DELETE FROM auth_attempts WHERE identity LIKE ?", (f"%{token}%",))
        c.commit()
        c.close()
        one.close()
        two.close()
