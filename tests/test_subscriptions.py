from app.subscriptions import PAYEE_NAMES, PLANS, _norm


def test_subscription_plan_amounts_and_durations_are_configured():
    normal = [p for p in PLANS if p.get("tier") != "pro"]
    pro = [p for p in PLANS if p.get("tier") == "pro"]
    assert [(p["days"], p["amount"]) for p in normal] == [
        (30, 99), (60, 179), (90, 249), (180, 399), (365, 499)
    ]
    assert [(p["days"], p["amount"]) for p in pro] == [
        (30, 198), (60, 358), (90, 498), (180, 798), (365, 998)
    ]
    assert all(pro_plan["amount"] == normal_plan["amount"] * 2
               and pro_plan["days"] == normal_plan["days"]
               for normal_plan, pro_plan in zip(normal, pro))


def test_only_mayabandhan_is_an_accepted_payee_name():
    accepted = {_norm(name) for name in PAYEE_NAMES}
    assert accepted == {"mayabandhan"}
    assert _norm("MayaBandhan") in accepted
    assert _norm("IMRAN SHOP") not in accepted
    assert _norm("imran sekh") not in accepted
    assert _norm("IMRAN WRONG") not in accepted


def test_subscription_upload_table_persists_binary_screenshot(tmp_path):
    import sqlite3
    from app.subscriptions import init_schema

    database = tmp_path / "subscriptions.sqlite3"

    def db():
        connection = sqlite3.connect(database)
        connection.row_factory = sqlite3.Row
        return connection

    init_schema(db)
    screenshot = bytes([255, 216, 255, 224, 0, 1, 2, 3])
    connection = db()
    connection.execute(
        """INSERT INTO subscription_uploads
        (id,user_id,screenshot_hash,screenshot_data,content_type,created,delete_after,status,failure_reason)
        VALUES(?,?,?,?,?,?,?,?,?)""",
        ("upload-test", "user-test", "hash-test", screenshot, "image/jpeg", 100, 200, "pending", ""),
    )
    connection.commit()
    stored = connection.execute(
        "SELECT screenshot_data,content_type,status FROM subscription_uploads WHERE id=?",
        ("upload-test",),
    ).fetchone()
    connection.close()

    assert bytes(stored["screenshot_data"]) == screenshot
    assert stored["content_type"] == "image/jpeg"
    assert stored["status"] == "pending"


def test_public_subscription_state_exposes_only_active_pro_entitlement(tmp_path):
    import sqlite3
    from app.subscriptions import public_subscription_state

    connection = sqlite3.connect(tmp_path / "pro-state.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute("""CREATE TABLE subscriptions(
        user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at REAL NOT NULL,
        expires_at REAL NOT NULL, source TEXT NOT NULL)""")
    connection.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
                       ("pro-user", "pro_monthly", 100, 500, "payment"))
    connection.execute("INSERT INTO subscriptions VALUES(?,?,?,?,?)",
                       ("normal-user", "monthly", 100, 500, "payment"))
    connection.commit()

    assert public_subscription_state(connection, "pro-user", now=200) == {
        "pro_active": True, "pro_expires_at": 500.0, "subscription_tier": "pro"
    }
    assert public_subscription_state(connection, "pro-user", now=500) == {
        "pro_active": False, "pro_expires_at": None, "subscription_tier": "normal"
    }
    assert public_subscription_state(connection, "normal-user", now=200) == {
        "pro_active": False, "pro_expires_at": None, "subscription_tier": "normal"
    }
    assert public_subscription_state(connection, "missing-user", now=200) == {
        "pro_active": False, "pro_expires_at": None, "subscription_tier": "normal"
    }
    connection.close()



def _subscription_test_db(tmp_path):
    import sqlite3
    connection = sqlite3.connect(tmp_path / "subscription-cancel.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.executescript("""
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
    """)
    return connection


def test_cancel_pro_restores_remaining_normal_subscription(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions

    c = _subscription_test_db(tmp_path)
    monkeypatch.setattr(subscriptions.time, "time", lambda: 200.0)
    normal_expiry = subscriptions._activate(c, "u1", "monthly", 30, "payment", "normal-1")
    pro_expiry = subscriptions._activate(c, "u1", "pro_monthly", 30, "admin", "pro-1")
    assert pro_expiry > normal_expiry
    assert c.execute("SELECT plan_id FROM subscriptions WHERE user_id='u1'").fetchone()["plan_id"] == "pro_monthly"

    assert subscriptions._cancel_pro_subscription(c, "u1", now=250.0) is True
    restored = c.execute("SELECT plan_id,expires_at FROM subscriptions WHERE user_id='u1'").fetchone()
    assert restored["plan_id"] == "monthly"
    assert restored["expires_at"] == normal_expiry
    assert c.execute("SELECT 1 FROM subscription_pro_backups WHERE user_id='u1'").fetchone() is None
    c.close()


def test_cancel_pro_does_not_restore_already_expired_normal_subscription(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions

    c = _subscription_test_db(tmp_path)
    monkeypatch.setattr(subscriptions.time, "time", lambda: 200.0)
    subscriptions._activate(c, "u1", "monthly", 1, "payment", "normal-1")
    subscriptions._activate(c, "u1", "pro_monthly", 30, "admin", "pro-1")

    assert subscriptions._cancel_pro_subscription(c, "u1", now=200.0 + 86400 + 1) is True
    assert c.execute("SELECT 1 FROM subscriptions WHERE user_id='u1'").fetchone() is None
    c.close()


def test_pro_extension_keeps_current_pro_active_while_new_period_is_queued(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions

    c = _subscription_test_db(tmp_path)
    monkeypatch.setattr(subscriptions.time, "time", lambda: 200.0)
    first_expiry = subscriptions._activate(c, "u1", "pro_monthly", 30, "admin", "pro-first")
    queued_expiry = subscriptions._activate(c, "u1", "pro_monthly", 30, "payment", "pro-second")
    row = c.execute("SELECT started_at,expires_at FROM subscriptions WHERE user_id='u1'").fetchone()
    assert row["started_at"] == 200.0
    assert row["expires_at"] == queued_expiry
    assert subscriptions.public_subscription_state(c, "u1", now=201.0)["pro_active"] is True
    assert subscriptions.public_subscription_state(c, "u1", now=first_expiry + 1)["pro_active"] is True
    c.close()


def test_queued_pro_is_not_active_before_its_start(tmp_path, monkeypatch):
    import app.subscriptions as subscriptions

    c = _subscription_test_db(tmp_path)
    monkeypatch.setattr(subscriptions.time, "time", lambda: 200.0)
    normal_expiry = subscriptions._activate(c, "u1", "monthly", 30, "payment", "normal-first")
    subscriptions._activate(c, "u1", "pro_monthly", 30, "payment", "pro-queued")
    state = subscriptions.public_subscription_state(c, "u1", now=201.0)
    assert state["pro_active"] is False
    assert state["subscription_tier"] == "normal"
    assert normal_expiry > 201.0
    c.close()
