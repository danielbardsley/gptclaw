"""Offline API contract for the single provisional HCP run."""

import datetime as dt
import io
import os
from pathlib import Path
import sys
import tarfile
import unittest
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import inert_run
import launch
import publication
import publisher
import release
sys.path.pop(0)


def ref(value):
    return {"data": {"id": value} if value else None}


def archive(files):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        for path, data in files.items():
            item = tarfile.TarInfo(path)
            item.size = len(data)
            tar.addfile(item, io.BytesIO(data))
    return raw.getvalue()


class Remote:
    token = "fixture"

    def __init__(self):
        self.sha = "e" * 40
        registration = {
            "version": 1, "environment": "production", "project": "alpha", "account_id": "123456789012",
            "region": "us-east-1", "organization": "example", "workspace": "alpha-production",
            "github_owner": "owner", "repository": "alpha", "owner_id": 11, "operator_id": 11,
            "repository_id": 12, "subject": "repo:owner/alpha:ref:refs/heads/main",
            "publisher_app_id": 14, "installation_id": 13, "hcp_app_id": 15, "hcp_bot_id": 16,
            "stage": "provisional", "revision": "", "workspace_id": "",
            "publisher_workflow": "owner/gptclaw/.github/workflows/enrolment-publish.yml@" + "d" * 40,
        }
        registration["registration_sha256"] = publication.identity(registration)
        self.files = publication.files(registration, "provisional", "b" * 40, "a" * 32)
        self.reg = dict(registration, stage="connected", workspace_id="ws-example")
        self.run = None
        self.duplicate = self.drop = False
        self.writes = []
        self.vcs = {"identifier": "owner/alpha", "branch": "terraform/production",
                    "github-app-installation-id": "ghain-example"}
        self.attrs = {"execution-mode": "remote", "working-directory": "product",
                      "terraform-version": "1.16.5", "auto-apply": True, "speculative-enabled": False,
                      "allow-destroy-plan": False, "file-triggers-enabled": True, "queue-all-runs": False,
                      "global-remote-state": False, "vcs-repo": self.vcs, "resource-count": 0,
                      "locked": False}
        self.links = {"current-run": ref(None), "project": ref("prj-example"),
                      "current-state-version": ref(None)}
        self.ingress = {
            "identifier": "owner/alpha", "branch": "terraform/production", "commit-sha": self.sha,
            "is-pull-request": False, "commit-message": " ".join([
                "enrolment", "provisional", "a" * 32, "b" * 40, self.reg["registration_sha256"],
                publisher.manifest_digest(self.files)]),
        }
        marker = {"registration": self.reg["registration_sha256"], "marker": "provisional"}
        self.change = {"actions": ["create"], "before": None, "after": {"input": marker}}
        self.versions = [{"id": "cv-one", "attributes": {"source": "github", "status": "uploaded",
                                                          "speculative": False}}]
        role = "arn:aws:iam::123456789012:role/deploy-alpha-production-"
        self.variables = [
            {"id": key, "attributes": {"category": "env", "key": key, "value": value,
                                        "version-id": "version1", "sensitive": False}}
            for key, value in [("TFC_AWS_PROVIDER_AUTH", "true"), ("TFC_AWS_PLAN_ROLE_ARN", role + "plan"),
                               ("TFC_AWS_APPLY_ROLE_ARN", role + "apply")]
        ]

    def lookup(self, ws, key):
        return [] if self.run is None else [self.run] * (2 if self.duplicate else 1)

    def api(self, path, payload=None):
        if payload is not None:
            self.writes.append(path)
        if path == "/organizations/example/workspaces/alpha-production":
            return {"data": {"id": "ws-example", "attributes": self.attrs, "relationships": self.links}}
        if path == "/projects/prj-example":
            return {"data": {"id": "prj-example", "attributes": {"name": "launch-alpha"},
                             "relationships": {"organization": ref("example")}}}
        if path.startswith("/workspaces/ws-example/"):
            if path.endswith("/vars"):
                return {"data": self.variables}
            if path.endswith("/configuration-versions"):
                return {"data": self.versions}
            if path.split("/")[-1].split("?")[0] in {"varsets", "remote-state-consumers", "run-triggers"}:
                return {"data": []}
        if path == "/configuration-versions/cv-one/ingress-attributes":
            return {"data": {"attributes": self.ingress}}
        if path == "/runs":
            self.run = payload["data"]
            assert self.run["attributes"]["auto-apply"] is False
            self.run["id"] = "run-one"
            self.run["attributes"].update({
                "source": "tfe-api", "is-destroy": False, "status": "planned",
                "actions": {"is-confirmable": True}, "created-at": dt.datetime.now(dt.UTC).isoformat(),
            })
            self.run["relationships"].update({"plan": ref("plan-one"), "input-state-version": ref(None)})
            self.links["current-run"] = ref("run-one")
            self.links["locked-by"] = {"data": {"type": "runs", "id": "run-one"}}
            self.attrs["locked"] = True
            return {"data": self.run}
        if path == "/runs/run-one":
            return {"data": self.run}
        if path == "/plans/plan-one":
            return {"data": {"id": "plan-one", "attributes": {
                "status": "finished", "has-changes": True, "resource-additions": 1,
                "resource-changes": 0, "resource-destructions": 0, "resource-imports": 0,
            }}}
        if path == "/plans/plan-one/json-output":
            return {"terraform_version": "1.16.5", "format_version": "1.2", "complete": True,
                    "errored": False, "applyable": True, "resource_changes": [{
                        "address": "terraform_data.enrolment", "mode": "managed",
                        "provider_name": "terraform.io/builtin/terraform", "change": self.change,
                    }]}
        if path == "/runs/run-one/actions/apply":
            self.run["attributes"]["status"] = "applied"
            self.attrs.update({"locked": False, "resource-count": 1})
            self.links["current-state-version"] = ref("sv-first")
            if self.drop:
                raise TimeoutError()
            return {}
        if path == "/state-versions/sv-first":
            return {"data": {"id": "sv-first", "attributes": {"status": "finalized"},
                             "relationships": {"run": ref("run-one")}}}
        raise AssertionError(path)


