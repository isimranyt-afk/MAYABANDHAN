import math
import pytest
from fastapi import HTTPException
from pathlib import Path

from app.main import (
    _duo_carrom_initial_state,
    _duo_carrom_shot,
    _duo_chess_board_from_state,
    _duo_chess_transition_valid,
    _duo_chess_terminal_result,
    _duo_ludo_roll,
    _duo_solguti_apply,
    _duo_solguti_initial_state,
    _duo_solguti_geometry,
    _duo_solguti_moves,
    _duo_snakes_roll,
    _game_duo_board_ready,
    _game_duo_invite_accept_value,
    _game_duo_turn_seconds,
    _game_duo_timeout_expired,
    _valid_duo_chess_state,
)


def test_duo_turn_limits_for_all_five_games():
    assert _game_duo_turn_seconds("ludo") == 30
    for game in ("solguti", "chess", "snakes", "carrom"):
        assert _game_duo_turn_seconds(game) == 10
    assert _game_duo_turn_seconds("unknown") is None


def test_duo_timeout_deadline_is_authoritative_for_automatic_turn_pass():
    active = {"status": "playing", "game": "carrom", "updated": 100.0}
    assert not _game_duo_timeout_expired(active, now=109.9)
    assert _game_duo_timeout_expired(active, now=110.0)
    ludo = {"status": "playing", "game": "ludo", "updated": 100.0}
    assert not _game_duo_timeout_expired(ludo, now=129.9)
    assert _game_duo_timeout_expired(ludo, now=130.0)
    sholo = {"status": "playing", "game": "solguti", "updated": 100.0}
    assert not _game_duo_timeout_expired(sholo, now=109.9)
    assert _game_duo_timeout_expired(sholo, now=110.0)
    assert not _game_duo_timeout_expired({"status": "finished", "game": "carrom", "updated": 1.0}, now=999.0)
    assert not _game_duo_timeout_expired({"status": "playing", "game": "unknown", "updated": 1.0}, now=999.0)


def test_duo_invite_response_route_is_registered_to_request_handler():
    from app.main import app
    route = next(
        route for route in app.routes
        if getattr(route, "path", None) == "/api/games/duo/invites/{invite_id}/respond"
    )
    assert route.endpoint.__name__ == "game_duo_respond"


def test_duo_invite_response_requires_explicit_boolean():
    assert _game_duo_invite_accept_value({"accept": True}) is True
    assert _game_duo_invite_accept_value({"accept": False}) is False
    for invalid in ({}, {"accept": "false"}, {"accept": "true"}, {"accept": 0}, {"accept": 1}, None):
        with pytest.raises(HTTPException) as exc:
            _game_duo_invite_accept_value(invalid)
        assert exc.value.status_code == 400


def test_all_five_duo_board_engines_are_ready():
    for game in ("ludo", "solguti", "chess", "snakes", "carrom"):
        assert _game_duo_board_ready(game)
    assert not _game_duo_board_ready("unknown")
    assert not _game_duo_board_ready(None)


def test_chess_snapshot_replays_legal_history_and_matches_fen():
    valid = {
        "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        "history": ["e4"],
    }
    assert _valid_duo_chess_state(valid)
    assert _valid_duo_chess_state(valid, version=0)
    assert not _valid_duo_chess_state(valid, version=1)
    assert not _valid_duo_chess_state({"fen": "not a fen", "history": ["e4"]})
    assert not _valid_duo_chess_state({"fen": valid["fen"], "history": ["e5"]})
    assert not _valid_duo_chess_state({"fen": valid["fen"], "history": ["e4", "e5"]})
    assert not _valid_duo_chess_state({"fen": valid["fen"], "history": [""]})
    assert not _valid_duo_chess_state({"fen": valid["fen"], "history": "e4"})


def test_chess_transition_requires_one_legal_move_by_current_player():
    initial = {}
    white_move = {
        "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        "history": ["e4"],
    }
    black_move = {
        "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
        "history": ["e4", "e5"],
    }
    assert _duo_chess_transition_valid(initial, white_move, 0, True)
    assert not _duo_chess_transition_valid(initial, white_move, 0, False)
    assert _duo_chess_transition_valid(white_move, black_move, 1, False)
    assert not _duo_chess_transition_valid(white_move, black_move, 1, True)
    assert not _duo_chess_transition_valid(initial, black_move, 1, True)


