import time
import uuid

from fastapi.testclient import TestClient
import app.main as main


def test_referral_is_counted_only_after_verified_registration(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", "ci-referral-secret-that-is-long-enough-for-tests")
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    client = TestClient(main.app, base_url="https://testserver.local")
    referrer = "ref_test_" + uuid.uuid4().hex
    referrer_email = "ref-" + uuid.uuid4().hex + "@example.com"
    identifier = "new-" + uuid.uuid4().hex + "@example.com"
    referred_id = None
    try:
        c = main.db()
        c.execute(
            "INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)",
            (referrer, "Referral Test", time.time()),
        )
        c.execute(
            "INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,NULL,?,?)",
            (referrer, referrer_email, "test-password-hash", time.time()),
        )
        c.commit()
        c.close()

        dashboard = client.get(f"/api/referrals/{referrer}")
        assert dashboard.status_code == 200, dashboard.text
        first_link = dashboard.json()["link"]
        assert first_link.startswith("https://testserver.local/r/")
        assert client.get(f"/api/referrals/{referrer}").json()["link"] == first_link
        token = first_link.rsplit("/", 1)[-1]

        # An invalid stale cookie is replaced by the first valid referral link.
        client.cookies.set("maya_referral", "invalid-stale-token", domain="testserver.local", path="/")
        # Visiting the link alone must not create a referral.
        client.get(f"/r/{token}")
        assert client.cookies.get("maya_referral") == token
        before_signup = client.get(f"/api/referrals/{referrer}").json()
        assert before_signup["total_referrals"] == 0

        otp_response = client.post(
            "/api/auth/register/request-otp",
            json={
                "identifier": identifier,
                "password": "safe-test-password",
                "name": "Referred Test",
                "language": "en",
            },
        )
        assert otp_response.status_code == 200, otp_response.text
        verified = client.post(
            "/api/auth/register/verify-otp",
            json={"identifier": identifier, "otp": otp_response.json()["otp"]},
        )
        assert verified.status_code == 200, verified.text
        referred_id = verified.json()["user_id"]

        data = client.get(f"/api/referrals/{referrer}").json()
        assert data["total_referrals"] == 1
        assert data["successful_signups"] == 1
        assert data["paid_subscribers"] == 0
        assert data["reward_months"] == 0
        assert data["payment_rewards_ready"] is True
        assert data["reward_credit_only"] is False
        assert data["rank"] == 1
        assert data["me"]["name"] == "Referral Test"
        assert data["me"]["tier"] == "Light Member"
        assert data["tier"] == "Light Member"
        signup_row = next(row for row in data["leaderboard"] if row["user_id"] == referrer)
        assert signup_row["referrals"] == 1
        assert signup_row["paid_subscribers"] == 0

        # A paid subscription changes only the separate subscription reward count.
        c = main.db()
        c.execute("UPDATE referrals SET status=?,paid_at=? WHERE referred_id=?", ("paid", time.time(), referred_id))
        c.commit()
        c.close()
        paid_data = client.get(f"/api/referrals/{referrer}").json()
        assert paid_data["paid_subscribers"] == 1
        assert paid_data["tier"] == "Light Member"
        assert paid_data["rank"] == 1
        assert paid_data["reward_months"] == 0
        assert paid_data["me"]["name"] == "Referral Test"
        assert paid_data["me"]["tier"] == "Light Member"
        paid_row = next(row for row in paid_data["leaderboard"] if row["user_id"] == referrer)
        assert paid_row["name"] == "Referral Test"
        assert paid_row["paid_subscribers"] == 1

        # Leaderboard profile data is read from the current profile, not cached.
        c = main.db()
        c.execute("UPDATE users SET name=? WHERE id=?", ("Updated Referral Name", referrer))
        c.commit()
        c.close()
        refreshed = client.get(f"/api/referrals/{referrer}").json()
        refreshed_row = next(row for row in refreshed["leaderboard"] if row["user_id"] == referrer)
        assert refreshed_row["name"] == "Updated Referral Name"

        c = main.db()
        relationship = c.execute(
            "SELECT referrer_id,referred_id,status FROM referrals WHERE referred_id=?",
            (referred_id,),
        ).fetchone()
        assert relationship["referrer_id"] == referrer
        assert relationship["status"] == "paid"
        c.close()
    finally:
        c = main.db()
        if referred_id:
            c.execute("DELETE FROM referrals WHERE referred_id=?", (referred_id,))
            c.execute("DELETE FROM auth_accounts WHERE user_id=?", (referred_id,))
            c.execute("DELETE FROM users WHERE id=?", (referred_id,))
        c.execute("DELETE FROM referrals WHERE referrer_id=?", (referrer,))
        c.execute("DELETE FROM referral_profiles WHERE user_id=?", (referrer,))
        c.execute("DELETE FROM auth_accounts WHERE user_id=?", (referrer,))
        c.execute("DELETE FROM users WHERE id=?", (referrer,))
        c.execute("DELETE FROM auth_registration_otps WHERE identifier=?", (identifier,))
        c.execute("DELETE FROM auth_attempts WHERE identity=?", ("register:" + identifier,))
        c.commit()
        c.close()
        client.close()


def test_referral_membership_tiers_use_successful_referral_thresholds():
    assert main._referral_tier(0) == "Starter Member"
    assert main._referral_tier(1) == "Light Member"
    assert main._referral_tier(2) == "Light Member"
    assert main._referral_tier(3) == "Superstar Member"
    assert main._referral_tier(5) == "Silver"
    assert main._referral_tier(8) == "Gold"
    assert main._referral_tier(12) == "Diamond"
    assert main._referral_tier(15) == "Ultra"
    assert main._referral_tier(18) == "Premium Ultra"
    assert main._referral_tier(20) == "Super Ultra"


def test_quiz_month_key_resets_at_india_midnight_on_first_day():
    assert main._quiz_month_key(1798741799) == "2026-12"
    assert main._quiz_month_key(1798741800) == "2027-01"


def test_legacy_referral_credit_is_backfilled_once():
    referrer = "legacy_reward_test_" + uuid.uuid4().hex
    c = main.db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)", (referrer, "Legacy Reward Test", time.time()))
    c.execute("INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,NULL,?,?)", (referrer, "legacy-reward-" + uuid.uuid4().hex + "@example.com", "test-password-hash", time.time()))
    for i in range(6):
        c.execute("INSERT INTO referrals(referrer_id,referred_id,created,status,paid_at) VALUES(?,?,?,?,?)", (referrer, "legacy-paid-ref-" + uuid.uuid4().hex, time.time(), "paid", time.time()))
    c.execute("INSERT INTO referral_reward_ledger(user_id,milestone,months,created) VALUES(?,3,1,?)", (referrer, time.time()))
    c.execute("INSERT INTO referral_reward_ledger(user_id,milestone,months,created) VALUES(?,6,2,?)", (referrer, time.time()))
    main._sync_referral_reward_credits(c, referrer, 6)
    main._sync_referral_reward_credits(c, referrer, 6)
    assert c.execute("SELECT COUNT(*) FROM subscription_grants WHERE user_id=? AND source='referral'", (referrer,)).fetchone()[0] == 2
    assert c.execute("SELECT COALESCE(SUM(months),0) FROM referral_reward_ledger WHERE user_id=?", (referrer,)).fetchone()[0] == 2
    c.execute("DELETE FROM subscription_grants WHERE user_id=? AND source='referral'", (referrer,))
    c.execute("DELETE FROM subscriptions WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM referral_reward_ledger WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM referrals WHERE referrer_id=?", (referrer,))
    c.execute("DELETE FROM auth_accounts WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM users WHERE id=?", (referrer,))
    c.commit()
    c.close()


