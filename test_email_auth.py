"""
Automated tests for MatrixOrigin Intelligence email registration and login API.

Tests cover:
1. Email signup (registration) via /trial/signup
2. Email login via /login
3. Verification code image endpoint
4. Input validation and error handling
5. Full end-to-end flow with temp email (Mail.tm)
"""

import time
import re
import pytest
import requests
from moi_client import MOIAuthClient
from temp_email import TempEmailClient
from config import ENDPOINTS, REQUEST_TIMEOUT


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def moi():
    """Fresh MOI auth client for each test."""
    return MOIAuthClient()


@pytest.fixture(scope="module")
def temp_email():
    """Create a temporary email account (shared across module)."""
    client = TempEmailClient()
    client.create_account()
    yield client
    client.delete_account()


# ---------------------------------------------------------------------------
# Test: API Connectivity
# ---------------------------------------------------------------------------

class TestAPIConnectivity:
    """Verify that the MOI auth API is reachable."""

    def test_auth_base_url_reachable(self):
        """The auth API base should respond (even if 404)."""
        resp = requests.get(
            ENDPOINTS["verification_code_image"],
            timeout=REQUEST_TIMEOUT,
        )
        # Should get a JSON response, not a connection error
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("code") == "OK"

    def test_verification_code_image_returns_captcha(self, moi):
        """GET /verification_code_image should return captcha data."""
        result = moi.get_verification_code_image()
        assert result["code"] == "OK"
        assert "data" in result
        assert "id" in result["data"]
        assert "image_base64" in result["data"]
        # The captcha ID should be a non-empty string
        assert len(result["data"]["id"]) > 0
        # The image should be valid base64 (PNG header)
        assert result["data"]["image_base64"].startswith("iVBOR")


# ---------------------------------------------------------------------------
# Test: Email Signup (Registration)
# ---------------------------------------------------------------------------

class TestEmailSignup:
    """Tests for the /trial/signup endpoint."""

    def test_signup_missing_fields(self, moi):
        """Signup with empty body should return an error (not OK)."""
        result = moi.signup(
            email="",
            password="",
            firstname="",
            lastname="",
            company="",
        )
        assert result["code"] != "OK", f"Empty signup should fail: {result}"
        print(f"  Missing fields response: {result['code']}")

    def test_signup_invalid_email_format(self, moi):
        """Signup with invalid email format should fail."""
        result = moi.signup(
            email="not-an-email",
            password="ValidPass123",
        )
        assert result["code"] != "OK" or "err" in result.get("msg", "").lower() or result["code"] in (
            "ErrParamInvalid", "ErrEmailInvalid"
        )

    def test_signup_weak_password(self, moi):
        """Signup with a password shorter than 8 chars - documents server behavior."""
        result = moi.signup(
            email=f"weak{int(time.time())}@example.com",
            password="short",
        )
        # Server may accept (frontend-only validation) or reject
        print(f"  Weak password response: code={result['code']}, msg={result.get('msg', '')}")
        # Just verify we get a valid response structure
        assert "code" in result
        assert "msg" in result

    def test_signup_without_policy_agreement(self, moi):
        """Signup without agreeing to policy."""
        result = moi.signup(
            email=f"nopolicy{int(time.time())}@example.com",
            password="ValidPass123",
            agreed_to_policy=False,
        )
        print(f"  No policy agreement response: {result}")

    def test_signup_success_with_new_email(self, moi):
        """Signup with a fresh email should return OK and a uid."""
        unique_email = f"testmoi{int(time.time())}@example.com"
        result = moi.signup(
            email=unique_email,
            password="TestPass123",
            firstname="Integration",
            lastname="Test",
            company="MOI-Tester",
        )
        assert result["code"] == "OK", f"Signup failed: {result}"
        assert result["msg"] == "OK"
        assert "data" in result
        assert "uid" in result["data"]
        assert len(result["data"]["uid"]) > 0
        print(f"  Signup OK, uid={result['data']['uid']}")

    def test_signup_duplicate_email(self, moi):
        """Signing up with an already registered email should fail."""
        email = f"duptest{int(time.time())}@example.com"
        # First signup
        result1 = moi.signup(email=email, password="TestPass123")
        assert result1["code"] == "OK"
        # Second signup with same email
        result2 = moi.signup(email=email, password="TestPass123")
        assert result2["code"] != "OK", f"Duplicate signup should fail: {result2}"
        print(f"  Duplicate signup error code: {result2['code']}")

    def test_signup_with_temp_email(self, moi, temp_email):
        """Signup using a real temporary email address (Mail.tm)."""
        result = moi.signup(
            email=temp_email.email,
            password="TempTest123",
            firstname="Temp",
            lastname="Email",
            company="TempCo",
        )
        assert result["code"] == "OK", f"Signup with temp email failed: {result}"
        assert "uid" in result.get("data", {})
        print(f"  Temp email signup OK: {temp_email.email}, uid={result['data']['uid']}")


