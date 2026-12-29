import sqlite3

from app.main import _ensure_quiz_schema, _QUIZ_CATEGORY_IDS, _quiz_round_question_ids, _quiz_season_info, _sync_quiz_season_badges, _quiz_season_number_for_month, _quiz_daily_free_answer_usage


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

    # The bank now contains only authored questions, not thousands of fake
    # rewordings of the same ten base questions.
    assert conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE active=1").fetchone()[0] >= 100
    for category in _QUIZ_CATEGORY_IDS:
        assert conn.execute(
            "SELECT COUNT(*) FROM quiz_questions WHERE active=1 AND category=?",
            (category,),
        ).fetchone()[0] >= 8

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


def test_completed_quiz_season_badges_are_snapshotted_and_locked_once():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)
    conn.execute("CREATE TABLE users(id TEXT PRIMARY KEY, name TEXT, created REAL)")
    conn.execute("CREATE TABLE auth_accounts(user_id TEXT PRIMARY KEY)")
    conn.executemany("INSERT INTO users(id,name,created) VALUES(?,?,?)", [
        ("u1", "First", 1.0), ("u2", "Second", 2.0), ("u3", "No points", 3.0)
    ])
    from datetime import datetime, timezone, timedelta
    ist=timezone(timedelta(hours=5,minutes=30))
    season_one_end=datetime(2027,1,1,tzinfo=ist).timestamp()
    conn.execute("INSERT INTO users(id,name,created) VALUES(?,?,?)", ("u4", "Late signup", season_one_end))
    conn.executemany("INSERT INTO auth_accounts(user_id) VALUES(?)", [("u1",), ("u2",), ("u3",), ("u4",)])
    # Simulate an old incorrect badge: syncing must remove it for a late signup.
    conn.execute("INSERT INTO quiz_season_badges(user_id,month_key,season_number,rank,points,awarded) VALUES(?,?,?,?,?,?)",
                 ("u4", "2026-12", 1, 4, 0, 1.0))
    conn.executemany("INSERT INTO quiz_monthly_scores(user_id,month_key,points,updated) VALUES(?,?,?,?)", [
        ("u1", "2026-12", 12, 10.0), ("u2", "2026-12", 8, 11.0), ("u3", "2026-12", 0, 12.0)
    ])
    _sync_quiz_season_badges(conn, current_month="2027-01")
    rows = conn.execute("SELECT user_id,season_number,rank,points FROM quiz_season_badges ORDER BY rank").fetchall()
    assert [(r["user_id"], r["season_number"], r["rank"], r["points"]) for r in rows] == [
        ("u1", 1, 1, 12), ("u2", 1, 2, 8), ("u3", 1, 3, 0)
    ]
    assert conn.execute("SELECT 1 FROM quiz_season_badges WHERE user_id='u4' AND month_key='2026-12'").fetchone() is None
    # The same account becomes eligible from the first season after signup.
    _sync_quiz_season_badges(conn, current_month="2027-02")
    next_season=conn.execute("SELECT season_number FROM quiz_season_badges WHERE user_id='u4' AND month_key='2027-01'").fetchone()
    assert next_season is not None and next_season["season_number"] == 2
    conn.execute("UPDATE quiz_monthly_scores SET points=99 WHERE user_id='u2' AND month_key='2026-11'")
    _sync_quiz_season_badges(conn, current_month="2027-01")
    locked = conn.execute("SELECT user_id,rank,points FROM quiz_season_badges WHERE month_key='2026-12' ORDER BY rank").fetchall()
    assert [(r["user_id"], r["rank"], r["points"]) for r in locked] == [("u1", 1, 12), ("u2", 2, 8), ("u3", 3, 0)]
    assert _quiz_season_number_for_month("2027-01") == 2
    conn.close()



def test_daily_free_quiz_answers_are_shared_across_categories_and_reset_at_ist_midnight():
    from datetime import datetime, timezone, timedelta
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)
    ist = timezone(timedelta(hours=5, minutes=30))
    day_start = datetime(2026, 12, 27, 0, 0, tzinfo=ist).timestamp()
    conn.execute(
        "INSERT INTO quiz_answers(user_id,cycle_id,question_id,choice,correct,created) VALUES(?,?,?,?,?,?)",
        ("u1", 10, "global-q1", 0, 1, day_start + 100))
    conn.execute(
        "INSERT INTO quiz_category_answers(user_id,category,cycle_id,question_id,choice,correct,created) VALUES(?,?,?,?,?,?,?)",
        ("u1", "science", 10, "cat-q1", 1, 0, day_start + 200))
    usage = _quiz_daily_free_answer_usage(conn, "u1", now=day_start + 300)
    assert usage["used"] == 2
    assert usage["remaining"] == 0
    # Previous-day answers do not consume today's free allowance.
    yesterday = day_start - 1
    conn.execute(
        "INSERT INTO quiz_answers(user_id,cycle_id,question_id,choice,correct,created) VALUES(?,?,?,?,?,?)",
        ("u1", 9, "old-q", 0, 1, yesterday))
    next_day = _quiz_daily_free_answer_usage(conn, "u1", now=day_start + 86400 + 10)
    assert next_day["used"] == 0
    assert next_day["remaining"] == 2
    conn.close()


