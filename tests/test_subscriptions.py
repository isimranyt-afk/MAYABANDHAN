from app.subscriptions import PAYEE_NAMES, PLANS, _norm


def test_subscription_plan_amounts_and_durations_are_configured():
    assert [(p["days"], p["amount"]) for p in PLANS] == [
        (30, 99), (60, 179), (90, 249), (180, 399), (365, 499)
    ]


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