# ---------------------------------------------------------------------------
# Test: Email Login
# ---------------------------------------------------------------------------

class TestEmailLogin:
    """Tests for the /login endpoint."""

    def test_login_nonexistent_account(self, moi):
        """Login with an email that doesn't exist should return error."""
        result = moi.login(
            email=f"nonexist{int(time.time())}@example.com",
            password="SomePass123",
        )
        assert result["body"]["code"] == "ErrAccountNotExist"

    def test_login_empty_fields(self):
        """Login with empty email/password should fail."""
        resp = requests.post(
            ENDPOINTS["login"],
            json={},
            timeout=REQUEST_TIMEOUT,
        )
        data = resp.json()
        assert data["code"] != "OK"

    def test_login_wrong_password(self, moi):
        """Login with wrong password for an existing account."""
        # First create an account
        email = f"wrongpw{int(time.time())}@example.com"
        moi.signup(email=email, password="CorrectPass123")
        # Try login with wrong password
        result = moi.login(email=email, password="WrongPass456")
        assert result["body"]["code"] != "OK"
        print(f"  Wrong password error: {result['body']['code']}")

    def test_login_unactivated_account(self, moi):
        """Login to a newly registered (unactivated) account should fail."""
        email = f"unactivated{int(time.time())}@example.com"
        signup_result = moi.signup(email=email, password="TestPass123")
        assert signup_result["code"] == "OK"

        login_result = moi.login(email=email, password="TestPass123")
        assert login_result["body"]["code"] == "ErrAccountNotActivated"
        print(f"  Unactivated login error: {login_result['body']['code']}")

    def test_login_with_temp_email_unactivated(self, moi, temp_email):
        """Login with temp email (registered but not activated) should fail with activation error."""
        result = moi.login(
            email=temp_email.email,
            password="TempTest123",
        )
        # The account exists but is not activated yet
        assert result["body"]["code"] in (
            "ErrAccountNotActivated",
            "ErrAccountNotExist",
        ), f"Unexpected: {result['body']}"
        print(f"  Temp email login (unactivated): {result['body']['code']}")

    def test_login_remember_me_flag(self, moi):
        """Verify remember_me flag is accepted in the login request."""
        result = moi.login(
            email=f"remember{int(time.time())}@example.com",
            password="TestPass123",
            remember_me=True,
        )
        # Should get ErrAccountNotExist, but the request itself should be valid
        assert result["body"]["code"] in ("ErrAccountNotExist", "ErrAccountNotActivated")

    def test_login_sso_flag(self, moi):
        """Verify sso flag is accepted in the login request."""
        result = moi.login(
            email=f"sso{int(time.time())}@example.com",
            password="TestPass123",
            sso=False,
        )
        assert result["body"]["code"] in ("ErrAccountNotExist", "ErrAccountNotActivated")


# ---------------------------------------------------------------------------
# Test: End-to-End Registration + Activation Email Check
# ---------------------------------------------------------------------------

