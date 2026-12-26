"""End-to-end offline tests for the SPEC-055 publisher using synthetic Git objects."""

import base64
import datetime as dt
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml


KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import launch
import publication
import publisher as pub
sys.path.pop(0)

ROOT = KIT.parents[2]
SOURCE = "a" * 40
PIN = "b" * 40
REPO = "owner/alpha"
PREFIX = "/repos/" + REPO
APPLICATION = {
    "product/main.tf": b'module "application" { source = "./service" }',
    "product/service/main.tf": b'resource "aws_ecs_service" "application" {}',
    "product/.terraform.lock.hcl": b"# Existing service lock",
    "app/code": b"excluded from release",
}


def key(raw):
    return hashlib.sha256(raw).hexdigest()[:40]


APPLICATION_BLOBS = {key(data) for data in APPLICATION.values()}


class GitFixture:
    """Git data service with independent branch, app permissions and receipt state."""

    def __init__(self):
        self.source = SOURCE
        self.tip = ""
        self.refs = []
        self.commits = {}
        self.trees = {}
        self.blobs = {}
        self.terminal = "applied"
        self.auth = []
        self.drop = self.stale = False
        self.repo = {"id": 12, "owner": {"id": 11}, "private": True, "visibility": "private",
                     "fork": False, "archived": False, "default_branch": "main", "full_name": REPO}
        self.install = {"id": 13, "app_id": 14, "permissions": dict(pub.PERMISSIONS),
                        "target_id": 11, "suspended_at": None, "repository_selection": "selected"}
        self.reg = {
            "version": 1, "environment": "production", "project": "alpha", "account_id": "123456789012",
            "region": "us-east-1", "organization": "example", "workspace": "alpha-production",
            "github_owner": "owner", "repository": "alpha", "owner_id": 11, "operator_id": 11,
            "repository_id": 12, "publisher_app_id": 14, "installation_id": 13, "subject":
            "repo:owner/alpha:ref:refs/heads/main", "hcp_app_id": 15, "hcp_bot_id": 16,
            "publisher_workflow": "owner/gptclaw/.github/workflows/enrolment-publish.yml@" + PIN,
        }
        self.reg["registration_sha256"] = publication.identity(self.reg)
        self.env = {
            "GITHUB_REPOSITORY": REPO, "GITHUB_ACTOR_ID": "11", "GITHUB_REPOSITORY_ID": "12",
            "GITHUB_REPOSITORY_OWNER_ID": "11", "GITHUB_ACTOR": "owner",
            "GITHUB_TRIGGERING_ACTOR": "owner", "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/release/production", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": SOURCE, "GITHUB_WORKFLOW_SHA": SOURCE,
            "GITHUB_WORKFLOW_REF": REPO + "/" + pub.CALLER + "@refs/heads/release/production",
            "KIT_REF": self.reg["publisher_workflow"], "KIT_SHA": PIN,
            "ENROLMENT_SHA256": self.reg["registration_sha256"],
            "PUBLISHER_ROLE_ARN": "arn:aws:iam::123456789012:role/publish-alpha-production",
            "PUBLISHER_SECRET_ARN": "arn:aws:secretsmanager:us-east-1:123456789012:secret:gptclaw/publisher/alpha-AbCdEf",
            "READBACK_ROLE_ARN": "arn:aws:iam::123456789012:role/read-alpha-production",
        }
        self.configure("provisional")

    def configure(self, op, revision=""):
        stage = pub.STAGES[op]
        self.reg.update(stage=stage, workspace_id="" if stage == "provisional" else "ws-example",
                        revision="refresh" if op == "refresh" else revision)
        self.env.update(PREVIOUS_TIP=self.tip, ENROLMENT_BINDING_SHA256=
                        launch.digest({k: v for k, v in self.reg.items() if k != "revision"}))
        root = KIT / "enrolment" / ("product" if stage == "active" else "inert")
        static = ["main.tf", ".terraform.lock.hcl"] if stage == "active" else ["main.tf"]
        source = {"enrolment/product/" + name: (root / name).read_bytes() for name in static}
        source[pub.RECORD] = json.dumps(self.reg).encode()
        source[pub.CALLER] = (KIT / "workflows/enrolment-deploy.yml").read_text().replace(
            pub.TEMPLATE, self.reg["publisher_workflow"]).encode()
        source.update(APPLICATION)
        self.tree(self.source, source)

    def tree(self, sha, files):
        parents = {str(parent) for name in files for parent in PurePosixPath(name).parents if parent.parts}
        entries = [{"type": "tree", "path": parent} for parent in sorted(parents)]
        for path, raw in files.items():
            obj = key(raw)
            self.blobs[obj] = {"encoding": "base64", "sha": obj,
                               "content": base64.b64encode(raw).decode()}
            entries.append({"path": path, "mode": "100644", "type": "blob",
                            "sha": obj, "size": len(raw)})
        self.trees[sha] = {"truncated": False, "sha": sha, "tree": entries}

    def get(self, path):
        if path == "":
            return self.repo
        if path == "/git/ref/heads/release/production":
            return {"ref": pub.SOURCE, "object": {"type": "commit", "sha": self.source}}
        if path == "/git/matching-refs/heads/terraform/production":
            return [{"ref": pub.RELEASE, "object": {"type": "commit", "sha": self.tip}}] if self.tip else []
        if path.startswith("/git/trees/"):
            return self.trees[path.split("/")[3].split("?")[0]]
        if path.startswith("/git/blobs/"):
            sha = path.split("/")[-1]
            if sha in APPLICATION_BLOBS:
                raise AssertionError("publisher fetched unrelated application code")
            return self.blobs[sha]
        if path.startswith("/git/commits/"):
            return self.commits[path.split("/")[-1]]
        if "/check-runs?" in path:
            return {"check_runs": [], "total_count": 0}
        if "/statuses?" in path:
            commit = self.commits[path.split("/")[2]]
            status = "planned_and_finished" if " refresh " in commit["message"] else self.terminal
            return [{"creator": {"type": "Bot", "id": 16}, "state": "success", "description": status,
                     "url": f"https://api.github.com/repos/{REPO}/statuses/{path.split('/')[2]}",
                     "target_url": "https://app.terraform.io/app/example/workspaces/alpha-production/runs/run-1"}]
        raise AssertionError(path)

    def request(self, token, method, path, data=None):
        if method == "GET" and path == "/app/installations?per_page=2":
            return [self.install]
        if method == "POST" and path == "/app/installations/13/access_tokens":
            self.auth.append(data)
            expiry = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=45)
            return {"token": "installation", "permissions": dict(pub.PERMISSIONS),
                    "expires_at": expiry.isoformat()}
        if token != "installation":
            raise AssertionError("wrong write principal")
        if method == "DELETE" and path == "/installation/token":
            self.auth.append("revoked")
            return
        if path == "/installation/repositories?per_page=2":
            return {"total_count": 1, "repositories": [self.repo]}
        if method == "GET":
            return self.get(path.removeprefix(PREFIX))
        if path == PREFIX + "/git/trees":
            sha = key(json.dumps(data).encode())
            self.tree(sha, {e["path"]: e["content"].encode() for e in data["tree"]})
            return {"sha": sha}
        if path == PREFIX + "/git/commits":
            sha = key(json.dumps(data).encode())
            self.trees[sha] = self.trees[data["tree"]]
            self.commits[sha] = {"sha": sha, "message": data["message"], "tree": {"sha": data["tree"]},
                                 "parents": [{"sha": parent} for parent in data["parents"]]}
            if self.stale:
                self.source = "c" * 40
            return self.commits[sha]
        if path in (PREFIX + "/git/refs", PREFIX + "/git/" + pub.RELEASE):
            self.refs.append((method, data))
            self.tip = data["sha"]
            if self.drop:
                raise TimeoutError()
            return {"ref": pub.RELEASE, "object": {"sha": self.tip}}
        raise AssertionError(path)

    def publish(self):
        reg, previous, op = pub.prepare(self.get, self.env)
        with patch.object(pub, "request", self.request), patch.object(pub, "app_identity", return_value="app"):
            return pub.publish(self.get, reg, self.env, previous, op)


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.git = GitFixture()
        self.output = self.enterContext(patch("sys.stdout", new_callable=io.StringIO))

    def test_all_phases_and_independent_readback_input(self):
        git = self.git
        for index, op in enumerate(["provisional", "registered", "deploy", "deploy", "refresh"]):
            git.source = f"{index + 1:040x}"
            git.env.update(GITHUB_SHA=git.source, GITHUB_WORKFLOW_SHA=git.source)
            git.configure(op)
            previous = git.tip
            with patch("subprocess.Popen", side_effect=AssertionError("unexpected command in publisher")):
                release = git.publish()
            self.assertEqual(release, git.tip)
            expected_revision = f"{4:040x}" if index >= 3 else ""
            self.assertEqual(publication.previous(git.reg, git.tip, git.get)[2], expected_revision)
            if op in {"deploy", "refresh"}:
                with patch.dict(git.env, RELEASE_SHA=release):
                    actual, current, actual_op = pub.prepare(git.get, git.env, readback=True)
                    self.assertEqual((current, actual_op, actual["revision"]), (release, op, expected_revision))
            self.assertEqual(git.commits[release]["parents"], [{"sha": previous}] if previous else [])
            self.assertEqual(git.auth[-2:], [{"repository_ids": [12], "permissions": {"contents": "write"}},
                                            "revoked"])
            self.assertEqual(git.refs[-1], ("PATCH", {"sha": release, "force": False}) if previous else
                             ("POST", {"sha": release, "ref": pub.RELEASE}))
            entries = {r["path"]: r for r in git.trees[release]["tree"]}
            expected = {"product", "product/main.tf", "product/deployment.auto.tfvars.json", "product/release.json"}
            if op in {"deploy", "refresh"}:
                expected.add("product/.terraform.lock.hcl")
            self.assertEqual(set(entries), expected)
            self.assertTrue(APPLICATION_BLOBS.isdisjoint(r.get("sha") for r in entries.values()))
        self.assertNotIn("installation", self.output.getvalue())
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            pub, "request", lambda token, method, path: git.get(path.removeprefix(PREFIX))
        ):
            pub.main("readback", dict(git.env, RUNNER_TEMP=tmp, GITHUB_OUTPUT=str(Path(tmp) / "out"),
                                       RELEASE_SHA=release, GH_TOKEN="reader"))
            self.assertEqual(launch.read(Path(tmp) / "registration.json"), dict(git.reg, revision=expected_revision))

    def test_marker_binds_both_tips_the_exact_source_and_sender(self):
        git = self.git
        first = git.publish()
        self.assertEqual(pub.marker_receipt(git.reg, git.get, git.source, first, initial=True)[1], "")
        git.source = "c" * 40
        git.env.update(GITHUB_SHA=git.source, GITHUB_WORKFLOW_SHA=git.source)
        git.configure("registered")
        generated = git.publish()
        self.assertEqual(pub.marker_receipt(git.reg, git.get, git.source, generated)[1], "run-1")
        for source, tip in [(SOURCE, generated), (git.source, first)]:
            with self.assertRaises(launch.Blocked):
                pub.marker_receipt(git.reg, git.get, source, tip)
        # Identical content in a new source commit cannot reuse an old apply.
        git.source = "d" * 40
        git.configure("registered")
        with self.assertRaisesRegex(launch.Blocked, "wrong publication source"):
            pub.marker_receipt(git.reg, git.get, git.source, generated)

    def test_reject_untrusted_caller_and_stale_registration(self):
        for name, wrong in {
            "GITHUB_ACTOR_ID": "99", "GITHUB_REPOSITORY_OWNER_ID": "99", "KIT_SHA": "9" * 40,
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "2", "GITHUB_TRIGGERING_ACTOR": "other",
            "GITHUB_WORKFLOW_REF": "other", "GITHUB_REF": "refs/heads/feature", "GITHUB_WORKFLOW_SHA": PIN,
            "ENROLMENT_SHA256": "0" * 64, "PUBLISHER_SECRET_ARN": "other",
            "PUBLISHER_ROLE_ARN": "other",
        }.items():
            with self.subTest(name=name), patch.dict(self.git.env, {name: wrong}), self.assertRaises(launch.Blocked):
                self.git.publish()
        for attr in [{"private": False}, {"fork": True}, {"id": 99}]:
            with patch.dict(self.git.repo, attr), self.assertRaises(launch.Blocked):
                self.git.publish()
        self.assertEqual(self.git.auth, [])

    def test_reject_extra_config_symlink_truncated_or_changed_caller(self):
        tree = self.git.trees[SOURCE]
        with patch.dict(tree, truncated=True), self.assertRaises(launch.Blocked):
            self.git.publish()
        entries = {r["path"]: r for r in tree["tree"]}
        inputs = [entries[p] for p in [pub.CALLER, pub.RECORD, "enrolment/product/main.tf"]]
        for entry in inputs:
            with patch.dict(entry, mode="120000"), self.assertRaises(launch.Blocked):
                self.git.publish()
        tree["tree"].append({"path": "enrolment/product/extra.tf"})
        with self.assertRaises(launch.Blocked):
            self.git.publish()
        tree["tree"].pop()
        for entry in inputs:
            other = entries[pub.CALLER] if entry is entries[pub.RECORD] else entries[pub.RECORD]
            with patch.dict(entry, sha=other["sha"], size=other["size"]):
                with self.assertRaises((launch.Blocked, ValueError)):
                    self.git.publish()
        self.assertEqual(self.git.auth, [])

    def test_never_fall_back_to_the_service_root(self):
        for operation, missing in [("provisional", "enrolment/product"),
                                   ("registered", "enrolment/product/main.tf"),
                                   ("deploy", "enrolment/product/.terraform.lock.hcl")]:
            self.git.configure(operation)
            tree = self.git.trees[SOURCE]
            tree["tree"] = [r for r in tree["tree"] if r["path"] != missing]
            with self.subTest(missing=missing), self.assertRaisesRegex(launch.Blocked, "enrolment product tree"):
                self.git.publish()
        self.assertEqual(self.git.auth, [])

    def test_ignore_default_and_generated_branches_and_stale_bindings(self):
        for ref in ["refs/heads/main", "refs/heads/terraform/production", "refs/tags/release/production"]:
            with patch.dict(self.git.env, GITHUB_REF=ref, GITHUB_WORKFLOW_REF=REPO + "/" + pub.CALLER + "@" + ref):
                with self.assertRaises(launch.Blocked):
                    self.git.publish()
        self.git.configure("deploy")
        with patch.dict(self.git.env, ENROLMENT_BINDING_SHA256="0" * 64):
            with self.assertRaisesRegex(launch.Blocked, "registration bindings changed"):
                self.git.publish()
        self.assertEqual(self.git.auth, [])

    def test_reject_wrong_app_before_mint_and_stale_source_before_write(self):
        for change in [{"permissions": {"administration": "write"}}, {"target_id": 99},
                       {"id": 99}, {"suspended_at": "suspended"}, {"repository_selection": "all"}]:
            with patch.dict(self.git.install, change), self.assertRaises(launch.Blocked):
                self.git.publish()
        self.assertEqual(self.git.auth, [])
        self.git.stale = True
        with self.assertRaisesRegex(launch.Blocked, "deployment source changed"):
            self.git.publish()
        self.assertEqual(self.git.refs, [])
        self.assertEqual(self.git.auth[-1], "revoked")

    def test_missing_response_never_replays_or_overwrites_unresolved_tip(self):
        self.git.drop = True
        with self.assertRaises(TimeoutError):
            self.git.publish()
        self.assertEqual(self.git.auth[-1], "revoked")
        with self.assertRaises(launch.Blocked):
            self.git.publish()
        self.git.drop = False
        self.git.configure("registered")
        self.git.publish()
        self.git.configure("deploy")
        self.git.terminal = "plan succeeded"
        with self.assertRaisesRegex(launch.Blocked, "unresolved"):
            self.git.publish()
        self.assertEqual(len(self.git.refs), 2)

    def test_pin_and_workflow_isolation(self):
        caller = yaml.load((KIT / "workflows/enrolment-deploy.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(caller["jobs"]["deploy"]["uses"], pub.TEMPLATE)
        self.assertEqual(caller["on"], {"push": {"branches": ["release/production"]}})
        self.assertEqual(caller["permissions"]["contents"], "read")
        raw = (ROOT / ".github/workflows/enrolment-publish.yml").read_text()
        workflow = yaml.load(raw, Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow["on"]), {"workflow_call"})
        self.assertEqual(workflow["concurrency"]["cancel-in-progress"], "false")
        self.assertIn("github.repository_id", workflow["concurrency"]["group"])
        self.assertNotIn("secrets.", raw)
        self.assertNotIn("HCP_TOKEN", raw)
        self.assertEqual(workflow["permissions"]["contents"], "read")
        self.assertEqual(set(workflow["jobs"]), {"publish", "readback"})
        for job in workflow["jobs"].values():
            self.assertEqual(job.get("permissions", workflow["permissions"])["contents"], "read")
            for step in job["steps"]:
                if "uses" in step:
                    self.assertRegex(step["uses"], "@[a-f0-9]{40}$")
            checkout = job["steps"][0]["with"]
            self.assertEqual(checkout["repository"], "${{ job.workflow_repository }}")
            self.assertEqual(checkout["ref"], "${{ job.workflow_sha }}")
            self.assertEqual(checkout["persist-credentials"], "false")
