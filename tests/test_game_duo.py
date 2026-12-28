from app.main import _duo_carrom_initial_state, _duo_carrom_shot, _duo_chess_board_from_state, _duo_carrom_initial_state, _duo_carrom_shot, _duo_carrom_initial_state, _duo_carrom_shot, _duo_chess_transition_valid, _duo_ludo_roll, _duo_solguti_apply, _duo_solguti_initial_state, _duo_solguti_moves, _duo_snakes_roll, _game_duo_turn_seconds, _valid_duo_chess_state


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
    assert _game_duo_board_ready("snakes")
    assert _game_duo_board_ready("solguti")
    assert _game_duo_board_ready("ludo")
    assert _game_duo_board_ready("carrom")
    for game in ("unknown", None):
        assert not _game_duo_board_ready(game)


def test_duo_chess_board_replays_checkmate_position():
    state = {
        "fen": "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3",
        "history": ["f3", "e5", "g4", "Qh4#"],
    }
    board = _duo_chess_board_from_state(state)
    assert board is not None
    assert board.is_checkmate()



def test_duo_chess_accepts_only_one_move_by_the_correct_player():
    initial = {}
    white_move = {
        "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
        "history": ["e4"],
    }
    black_move = {
        "fen": "rnbqkbnr/pppp1ppp/8/8/4p3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
        "history": ["e4", "e5"],
    }
    skipped_move = {
        "fen": "rnbqkbnr/pppp1ppp/8/8/4p3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2",
        "history": ["e4", "e5"],
    }
    assert _duo_chess_transition_valid(initial, white_move, 0, True)
    assert not _duo_chess_transition_valid(initial, white_move, 0, False)
    assert _duo_chess_transition_valid(white_move, black_move, 1, False)
    assert not _duo_chess_transition_valid(white_move, black_move, 1, True)
    assert not _duo_chess_transition_valid(initial, skipped_move, 1, True)
    assert not _duo_chess_transition_valid(white_move, white_move, 1, False)



def test_duo_snakes_requires_six_to_start_and_uses_server_rules():
    state, next_player, won = _duo_snakes_roll({"positions": [0, 0]}, 0, 3)
    assert state["positions"] == [0, 0]
    assert next_player == 1
    assert not won

    state, next_player, won = _duo_snakes_roll({"positions": [0, 0]}, 0, 6)
    assert state["positions"] == [6, 0]
    assert next_player == 0
    assert not won


def test_duo_snakes_applies_ladders_snakes_exact_finish_and_turns():
    state, next_player, won = _duo_snakes_roll({"positions": [1, 0]}, 0, 2)
    assert state["positions"] == [22, 0]  # ladder from 3 to 22
    assert next_player == 1
    assert not won

    state, next_player, won = _duo_snakes_roll({"positions": [25, 0]}, 0, 2)
    assert state["positions"] == [1, 0]  # snake from 27 to 1
    assert next_player == 1
    assert not won

    state, next_player, won = _duo_snakes_roll({"positions": [95, 0]}, 0, 5)
    assert state["positions"] == [100, 0]
    assert next_player == 0
    assert won

    state, next_player, won = _duo_snakes_roll({"positions": [98, 0]}, 0, 5)
    assert state["positions"] == [98, 0]  # exact roll required
    assert next_player == 1
    assert not won



def test_duo_solguti_initial_board_has_sixteen_pieces_each_and_legal_first_move():
    state = _duo_solguti_initial_state()
    board = state["board"]
    assert len(board) == 37
    assert board.count("p1") == 16
    assert board.count("p2") == 16
    assert (10, None) in _duo_solguti_moves(board, "p1", 15)
    updated, captured, chain, won = _duo_solguti_apply(state, "p1", 15, 10)
    assert updated["board"][15] is None
    assert updated["board"][10] == "p1"
    assert not captured and not chain and not won