def test_chess_board_reconstructs_checkmate():
    state = {
        "fen": "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
        "history": ["f3", "e5", "g4", "Qh4#"],
    }
    board = _duo_chess_board_from_state(state)
    assert board is not None and board.is_checkmate()
    assert _duo_chess_terminal_result(state) == 'checkmate'


def test_solguti_has_sixteen_pieces_each_and_legal_first_move():
    state = _duo_solguti_initial_state()
    board = state["board"]
    points, edges = _duo_solguti_geometry()
    assert len(points) == 37 and len(set(points)) == 37
    assert len(edges) == 37 and all(edges)
    assert [points[i] for i in range(25)] == [(72+c*54,150+r*50) for r in range(5) for c in range(5)]
    assert len(board) == 37
    assert board[10:15] == [None] * 5
    assert board.count("p1") == 16
    assert board.count("p2") == 16
    assert (10, None) in _duo_solguti_moves(board, "p1", 15)
    updated, captured, chain, won = _duo_solguti_apply(state, "p1", 15, 10)
    assert updated["board"][15] is None and updated["board"][10] == "p1"
    assert not captured and not chain and not won


def test_solguti_capture_and_illegal_move_validation():
    board = [None] * 37
    board[15] = "p1"
    board[10] = "p2"
    updated, captured, chain, won = _duo_solguti_apply({"board": board}, "p1", 15, 5)
    assert captured and not chain and won
    assert updated["board"][15] is None and updated["board"][10] is None
    assert updated["board"][5] == "p1"
    with pytest.raises(ValueError):
        _duo_solguti_apply({"board": board}, "p1", 15, 20)


def test_solguti_requires_capture_when_any_piece_can_capture():
    board = [None] * 37
    board[15] = "p1"
    board[20] = "p1"
    board[10] = "p2"
    # Piece 20 has a quiet adjacent move, but piece 15 can capture 10.
    with pytest.raises(ValueError):
        _duo_solguti_apply({"board": board}, "p1", 20, 21)
    updated, captured, chain, won = _duo_solguti_apply({"board": board}, "p1", 15, 5)
    assert captured and updated["board"][10] is None


def test_solguti_chain_capture_must_continue_with_same_piece():
    board = [None] * 37
    board[0] = "p1"
    board[20] = "p1"
    board[1] = "p2"
    board[3] = "p2"
    updated, captured, chain, won = _duo_solguti_apply({"board": board}, "p1", 0, 2)
    assert captured and chain and not won
    assert updated["chain_from"] == 2
    with pytest.raises(ValueError):
        _duo_solguti_apply(updated, "p1", 20, 15)
    finished, captured, chain, won = _duo_solguti_apply(updated, "p1", 2, 4)
    assert captured and not chain and won
    assert finished["board"][1] is None and finished["board"][3] is None


def test_snakes_six_to_start_ladders_snakes_and_exact_finish():
    state, next_player, won = _duo_snakes_roll({"positions": [0, 0]}, 0, 3)
    assert state["positions"] == [0, 0] and next_player == 1 and not won
    state, next_player, won = _duo_snakes_roll({"positions": [0, 0]}, 0, 6)
    assert state["positions"] == [6, 0] and next_player == 0 and not won
    state, next_player, won = _duo_snakes_roll({"positions": [1, 0]}, 0, 2)
    assert state["positions"] == [22, 0] and next_player == 1 and not won
    state, next_player, won = _duo_snakes_roll({"positions": [25, 0]}, 0, 2)
    assert state["positions"] == [1, 0] and next_player == 1 and not won
    state, next_player, won = _duo_snakes_roll({"positions": [95, 0]}, 0, 5)
    assert state["positions"] == [100, 0] and next_player == 0 and won
    state, next_player, won = _duo_snakes_roll({"positions": [98, 0]}, 0, 5)
    assert state["positions"] == [98, 0] and next_player == 1 and not won


def test_snakes_rejects_malformed_positions_and_rolls():
    for state in ({"positions": [0]}, {"positions": [-1, 0]}, {"positions": [101, 0]},
                  {"positions": [True, 0]}, {"positions": "0,0"}):
        with pytest.raises(ValueError):
            _duo_snakes_roll(state, 0, 3)
    for player, roll in ((2, 3), (-1, 3), (0, 0), (0, 7), (0, True)):
        with pytest.raises(ValueError):
            _duo_snakes_roll({"positions": [0, 0]}, player, roll)