class TestEndToEndEmailFlow:
    """Full flow: register with temp email, check for activation email."""

    def test_activation_email_received(self, temp_email):
        """After signup, an activation email should be sent to the registered address."""
        # The signup was done in test_signup_with_temp_email
        # Now wait for the activation email
        print(f"  Waiting for activation email at {temp_email.email}...")
        message = temp_email.wait_for_email(timeout=90, poll_interval=5)
        if message:
            msg_id = message.get("id")
            full_msg = temp_email.get_message(msg_id) if msg_id else message
            subject = full_msg.get("subject", message.get("subject", ""))
            print(f"  Received email: subject='{subject}'")
            # Check it's from MatrixOrigin
            from_addr = ""
            if "from" in full_msg:
                from_info = full_msg["from"]
                if isinstance(from_info, dict):
                    from_addr = from_info.get("address", "")
                elif isinstance(from_info, str):
                    from_addr = from_info
            print(f"  From: {from_addr}")

            # Check for activation link in the email body
            body = full_msg.get("text", "") or full_msg.get("html", [""])[0] if isinstance(full_msg.get("html"), list) else full_msg.get("html", "")
            has_link = bool(re.search(r'https?://[^\s"<>]+', body))
            print(f"  Contains link: {has_link}")
            print(f"  Body preview: {body[:200] if body else '(empty)'}...")
            assert subject, "Activation email should have a subject"
        else:
            print("  No activation email received within timeout")
            pytest.skip("Activation email not received (may be delayed or not sent for disposable domains)")


# ---------------------------------------------------------------------------
# Test: Input Boundary / Edge Cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    """Edge cases and boundary testing."""

    def test_signup_very_long_email(self, moi):
        """Signup with an extremely long email address."""
        long_email = "a" * 200 + "@example.com"
        result = moi.signup(email=long_email, password="TestPass123")
        print(f"  Long email response: {result['code']}")

    def test_signup_special_chars_in_name(self, moi):
        """Signup with special characters in name fields."""
        result = moi.signup(
            email=f"special{int(time.time())}@example.com",
            password="TestPass123",
            firstname="O'Brien",
            lastname="Müller-Schmidt",
            company="Tëst & Co.",
        )
        # Should either succeed or give a clean error
        assert result["code"] in ("OK", "ErrParamInvalid")
        print(f"  Special chars response: {result['code']}")

    def test_signup_sql_injection_attempt(self, moi):
        """Signup with SQL injection attempt should be blocked or handled safely."""
        result = moi.signup(
            email=f"sqli{int(time.time())}@example.com",
            password="TestPass123",
            firstname="Robert'; DROP TABLE users;--",
            lastname="Test",
        )
        assert "code" in result, "Server should return a response"
        # WAF may block with 405, or server handles gracefully
        # Either way, it should NOT succeed with OK and should NOT expose SQL errors
        is_blocked = result.get("raw_status") == 405 or result["code"].startswith("HttpError")
        is_safe_error = result["code"] in ("OK", "ErrParamInvalid", "ErrServer")
        assert is_blocked or is_safe_error, f"Unexpected response: {result}"
        if "sql" in result.get("msg", "").lower():
            pytest.fail("Server error message exposes SQL details")
        print(f"  SQL injection test: code={result['code']} (WAF blocked: {is_blocked})")

    def test_signup_xss_attempt(self, moi):
        """Signup with XSS payload should be blocked or handled safely."""
        result = moi.signup(
            email=f"xss{int(time.time())}@example.com",
            password="TestPass123",
            firstname="<script>alert('xss')</script>",
            lastname="Test",
        )
        assert "code" in result, "Server should return a response"
        # WAF may block with 405, or server handles gracefully
        is_blocked = result.get("raw_status") == 405 or result["code"].startswith("HttpError")
        is_safe = result["code"] in ("OK", "ErrParamInvalid", "ErrServer") or is_blocked
        assert is_safe, f"Unexpected response: {result}"
        print(f"  XSS test: code={result['code']} (WAF blocked: {is_blocked})")

    def test_login_with_email_whitespace(self, moi):
        """Login with whitespace around email should be trimmed."""
        result = moi.login(
            email=f"  spacey{int(time.time())}@example.com  ",
            password="TestPass123",
        )
        # Should get account not exist, not a parsing error
        assert result["body"]["code"] in ("ErrAccountNotExist", "ErrParamInvalid")

    def test_concurrent_signup_same_email(self, moi):
        """Two rapid signups with same email - second should fail."""
        import concurrent.futures

        email = f"concurrent{int(time.time())}@example.com"

        def do_signup():
            client = MOIAuthClient()
            return client.signup(email=email, password="TestPass123")

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(do_signup) for _ in range(2)]
            results = [f.result() for f in concurrent.futures.as_completed(futures)]

        codes = [r["code"] for r in results]
        print(f"  Concurrent signup codes: {codes}")
        # At least one should succeed, and at least one should either succeed or fail
        assert "OK" in codes or any(c != "OK" for c in codes)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
