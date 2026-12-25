import sqlite3

from app.main import _ensure_quiz_schema, _quiz_round_question_ids


def test_global_quiz_round_is_stable_and_respects_ten_day_cooldown():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)

    start = 1_800_000_000
    first = _quiz_round_question_ids(conn, 100, now=start)
    assert len(first) == 5
    assert _quiz_round_question_ids(conn, 100, now=start + 30) == first

    used = set(first)
    for offset in range(1, 4):
        ids = _quiz_round_question_ids(conn, 100 + offset, now=start + offset * 600)
        assert len(ids) == 5
        assert not used.intersection(ids)
        used.update(ids)

    # Twenty seed questions can supply four five-question rounds, but not a fifth.
    assert _quiz_round_question_ids(conn, 104, now=start + 4 * 600) == []

    # Once ten days have elapsed, the first used questions become eligible again.
    recycled = _quiz_round_question_ids(conn, 300, now=start + 10 * 86400 + 4 * 600)
    assert len(recycled) == 5
    conn.close()
