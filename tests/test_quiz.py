import sqlite3

from app.main import _ensure_quiz_schema, _quiz_round_question_ids, _quiz_season_info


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

    # The bundled multilingual bank is large enough for ten days of five-question rounds.
    assert conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE active=1").fetchone()[0] >= 7200

    # Once ten days have elapsed, the first used questions become eligible again.
    recycled = _quiz_round_question_ids(conn, 300, now=start + 10 * 86400 + 4 * 600)
    assert len(recycled) == 5
    conn.close()


def test_seed_answer_positions_are_not_always_first():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)
    positions = {
        row["correct_index"]
        for row in conn.execute("SELECT correct_index FROM quiz_questions WHERE id LIKE 'q%'").fetchall()
    }
    assert positions == {0, 1, 2, 3}
    conn.close()




def test_quiz_season_one_starts_december_2026_and_changes_at_ist_month_boundary():
    from datetime import datetime, timezone, timedelta
    ist=timezone(timedelta(hours=5,minutes=30))
    dec31=datetime(2026,12,31,18,29,59,tzinfo=timezone.utc).timestamp()
    jan1=datetime(2026,12,31,18,30,0,tzinfo=timezone.utc).timestamp()
    assert _quiz_season_info(dec31)[0] == 1
    assert _quiz_season_info(jan1)[0] == 2
    assert _quiz_season_info(dec31)[1] == datetime(2027,1,1,0,0,0,tzinfo=ist).timestamp()
    assert _quiz_season_info(jan1)[1] == datetime(2027,2,1,0,0,0,tzinfo=ist).timestamp()
