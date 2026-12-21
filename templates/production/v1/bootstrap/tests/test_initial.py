"""Offline HCP Free rehearsal. No credentials, provider requests or plan downloads."""

import contextlib
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import administration as admin
import initial_access
import launch
import release
import sole_operator

sys.path.pop(0)


class Initial(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(KIT))
        self.pointer = Path(self.enterContext(tempfile.TemporaryDirectory())) / "request.json"
        self.enterContext(patch.object(admin, "POINTER", self.pointer))
        self.enterContext(patch("builtins.print"))
        self.request = "first-setup-01"
        self.repo = "example/gptclaw"
        self.now = dt.datetime.now(dt.UTC)
        self.common = {
            "account_id": "111122223333", "region": "us-east-1", "organization": "example",
            "expires_at": (self.now + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.trust = dict(
            self.common, workspace_id="ws-Admin",
            administrator_arn="arn:aws:sts::111122223333:assumed-role/Administrator/test",
        )
        self.account = dict(
            self.common, workspace_id="ws-Foundation", budget_usd=100, alert_email="owner@example.com",
        )
        self.enterContext(patch.dict(os.environ, {
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REPOSITORY": self.repo,
            "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_ACTOR_ID": "8332832", "GITHUB_REPOSITORY_OWNER_ID": "8332832",
            "RELEASE_OPERATOR_ID": "8332832", "PROJECT_OWNER_ID": "8332832",
            "GITHUB_REPOSITORY_ID": "1358399482", "RELEASE_REPOSITORY_ID": "1358399482",
            "GITHUB_WORKFLOW_REF": self.repo + "/.github/workflows/foundation-bootstrap.yml@refs/heads/main",
            "GITHUB_WORKFLOW_SHA": "f" * 40, "GITHUB_SHA": "f" * 40,
        }, clear=True))
        self.environment = {"name": "foundation-initial", "deployment_branch_policy": {
            "protected_branches": False, "custom_branch_policies": True,
        }}
        self.rules = {"total_count": 1, "branch_policies": [{"name": "main", "type": "branch"}]}
        self.github = {
            "": {
                "id": 1358399482, "full_name": self.repo, "owner": {"id": 8332832, "type": "User"},
                "fork": False, "archived": False, "default_branch": "main", "visibility": "public",
            },
            "environments/foundation-initial": self.environment,
            "environments/foundation-initial/deployment-branch-policies": self.rules,
        }
        self.enterContext(patch.object(sole_operator, "github_json", side_effect=lambda repo, path: self.github[path]))
        self.enterContext(patch.object(release, "current_main"))

    def test_static_environment_and_mutually_exclusive_jobs(self):
        flow = yaml.load((KIT.parents[2] / ".github/workflows/foundation-bootstrap.yml").read_text(), Loader=yaml.BaseLoader)
        job = flow["jobs"]["initial"]
        self.assertEqual(job["environment"], "foundation-initial")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "read"})
        for condition in [
            "vars.INITIAL_FOUNDATION == 'true'", "vars.BOOTSTRAP_ENABLED != 'true'",
            "vars.PUBLIC_FOUNDATION != 'true'", "refs/heads/main", "8332832", "1358399482",
        ]:
            self.assertIn(condition, job["if"])
        self.assertIn("vars.INITIAL_FOUNDATION != 'true'", flow["jobs"]["bootstrap"]["if"])
        for step in job["steps"][:-1]:
            self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")
            self.assertNotIn("secrets.", str(step))
        step = job["steps"][-1]
        self.assertIn("administration.py --initial", step["run"])
        self.assertEqual(
            {k: v for k, v in step["env"].items() if "secrets." in v},
            {k: "${{ secrets." + k + " }}" for k in ("INITIAL_HCP_TOKEN", "INITIAL_TARGET")},
        )

    def test_closed_inputs_and_expiry(self):
        for target, phase in ((self.trust, "initial-trust"), (self.account, "initial-account")):
            for changes in (
                {"projects": {}}, {"workspace": "gptclaw-dev-host"}, {"workspace_id": "run-Wrong"},
                {"expires_at": (self.now + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")},
                {"expires_at": (self.now - dt.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")},
            ):
                with self.assertRaises(launch.Blocked):
                    initial_access.prepare(dict(target, **changes), phase, self.request)
        for arn in (
            "arn:aws:iam::111122223333:root", "arn:aws:sts::999988887777:assumed-role/Administrator/test",
            "arn:aws:sts::111122223333:assumed-role/gptclaw-dev-host/test",
            "arn:aws:sts::111122223333:assumed-role/gptclaw-foundation-apply/test",
        ):
            with self.assertRaises(launch.Blocked):
                initial_access.prepare(dict(self.trust, administrator_arn=arn), "initial-trust", self.request)
        for changes in ({"budget_usd": True}, {"budget_usd": 0}, {"alert_email": "invalid"}):
            with self.assertRaises(launch.Blocked):
                initial_access.prepare(dict(self.account, **changes), "initial-account", self.request)

    def test_session_policy_only_scopes_the_selected_iam_resources(self):
        target = dict(self.trust, administrator_arn="arn:aws:iam::111122223333:user/operators/example")
        encoded = initial_access.session_policy(target)
        self.assertLessEqual(len(encoded), 2048)
        self.assertNotIn("*", encoded)
        self.assertNotIn("administrator_arn", encoded)
        statements = json.loads(encoded)["Statement"]
        self.assertEqual(len(statements), 6)
        self.assertEqual(statements[0]["Action"], ["iam:GetOpenIDConnectProvider"])
        self.assertEqual(statements[0]["Resource"], "arn:aws:iam::111122223333:oidc-provider/app.terraform.io")
        for stmt in statements:
            for action in stmt["Action"]:
                self.assertRegex(action, "^iam:(Get|List|Create|Tag|Attach)")
        for stmt, phase in zip(statements[-2:], ("plan", "apply"), strict=True):
            self.assertTrue(stmt["Resource"].endswith(":role/gptclaw-foundation-" + phase))
            conditions = stmt["Condition"]["ArnEquals"]
            self.assertTrue(conditions["iam:PolicyARN"].endswith(":policy/gptclaw-foundation-" + phase))
            self.assertTrue(conditions["iam:PermissionsBoundary"].endswith(":policy/gptclaw-foundation-boundary"))
        for user in ("operators/gptclaw-dev-host", "ops/deploy-alpha", "admin*", "operator/../"):
            with self.assertRaises(launch.Blocked):
                initial_access.session_policy(dict(target, administrator_arn="arn:aws:iam::111122223333:user/" + user))

    def test_refuse_unprotected_environment_or_changed_request_before_hcp(self):
        pointer = initial_access.prepare(self.trust, "initial-trust", self.request)
        self.assertEqual(set(pointer), {"request_id", "phase", "target_sha256"})
        self.pointer.write_text(json.dumps(pointer))
        remote = Mock()

        def attempt(target):
            with patch.dict(os.environ, INITIAL_TARGET=json.dumps(target)), self.assertRaises(launch.Blocked):
                admin.execute(remote, "plan", self.request, "", initial=True)

        attempt(dict(self.trust, organization="elsewhere"))
        for policy in ({"name": "*"}, {"name": "main", "type": "tag"}):
            with patch.dict(self.rules, branch_policies=[policy]):
                attempt(self.trust)
        with patch.dict(self.rules, total_count=2):
            attempt(self.trust)
        with patch.dict(self.environment["deployment_branch_policy"], custom_branch_policies=False):
            attempt(self.trust)
        with patch.dict(os.environ, GITHUB_ACTOR_ID="9"):
            attempt(self.trust)
        self.assertFalse(remote.mock_calls)

    def test_two_create_only_runs(self):
        for phase, target, name, root, additions, filenames in [
            ("initial-trust", self.trust, "gptclaw-bootstrap", "bootstrap", 14,
             {"trust.tf", "versions.tf", "workspace.tf"}),
            ("initial-account", self.account, "gptclaw-foundation-111122223333", "foundation", 2,
             {"account.tf"}),
        ]:
            with self.subTest(phase=phase):
                self.rehearse(phase, target, name, root, additions, filenames)

    def rehearse(self, phase, target, name, root, additions, filenames):
        self.pointer.write_text(json.dumps(initial_access.prepare(target, phase, self.request)))
        remote = Mock()
        remote.lookup.return_value = []
        remote.submit.return_value = "run-Test"
        ws = {
            "id": target["workspace_id"],
            "attributes": {
                "working-directory": root, "execution-mode": "remote", "auto-apply": False,
                "terraform-version": "1.16.5", "global-remote-state": False,
                "allow-destroy-plan": False, "resource-count": 0,
            },
            "relationships": {"current-run": {"data": None}, "current-state-version": {"data": None}},
        }
        run = {
            "id": "run-Test", "attributes": {
                "status": "planned", "source": "tfe-api", "auto-apply": False, "refresh": True,
                "created-at": self.now.isoformat(), "actions": {"is-confirmable": True}, "is-destroy": False,
            },
            "relationships": {key: {"data": {"id": value}} for key, value in {
                "workspace": ws["id"], "plan": "plan-Test", "configuration-version": "cv-Test",
            }.items()},
        }
        attrs = {
            "status": "finished", "resource-additions": additions, "resource-changes": 0,
            "resource-destructions": 0, "resource-imports": 0,
        }
        applies = []
        consumers = []

        def api(path, payload=None):
            if path == "/organizations/example/workspaces/" + name:
                return {"data": ws}
            if path == "/workspaces/" + ws["id"] + "/relationships/remote-state-consumers":
                return {"data": consumers}
            if path == "/runs/run-Test":
                run["attributes"]["message"] = remote.submit.call_args.args[1]
                return {"data": run}
            if path == "/plans/plan-Test":
                return {"data": {"id": "plan-Test", "attributes": attrs}}
            if path == "/runs/run-Test/actions/apply":
                applies.append(payload)
                run["attributes"]["status"] = "applied"
                ws["attributes"]["resource-count"] = additions
                raise TimeoutError
            raise AssertionError(path)

        def dispatch(operation, rid="run-Test"):
            os.environ["INITIAL_TARGET"] = json.dumps(target)
            return admin.execute(remote, operation, self.request, rid, initial=True)

        remote.api.side_effect = api
        with patch.dict(ws["attributes"], {"global-remote-state": True}), self.assertRaises(launch.Blocked):
            dispatch("plan", "")
        consumers.append({"id": "ws-Neighbor"})
        with self.assertRaises(launch.Blocked):
            dispatch("plan", "")
        consumers.clear()
        with patch.dict(ws["attributes"], {"resource-count": 1}), self.assertRaises(launch.Blocked):
            dispatch("plan", "")
        self.assertEqual(dispatch("plan", "")["status"], "review-required")
        workspace, message, blob = remote.submit.call_args.args
        self.assertEqual(workspace, ws["id"])
        self.assertNotIn(target["account_id"], message)
        config = initial_access.configuration(target, phase)[2]
        _, files = release.archive(root, config, initial=True)
        self.assertEqual(set(files), {
            f"{root}/{name}" for name in filenames | {".terraform.lock.hcl", "deployment.auto.tfvars.json"}
        })
        self.assertNotIn("expires_at", str(config))
        remote.lookup.return_value = [run]
        ws["relationships"]["current-run"]["data"] = {"id": "run-Test"}
        ws["attributes"]["locked"] = True
        ws["relationships"]["locked-by"] = {"data": {"id": "run-Test", "type": "runs"}}
        with patch.object(release, "request", return_value=blob):
            for owner in (None, {"id": "user-Test", "type": "users"}, {"id": "run-Other", "type": "runs"}):
                with patch.dict(ws["relationships"]["locked-by"], data=owner), self.assertRaises(launch.Blocked):
                    dispatch("apply")
            for key in ("resource-additions", "resource-imports", "resource-destructions", "resource-changes"):
                with patch.dict(attrs, {key: 1}), self.assertRaises(launch.Blocked):
                    dispatch("apply")
            with patch.dict(ws["attributes"], {"resource-count": 1}), self.assertRaises(launch.Blocked):
                dispatch("apply")
            with patch.dict(ws["relationships"]["current-state-version"], data={"id": "sv-Test"}), self.assertRaises(launch.Blocked):
                dispatch("apply")
            with patch.dict(self.rules, total_count=2), self.assertRaises(launch.Blocked):
                dispatch("apply")
            self.assertFalse(applies)
            with self.assertRaises(TimeoutError):
                dispatch("apply")
            self.assertEqual(dispatch("observe")["status"], "deployed-unverified")
            with self.assertRaises(launch.Blocked):
                dispatch("apply")
        self.assertEqual(len(applies), 1)
        remote.submit.assert_called_once()
