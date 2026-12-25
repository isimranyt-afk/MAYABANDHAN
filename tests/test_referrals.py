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
        assert data["payment_rewards_ready"] is False
        assert data["rank"] is not None
        assert data["me"]["name"] == "Referral Test"
        own_rows = [row for row in data["leaderboard"] if row["is_me"]]
        assert len(own_rows) == 1
        assert own_rows[0]["name"] == "Referral Test"
        assert own_rows[0]["membership_tier"] == "Light Member"

        # Leaderboard profile data is read from the current profile, not cached.
        c = main.db()
        c.execute("UPDATE users SET name=? WHERE id=?", ("Updated Referral Name", referrer))
        c.commit()
        c.close()
        refreshed = client.get(f"/api/referrals/{referrer}").json()
        assert refreshed["me"]["name"] == "Updated Referral Name"
        assert refreshed["leaderboard"][0]["name"] == "Updated Referral Name"

        c = main.db()
        relationship = c.execute(
            "SELECT referrer_id,referred_id,status FROM referrals WHERE referred_id=?",
            (referred_id,),
        ).fetchone()
        assert relationship["referrer_id"] == referrer
        assert relationship["status"] == "registered"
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


def test_referral_membership_tiers_unlock_every_twenty_referrals():
    assert main._referral_tier(0) == "Light Member"
    assert main._referral_tier(19) == "Light Member"
    assert main._referral_tier(20) == "Superstar Member"
    assert main._referral_tier(40) == "Silver"
    assert main._referral_tier(60) == "Gold"
    assert main._referral_tier(80) == "Diamond"
    assert main._referral_tier(100) == "Ultra"
    assert main._referral_tier(120) == "Premium Ultra"
    assert main._referral_tier(140) == "Super Ultra"
