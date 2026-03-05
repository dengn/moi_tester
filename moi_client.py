"""Client for MatrixOrigin Intelligence Auth API."""

import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from config import ENDPOINTS, REQUEST_TIMEOUT, DEFAULT_HEADERS


def _create_session_with_retries(max_retries=3):
    """Create a requests session with automatic retry on connection errors."""
    session = requests.Session()
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=1,
        status_forcelist=[502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class MOIAuthClient:
    """Client for interacting with MOI authentication endpoints."""

    def __init__(self):
        self.session = _create_session_with_retries()
        self.session.headers.update(DEFAULT_HEADERS)
        self.access_token = None
        self.refresh_token = None
        self.uid = None

    def signup(
        self,
        email: str,
        password: str,
        firstname: str = "Test",
        lastname: str = "User",
        company: str = "TestCompany",
        agreed_to_policy: bool = True,
    ) -> dict:
        """Register a new account via email.

        Returns the parsed JSON response.
        """
        payload = {
            "email": email,
            "password": password,
            "firstname": firstname,
            "lastname": lastname,
            "company": company,
            "agreed_to_policy": agreed_to_policy,
        }
        resp = self.session.post(
            ENDPOINTS["signup"],
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        try:
            result = resp.json()
        except requests.exceptions.JSONDecodeError:
            # WAF or proxy may return non-JSON (e.g., HTML 405 page)
            result = {
                "code": f"HttpError{resp.status_code}",
                "msg": f"Non-JSON response: HTTP {resp.status_code}",
                "raw_status": resp.status_code,
            }
        if result.get("code") == "OK" and result.get("data", {}).get("uid"):
            self.uid = result["data"]["uid"]
        return result

    def login(
        self,
        email: str,
        password: str,
        remember_me: bool = False,
        sso: bool = True,
    ) -> dict:
        """Login with email and password.

        Returns dict with 'status_code', 'body', 'access_token', 'refresh_token'.
        """
        payload = {
            "email": email.strip(),
            "password": password,
            "remember_me": remember_me,
            "sso": sso,
        }
        resp = self.session.post(
            ENDPOINTS["login"],
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        access_token = resp.headers.get("Access-Token", "")
        refresh_token = resp.headers.get("Refresh-Token", "")
        body = resp.json()

        if access_token:
            self.access_token = access_token
            self.refresh_token = refresh_token

        return {
            "status_code": resp.status_code,
            "body": body,
            "access_token": access_token,
            "refresh_token": refresh_token,
        }

    def resend_activation(self, email: str) -> dict:
        """Resend activation email. Requires auth token."""
        headers = {}
        if self.access_token:
            headers["Access-Token"] = self.access_token
        resp = self.session.post(
            ENDPOINTS["resend"],
            json={"email": email},
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        return resp.json()

    def get_verification_code_image(self) -> dict:
        """Get a captcha image for verification."""
        resp = self.session.get(
            ENDPOINTS["verification_code_image"],
            timeout=REQUEST_TIMEOUT,
        )
        return resp.json()

    def account_describe(self) -> dict:
        """Get current account info. Requires auth token."""
        headers = {}
        if self.access_token:
            headers["Access-Token"] = self.access_token
        resp = self.session.post(
            ENDPOINTS["account_describe"],
            json={},
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        return resp.json()