def test_duo_solguti_server_captures_only_a_legal_adjacent_jump():
    board = [None] * 37
    board[15] = "p1"
    board[10] = "p2"
    state = {"board": board}
    updated, captured, chain, won = _duo_solguti_apply(state, "p1", 15, 5)
    assert captured
    assert not chain
    assert won
    assert updated["board"][15] is None
    assert updated["board"][10] is None
    assert updated["board"][5] == "p1"

    try:
        _duo_solguti_apply(state, "p1", 15, 20)
    except ValueError:
        pass
    else:
        raise AssertionError("illegal Sholo Guti move was accepted")


def test_duo_snakes_rejects_malformed_positions_and_rolls():
    import pytest

    for state in (
        {"positions": [0]},
        {"positions": [-1, 0]},
        {"positions": [101, 0]},
        {"positions": [True, 0]},
        {"positions": "0,0"},
    ):
        with pytest.raises(ValueError):
            _duo_snakes_roll(state, 0, 3)

    for player_index, roll in ((2, 3), (-1, 3), (0, 0), (0, 7), (0, True)):
        with pytest.raises(ValueError):
            _duo_snakes_roll({"positions": [0, 0]}, player_index, roll)


def test_duo_solguti_chain_capture_must_continue_with_same_piece():
    board = [None] * 37
    board[0] = "p1"
    board[1] = "p2"
    board[3] = "p2"
    board[10] = "p2"
    state = {"board": board}

    updated, captured, chain, won = _duo_solguti_apply(state, "p1", 0, 2)
    assert captured and chain and not won
    assert updated["chain_from"] == 2
    assert updated["board"][2] == "p1"
    assert updated["board"][1] is None

    import pytest
    with pytest.raises(ValueError):
        _duo_solguti_apply(updated, "p1", 10, 15)

    finished, captured, chain, won = _duo_solguti_apply(updated, "p1", 2, 4)
    assert captured and not chain and won
    assert finished["board"][4] == "p1"
    assert finished["board"][3] is None



def test_duo_ludo_entry_capture_exact_finish_and_three_sixes():
    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [0, -1]
    assert not captured and not won and not extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [4, 31], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [5, -1]
    assert captured and not won and extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [58, -1]
    assert won

    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 2)
    assert state["positions"] == [57, -1]
    assert not won and not extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [10, -1], "six_run": [2, 0]}, 0, 6)
    assert state["positions"] == [10, -1]
    assert state["six_run"] == [0, 0]
    assert not won and not extra


def test_duo_ludo_entry_finish_and_three_sixes():
    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [0, -1]
    assert not captured and not won and not extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [58, -1]
    assert won and extra

    state = {"positions": [-1, -1], "six_run": [2, 0]}
    updated, captured, won, extra = _duo_ludo_roll(state, 0, 6)
    assert updated["positions"] == [-1, -1]
    assert updated["six_run"] == [0, 0]
    assert not captured and not won and not extra


def test_duo_ludo_capture_safe_squares_and_invalid_state():
    state = {"positions": [0, 27], "six_run": [0, 0]}
    updated, captured, won, extra = _duo_ludo_roll(state, 0, 1)
    assert captured
    assert updated["positions"] == [1, -1]
    assert extra

    safe_state = {"positions": [7, 34], "six_run": [0, 0]}
    updated, captured, won, extra = _duo_ludo_roll(safe_state, 0, 1)
    assert not captured
    assert updated["positions"] == [8, 34]

    import pytest
    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [59, -1], "six_run": [0, 0]}, 0, 1)


def test_duo_ludo_entry_movement_capture_and_exact_finish():
    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [0, -1]
    assert not captured and not won and not extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [0, 20], "six_run": [0, 0]}, 0, 3)
    assert state["positions"] == [3, 20]
    assert not captured and not won and not extra

    state, captured, won, extra = _duo_ludo_roll({"positions": [57, -1], "six_run": [0, 0]}, 0, 1)
    assert state["positions"] == [58, -1]
    assert won and not captured


def test_duo_ludo_capture_extra_turn_and_three_sixes_skip():
    state, captured, won, extra = _duo_ludo_roll({"positions": [5, 32], "six_run": [0, 0]}, 0, 1)
    assert captured and extra and state["positions"][1] == -1
    assert not won

    state, captured, won, extra = _duo_ludo_roll({"positions": [-1, -1], "six_run": [2, 0]}, 0, 6)
    assert state["positions"] == [-1, -1]
    assert state["six_run"][0] == 0
    assert not captured and not won and not extra