def test_ludo_entry_capture_exact_finish_and_three_sixes():
    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [-1, -1]
    assert not captured and not won and not extra
    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 6)
    assert state["positions"] == [0, -1] and extra
    state, captured, won, extra = _duo_ludo_roll({"positions": [4, 31], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [5, -1]
    assert captured and not won and extra
    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [58, -1] and won
    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 2)
    assert state["positions"] == [57, -1] and not won and not extra
    state, captured, won, extra = _duo_ludo_roll({"positions": [10, -1], "six_run": [2, 0]}, 0, 6)
    assert state["positions"] == [10, -1] and state["six_run"] == [0, 0]
    assert not captured and not won and not extra

    # An opponent action breaks the previous player's consecutive-six streak.
    state, captured, won, extra = _duo_ludo_roll({"positions": [10, -1], "six_run": [2, 1]}, 1, 1)
    assert state["six_run"] == [0, 0]
    assert not captured and not won and not extra


def test_ludo_safe_square_and_invalid_state():
    state, captured, won, extra = _duo_ludo_roll({"positions": [7, 34], "six_run": [0, 0]}, 0, 1)
    assert not captured and state["positions"] == [8, 34]
    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [59, -1], "six_run": [0, 0]}, 0, 1)
    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [-1, -1], "six_run": [3, 0]}, 0, 2)


def test_carrom_initial_board_and_authoritative_shot():
    state = _duo_carrom_initial_state()
    assert len(state["coins"]) == 19 and state["scores"] == [0, 0]
    assert state["colors"] == ["white", "black"]
    for i, coin in enumerate(state["coins"]):
        for other in state["coins"][i + 1:]:
            assert math.hypot(coin["x"] - other["x"], coin["y"] - other["y"]) >= 16
    moved, pocketed, won = _duo_carrom_shot(state, 0, 180, 0, -12)
    assert len(moved["coins"]) <= 19 and len(moved["scores"]) == 2
    assert not won
    with pytest.raises(ValueError):
        _duo_carrom_shot(state, 0, 180, 0, 12)
    with pytest.raises(ValueError):
        _duo_carrom_shot(state, 0, 180, 0, -25)
    with pytest.raises(ValueError):
        _duo_carrom_shot(state, 0, 400, 0, -12)
    with pytest.raises(ValueError):
        _duo_carrom_shot(state, 2, 180, 0, -12)


def test_carrom_pocket_scoring_and_opponent_coin_return():
    white_coin = {"coins": [{"x": 35.0, "y": 35.0, "c": "white"}],
                  "scores": [0, 0], "colors": ["white", "black"], "striker_x": 48}
    updated, pocketed, won = _duo_carrom_shot(white_coin, 0, 48, 0, -1)
    assert pocketed and not won and updated["scores"] == [1, 0]
    assert updated["coins"] == []

    black_coin = {"coins": [{"x": 35.0, "y": 35.0, "c": "black"}],
                  "scores": [0, 0], "colors": ["white", "black"], "striker_x": 48}
    updated, pocketed, won = _duo_carrom_shot(black_coin, 0, 48, 0, -1)
    assert not pocketed and not won and updated["scores"] == [0, 0]
    assert len(updated["coins"]) == 1
    assert updated["coins"][0]["c"] == "black"
    assert updated["coins"][0]["x"] == 180.0
    assert updated["coins"][0]["y"] == 180.0



def test_carrom_queen_must_be_covered_by_same_player():
    queen = {"coins": [{"x": 35.0, "y": 35.0, "c": "red"}],
             "scores": [0, 0], "colors": ["white", "black"], "striker_x": 180}
    pending, pocketed, won = _duo_carrom_shot(queen, 0, 180, 0, -1)
    assert pocketed and not won
    assert pending["scores"] == [0, 0]
    assert pending["queen_pending"] == 0
    assert all(coin["c"] != "red" for coin in pending["coins"])

    cover = {"coins": [{"x": 35.0, "y": 35.0, "c": "white"}],
             "scores": [0, 0], "colors": ["white", "black"],
             "striker_x": 48, "queen_pending": 0}
    covered, pocketed, won = _duo_carrom_shot(cover, 0, 48, 0, -1)
    assert pocketed and not won
    assert covered["scores"] == [2, 0]
    assert covered["queen_pending"] is None