def test_referral_reward_credits_are_idempotent_at_paid_milestones():
    referrer = "reward_test_" + uuid.uuid4().hex
    c = main.db()
    c.execute("INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)", (referrer, "Reward Test", time.time()))
    c.execute("INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,NULL,?,?)", (referrer, "reward-" + uuid.uuid4().hex + "@example.com", "test-password-hash", time.time()))
    for i in range(15):
        c.execute("INSERT INTO referrals(referrer_id,referred_id,created,status,paid_at) VALUES(?,?,?,?,?)", (referrer, "paid-ref-" + uuid.uuid4().hex, time.time(), "paid", time.time()))
    main._sync_referral_reward_credits(c, referrer, 15)
    main._sync_referral_reward_credits(c, referrer, 15)
    earned = c.execute("SELECT COALESCE(SUM(months),0) FROM referral_reward_ledger WHERE user_id=?", (referrer,)).fetchone()[0]
    assert earned == 5
    assert c.execute("SELECT COUNT(*) FROM referral_reward_ledger WHERE user_id=?", (referrer,)).fetchone()[0] == 5
    assert c.execute("SELECT COUNT(*) FROM subscription_grants WHERE user_id=? AND source='referral'", (referrer,)).fetchone()[0] == 5
    c.execute("DELETE FROM subscription_grants WHERE user_id=? AND source='referral'", (referrer,))
    c.execute("DELETE FROM subscriptions WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM referral_reward_ledger WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM referrals WHERE referrer_id=?", (referrer,))
    c.execute("DELETE FROM auth_accounts WHERE user_id=?", (referrer,))
    c.execute("DELETE FROM users WHERE id=?", (referrer,))
    c.commit()
    c.close()
