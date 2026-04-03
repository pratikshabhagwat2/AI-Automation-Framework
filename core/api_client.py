"""
api_client.py — Reusable HTTP client for API tests.
Wraps requests library with logging, timing, and error handling.
No AI dependency — works fully offline.
"""

import os
import time
import logging
import requests
from typing import Any

logger = logging.getLogger(__name__)


class APIClient:
    """
    Thin wrapper around requests.Session.
    Automatically reads BASE_URL from environment.
    Logs request/response details and measures response time.
    """

    def __init__(self, base_url: str = None, default_headers: dict = None):
        self.base_url = (base_url or os.getenv("BASE_URL", "http://localhost:8000")).rstrip("/")
        self.session = requests.Session()

        # Default headers for all requests
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

        if default_headers:
            self.session.headers.update(default_headers)

    def request(
        self,
        method: str,
        path: str,
        payload: Any = None,
        headers: dict = None,
        override_headers: bool = False,
        **kwargs,
    ) -> requests.Response:
        """
        Send an HTTP request and return the response.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE, PATCH)
            path: URL path relative to base_url (e.g. /api/v1/auth/login)
            payload: Request body (will be sent as JSON)
            headers: Additional or override headers
            override_headers: If True, replace default headers entirely with provided headers
            **kwargs: Extra args passed to requests.Session.request
        """
        url = f"{self.base_url}{path}"

        # Merge or override headers
        if override_headers and headers is not None:
            req_headers = headers
        else:
            req_headers = headers or {}

        start = time.time()
        try:
            response = self.session.request(
                method=method.upper(),
                url=url,
                json=payload,
                headers=req_headers,
                timeout=kwargs.pop("timeout", 10),
                **kwargs,
            )
            elapsed_ms = round((time.time() - start) * 1000)
            logger.info(
                "[%s] %s %s → %d (%dms)",
                method.upper(),
                url,
                str(payload)[:120] if payload else "",
                response.status_code,
                elapsed_ms,
            )
            # Attach elapsed time as a custom attribute for assertions
            response.elapsed_ms = elapsed_ms
            return response

        except requests.exceptions.ConnectionError as e:
            logger.error("Connection failed to %s: %s", url, e)
            raise
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method, url)
            raise

    def post(self, path: str, payload: Any = None, **kwargs) -> requests.Response:
        return self.request("POST", path, payload=payload, **kwargs)

    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def put(self, path: str, payload: Any = None, **kwargs) -> requests.Response:
        return self.request("PUT", path, payload=payload, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def set_auth_token(self, token: str):
        """Attach a Bearer token to all subsequent requests."""
        self.session.headers.update({"Authorization": f"Bearer {token}"})

    def clear_auth_token(self):
        """Remove Authorization header."""
        self.session.headers.pop("Authorization", None)
