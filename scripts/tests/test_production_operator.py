"""Offline checks for owner-operated private repositories."""

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import launch
import release
import sole_operator

sys.path.pop(0)


class OperatorTests(unittest.TestCase):
    def setUp(self):
        self.repo = "owner/alpha"
        self.record = launch.read(KIT / "examples/release.json")
        self.record.pop("gates")
        self.record["evidence"].pop("attestation")
        self.record["evidence"]["build"] = "1123"
        self.config = launch.read(KIT / "examples/config.json")
        self.enterContext(patch.dict(os.environ, {
            "RELEASE_PROFILE": "single-operator",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main", "GITHUB_REF_PROTECTED": "false",
            "GITHUB_WORKFLOW_REF": self.repo + "/.github/workflows/launch.yml@refs/heads/main",
            "GITHUB_RUN_ATTEMPT": "1", "GITHUB_REPOSITORY": self.repo,
            "GITHUB_SHA": "d" * 40, "GITHUB_WORKFLOW_SHA": "d" * 40,
            "GITHUB_REPOSITORY_ID": "10", "RELEASE_REPOSITORY_ID": "10",
            "GITHUB_REPOSITORY_OWNER_ID": "2", "GITHUB_ACTOR_ID": "2",
            "PROJECT_OWNER_ID": "2", "RELEASE_OPERATOR_ID": "2",
        }, clear=True))

    def test_profiles_are_explicit_and_disjoint(self):
        self.enterContext(contextlib.chdir(KIT))
        plan = launch.read(KIT / "examples/launch.json")
        release.verify_product(
            plan, self.record, self.config, launch.digest(self.config["registration"]),
            launch.timestamp(self.record["history"]["at"]), single_operator=True,
        )
        with self.assertRaises(launch.Blocked):
            launch.check(self.record)
        with self.assertRaises(launch.Blocked):
            launch.check(launch.read(KIT / "examples/release.json"), single_operator=True)
        for bad in ["", "0", "1123/attempts", "1123?run=42"]:
            self.record["evidence"]["build"] = bad
            with self.assertRaises(launch.Blocked):
                launch.check(self.record, single_operator=True)

    def test_owner_checks_precede_provider_use(self):
        remote = Mock()
        info = {
            "id": 10, "full_name": self.repo, "owner": {"type": "User", "id": 2},
            "default_branch": "main", "archived": False, "fork": False, "visibility": "private",
        }
        with patch.object(sole_operator, "github_json", return_value=info) as api:
            sole_operator.verify_dispatch(self.repo)
            for changes in [
                {"visibility": "public"}, {"owner": {"type": "Organization", "id": 2}},
                {"fork": True}, {"id": 9}, {"archived": True}, {"full_name": "other/alpha"},
                {"default_branch": "dev"}, {"owner": {"type": "User", "id": 1}},
            ]:
                with patch.dict(info, changes), self.assertRaises(launch.Blocked):
                    release.execute(remote, "observe", "production", "request-1", "")
            api.reset_mock()
            for key, value in {
                "GITHUB_ACTOR_ID": "1", "GITHUB_REPOSITORY_ID": "19",
                "GITHUB_RUN_ATTEMPT": "2", "GITHUB_REF": "refs/heads/dev",
                "GITHUB_WORKFLOW_SHA": "1" * 40, "GITHUB_EVENT_NAME": "push",
                "RELEASE_OPERATOR_ID": "3", "GITHUB_WORKFLOW_REF": "foreign",
            }.items():
                with patch.dict(os.environ, {key: value}), self.assertRaises(launch.Blocked):
                    release.execute(remote, "plan", "staging", "request-1", "")
            api.assert_not_called()
        self.assertFalse(remote.mock_calls)

    def test_match_build_source_and_digest(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source, image, tree = self.record["source"], self.record["digest"], "f" * 40
        manifest = {
            "repository": self.repo, "repository_id": "10", "owner_id": "2",
            "operator_id": "2", "source": source, "source_tree": tree, "digest": image,
            "registry": self.config["registration"]["registry_url"], "build_run": "1123",
        }
        (directory / "candidate.json").write_text(json.dumps(manifest))
        run = {
            "id": 1123, "actor": {"id": 2}, "repository": {"id": 10, "full_name": self.repo},
            "event": "workflow_dispatch", "path": ".github/workflows/build.yml",
            "head_branch": "main", "run_attempt": 1, "conclusion": "success", "head_sha": source,
        }
        blob = {"path": "pilot", "type": "tree", "sha": tree}
        step = {"name": "Record release " + image, "conclusion": "success"}
        data = {
            "actions/runs/1123": run,
            "git/trees/" + source: {"tree": [blob], "truncated": False},
            "actions/runs/1123/jobs": {"total_count": 2, "jobs": [
                {"name": "verify", "conclusion": "success"},
                {"name": "build", "conclusion": "success", "steps": [step]},
            ]},
        }

        def verify():
            sole_operator.verify_build(directory, self.record, self.config, self.repo, "pilot")

        with patch.object(sole_operator, "github_json", side_effect=lambda _, key: data[key]), patch(
            "subprocess.check_output", return_value=tree
        ):
            verify()
            for obj, changes in [
                (run, {"actor": {"id": 3}}), (run, {"conclusion": "failure"}),
                (run, {"run_attempt": 2}), (run, {"head_sha": "c" * 40}),
                (blob, {"sha": "a" * 40}), (step, {"conclusion": "skipped"}),
                (step, {"name": "Record release sha256:" + "a" * 64}),
            ]:
                with patch.dict(obj, changes), self.assertRaises(launch.Blocked):
                    verify()

    def test_public_gptclaw_is_management_only(self):
        raw = (KIT.parents[2] / ".github/workflows/foundation.yml").read_text()
        flow = yaml.load(raw, Loader=yaml.BaseLoader)
        self.assertEqual(set(flow["on"]), {"workflow_dispatch"})
        self.assertEqual(set(flow["on"]["workflow_dispatch"]["inputs"]), {"operation", "request_id", "run_id"})
        self.assertEqual(flow["permissions"], {"contents": "read"})
        job = flow["jobs"]["foundation"]
        for clause in ("vars.PUBLIC_FOUNDATION == 'true'", "1358399482", "8332832", "refs/heads/main"):
            self.assertIn(clause, job["if"])
        self.assertNotRegex(raw, "vars.FOUNDATION_(ACCOUNT|REGION|HCP)|terraform apply|id-token:")
        step = job["steps"][-1]
        self.assertEqual(step["working-directory"], "templates/production/v1")
        self.assertIn('"$OPERATION" foundation "$REQUEST_ID"', step["run"])
        self.assertEqual(step["env"]["RELEASE_PROFILE"], "gptclaw-foundation")
        self.assertIn("secrets.FOUNDATION_RECORDS", step["env"]["FOUNDATION_RECORDS"])
        self.assertIn("vars.FOUNDATION_TARGET_SHA", step["env"]["FOUNDATION_TARGET_SHA"])
        self.assertIn("inputs.operation == 'apply' && 'APPLY' || 'PLAN'", step["env"]["HCP_TOKEN"])
        with patch.object(sole_operator, "github_json") as api, self.assertRaises(launch.Blocked):
            sole_operator.verify_dispatch(self.repo, public_foundation=True)
        api.assert_not_called()

    def test_workflow_privileges_and_selection(self):
        for name in ("build", "launch"):
            raw = (KIT / f"workflows/operator-{name}.yml").read_text()
            workflow = yaml.load(raw, Loader=yaml.BaseLoader)
            self.assertEqual(set(workflow["on"]), {"workflow_dispatch"})
            self.assertNotRegex(raw, r"attest|ref_protected|terraform apply|secrets[.]HCP_TOKEN")
            for job in workflow["jobs"].values():
                self.assertNotIn("environment", job)
                for clause in ("github.event.repository.private", "vars.RELEASE_OPERATOR_ID",
                               "vars.RELEASE_REPOSITORY_ID", "refs/heads/main"):
                    self.assertIn(clause, job["if"])
                for step in job["steps"]:
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"@[a-f0-9]{40}$")
                    if "run" in step:
                        subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
            if name == "build":
                self.assertNotIn("secrets", raw)
                self.assertIn("HEAD:pilot", raw)
                self.assertIn("Record release ", raw)
                self.assertEqual(workflow["jobs"]["build"]["permissions"]["id-token"], "write")
                continue
            env = workflow["jobs"]["release"]["steps"][-1]["env"]
            self.assertEqual(env["RELEASE_PROFILE"], "single-operator")
            self.assertEqual(workflow["permissions"], {"contents": "read", "actions": "read"})
            self.assertEqual(raw.count("secrets["), 1)
            self.assertIn("'{0}_{1}_HCP_TOKEN'", env["HCP_TOKEN"])
            self.assertIn("inputs.operation == 'apply' && 'APPLY' || 'PLAN'", env["HCP_TOKEN"])
            for key in ("HCP_TOKEN", "HCP_WORKSPACE", "HCP_WORKSPACE_ID", "HCP_ORG", "REGISTRATION_SHA"):
                for target in ("FOUNDATION", "STAGING", "PRODUCTION"):
                    self.assertIn("'" + target + "'", env[key])


if __name__ == "__main__":
    unittest.main()
