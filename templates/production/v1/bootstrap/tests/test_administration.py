"""Offline administrative workflow tests using a fake remote and synthetic targets."""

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
import launch
import release
import sole_operator

sys.path.pop(0)


class Bootstrap(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(KIT))
        self.request = "bootstrap-0001"
        self.repo = "example/gptclaw"
        management = launch.read(Path("bootstrap/tests/management.json"))
        management.update(
            repository="gptclaw", repository_id=1358399482, github_owner_id=8332832,
            operator_id=8332832, public_foundation=True, reviewers=[],
        )
        self.target = {"workspace": "admin", "workspace_id": "ws-Admin", "management": management}
        self.pointer = Path(self.enterContext(tempfile.TemporaryDirectory())) / "request.json"
        self.pointer.write_text(json.dumps(admin.prepare(self.target, "trust", self.request)))
        self.enterContext(patch.object(admin, "POINTER", self.pointer))
        self.enterContext(patch.dict(os.environ, {
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REPOSITORY": self.repo,
            "GITHUB_REF": "refs/heads/main", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_ACTOR_ID": "8332832", "GITHUB_REPOSITORY_OWNER_ID": "8332832",
            "RELEASE_OPERATOR_ID": "8332832", "PROJECT_OWNER_ID": "8332832",
            "GITHUB_REPOSITORY_ID": "1358399482", "RELEASE_REPOSITORY_ID": "1358399482",
            "GITHUB_WORKFLOW_REF": self.repo + "/.github/workflows/foundation-bootstrap.yml@refs/heads/main",
            "GITHUB_WORKFLOW_SHA": "f" * 40, "GITHUB_SHA": "f" * 40,
        }, clear=True))
        self.enterContext(patch.object(sole_operator, "github_json", return_value={
            "id": 1358399482, "full_name": self.repo, "owner": {"id": 8332832, "type": "User"},
            "fork": False, "archived": False, "default_branch": "main", "visibility": "public",
        }))
        self.enterContext(patch.object(release, "current_main"))
        self.enterContext(patch("builtins.print"))
        self.remote = Mock()
        self.remote.lookup.return_value = []

    def call(self, operation, rid=""):
        os.environ["BOOTSTRAP_TARGET"] = json.dumps(self.target)
        return admin.execute(self.remote, operation, self.request, rid)

    def test_manual_workflow_only_with_dedicated_credentials(self):
        raw = (KIT.parents[2] / ".github/workflows/foundation-bootstrap.yml").read_text()
        flow = yaml.load(raw, Loader=yaml.BaseLoader)
        self.assertEqual(flow["permissions"], {"contents": "read"})
        self.assertEqual(set(flow["on"]), {"workflow_dispatch"})
        self.assertEqual(set(flow["on"]["workflow_dispatch"]["inputs"]), {"operation", "request_id", "run_id"})
        job = flow["jobs"]["bootstrap"]
        for marker in ["vars.BOOTSTRAP_ENABLED", "8332832", "1358399482", "refs/heads/main"]:
            self.assertIn(marker, job["if"])
        for step in job["steps"][:-1]:
            self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")
        env = job["steps"][-1]["env"]
        self.assertIn("secrets.BOOTSTRAP_TARGET", env["BOOTSTRAP_TARGET"])
        self.assertIn("BOOTSTRAP_{0}_HCP_TOKEN", env["HCP_TOKEN"])
        self.assertIn("inputs.operation == 'apply' && 'APPLY' || 'PLAN'", env["HCP_TOKEN"])
        self.assertNotRegex(raw, "TF_API_TOKEN|FOUNDATION_.*TOKEN|id-token:|terraform apply|pull_request")

    def test_binding_rejects_dev_or_wrong_scope(self):
        self.assertEqual(set(launch.read(self.pointer)), {"request_id", "phase", "target_sha256"})
        for name in ("gptclaw-dev-host", "gptclaw-foundation-111122223333", "gptclaw-tailscale-federation"):
            with patch.dict(self.target, workspace=name), self.assertRaises(launch.Blocked):
                admin.prepare(self.target, "trust", self.request)
        for change in [
            {"operator_id": 1}, {"public_foundation": False}, {"repository": "other"},
            {"region": "us-west-1"}, {"account_id": "999988887777"}, {"extra": "unexpected"},
        ]:
            with patch.dict(self.target["management"], change), self.assertRaises(launch.Blocked):
                self.call("plan")
        with patch.dict(os.environ, GITHUB_ACTOR_ID="9"), self.assertRaises(launch.Blocked):
            self.call("plan")
        with patch.dict(os.environ, GITHUB_WORKFLOW_REF="other"), self.assertRaises(launch.Blocked):
            self.call("plan")
        self.assertFalse(self.remote.mock_calls)

    def test_archive_is_limited_to_bootstrap_and_sibling_policy(self):
        payload, files = release.archive("bootstrap", {"management": self.target["management"]})
        self.assertEqual(set(files), {
            "bootstrap/management.tf", "bootstrap/gates.tf", "bootstrap/workspace.tf",
            "bootstrap/versions.tf", "bootstrap/.terraform.lock.hcl",
            "foundation/launch.rego", "bootstrap/deployment.auto.tfvars.json",
        })
        self.assertEqual(files["foundation/launch.rego"], Path("foundation/launch.rego").read_bytes())
        self.assertGreater(len(payload), 0)

    def test_change_limits(self):
        run = {"relationships": {"plan": {"data": {"id": "plan-1"}}}}
        attrs = {"status": "finished", "resource-destructions": 0, "resource-imports": 0}
        self.remote.api.return_value = {"data": {"id": "plan-1", "attributes": attrs}}
        for phase, additions, changes in [
            ("trust", 22, 0), ("tokens", 2, 0), ("records", 1, 0), ("records", 0, 1),
        ]:
            attrs.update({"resource-additions": additions, "resource-changes": changes})
            admin.verify_plan(self.remote, run, phase)
            for field in ("resource-additions", "resource-changes", "resource-destructions", "resource-imports"):
                with patch.dict(attrs, {field: 10}), self.assertRaises(launch.Blocked):
                    admin.verify_plan(self.remote, run, phase)

    def test_plan_confirm_exact_run_and_reconcile_lost_response(self):
        remote = self.remote
        remote.submit.return_value = "run-1"
        ws = {
            "id": "ws-Admin",
            "attributes": {
                "execution-mode": "remote", "terraform-version": "1.16.5",
                "working-directory": "bootstrap", "auto-apply": False,
            },
            "relationships": {"current-run": {"data": None}},
        }
        run = {
            "id": "run-1", "attributes": {
                "status": "planned", "source": "tfe-api", "auto-apply": False,
                "actions": {"is-confirmable": True}, "is-destroy": False,
                "refresh": True, "created-at": dt.datetime.now(dt.UTC).isoformat(),
            },
            "relationships": {key: {"data": {"id": value}} for key, value in {
                "workspace": "ws-Admin", "plan": "plan-1", "configuration-version": "cv-1",
            }.items()},
        }
        plan = {"id": "plan-1", "attributes": {
            "status": "finished", "resource-additions": 22, "resource-changes": 0,
            "resource-destructions": 0, "resource-imports": 0,
        }}
        applies = []

        def api(path, payload=None):
            if path == "/organizations/example/workspaces/admin":
                return {"data": ws}
            if path == "/runs/run-1":
                run["attributes"]["message"] = remote.submit.call_args.args[1]
                return {"data": run}
            if path == "/plans/plan-1":
                return {"data": plan}
            if path == "/runs/run-1/actions/apply":
                applies.append(payload)
                run["attributes"]["status"] = "applied"
                raise TimeoutError("lost receipt")
            raise AssertionError(path)

        remote.api.side_effect = api
        with patch.dict(ws["attributes"], {"auto-apply": True}), self.assertRaises(launch.Blocked):
            self.call("plan")
        self.assertEqual(self.call("plan")["status"], "review-required")
        remote.lookup.return_value = [run]
        ws["relationships"]["current-run"]["data"] = {"id": "run-1"}
        with self.assertRaises(launch.Blocked):
            self.call("plan")
        with self.assertRaises(launch.Blocked):
            self.call("apply", "run-2")
        with patch.object(release, "request", return_value=remote.submit.call_args.args[2]):
            with patch.dict(plan["attributes"], {"resource-destructions": 1}), self.assertRaises(launch.Blocked):
                self.call("apply", "run-1")
            self.assertFalse(applies)
            with self.assertRaises(TimeoutError):
                self.call("apply", "run-1")
            self.assertEqual(self.call("observe")["status"], "deployed-unverified")
            with self.assertRaises(launch.Blocked):
                self.call("apply", "run-1")
        remote.submit.assert_called_once()
        self.assertEqual(len(applies), 1)


if __name__ == "__main__":
    unittest.main()