def test_v3_authored_quiz_bank_is_unique_multilingual_and_migration_is_idempotent():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)
    before = conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE active=1").fetchone()[0]
    assert before >= 100
    assert conn.execute(
        "SELECT COUNT(*) FROM quiz_questions WHERE active=1 AND id LIKE 'qv%'"
    ).fetchone()[0] == 30
    assert conn.execute(
        "SELECT COUNT(*) FROM quiz_question_fingerprints"
    ).fetchone()[0] == conn.execute(
        "SELECT COUNT(DISTINCT fingerprint) FROM quiz_question_fingerprints"
    ).fetchone()[0]
    for category in _QUIZ_CATEGORY_IDS:
        assert conn.execute(
            "SELECT COUNT(*) FROM quiz_questions WHERE active=1 AND category=?",
            (category,),
        ).fetchone()[0] >= 8
    # Every new item has all three localized prompts/options and four choices.
    rows = conn.execute(
        "SELECT text_bn,text_hi,text_en,options_bn,options_hi,options_en,correct_index "
        "FROM quiz_questions WHERE id LIKE 'qv%'"
    ).fetchall()
    for row in rows:
        assert all(row[key].strip() for key in ("text_bn", "text_hi", "text_en"))
        assert all(len(__import__("json").loads(row[key])) == 4
                   for key in ("options_bn", "options_hi", "options_en"))
        assert 0 <= row["correct_index"] < 4
    _ensure_quiz_schema(conn)
    after = conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE active=1").fetchone()[0]
    assert after == before
    conn.close()


def test_quiz_bank_shortage_response_includes_daily_free_usage(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE quiz_questions(id TEXT, active INTEGER);
        CREATE TABLE quiz_question_month_usage(question_id TEXT, month_key TEXT);
        CREATE TABLE quiz_monthly_scores(user_id TEXT, month_key TEXT, points INTEGER);
    """)
    monkeypatch.setattr(main, "db", lambda: conn)
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    monkeypatch.setattr(main, "_ensure_quiz_schema", lambda connection: None)
    monkeypatch.setattr(main, "_sync_quiz_season_badges", lambda connection: None)
    monkeypatch.setattr(main, "_quiz_cycle", lambda: (42, 90))
    monkeypatch.setattr(main, "_quiz_round_question_ids", lambda connection, cycle: [])
    monkeypatch.setattr(main, "_quiz_month_key", lambda now=None: "2026-12")
    monkeypatch.setattr(main, "_quiz_daily_free_answer_usage",
                        lambda connection, user_id: {"used": 1, "remaining": 1})
    monkeypatch.setattr(main, "_quiz_season_info", lambda: (1, 1_800_000_000))

    client = TestClient(main.app)
    try:
        response = client.get("/api/quiz/test-user?language=bn")
    finally:
        client.close()
        conn.close()

    assert response.status_code == 200
    payload = response.json()
    assert payload["bank_shortage"] is True
    assert payload["daily_free_answers_used"] == 1
    assert payload["daily_free_answers_remaining"] == 1

def test_quiz_leaderboard_api_returns_gold_buckets_without_duplicate_rank_scan(monkeypatch):
    from fastapi.testclient import TestClient
    import sqlite3
    import app.main as main

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    rows = [{
        "id": "pro-user", "name": "Pro User", "created": 1.0,
        "points": 125, "has_status": 0, "admin_verified": 0,
    }]
    monkeypatch.setattr(main, "db", lambda: conn)
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    monkeypatch.setattr(main, "_ensure_quiz_schema", lambda connection: None)
    monkeypatch.setattr(main, "_sync_quiz_season_badges", lambda connection: None)
    monkeypatch.setattr(main, "_quiz_public_rankings", lambda connection: rows)
    monkeypatch.setattr(main, "_user_avatar_map", lambda connection: {})
    monkeypatch.setattr(main, "_profile_photo_versions", lambda connection: {"pro-user": 1.0})
    monkeypatch.setattr(main, "_referral_public_badges", lambda connection, include_quiz=True: {})
    monkeypatch.setattr(main, "_quiz_point_bucket_map", lambda connection, user_ids, month_key=None: {
        str(user_id): {"normal_points": 0, "gold_points": 125} for user_id in user_ids
    })
    monkeypatch.setattr(main, "_default_user_avatar", lambda user_id: "👤")
    monkeypatch.setattr(main, "_quiz_verified_map", lambda connection: (_ for _ in ()).throw(
        AssertionError("The leaderboard must reuse its already-sorted ranking rows.")
    ))

    client = TestClient(main.app)
    try:
        response = client.get("/api/quiz/pro-user/leaderboard")
    finally:
        client.close()
        conn.close()

    assert response.status_code == 200
    payload = response.json()
    assert payload["me"]["rank"] == 1
    assert payload["me"]["normal_points"] == 0
    assert payload["me"]["gold_points"] == 125
    assert payload["leaderboard"][0]["gold_points"] == 125
    assert payload["leaderboard"][0]["pro_active"] is False