class InertTests(unittest.TestCase):
    def setUp(self):
        self.remote = Remote()
        self.target = "a" * 64
        deadline = (dt.datetime.now(dt.UTC) + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.enterContext(patch.dict(os.environ, ENROLMENT_EXPIRES_AT=deadline, GITHUB_REPOSITORY="owner/gptclaw",
                                     GITHUB_SHA="f" * 40, GITHUB_RUN_ATTEMPT="1"))
        self.enterContext(patch.object(release, "current_main"))
        self.enterContext(patch.object(release, "request", side_effect=self.download))

    def download(self, method, url, token):
        cid = self.remote.versions[-1]["id"]
        self.assertEqual((method, url), ("GET", f"{release.API}/configuration-versions/{cid}/download"))
        return archive(self.remote.files)

    def execute(self, operation):
        result = inert_run.execute(self.remote, self.remote.reg, self.remote.sha, "c" * 32,
                                   operation, installation_id="ghain-example",
                                   target_sha256=self.target,
                                   review=self.review if operation == "apply" else "")
        if operation == "plan":
            self.review = result["receipt_sha256"]
        return result

    def test_review_bound_to_exact_run_plan_and_configuration(self):
        self.execute("plan")
        for wrong in ("", "0" * 64):
            self.review = wrong
            with self.assertRaisesRegex(launch.Blocked, "reviewed inert run changed"):
                self.execute("apply")
        self.assertEqual(self.remote.writes, ["/runs"])

    def test_private_request_fingerprint_is_required_and_bound_to_confirmation(self):
        self.target = "a" * 63
        with self.assertRaisesRegex(launch.Blocked, "private request fingerprint"):
            self.execute("plan")
        self.target = "a" * 64
        self.execute("plan")
        self.target = "b" * 64
        with self.assertRaisesRegex(launch.Blocked, "approved request"):
            self.execute("apply")
        self.assertEqual(self.remote.writes, ["/runs"])

    def test_exact_plan_apply_and_observation(self):
        review = self.execute("plan")
        self.assertEqual(review["status"], "review-required")
        result = self.execute("apply")
        self.assertEqual(result["status"], "deployed-unverified")
        self.assertEqual(result["receipt_sha256"], review["receipt_sha256"])
        self.assertEqual(self.execute("observe"), result)
        with self.assertRaises(launch.Blocked):
            self.execute("apply")
        self.assertEqual(self.remote.writes, ["/runs", "/runs/run-one/actions/apply"])

    def test_no_fallback_without_verified_vcs_ingress_or_empty_workspace(self):
        r = self.remote
        for section, updates in [
            (r.vcs, {"branch": "main"}), (r.vcs, {"github-app-installation-id": "ghain-other"}),
            (r.vcs, {"branch": "release/production"}), (r.ingress, {"branch": "release/production"}),
            (r.attrs, {"global-remote-state": True}), (r.attrs, {"resource-count": 1}),
            (r.ingress, {"is-pull-request": True}), (r.ingress, {"commit-sha": "a" * 40}),
            (r.files, {"product/evil.tf": b"unapproved"}), (r.files, {"product/main.tf": b"changed"}),
            (r.variables[0]["attributes"], {"value": "false"}),
        ]:
            with self.subTest(case=list(updates)), patch.dict(section, updates), self.assertRaises(launch.Blocked):
                self.execute("plan")
        r.versions.clear()
        with self.assertRaises(launch.Blocked):
            self.execute("plan")
        self.assertFalse(r.writes)

    def test_mismatched_lock_changed_plan_and_duplicate_lookup(self):
        r = self.remote
        self.execute("plan")
        for section, updates in [
            (r.links["locked-by"]["data"], {"id": "run-other"}),
            (r.change, {"actions": ["delete", "create"]}),
            (r.change, {"after": {"input": {}}}),
            (r.run["attributes"], {"auto-apply": True}),
            (r.variables[0]["attributes"], {"version-id": "version2"}),
        ]:
            with self.subTest(case=list(updates)), patch.dict(section, updates), self.assertRaises(launch.Blocked):
                self.execute("apply")
        r.duplicate = True
        with self.assertRaises(launch.Blocked):
            self.execute("apply")
        self.assertEqual(r.writes, ["/runs"])

    def test_uncertain_confirmation_is_recovered_without_second_apply(self):
        self.execute("plan")
        self.remote.drop = True
        with self.assertRaises(TimeoutError):
            self.execute("apply")
        self.assertEqual(self.execute("observe")["status"], "deployed-unverified")
        self.assertEqual(self.remote.writes, ["/runs", "/runs/run-one/actions/apply"])

    def test_outside_window_refuses_queue_and_confirmation(self):
        with patch.dict(os.environ, ENROLMENT_EXPIRES_AT="2020-01-01T00:00:00Z"):
            with self.assertRaisesRegex(launch.Blocked, "window"):
                self.execute("plan")
        self.execute("plan")
        with patch.dict(os.environ, ENROLMENT_EXPIRES_AT="2020-01-01T00:00:00Z"):
            with self.assertRaisesRegex(launch.Blocked, "window"):
                self.execute("apply")
        self.assertEqual(self.remote.writes, ["/runs"])

    def test_registered_only_from_single_applied_vcs_update(self):
        self.execute("plan")
        self.execute("apply")
        r = self.remote
        r.links.update({"current-run": ref("run-two"), "current-state-version": ref("sv-second")})
        r.files = publication.files(r.reg, "registered", "a" * 40, "b" * 32)
        r.ingress["commit-message"] = " ".join([
            "enrolment", "registered", "b" * 32, "a" * 40, r.reg["registration_sha256"],
            publisher.manifest_digest(r.files)])
        r.versions.append(dict(r.versions[0], id="cv-two"))
        current = {
            "id": "run-two", "attributes": {"status": "applied", "source": "tfe-configuration-version",
                                             "auto-apply": True, "refresh": True, "is-destroy": False},
            "relationships": {"configuration-version": ref("cv-two"), "plan": ref("plan-two"),
                              "input-state-version": ref("sv-first"), "workspace": ref("ws-example")},
        }
        original = r.api
        runs = [r.run, current]
        after = {"registration": r.reg["registration_sha256"], "marker": "registered"}

        def service(path):
            if path == "/workspaces/ws-example/runs":
                return {"data": runs}
            if path == "/runs/run-two":
                return {"data": current}
            if path == "/state-versions/sv-second":
                return {"data": {"id": "sv-second", "attributes": {"status": "finalized"},
                                 "relationships": {"run": ref("run-two")}}}
            if path == "/plans/plan-two":
                plan = original("/plans/plan-one")
                plan["data"]["id"] = "plan-two"
                plan["data"]["attributes"].update({"resource-additions": 0, "resource-changes": 1})
                return plan
            if path == "/plans/plan-two/json-output":
                doc = original("/plans/plan-one/json-output")
                doc["resource_changes"][0]["change"] = {
                    "actions": ["update"], "before": r.change["after"], "after": {"input": after},
                }
                return doc
            return original(path.replace("/cv-two/", "/cv-one/"))

        def verify():
            return inert_run.verify_registered(r, r.reg, r.sha, installation_id="ghain-example")

        with patch.object(r, "api", side_effect=service):
            self.assertEqual(verify(), "run-two")
            for data, update in [(current["attributes"], {"auto-apply": False}),
                                 (current["attributes"], {"status": "planned"}),
                                 (current["attributes"], {"source": "tfe-api"}),
                                 (after, {"marker": "provisional"}),
                                 (r.ingress, {"commit-sha": "c" * 40})]:
                with patch.dict(data, update), self.assertRaises(launch.Blocked):
                    verify()
            runs.append(current)
            with self.assertRaises(launch.Blocked):
                verify()
