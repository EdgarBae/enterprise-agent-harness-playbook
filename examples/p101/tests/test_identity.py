"""Authentication: every way a token can be refused."""
import base64
import json
import unittest

from harness.identity import DemoIdentityProvider
from harness.models import AuthenticationError
from support import QUESTION, HarnessCase


class IdentityTest(HarnessCase):
    def assert_rejected(self, token: str, reason: str) -> None:
        with self.assertRaisesRegex(AuthenticationError, reason):
            self.harness.ask(token, QUESTION)

    def provider(self, key_name: str = "signing.key", **claims) -> DemoIdentityProvider:
        return DemoIdentityProvider(self.data / "directory.json", self.state / key_name,
                                    self.clock, **claims)

    def test_token_carries_identity_only(self):
        body = self.token().split(".")[0]
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        self.assertEqual(set(claims), {"sub", "iss", "aud", "iat", "exp"})

    def test_malformed(self):
        for token in ("", "abc", "a.b.c", None, "é.é"):
            with self.subTest(token=token), self.assertRaises(AuthenticationError):
                self.harness.ask(token, QUESTION)

    def test_bad_signature(self):
        body, signature = self.token().split(".")
        other = self.token("manager").split(".")[0]
        self.assert_rejected(f"{other}.{signature}", "bad signature")
        self.assert_rejected(self.provider("other.key").issue_demo_token("planner"),
                             "bad signature")

    def test_wrong_issuer_and_audience(self):
        self.assert_rejected(self.provider(issuer="x").issue_demo_token("planner"), "issuer")
        self.assert_rejected(self.provider(audience="x").issue_demo_token("planner"), "audience")

    def test_expired(self):
        token = self.token()
        self.clock.advance(minutes=5)
        self.assert_rejected(token, "expired")

    def test_unknown_and_disabled_user(self):
        self.assert_rejected(self.token("nobody"), "unknown user")
        self.assert_rejected(self.token("former_employee"), "disabled user")

    def test_role_removal_applies_to_an_issued_token(self):
        token = self.token()
        self.assertEqual(self.harness.ask(token, QUESTION).verdict.value, "CONDITIONAL")
        self.edit_json("directory.json", lambda d: d["users"]["planner"].update(roles=[]))
        answer = self.harness.ask(token, QUESTION)
        self.assertEqual({e["status"] for e in answer.evidence}, {"denied"})


if __name__ == "__main__":
    unittest.main()
