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
    c.execute("""CREATE TABLE pro_subscription_periods(
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    return c


def test_monthly_points_keep_pro_gold_separate_after_expiry(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", 100, 300, "admin"))
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "admin", "pro-dec", 100, 300))
    c.commit()

    _record_quiz_points(c, "u1", "1970-01", 5, 200)
    # Even points earned before Pro expiry become gold because Pro overlapped this month.
    _record_quiz_points(c, "u1", "1970-01", 3, 301)
    assert _quiz_point_buckets(c, "u1", "1970-01") == {
        "normal_points": 0, "gold_points": 8
    }
    total = c.execute(
        "SELECT points FROM quiz_monthly_scores WHERE user_id=? AND month_key=?",
        ("u1", "1970-01"),
    ).fetchone()["points"]
    assert total == 8
    c.close()


def test_point_deductions_reduce_normal_before_gold(tmp_path):
    c = _db(tmp_path)
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", 100, 300, "admin"))
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "admin", "pro-jan", 100, 300))
    _record_quiz_points(c, "u1", "1970-01", 5, 200)
    _record_quiz_points(c, "u1", "1970-01", 4, 301)
    _record_quiz_points(c, "u1", "1970-01", -6, 302)
    assert _quiz_point_buckets(c, "u1", "1970-01") == {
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
    """)
    c.execute("INSERT INTO users VALUES('u1','Member',1)")
    c.execute("INSERT INTO auth_accounts VALUES('u1')")
    c.execute("INSERT INTO quiz_season_badges VALUES('u1','2026-11',11,4,12)")
    c.execute("INSERT INTO quiz_monthly_scores VALUES('u1','2026-11',12,1)")
    c.execute("INSERT INTO quiz_monthly_point_buckets VALUES('u1','2026-11',0,12)")
    c.execute("INSERT INTO quiz_monthly_scores VALUES('u1','2026-12',7,2)")
    c.execute("INSERT INTO quiz_monthly_point_buckets VALUES('u1','2026-12',7,0)")
    # Pro was active earlier in December; the full December badge is gold
    # even though its points remain in the normal bucket.
    from datetime import datetime, timezone, timedelta
    ist = timezone(timedelta(hours=5, minutes=30))
    dec_start = datetime(2026, 12, 20, 12, 0, tzinfo=ist).timestamp()
    dec_end = datetime(2026, 12, 21, 12, 0, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "dec-pro", dec_start, dec_end))
    c.commit()

    monkeypatch.setattr(main, "_sync_quiz_season_badges", lambda _c: None)
    monkeypatch.setattr(main, "_quiz_month_key", lambda: "2026-12")
    monkeypatch.setattr(main, "_quiz_season_number_for_month", lambda _key: 12)

    badges = main._quiz_profile_badges(c, "u1")
    assert badges[0]["month_key"] == "2026-12"
    assert badges[0]["points"] == 7
    assert badges[0]["normal_points"] == 0
    assert badges[0]["gold_points"] == 7
    assert badges[0]["pro_season_gold"] is True
    assert badges[1]["month_key"] == "2026-11"
    assert badges[1]["points"] == 12
    assert badges[1]["normal_points"] == 12
    assert badges[1]["gold_points"] == 0
    assert badges[1]["pro_season_gold"] is False
    c.close()


def test_pro_entitlement_overlap_sets_permanent_monthly_gold_badge(tmp_path):
    from app.subscriptions import pro_active_during_month
    from datetime import datetime, timezone, timedelta

    c = sqlite3.connect(tmp_path / "pro-month-history.sqlite3")
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE pro_subscription_periods(
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    ist = timezone(timedelta(hours=5, minutes=30))
    dec_start = datetime(2026, 12, 31, 23, 0, tzinfo=ist).timestamp()
    dec_end = datetime(2026, 12, 31, 23, 59, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,?)",
              ("u1", "admin", "late-dec", dec_start, dec_end, dec_start + 1800))
    # The interval is future at the beginning of the month and only counts after start.
    assert pro_active_during_month(c, "u1", "2026-12", now=dec_start - 1) is False
    assert pro_active_during_month(c, "u1", "2026-12", now=dec_start + 3600) is True
    assert pro_active_during_month(c, "u1", "2027-01", now=dec_start + 3600) is False
    jan_start = datetime(2027, 1, 1, 0, 0, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "jan", jan_start, jan_start + 86400))
    assert pro_active_during_month(c, "u1", "2027-01", now=jan_start - 1) is False
    assert pro_active_during_month(c, "u1", "2027-01", now=jan_start) is True
    c.close()


