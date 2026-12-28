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
