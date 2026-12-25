import time
import uuid

from fastapi.testclient import TestClient
import app.main as main


def test_referral_is_counted_only_after_verified_registration(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", "ci-referral-secret-that-is-long-enough-for-tests")
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    client = TestClient(main.app, base_url="https://testserver")
    referrer = "ref_test_" + uuid.uuid4().hex
    email = "ref-" + uuid.uuid4().hex + "@example.com"
    referred_id = None
    try:
        c = main.db()
        c.execute(
            "INSERT INTO users(id,name,mode,character_id,adult,created) VALUES(?,?,'friend',0,0,?)",
            (referrer, "Referral Test", time.time()),
        )
        c.execute(
            "INSERT INTO auth_accounts(user_id,email,phone,password_hash,created) VALUES(?,?,NULL,?,?)",
            (referrer, email, "test-password-hash", time.time()),
        )
        c.commit()
        c.close()

        dashboard = client.get(f"/api/referrals/{referrer}")
        assert dashboard.status_code == 200, dashboard.text
        first_link = dashboard.json()["link"]
        assert first_link.startswith("https://testserver/r/")
        token = first_link.rsplit("/", 1)[-1]

        # Visiting the link alone must not create a referral.
        client.get(f"/r/{token}")
        assert client.cookies.get("maya_referral") == token
        before_signup = client.get(f"/api/referrals/{referrer}").json()
        assert before_signup["total_referrals"] == 0

        otp_response = client.post(
            "/api/auth/register/request-otp",
            json={
                "identifier": "new-" + uuid.uuid4().hex + "@example.com",
                "password": "safe-test-password",
                "name": "Referred Test",
                "language": "en",
            },
        )
        assert otp_response.status_code == 200, otp_response.text
        identifier = "new-" + uuid.uuid4().hex + "@example.com"
        # The OTP request must use the same identifier that is verified.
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

        after_signup = client.get(f"/api/referrals/{referrer}")
        assert after_signup.status_code == 200, after_signup.text
        data = after_signup.json()
        assert data["total_referrals"] == 1
        assert data["successful_signups"] == 1
        assert data["paid_subscribers"] == 0
        assert data["reward_months"] == 0
        assert data["payment_rewards_ready"] is False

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
        c.execute("DELETE FROM auth_registration_otps")
        c.execute("DELETE FROM auth_attempts WHERE identity LIKE 'register:%'")
        c.commit()
        c.close()
        client.close()
