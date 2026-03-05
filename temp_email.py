"""Temporary email client using Mail.tm free API."""

import time
import requests
from config import MAIL_TM_API_BASE, REQUEST_TIMEOUT


class TempEmailClient:
    """Client for creating and managing temporary email addresses via Mail.tm."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self.token = None
        self.email = None
        self.password = None
        self.account_id = None

    def get_available_domain(self) -> str:
        """Get an available email domain from Mail.tm."""
        resp = self.session.get(
            f"{MAIL_TM_API_BASE}/domains",
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        domains = resp.json()
        if not domains:
            raise RuntimeError("No available domains from Mail.tm")
        # Pick the first active domain
        for d in domains:
            if d.get("isActive"):
                return d["domain"]
        return domains[0]["domain"]

    def create_account(self, username: str = None, password: str = "TestPass123!") -> str:
        """Create a new temp email account. Returns the email address."""
        domain = self.get_available_domain()
        if username is None:
            username = f"moitest{int(time.time())}"
        self.email = f"{username}@{domain}"
        self.password = password

        resp = self.session.post(
            f"{MAIL_TM_API_BASE}/accounts",
            json={"address": self.email, "password": self.password},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        self.account_id = data.get("id")
        # Authenticate to get token
        self._login()
        return self.email

    def _login(self):
        """Authenticate with Mail.tm to get access token."""
        resp = self.session.post(
            f"{MAIL_TM_API_BASE}/token",
            json={"address": self.email, "password": self.password},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        self.token = data.get("token")
        self.session.headers["Authorization"] = f"Bearer {self.token}"

    def wait_for_email(self, timeout: int = 120, poll_interval: int = 5) -> dict | None:
        """Poll for new emails until one arrives or timeout is reached.

        Returns the first message found, or None on timeout.
        """
        if not self.token:
            raise RuntimeError("Not authenticated. Call create_account first.")

        deadline = time.time() + timeout
        while time.time() < deadline:
            resp = self.session.get(
                f"{MAIL_TM_API_BASE}/messages",
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            messages = resp.json()
            # Mail.tm returns list directly or hydra format
            if isinstance(messages, dict):
                messages = messages.get("hydra:member", [])
            if messages:
                return messages[0]
            time.sleep(poll_interval)
        return None

    def get_message(self, message_id: str) -> dict:
        """Get full message content by ID."""
        resp = self.session.get(
            f"{MAIL_TM_API_BASE}/messages/{message_id}",
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()

    def delete_account(self):
        """Delete the temp email account."""
        if self.account_id and self.token:
            try:
                self.session.delete(
                    f"{MAIL_TM_API_BASE}/accounts/{self.account_id}",
                    timeout=REQUEST_TIMEOUT,
                )
            except Exception:
                pass