def test_carrom_uncovered_queen_returns_to_center_and_cannot_change_player():
    pending = {"coins": [], "scores": [0, 0], "colors": ["white", "black"],
               "striker_x": 180, "queen_pending": 0}
    returned, pocketed, won = _duo_carrom_shot(pending, 0, 180, 0, -1)
    assert not pocketed and not won
    assert returned["queen_pending"] is None
    assert returned["coins"] == [{"x": 180.0, "y": 180.0, "c": "red"}]
    with pytest.raises(ValueError):
        _duo_carrom_shot(pending, 1, 180, 0, 1)

def test_carrom_pointer_mapping_excludes_canvas_border():
    source = (Path(__file__).resolve().parents[1] / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    start = source.index("async function openDuoCarrom(")
    end = source.index("async function openDuoLudo(", start)
    client = source[start:end]
    assert "cv.clientLeft" in client and "cv.clientTop" in client
    assert "360/(cv.clientWidth||360)" in client
    assert "360/(cv.clientHeight||360)" in client


def test_carrom_striker_foul_returns_one_coin_pocketed_in_same_shot():
    state = {"coins": [{"x": 35.0, "y": 35.0, "c": "white"}],
             "scores": [0, 0], "colors": ["white", "black"], "striker_x": 48}
    updated, pocketed, won = _duo_carrom_shot(state, 0, 48, -0.1, -18)
    assert not pocketed and not won
    assert updated["scores"] == [0, 0]
    assert len(updated["coins"]) == 1
    assert updated["coins"][0] == {"x": 180.0, "y": 180.0, "c": "white"}



def test_chess_duo_client_shows_correct_finished_result_on_reconnect():
    source = (Path(__file__).resolve().parents[1] / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    start = source.index("async function openDuoChess(")
    client = source[start:]
    assert "initial.status==='playing'||initial.status==='finished'" in client
    assert "initial.winner_id===me?'🏆 আপনি জিতেছেন!':'বন্ধু জিতেছেন।'" in client
    assert "latest.winner_id===me?'🏆 আপনি জিতেছেন!':'বন্ধু জিতেছেন।'" in client
    assert ":'গেম ড্র হয়েছে।'" in client


def test_solguti_duo_client_coordinates_match_server_geometry():
    source = (Path(__file__).resolve().parents[1] / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    start = source.index("async function openDuoSolguti(")
    end = source.index("async function openDuoSnakes(", start)
    client = source[start:end]
    points, _ = _duo_solguti_geometry()
    expected = (
        "const top=[add(180,30),add(126,80),add(234,80),add(72,132),add(180,132),add(288,132)];",
        "const bot=[add(72,368),add(180,368),add(288,368),add(126,420),add(234,420),add(180,470)];",
    )
    assert all(line in client for line in expected)
    assert points[25:] == [(180,30),(126,80),(234,80),(72,132),(180,132),(288,132),
                           (72,368),(180,368),(288,368),(126,420),(234,420),(180,470)]


def test_duo_timeout_settlement_requires_room_membership_first():
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(encoding="utf-8")
    state_start = source.index("async def game_duo_update_state(")
    state_end = source.index("def _duo_solguti_geometry(", state_start)
    state_route = source[state_start:state_end]
    assert state_route.index("if not r:") < state_route.index("_settle_duo_timeout(room_id)")
    room_start = source.index("def game_duo_room(")
    room_end = source.index("def game_duo_start_room(", room_start)
    room_route = source[room_start:room_end]
    assert room_route.index("if not r:") < room_route.index("_settle_duo_timeout(room_id)")


def test_duo_invitation_and_two_player_snakes_turns_end_to_end(monkeypatch):
    import secrets
    import time
    from fastapi.testclient import TestClient
    import app.main as main

    suffix = secrets.token_hex(6)
    sender = "ci_duo_sender_" + suffix
    receiver = "ci_duo_receiver_" + suffix
    now = time.time()
    connection = main.db()
    connection.execute(
        "INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?)",
        (sender, "Sender", "friend", 0, 0, now),
    )
    connection.execute(
        "INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,?,?,?,?)",
        (receiver, "Receiver", "friend", 0, 0, now),
    )
    connection.execute(
        "INSERT INTO auth_accounts(user_id,password_hash,created) VALUES(?,?,?)",
        (sender, "test", now),
    )
    connection.execute(
        "INSERT INTO auth_accounts(user_id,password_hash,created) VALUES(?,?,?)",
        (receiver, "test", now),
    )
    connection.execute(
        "INSERT INTO live_presence(user_id,last_seen) VALUES(?,?)",
        (receiver, now),
    )
    connection.commit()
    connection.close()

    monkeypatch.setattr(main, "_auth_session", lambda request: request.headers.get("x-test-user"))
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    monkeypatch.setattr(main.random, "randint", lambda low, high: 3)

    client = TestClient(main.app)
    sender_headers = {"X-Test-User": sender}
    receiver_headers = {"X-Test-User": receiver}
    invite_id = None
    room_id = None
    try:
        # Live Chat All online users are inviteable without a friendship.
        directory = client.get("/api/games/duo/friends", headers=sender_headers)
        assert directory.status_code == 200, directory.text
        assert any(item["id"] == receiver for item in directory.json()["friends"])

        sent = client.post(
            "/api/games/duo/invite",
            headers=sender_headers,
            json={"receiver_id": receiver, "game": "snakes"},
        )
        assert sent.status_code == 200, sent.text
        invite_id = sent.json()["invite_id"]

        incoming = client.get("/api/games/duo/invites", headers=receiver_headers)
        assert incoming.status_code == 200
        assert any(item["id"] == invite_id for item in incoming.json()["invites"])

        notifications = client.get(f"/api/notifications/{receiver}", headers=receiver_headers)
        assert notifications.status_code == 200
        invite_notification = next(
            item for item in notifications.json()["notifications"]
            if item.get("kind") == "game_invite"
        )
        assert invite_notification["invite_id"] == invite_id

        accepted = client.post(
            f"/api/games/duo/invites/{invite_id}/respond",
            headers=receiver_headers,
            json={"accept": True},
        )
        assert accepted.status_code == 200, accepted.text
        room_id = accepted.json()["room_id"]

        started = client.post(
            f"/api/games/duo/rooms/{room_id}/start",
            headers=sender_headers,
        )
        assert started.status_code == 200
        assert started.json()["status"] == "playing"

        first_move = client.post(
            f"/api/games/duo/rooms/{room_id}/move",
            headers=sender_headers,
            json={"version": 0},
        )
        assert first_move.status_code == 200, first_move.text
        assert first_move.json()["version"] == 1
        assert first_move.json()["turn_user"] == receiver

        second_move = client.post(
            f"/api/games/duo/rooms/{room_id}/move",
            headers=receiver_headers,
            json={"version": 1},
        )
        assert second_move.status_code == 200, second_move.text
        assert second_move.json()["version"] == 2
        assert second_move.json()["turn_user"] == sender
    finally:
        connection = main.db()
        if invite_id:
            connection.execute("DELETE FROM notifications WHERE user_id IN (?,?) AND unique_key IN (?,?)",
                               (sender, receiver, f"game-invite:{invite_id}", f"game-invite-accepted:{invite_id}"))
            connection.execute("DELETE FROM game_duo_invites WHERE id=?", (invite_id,))
        if room_id:
            connection.execute("DELETE FROM game_duo_rooms WHERE id=?", (room_id,))
        connection.execute("DELETE FROM friends WHERE user_id=? AND friend_id=?", (sender, receiver))
        connection.execute("DELETE FROM live_presence WHERE user_id=?", (receiver,))
        connection.execute("DELETE FROM auth_accounts WHERE user_id IN (?,?)", (sender, receiver))
        connection.execute("DELETE FROM users WHERE id IN (?,?)", (sender, receiver))
        connection.commit()
        connection.close()


def test_neon_duo_tables_are_created_by_additive_runtime_migration():
    from app.database import REQUIRED_TABLES, TABLES

    # init_postgres() creates these two tables below its required-table check.
    # They must therefore not be treated as pre-existing mandatory tables.
    assert TABLES["game_duo_invites"] not in REQUIRED_TABLES
    assert TABLES["game_duo_rooms"] not in REQUIRED_TABLES
