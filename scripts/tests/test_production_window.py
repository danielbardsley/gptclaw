"""Exercise local registration input transfer with no CLI, provider, or usable token."""

import copy
import getpass
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import access_window as window
import launch

sys.path.pop(0)

REPO = "example/gptclaw"
PREFIX = "repos/" + REPO
ENV = PREFIX + "/environments/foundation-registration"
FIXTURE = "synthetic-dispatch-value"
Remote = window.release.Remote


class RegistrationWindow(unittest.TestCase):
    def setUp(self):
        self.stored = set()
        self.owner = {"id": 8332832, "type": "User", "login": "example"}
        self.repository = {"id": 1358399482, "owner": self.owner, "full_name": REPO,
                           "visibility": "public", "fork": False, "archived": False, "default_branch": "main"}
        self.env = {"name": "foundation-registration", "deployment_branch_policy": {
            "custom_branch_policies": True, "protected_branches": False,
        }}
        self.branches = [{"type": "branch", "name": "main"}]
        self.repo_secrets = []
        self.initial_secrets = []
        self.variables = []
        self.edits = []
        self.failure = ""
        self.terminal = self.enterContext(patch.object(sys.stdin, "isatty", return_value=True))
        self.password = self.enterContext(patch.object(getpass, "getpass", return_value=FIXTURE))
        self.command = self.enterContext(patch.object(subprocess, "run", side_effect=self.fake_gh))
        self.remote = self.enterContext(patch.object(window.release, "Remote"))
        self.remote.return_value.api.side_effect = self.hcp

    @staticmethod
    def hcp(path):
        for root, name, count in (("bootstrap", "gptclaw-bootstrap", 14),
                                  ("foundation", "gptclaw-foundation-111122223333", 2)):
            if path == "/organizations/example/workspaces/" + name:
                return {"data": {"id": "ws-" + root, "attributes": {
                    "execution-mode": "remote", "terraform-version": "1.16.5",
                    "working-directory": root, "global-remote-state": False, "resource-count": count,
                    "allow-destroy-plan": False, "auto-apply": False, "locked": False,
                }, "relationships": {"current-run": {"data": {"id": "run-Private"}},
                                     "current-state-version": {"data": {"id": "sv-" + root}}}}}
            if path == "/workspaces/ws-" + root + "/relationships/remote-state-consumers":
                return {"data": []}
        raise AssertionError("unexpected provider call")

    def fake_gh(self, cmd, **kwargs):
        self.assertEqual(cmd[0], "gh")
        self.assertNotIn(FIXTURE, str(cmd))
        self.assertNotIn(FIXTURE, str(kwargs["env"]))
        self.assertNotIn("GH_DEBUG", kwargs["env"])
        self.assertNotIn("GH_TOKEN", kwargs["env"])
        self.assertFalse(kwargs.get("shell", False))
        self.assertTrue(kwargs["capture_output"])
        if cmd[1] == "api":
            self.assertEqual(kwargs["input"], b"")
            path = cmd[2].split("?")[0]
            if path in ("user", PREFIX, ENV):
                value = {"user": self.owner, PREFIX: self.repository, ENV: self.env}[path]
            else:
                kind, rows = {
                    ENV + "/deployment-branch-policies": ("branch_policies", self.branches),
                    ENV + "/secrets": ("secrets", [{"name": s} for s in self.stored]),
                    ENV + "/variables": ("variables", []),
                    PREFIX + "/actions/secrets": ("secrets", self.repo_secrets),
                    PREFIX + "/actions/variables": ("variables", self.variables),
                    PREFIX + "/environments/foundation-initial/secrets": ("secrets", self.initial_secrets),
                }[path]
                value = {kind: rows, "total_count": len(rows)}
            return subprocess.CompletedProcess(cmd, 0, json.dumps(value).encode())
        self.assertEqual(cmd[1], "secret")
        op, name = cmd[2:4]
        self.assertEqual(cmd[4:], ["--repo", REPO, "--env", window.ENVIRONMENT])
        self.assertIn(name, window.NAMES)
        self.edits.append((op, name))
        if op == "set":
            self.assertEqual(kwargs["input"], FIXTURE.encode())
            self.stored.add(name)
        else:
            self.assertEqual(op, "delete")
            if self.failure != name:
                self.stored.remove(name)
        if self.failure == "timeout" and op == "set":
            raise subprocess.TimeoutExpired(cmd, 1, stderr=FIXTURE)
        return subprocess.CompletedProcess(cmd, int(self.failure == name), b"", FIXTURE.encode())

    def test_open_check_and_close_transfer_only_stdin(self):
        with patch.dict(os.environ, GH_DEBUG="api", GH_TOKEN=FIXTURE, ENROLMENT_HCP_TOKEN=FIXTURE):
            window.open_window(REPO)
        self.password.assert_called_once()
        self.remote.return_value.api.assert_not_called()
        self.assertIsNone(self.remote.return_value.token)
        self.assertEqual(window.check(REPO), {window.TOKEN})
        self.stored.add(window.REQUEST)
        with self.assertRaises(launch.Blocked):
            window.open_window(REPO)
        self.password.assert_called_once()
        self.assertEqual(window.check(REPO), window.NAMES)
        window.close_window(REPO)
        window.close_window(REPO)
        self.assertEqual(self.edits, [("set", window.TOKEN), ("delete", window.TOKEN), ("delete", window.REQUEST)])
        self.assertFalse(window.check(REPO))

    def test_drift_and_leaked_credentials_stop_before_prompt(self):
        for obj, key, bad in (
            (self.owner, "id", 1), (self.repository, "id", 22),
            (self.repository, "fork", True), (self.repository, "default_branch", "next"),
            (self.env["deployment_branch_policy"], "custom_branch_policies", False),
            (self.branches[0], "type", "tag"), (self.branches[0], "name", "m*"),
        ):
            with self.subTest(key=key), patch.dict(obj, {key: bad}), self.assertRaises(launch.Blocked):
                window.open_window(REPO)
        for collection, row in (
            (self.repo_secrets, {"name": window.TOKEN}),
            (self.initial_secrets, {"name": "INITIAL_TARGET"}),
            (self.branches, {"type": "tag", "name": "main"}),
            *((self.variables, {"name": name, "value": "True"}) for name in window.OLD_SWITCHES),
        ):
            collection.append(row)
            with self.assertRaises(launch.Blocked):
                window.open_window(REPO)
            collection.clear()
        self.terminal.return_value = False
        with self.assertRaises(launch.Blocked):
            window.open_window(REPO)
        self.assertEqual(self.edits, [])
        self.password.assert_not_called()

    def test_interrupted_transfer_attempts_cleanup_without_cli_output(self):
        self.failure = "timeout"
        with self.assertRaises(launch.Blocked) as caught:
            window.open_window(REPO)
        self.assertNotIn(FIXTURE, str(caught.exception))
        self.assertFalse(self.stored)
        self.assertEqual(self.edits, [("set", window.TOKEN), ("delete", window.TOKEN)])

    def test_guided_window_retains_only_a_read_only_client_and_cleans_up(self):
        self.remote.side_effect = Remote
        with patch.object(window.release, "request", return_value=b"{}") as request:
            with window.window(REPO) as remote:
                self.assertEqual(self.stored, {window.TOKEN})
                self.assertEqual(remote.minimum_interval, 2.2)
                with self.assertRaises(launch.Blocked):
                    remote.api("/runs", {"data": {}})
                request.assert_not_called()
                self.assertEqual(remote.api("/organizations/example/workspaces/gptclaw-bootstrap"), {})
                self.stored.add(window.REQUEST)
            self.assertFalse(self.stored)
            self.assertIsNone(remote.token)
            with self.assertRaises(launch.Blocked):
                remote.api("/organizations/example/workspaces/gptclaw-bootstrap")
            request.assert_called_once()
        self.password.assert_called_once()

    def test_issuer_reads_both_current_states_before_transfer_without_an_aws_session(self):
        account = ("example", "111122223333")
        seen = []

        def read(path):
            self.assertFalse(self.stored)
            seen.append(path)
            for root in ("bootstrap", "foundation"):
                prefix = "/workspaces/ws-" + root
                if path in ("/state-versions/sv-" + root, prefix + "/current-state-version"):
                    state = {"id": "sv-" + root, "relationships": {"run": {"data": {"id": "run-first"}}},
                             "attributes": {"status": "finalized", "resources-processed": True,
                                            "terraform-version": "1.16.5"}}
                    if path.startswith("/state-versions/"):
                        state.update(historical)
                    return {"data": state}
                if path == prefix + "/varsets" or path.startswith(prefix + "/run-triggers?"):
                    return {"data": []}
                if path == prefix + "/vars":
                    role = "arn:aws:iam::111122223333:role/gptclaw-foundation-"
                    if root == "bootstrap" and not category:
                        return {"data": []}
                    values = ({"TFE_TOKEN": None} if root == "bootstrap" else
                              dict(zip(window.continuation.AWS_ENV, ("true", role + "plan", role + "apply"), strict=True)))
                    return {"data": [{"id": "var-" + key, "attributes": {
                        "key": key, "value": value, "version-id": "1", "sensitive": value is None,
                        "category": category if root == "bootstrap" else "env",
                    }} for key, value in values.items()]}
            return self.hcp(path)

        client = self.remote.return_value
        client.read_only = True
        client.api.side_effect = read
        with patch("builtins.print"):
            for category, historical, reason in (
                ("terraform", {}, "Environment variables"),
                ("", {}, "TFE_TOKEN"),
                ("env", {"attributes": {"status": "finalized", "intermediate": True}}, "intermediate"),
                ("env", {"attributes": {"status": "pending"}}, "finalized"),
                ("env", {"relationships": {"run": {"data": {"id": "run-Other"}}}}, "producing run"),
            ):
                with self.subTest(reason=reason), self.assertRaisesRegex(launch.Blocked, reason):
                    with window.window(REPO, initial_account=account):
                        self.fail("invalid initial setup was accepted")
                self.assertFalse(self.edits)
                self.assertIsNone(client.token)
            category, historical = "env", {}
            seen.clear()
            with window.window(REPO, initial_account=account):
                self.assertIn("/workspaces/ws-bootstrap/current-state-version", seen)
                self.assertIn("/workspaces/ws-foundation/current-state-version", seen)
                self.assertEqual(self.stored, {window.TOKEN})
            self.assertFalse(self.stored)
        self.assertEqual(self.edits, [("set", window.TOKEN), ("delete", window.TOKEN)])

    def test_guided_window_interruption_and_cleanup_failure(self):
        for error in (KeyboardInterrupt, TimeoutError, SystemExit):
            with self.subTest(error=error), self.assertRaises(error):
                with window.window(REPO):
                    self.stored.add(window.REQUEST)
                    raise error
            self.assertFalse(self.stored)
        self.failure = window.REQUEST
        with self.assertRaisesRegex(launch.Blocked, "cleanup incomplete"):
            with window.window(REPO):
                self.stored.add(window.REQUEST)
        self.assertEqual(self.stored, {window.REQUEST})

    def test_close_only_removes_named_inputs_despite_drift_and_reports_residue(self):
        self.stored.update(window.NAMES | {"UNRELATED"})
        self.branches.clear()
        self.failure = window.TOKEN
        with self.assertRaises(launch.Blocked) as caught:
            window.close_window(REPO)
        self.assertNotIn(FIXTURE, str(caught.exception))
        self.assertEqual(self.stored, {"UNRELATED", window.TOKEN})
        self.failure = ""
        window.close_window(REPO)
        self.assertEqual(self.stored, {"UNRELATED"})
        with self.assertRaises(launch.Blocked):
            window.close_window("example/other")

    def test_capture_only_metadata_and_exclusive_private_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "account.json"
            target.write_text('{"organization":"example","account_id":"111122223333"}')
            window.open_window(REPO, target)
            self.password.assert_called_once()
            self.remote.assert_called_once_with(FIXTURE, minimum_interval=2.2, read_only=True)
            path = target.with_name("anchors.json")
            self.assertEqual(json.loads(path.read_text()), {
                name: {"workspace_id": "ws-" + name, "state_version_id": "sv-" + name}
                for name in ("bootstrap", "foundation")
            })
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            window.close_window(REPO)
            with self.assertRaises(launch.Blocked):
                window.open_window(REPO, target)
            self.assertFalse(self.stored)
            path.unlink()
            (Path(folder) / ".git").mkdir()
            with self.assertRaises(launch.Blocked):
                window.open_window(REPO, target)
            self.assertFalse(path.exists())

    def test_capture_rejects_identity_or_state_drift(self):
        remote = Mock()
        with self.assertRaises(launch.Blocked):
            window.capture(remote, "example/other", "111122223333")
        remote.api.assert_not_called()
        first = self.hcp("/organizations/example/workspaces/gptclaw-bootstrap")
        second = copy.deepcopy(first)
        second["data"]["relationships"]["current-state-version"]["data"]["id"] = "sv-Changed"
        remote.api.side_effect = [first, second, {"data": []}]
        with self.assertRaises(launch.Blocked):
            window.capture(remote, "example", "111122223333")


if __name__ == "__main__":
    unittest.main()
