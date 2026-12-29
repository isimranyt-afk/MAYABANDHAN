import sqlite3

from app.main import _quiz_point_buckets, _record_quiz_points


def _db(tmp_path):
    c = sqlite3.connect(tmp_path / "points.sqlite3")
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE subscriptions(
        user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
        expires_at REAL NOT NULL, source TEXT NOT NULL)""")
    c.execute("""CREATE TABLE quiz_monthly_scores(
        user_id TEXT NOT NULL, month_key TEXT NOT NULL, points INTEGER NOT NULL,
        updated REAL NOT NULL, PRIMARY KEY(user_id,month_key))""")
    return c


def test_monthly_points_keep_pro_gold_separate_after_expiry(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", 100, 300, "admin"))
    c.commit()

    _record_quiz_points(c, "u1", "2026-12", 5, 200)
    # Pro expires; later points in the same month must remain normal/black.
    _record_quiz_points(c, "u1", "2026-12", 3, 301)
    assert _quiz_point_buckets(c, "u1", "2026-12") == {
        "normal_points": 3, "gold_points": 5
    }
    total = c.execute(
        "SELECT points FROM quiz_monthly_scores WHERE user_id=? AND month_key=?",
        ("u1", "2026-12"),
    ).fetchone()["points"]
    assert total == 8
    c.close()


def test_point_deductions_reduce_normal_before_gold(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", 100, 300, "admin"))
    _record_quiz_points(c, "u1", "2026-12", 5, 200)
    _record_quiz_points(c, "u1", "2026-12", 4, 301)
    _record_quiz_points(c, "u1", "2026-12", -6, 302)
    assert _quiz_point_buckets(c, "u1", "2026-12") == {
        "normal_points": 0, "gold_points": 3
    }
    c.close()



def test_profile_badge_history_includes_each_month_point_color_bucket(tmp_path, monkeypatch):
    import app.main as main

    c = _db(tmp_path)
    c.executescript("""
        CREATE TABLE quiz_monthly_point_buckets(
            user_id TEXT NOT NULL, month_key TEXT NOT NULL,
            normal_points INTEGER NOT NULL DEFAULT 0, gold_points INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(user_id,month_key)
        );
        CREATE TABLE pro_subscription_periods(
            user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
            starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
            PRIMARY KEY(user_id,source,source_id)
        );
        CREATE TABLE users(id TEXT PRIMARY KEY, name TEXT, created REAL);
        CREATE TABLE auth_accounts(user_id TEXT PRIMARY KEY);
        CREATE TABLE quiz_season_badges(
            user_id TEXT, month_key TEXT, season_number INTEGER, rank INTEGER, points INTEGER
        );
        CREATE TABLE pro_subscription_periods(
            user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
            starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
            PRIMARY KEY(user_id,source,source_id)
        );
    """)
    c.execute("INSERT INTO users VALUES('u1','Member',1)")
    c.execute("INSERT INTO auth_accounts VALUES('u1')")
    c.execute("INSERT INTO quiz_season_badges VALUES('u1','2026-11',11,4,12)")
    c.execute("INSERT INTO quiz_monthly_scores VALUES('u1','2026-11',12,1)")
    c.execute("INSERT INTO quiz_monthly_point_buckets VALUES('u1','2026-11',0,12)")
    c.execute("INSERT INTO quiz_monthly_scores VALUES('u1','2026-12',7,2)")
    c.execute("INSERT INTO quiz_monthly_point_buckets VALUES('u1','2026-12',7,0)")
    # Pro overlaps December, so the entire December season badge is permanently gold,
    # even though its points were recorded in the normal bucket.
    from datetime import datetime, timezone, timedelta
    ist = timezone(timedelta(hours=5, minutes=30))
    dec_start = datetime(2026, 12, 20, 12, 0, tzinfo=ist).timestamp()
    jan_start = datetime(2027, 1, 1, 0, 0, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "dec-pro", dec_start, jan_start, None))
    c.commit()

    monkeypatch.setattr(main, "_sync_quiz_season_badges", lambda _c: None)
    monkeypatch.setattr(main, "_quiz_month_key", lambda: "2026-12")
    monkeypatch.setattr(main, "_quiz_season_number_for_month", lambda _key: 12)

    badges = main._quiz_profile_badges(c, "u1")
    assert badges[0]["month_key"] == "2026-12"
    assert badges[0]["points"] == 7
    assert badges[0]["normal_points"] == 7
    assert badges[0]["gold_points"] == 0
    assert badges[0]["pro_season_gold"] is True
    assert badges[1]["month_key"] == "2026-11"
    assert badges[1]["points"] == 12
    assert badges[1]["normal_points"] == 0
    assert badges[1]["gold_points"] == 12
    c.close()


def test_pro_entitlement_marks_any_overlapped_ist_month_gold_and_survives_expiry(tmp_path):
    from app.subscriptions import pro_active_during_month
    from datetime import datetime, timezone, timedelta

    c = sqlite3.connect(tmp_path / "pro-months.sqlite3")
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE pro_subscription_periods(
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    ist = timezone(timedelta(hours=5, minutes=30))
    last_day = datetime(2026, 12, 31, 23, 59, tzinfo=ist).timestamp()
    jan_first = datetime(2027, 1, 1, 0, 0, tzinfo=ist).timestamp()

    # Pro active near the end of December still makes December's badge gold,
    # even when it is revoked before midnight.
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,?)",
              ("u1", "admin", "late-dec", last_day, last_day + 3600, last_day + 1800))
    assert pro_active_during_month(c, "u1", "2026-12", now=last_day + 3600) is True
    assert pro_active_during_month(c, "u1", "2027-01", now=last_day + 3600) is False

    # The next season becomes gold only when Pro actually overlaps that month.
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "jan", jan_first, jan_first + 86400, None))
    assert pro_active_during_month(c, "u1", "2027-01", now=jan_first - 1) is False
    assert pro_active_during_month(c, "u1", "2027-01", now=jan_first) is True
    c.close()


def test_cancelled_future_pro_period_does_not_gold_a_month(tmp_path):
    from app.subscriptions import pro_active_during_month
    from datetime import datetime, timezone, timedelta

    c = sqlite3.connect(tmp_path / "pro-cancel.sqlite3")
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE pro_subscription_periods(
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    ist = timezone(timedelta(hours=5, minutes=30))
    future_start = datetime(2027, 1, 1, 0, 0, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,?)",
              ("u1", "payment", "queued", future_start, future_start + 30*86400, future_start - 10))
    assert pro_active_during_month(c, "u1", "2027-01") is False
    c.close()