def test_cancelled_before_start_pro_period_does_not_gold_month(tmp_path):
    from app.subscriptions import pro_active_during_month
    from datetime import datetime, timezone, timedelta

    c = sqlite3.connect(tmp_path / "pro-cancel-history.sqlite3")
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE pro_subscription_periods(
        user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
        starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
        PRIMARY KEY(user_id,source,source_id))""")
    ist = timezone(timedelta(hours=5, minutes=30))
    jan_start = datetime(2027, 1, 1, 0, 0, tzinfo=ist).timestamp()
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,?)",
              ("u1", "payment", "queued", jan_start, jan_start + 30*86400, jan_start - 1))
    assert pro_active_during_month(c, "u1", "2027-01") is False
    c.close()


def _subscription_db(tmp_path):
    c = sqlite3.connect(tmp_path / "subscription-periods.sqlite3")
    c.row_factory = sqlite3.Row
    c.executescript("""
        CREATE TABLE subscriptions(
            user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
            expires_at REAL NOT NULL, source TEXT NOT NULL
        );
        CREATE TABLE subscription_grants(
            user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
            days INTEGER NOT NULL, created REAL NOT NULL,
            PRIMARY KEY(user_id,source,source_id)
        );
        CREATE TABLE subscription_pro_backups(
            user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
            expires_at REAL NOT NULL, source TEXT NOT NULL
        );
        CREATE TABLE pro_subscription_periods(
            user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
            starts_at REAL NOT NULL, ends_at REAL NOT NULL, revoked_at REAL,
            PRIMARY KEY(user_id,source,source_id)
        );
    """)
    return c


def test_pro_extension_preserves_current_tick_until_queued_period_starts(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions
    from datetime import datetime, timezone, timedelta

    c = _subscription_db(tmp_path)
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 29, 12, 0, tzinfo=ist).timestamp()
    monkeypatch.setattr(subscriptions.time, "time", lambda: now)

    first_expiry = subscriptions._activate(c, "u1", "pro_monthly", 30, "admin", "first-pro")
    second_expiry = subscriptions._activate(c, "u1", "pro_monthly", 30, "payment", "second-pro")
    row = c.execute("SELECT started_at,expires_at FROM subscriptions WHERE user_id='u1'").fetchone()
    assert row["started_at"] == now
    assert row["expires_at"] == second_expiry
    assert second_expiry == first_expiry + 30 * 86400
    assert subscriptions.public_subscription_state(c, "u1", now=now + 1)["pro_active"] is True
    periods = c.execute("SELECT starts_at,ends_at FROM pro_subscription_periods ORDER BY starts_at").fetchall()
    assert len(periods) == 2
    assert periods[0]["starts_at"] == now
    assert periods[1]["starts_at"] == first_expiry
    c.close()


def test_cancelled_pro_keeps_its_month_gold_but_not_the_next_month(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions
    from datetime import datetime, timezone, timedelta

    c = _subscription_db(tmp_path)
    ist = timezone(timedelta(hours=5, minutes=30))
    start = datetime(2026, 12, 31, 12, 0, tzinfo=ist).timestamp()
    monkeypatch.setattr(subscriptions.time, "time", lambda: start)
    subscriptions._activate(c, "u1", "pro_monthly", 30, "admin", "short-pro")
    assert subscriptions._cancel_pro_subscription(c, "u1", now=start + 3600) is True
    assert subscriptions.pro_active_during_month(c, "u1", "2026-12", now=start + 3600) is True
    assert subscriptions.pro_active_during_month(c, "u1", "2027-01", now=start + 3600) is False
    assert subscriptions.public_subscription_state(c, "u1", now=start + 3600)["pro_active"] is False
    c.close()


def test_queued_pro_does_not_show_tick_or_gold_badge_before_normal_expiry(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions
    from datetime import datetime, timezone, timedelta

    c = _subscription_db(tmp_path)
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 29, 12, 0, tzinfo=ist).timestamp()
    monkeypatch.setattr(subscriptions.time, "time", lambda: now)
    normal_expiry = subscriptions._activate(c, "u1", "monthly", 30, "payment", "normal-first")
    subscriptions._activate(c, "u1", "pro_monthly", 30, "payment", "pro-queued")

    assert subscriptions.public_subscription_state(c, "u1", now=now + 1)["pro_active"] is False
    assert subscriptions.pro_active_during_month(c, "u1", "2026-12", now=now + 1) is False
    assert subscriptions.public_subscription_state(c, "u1", now=normal_expiry)["pro_active"] is True
    next_month = datetime.fromtimestamp(normal_expiry, ist).strftime("%Y-%m")
    assert subscriptions.pro_active_during_month(c, "u1", next_month, now=normal_expiry) is True
    c.close()


def test_startup_repairs_legacy_pro_renewal_without_activating_future_pro(tmp_path):
    import app.subscriptions as subscriptions
    from datetime import datetime, timezone, timedelta

    c = _subscription_db(tmp_path)
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 29, 12, 0, tzinfo=ist).timestamp()
    active_start = now - 10 * 86400
    active_end = now + 20 * 86400
    queued_end = active_end + 30 * 86400
    # Old renewal code overwrote the subscription row's started_at with queued start.
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", active_end, queued_end, "payment"))
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "admin", "active-period", active_start, active_end))
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "queued-period", active_end, queued_end))
    subscriptions._restore_current_pro_start(c, now=now)
    row = c.execute("SELECT started_at FROM subscriptions WHERE user_id='u1'").fetchone()
    assert row["started_at"] == active_start
    assert subscriptions.public_subscription_state(c, "u1", now=now)["pro_active"] is True
    c.close()


def test_startup_does_not_activate_a_pro_period_queued_behind_normal(tmp_path):
    import app.subscriptions as subscriptions
    from datetime import datetime, timezone, timedelta

    c = _subscription_db(tmp_path)
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime(2026, 12, 29, 12, 0, tzinfo=ist).timestamp()
    future_start = now + 30 * 86400
    c.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
              ("u1", "pro_monthly", future_start, future_start + 30*86400, "payment"))
    c.execute("INSERT INTO pro_subscription_periods VALUES(?,?,?,?,?,NULL)",
              ("u1", "payment", "queued-period", future_start, future_start + 30*86400))
    subscriptions._restore_current_pro_start(c, now=now)
    row = c.execute("SELECT started_at FROM subscriptions WHERE user_id='u1'").fetchone()
    assert row["started_at"] == future_start
    assert subscriptions.public_subscription_state(c, "u1", now=now)["pro_active"] is False
    c.close()


def test_new_season_starts_points_from_zero_and_keeps_previous_month_total(tmp_path):
    c = _db(tmp_path)
    _record_quiz_points(c, "u1", "2026-12", 14, 100)
    _record_quiz_points(c, "u1", "2027-01", 0, 200)
    assert c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id='u1' AND month_key='2027-01'").fetchone()["points"] == 0
    _record_quiz_points(c, "u1", "2027-01", 3, 201)
    assert c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id='u1' AND month_key='2027-01'").fetchone()["points"] == 3
    assert c.execute("SELECT points FROM quiz_monthly_scores WHERE user_id='u1' AND month_key='2026-12'").fetchone()["points"] == 14
    assert _quiz_point_buckets(c, "u1", "2027-01") == {"normal_points": 3, "gold_points": 0}
    assert _quiz_point_buckets(c, "u1", "2026-12") == {"normal_points": 14, "gold_points": 0}
    c.close()
