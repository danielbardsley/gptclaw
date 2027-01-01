"""Exercise the issuer-only scope writer with a synthetic account and no credentials."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / "templates/production/v1/issuer_access.py"
ACCOUNT = "012345678901"


class IssuerAccess(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dest = Path(folder.name).resolve() / "scope.json"

    def invoke(self, value, *, success=False):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), str(self.dest)],
            input=value, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertNotIn(ACCOUNT.encode(), result.stdout + result.stderr)
        self.assertNotIn(os.fsencode(self.dest), result.stdout + result.stderr)

    def test_powershell_input_limits_the_grant_to_refresh_and_tagged_issuer_creation(self):
        self.invoke((ACCOUNT + "\r\n").encode(), success=True)
        if os.name == "posix":
            self.assertEqual(self.dest.stat().st_mode & 0o077, 0)
        raw = self.dest.read_bytes()
        self.assertLessEqual(len(raw), 2048)
        document = json.loads(raw.decode("ascii"))
        self.assertEqual(raw, json.dumps(document, separators=(",", ":")).encode())
        iam = f"arn:aws:iam::{ACCOUNT}:"
        issuer = iam + "oidc-provider/token.actions.githubusercontent.com"
        self.assertEqual(document["Version"], "2012-10-17")
        providers, policies, roles, create = document["Statement"]
        for statement in document["Statement"]:
            self.assertEqual(statement["Effect"], "Allow")
        self.assertEqual(providers["Action"], ["iam:GetOpenIDConnectProvider"])
        self.assertEqual(providers["Resource"], [iam + "oidc-provider/app.terraform.io", issuer])
        self.assertEqual(policies["Action"], ["iam:GetPolicy", "iam:GetPolicyVersion"])
        self.assertEqual(policies["Resource"], [
            iam + "policy/gptclaw-foundation-" + name for name in ("plan", "apply", "boundary")
        ])
        self.assertEqual(roles["Action"], ["iam:GetRole", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies"])
        self.assertEqual(roles["Resource"], [iam + "role/gptclaw-foundation-" + name for name in ("plan", "apply")])
        self.assertEqual(create["Action"], ["iam:CreateOpenIDConnectProvider", "iam:TagOpenIDConnectProvider"])
        self.assertEqual(create["Resource"], issuer)
        self.assertEqual(create["Condition"], {
            "StringEquals": {"aws:RequestTag/ManagedBy": "Terraform", "aws:RequestTag/Scope": "administration"},
            "ForAllValues:StringEquals": {"aws:TagKeys": ["ManagedBy", "Scope"]},
        })

    def test_bad_inputs_do_not_write_or_replace_private_files(self):
        for value in (b"", b"01234567890*", b"012345678901\n1", b"012345678901\r\n2", b"\xff"):
            with self.subTest(value=value):
                self.invoke(value)
                self.assertFalse(self.dest.exists())
        self.dest.write_bytes(b"untouched")
        self.invoke(ACCOUNT.encode())
        self.assertEqual(self.dest.read_bytes(), b"untouched")

    def test_rejects_checkout(self):
        (self.dest.parent / ".git").mkdir()
        self.invoke(ACCOUNT.encode())
        self.assertFalse(self.dest.exists())
