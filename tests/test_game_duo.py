from app.main import _duo_chess_board_from_state, _game_duo_turn_seconds, _valid_duo_chess_state


def test_duo_turn_limits_are_consistent_for_all_five_games():
    assert _game_duo_turn_seconds("solguti") == 30
    for game in ("ludo", "chess", "snakes", "carrom"):
        assert _game_duo_turn_seconds(game) == 10
    assert _game_duo_turn_seconds("unknown") is None


def test_duo_chess_snapshot_replays_legal_history_and_matches_fen():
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
    assert not _valid_duo_chess_state({"fen": valid["fen"] + " " * 130, "history": ["e4"]})
    assert not _valid_duo_chess_state({"fen": valid["fen"], "history": ["e4; DROP TABLE users"]})


def test_only_fully_wired_duo_board_is_enabled():
    from app.main import _game_duo_board_ready

    assert _game_duo_board_ready("chess")
    for game in ("ludo", "solguti", "snakes", "carrom", "unknown", None):
        assert not _game_duo_board_ready(game)


def test_duo_chess_board_replays_checkmate_position():
    state = {
        "fen": "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
        "history": ["f3", "e5", "g4", "Qh4#"],
    }
    board = _duo_chess_board_from_state(state)
    assert board is not None
    assert board.is_checkmate()
