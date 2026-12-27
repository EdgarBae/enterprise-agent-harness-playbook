"""Demo authentication: short-lived HMAC-signed tokens that carry identity only."""
import base64
import hashlib
import hmac
import json
import os
import secrets
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from .models import AuthenticationError, Principal

ISSUER = "demo-sso"
AUDIENCE = "maintenance-harness"
TTL_SECONDS = 300


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class DemoIdentityProvider:
    """Stands in for company single sign-on.

    Roles and units are not in the token. They are read from the directory file on every
    verification, so removing a role takes effect on tokens already issued.
    """

    def __init__(self, directory_path: Path, key_path: Path, clock: Callable[[], datetime],
                 issuer: str = ISSUER, audience: str = AUDIENCE) -> None:
        self._directory_path = directory_path
        self._key_path = key_path
        self._clock = clock
        self._issuer = issuer
        self._audience = audience

    def issue_demo_token(self, user_id: str, ttl_seconds: int = TTL_SECONDS) -> str:
        """Sign a token for any name. A real system would authenticate the person first."""
        now = int(self._clock().timestamp())
        claims = {"sub": user_id, "iss": self._issuer, "aud": self._audience,
                  "iat": now, "exp": now + ttl_seconds}
        body = _encode(json.dumps(claims).encode("utf-8"))
        return f"{body}.{self._sign(body)}"

    def verify(self, token: str) -> Principal:
        """Check signature, issuer, audience, expiry and the current user record."""
        try:
            body, signature = token.split(".")
            expected = self._sign(body)
            matches = hmac.compare_digest(signature.encode("utf-8"), expected.encode("ascii"))
        except (AttributeError, ValueError):
            raise AuthenticationError("malformed token") from None
        if not matches:
            raise AuthenticationError("bad signature")
        try:
            claims = json.loads(_decode(body))
            subject, expires = str(claims["sub"]), int(claims["exp"])
            issuer, audience = claims["iss"], claims["aud"]
        except (ValueError, KeyError, TypeError):
            raise AuthenticationError("malformed token") from None
        if issuer != self._issuer:
            raise AuthenticationError("wrong issuer")
        if audience != self._audience:
            raise AuthenticationError("wrong audience")
        if self._clock().timestamp() >= expires:
            raise AuthenticationError("token expired")
        return self.lookup(subject)

    def lookup(self, user_id: str) -> Principal:
        """Read the user's current roles and units from the directory."""
        users = json.loads(self._directory_path.read_text(encoding="utf-8"))["users"]
        user = users.get(user_id)
        if user is None:
            raise AuthenticationError("unknown user")
        if user["enabled"] is not True:
            raise AuthenticationError("disabled user")
        return Principal(user_id, tuple(user["roles"]), tuple(user["units"]))

    def _sign(self, body: str) -> str:
        return _encode(hmac.new(self._key(), body.encode("utf-8"), hashlib.sha256).digest())

    def _key(self) -> bytes:
        """Random signing key, created in the state directory on first use."""
        if not self._key_path.exists():
            self._key_path.parent.mkdir(parents=True, exist_ok=True)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            with os.fdopen(os.open(self._key_path, flags, 0o600), "wb") as f:
                f.write(secrets.token_bytes(32))
        return self._key_path.read_bytes()