def test_duo_ludo_rejects_invalid_state_and_dice():
    import pytest

    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [99, -1], "six_run": [0, 0]}, 0, 2)
    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [-1, -1], "six_run": [3, 0]}, 0, 2)
    with pytest.raises(ValueError):
        _duo_ludo_roll({"positions": [-1, -1], "six_run": [0, 0]}, 0, 8)



def test_duo_carrom_server_state_and_shot_validation():
    state = _duo_carrom_initial_state()
    assert len(state["coins"]) == 19
    assert state["scores"] == [0, 0]
    updated, pocketed, won = _duo_carrom_shot(state, 0, 48, 0, -10)
    assert len(updated["coins"]) == 19
    assert updated["scores"] == [0, 0]
    assert not pocketed and not won

    try:
        _duo_carrom_shot(state, 0, 180, 0, 10)
    except ValueError:
        pass
    else:
        raise AssertionError("Carrom shot toward the wrong side was accepted")


def test_duo_carrom_initial_board_and_server_shot_validation():
    state = _duo_carrom_initial_state()
    assert len(state["coins"]) == 19
    assert state["scores"] == [0, 0]
    assert state["colors"] == ["white", "black"]
    moved, pocketed, won = _duo_carrom_shot(state, 0, 180, 0, -12)
    assert len(moved["coins"]) <= 19
    assert len(moved["scores"]) == 2
    assert not won

    import pytest
    for args in (
        (0, 180, 0, 12),   # player one cannot shoot toward own baseline
        (0, 400, 0, -12),  # invalid striker placement
        (0, 180, 0, -30),  # excessive shot power
        (2, 180, 0, -12),  # invalid player
    ):
        with pytest.raises(ValueError):
            _duo_carrom_shot(state, *args)


def test_duo_carrom_initial_board_and_authoritative_shot():
    state = _duo_carrom_initial_state()
    assert len(state["coins"]) == 19
    assert state["scores"] == [0, 0]
    assert state["colors"] == ["white", "black"]
    moved, pocketed, won = _duo_carrom_shot(state, 0, 180, 0, -12)
    assert len(moved["coins"]) <= 19
    assert len(moved["scores"]) == 2
    assert not won

    import pytest
    for args in ((0, 400, 0, -12), (0, 180, 0, 30), (0, 180, 0, 12), (2, 180, 0, -12)):
        with pytest.raises(ValueError):
            _duo_carrom_shot(state, *args)



def test_duo_solguti_capture_chain_must_continue_with_same_piece():
    board = [None] * 37
    board[0] = "p1"
    board[20] = "p1"
    board[1] = "p2"
    board[3] = "p2"
    state, captured, chain, won = _duo_solguti_apply({"board": board}, "p1", 0, 2)
    assert captured and chain and not won
    assert state["chain_from"] == 2

    try:
        _duo_solguti_apply(state, "p1", 20, 19)
    except ValueError:
        pass
    else:
        raise AssertionError("capture chain was allowed to switch pieces")

    state, captured, chain, won = _duo_solguti_apply(state, "p1", 2, 4)
    assert captured and not chain and won
    assert state["board"][1] is None and state["board"][3] is None


def test_duo_carrom_server_simulation_and_input_validation():
    import pytest

    initial = _duo_carrom_initial_state()
    assert len(initial["coins"]) == 19
    assert initial["scores"] == [0, 0]
    assert initial["colors"] == ["white", "black"]

    state, pocketed, won = _duo_carrom_shot(initial, 0, 48, 0.0, -1.0)
    assert isinstance(state["coins"], list)
    assert len(state["coins"]) <= 19
    assert state["scores"] in ([0, 0], [1, 0])
    assert not won
    assert isinstance(pocketed, bool)

    with pytest.raises(ValueError):
        _duo_carrom_shot(initial, 0, 180, 0.0, 20.0)
    with pytest.raises(ValueError):
        _duo_carrom_shot(initial, 0, 180, 0.0, 4.0)  # wrong direction for player one
