"""Private account continuation contracts exercised entirely on synthetic data."""

import contextlib
import copy
import datetime as dt
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import administration
import continuation
import launch
import release

sys.path.pop(0)


def link(value):
    return {"data": {"id": value}}


class Remote:
    """A workspace with pre-existing managed state and one earlier confirmed run."""

    token = None

    def __init__(self, root="foundation", *, change=False):
        self.events = []
        self.lost = None
        self.review = ""
        self.runs = []
        self.varsets = []
        self.triggers = []
        self.consumers = []
        self.now = dt.datetime.now(dt.UTC)
        account = "111122223333"
        bootstrap = root == "bootstrap"
        self.expected = dict.fromkeys(continuation.BOOTSTRAP if bootstrap else
                                      [continuation.ADMISSION, continuation.BUDGET], "no-op")
        self.context = {
            "organization": "example", "workspace_id": "ws-Account", "root": root,
            "workspace": "gptclaw-bootstrap" if bootstrap else "gptclaw-foundation-" + account,
            "repository": "example/gptclaw", "request_id": "fixture-0001", "sha": "a" * 40,
            "phase": "registry" if change else "baseline", "target_sha256": "c" * 64,
            "expires_at": (self.now + dt.timedelta(minutes=80)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "state_version_id": "sv-Original", "prior_run_id": "run-Original",
            "resource_count": len(self.expected),
        }
        iam = f"arn:aws:iam::{account}:role/gptclaw-foundation-"
        values = ({"TF_VAR_bootstrap_session": None, "TFE_TOKEN": None} if bootstrap else
                  dict(zip(continuation.AWS_ENV, ("true", iam + "plan", iam + "apply"), strict=True)))
        self.variables = [{"id": f"var-{i}", "attributes": {
            "key": k, "category": "env", "sensitive": v is None, "value": v, "version-id": "1",
        }} for i, (k, v) in enumerate(values.items())]
        self.workspace = {
            "id": "ws-Account", "attributes": {
                "execution-mode": "remote", "terraform-version": "1.16.5", "working-directory": root,
                "global-remote-state": False, "allow-destroy-plan": False, "auto-apply": False,
                "resource-count": len(self.expected), "locked": False,
            },
            "relationships": {"current-run": link("run-Original"), "current-state-version": link("sv-Original")},
        }
        self.prior = {
            "id": "run-Original", "attributes": {
                "status": "applied", "source": "tfe-api", "refresh": True,
                "auto-apply": False, "is-destroy": False, "message": "bootstrap-fixture",
            }, "relationships": {"workspace": link("ws-Account")},
        }
        self.state = {"id": "sv-Original", "attributes": {
            "status": "finalized", "intermediate": False,
            "resources-processed": True, "terraform-version": "1.16.5",
        }, "relationships": {"run": link("run-Original")}}
        self.run = {
            "id": "run-New", "attributes": {
                "status": "planned" if change else "planned_and_finished",
                "actions": {"is-confirmable": change}, "source": "tfe-api", "refresh": True,
                "is-destroy": False, "auto-apply": False, "created-at": self.now.isoformat(),
            },
            "relationships": {"workspace": link("ws-Account"), "plan": link("plan-New"),
                              "input-state-version": link("sv-Original"),
                              "configuration-version": link("cv-New")},
        }
        projects = ["alpha"] if change else []
        config = ({"initial": {"organization": "example"}, "projects": {}} if bootstrap else {
            "account": {"account_id": account, "budget_usd": 50, "alert_email": "alert@example.invalid"},
            "projects": projects,
        })
        if change:
            self.expected[continuation.ADMISSION] = "update"
            self.expected['aws_ecr_repository.build["alpha"]'] = "create"
        self.plan = {"id": "plan-New", "attributes": {
            "status": "finished", "resource-additions": int(change), "resource-changes": int(change),
            "resource-imports": 0, "resource-destructions": 0, "has-changes": change,
        }}
        self.budget = {
            "name": "launch-account", "budget_type": "COST", "limit_amount": "50.0",
            "limit_unit": "USD", "time_unit": "MONTHLY", "notification": [{
                "notification_type": "ACTUAL", "threshold": 80, "threshold_type": "PERCENTAGE",
                "comparison_operator": "GREATER_THAN", "subscriber_email_addresses": ["alert@example.invalid"],
            }],
        }
        self.doc = {
            "format_version": "1.2", "terraform_version": "1.16.5", "applyable": change,
            "complete": True, "errored": False, "resource_changes": [
                {"mode": "managed", "address": address, "change": {
                    "actions": [action], "after": self.budget if address == continuation.BUDGET else {"input": projects},
                }} for address, action in self.expected.items()
            ] + [{"mode": "data", "address": "data.aws_caller_identity.plan", "change": {"actions": ["read"]}}],
        }
        if change:
            self.repository = {
                "name": "build/alpha", "tags": {"Project": "alpha"}, "image_tag_mutability": "IMMUTABLE",
                "image_scanning_configuration": [{"scan_on_push": True}], "force_delete": False,
                "encryption_configuration": [{"encryption_type": "AES256"}],
            }
            self.doc["resource_changes"][-2]["change"]["after"] = self.repository
        self.payload, self.files = release.archive(root, config, initial=True)

    def submit(self, workspace, message, payload):
        self.events.append("submit")
        assert workspace == self.workspace["id"] and payload == self.payload
        self.workspace["relationships"]["current-run"] = link("run-New")
        self.run["attributes"]["message"] = message
        self.runs.append(self.run)
        if self.run["attributes"]["status"] == "planned":
            self.workspace["attributes"]["locked"] = True
            self.workspace["relationships"]["locked-by"] = {"data": {"id": "run-New", "type": "runs"}}
        if self.lost == "submit":
            raise TimeoutError
        return self.run["id"]

    def lookup(self, workspace, key):
        assert workspace == "ws-Account" and key == "continue-fixture-0001"
        return self.runs

    def api(self, path, payload=None):
        self.events.append(path)
        if path == "/runs/run-New/actions/apply":
            assert payload and self.run["attributes"]["status"] == "planned"
            self.workspace["attributes"].update({"locked": False, "resource-count": len(self.expected)})
            self.workspace["relationships"]["current-state-version"] = link("sv-New")
            self.state.update(id="sv-New", relationships={"run": link("run-New")})
            self.run["attributes"].update(status="applied", actions={"is-confirmable": False})
            if self.lost == "apply":
                raise TimeoutError
            return {}
        assert payload is None
        if path == "/plans/plan-New/json-output":
            return copy.deepcopy(self.doc)
        if path.startswith("/workspaces/ws-Account/run-triggers?"):
            return {"data": self.triggers}
        return {"data": copy.deepcopy({
            "/organizations/example/workspaces/" + self.context["workspace"]: self.workspace,
            "/workspaces/ws-Account/relationships/remote-state-consumers": self.consumers,
            "/workspaces/ws-Account/varsets": self.varsets,
            "/workspaces/ws-Account/vars": self.variables,
            "/state-versions/" + self.state["id"]: self.state,
            "/workspaces/ws-Account/current-state-version": self.state,
            "/runs/run-Original": self.prior, "/runs/run-New": self.run, "/plans/plan-New": self.plan,
        }[path])}


class Continuation(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(KIT))
        self.enterContext(patch.dict(os.environ, {
            "GITHUB_REPOSITORY": "example/gptclaw", "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ATTEMPT": "1",
        }, clear=True))
        self.head = self.enterContext(patch.object(release, "current_main"))

    def operate(self, remote, operation="plan", rid="", *, blob=None):
        output = io.StringIO()
        with patch.object(release, "request", return_value=remote.payload if blob is None else blob), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            try:
                result = continuation.execute(
                    remote, operation, remote.context, remote.payload, remote.files, remote.expected, rid,
                    review=remote.review if operation == "apply" else "",
                )
                if result["status"] == "review-required":
                    remote.review = result["receipt_sha256"]
                return result
            finally:
                self.assertEqual(output.getvalue(), "")

    def test_github_issuer_admits_only_one_expected_creation(self):
        remote = Remote("bootstrap")
        remote.context.update(phase="github-issuer", sensitive_inputs=[])
        path = "bootstrap/deployment.auto.tfvars.json"
        config = dict(json.loads(remote.files[path]), manage_github_issuer=True)
        remote.files[path] = json.dumps(config).encode()
        issuer = continuation.GITHUB_ISSUER
        remote.expected[issuer] = "create"
        continuation._validate(remote.context, remote.files, remote.expected)
        for phase, extra in [("publisher", {}), ("bootstrap-check", {}), ("github-issuer", {"extra": "create"}),
                             ("github-issuer", {"aws_iam_policy.boundary": "update"})]:
            with self.assertRaises(launch.Blocked):
                continuation._validate(dict(remote.context, phase=phase), remote.files, {**remote.expected, **extra})
        remote.plan["attributes"].update({"has-changes": True, "resource-additions": 1})
        remote.doc["applyable"] = True
        after = {"url": "https://token.actions.githubusercontent.com", "client_id_list": ["sts.amazonaws.com"]}
        change = {"actions": ["create"], "after": after}
        remote.doc["resource_changes"].append({"mode": "managed", "address": issuer, "change": change})
        self.assertTrue(continuation._plan(remote, "plan-New", remote.expected, config))
        for invalid in [dict(url="https://other.invalid"), dict(client_id_list=["sts.amazonaws.com", "extra"]),
                        dict(url="token.actions.githubusercontent.com"), dict(client_id_list=[])]:
            change["after"] = dict(after, **invalid)
            with self.assertRaises(launch.Blocked):
                continuation._plan(remote, "plan-New", remote.expected, config)

        # AWS may omit https:// on readback. Only accept it for the matching retained ARN.
        host = "token.actions.githubusercontent.com"
        config["initial"]["account_id"] = "111122223333"
        remote.plan["attributes"].update({"has-changes": False, "resource-additions": 0})
        remote.doc["applyable"] = False
        remote.expected[issuer] = "no-op"
        change.update(actions=["no-op"], after=dict(after, url=host, arn="arn:aws:iam::111122223333:oidc-provider/" + host))
        self.assertFalse(continuation._plan(remote, "plan-New", remote.expected, config))
        change["after"]["arn"] = "arn:aws:iam::444455556666:oidc-provider/" + host
        with self.assertRaises(launch.Blocked):
            continuation._plan(remote, "plan-New", remote.expected, config)

    def test_existing_account_refresh_without_apply(self):
        for root, count in (("bootstrap", 14), ("foundation", 2)):
            with self.subTest(root=root):
                remote = Remote(root)
                self.assertEqual(len(remote.expected), count)
                receipt = self.operate(remote)
                self.assertEqual(receipt["status"], "no-change")
                self.assertEqual(self.operate(remote, "observe"), receipt)
                self.assertNotIn("example", json.dumps(receipt))
                self.assertNotIn("example", remote.run["attributes"]["message"])
                with self.assertRaises(launch.Blocked):
                    self.operate(remote, "apply", "run-New")
                self.assertNotIn("/runs/run-New/actions/apply", remote.events)

    def test_workspace_current_state_is_bound_even_without_intermediate(self):
        for root in ("bootstrap", "foundation"):
            remote = Remote(root)
            del remote.state["attributes"]["intermediate"]
            remote.state["attributes"]["hosted-state-download-url"] = "https://example.invalid/private"
            self.assertEqual(self.operate(remote)["status"], "no-change")
            self.assertIn("/workspaces/ws-Account/current-state-version", remote.events)
            self.assertFalse(any("download" in event or "private" in event for event in remote.events))

        remote = Remote(change=True)
        del remote.state["attributes"]["intermediate"]
        self.assertEqual(self.operate(remote)["status"], "review-required")
        self.assertEqual(self.operate(remote, "apply", "run-New")["status"], "deployed-unverified")
        self.assertEqual(remote.events.count("/runs/run-New/actions/apply"), 1)

    def test_missing_snapshot_flag_never_authorizes_changed_or_incomplete_state(self):
        for key, value, reason in (
            ("intermediate", True, "intermediate"), ("intermediate", None, "intermediate"),
            ("intermediate", 0, "intermediate"), ("status", "pending", "finalized"),
            ("status", None, "finalized"), ("resources-processed", None, "processing"),
            ("terraform-version", None, "Terraform 1.16.5"), ("resources", [{"type": "private"}], "metadata"),
            ("resources", [None], "metadata"),
        ):
            with self.subTest(key=key, value=value):
                remote = Remote("bootstrap")
                attrs = remote.state["attributes"]
                del attrs["intermediate"]
                if value is None and key != "intermediate":
                    del attrs[key]
                else:
                    attrs[key] = value
                with self.assertRaisesRegex(launch.Blocked, reason) as exc:
                    self.operate(remote)
                self.assertNotIn("private", str(exc.exception))
                self.assertNotIn("submit", remote.events)

        for field, value in (("id", "sv-Changed"), ("relationships", {"run": link("run-Changed")}),
                             ("relationships", {"run": {"data": None}})):
            remote = Remote()
            del remote.state["attributes"]["intermediate"]
            remote.state[field] = value
            with self.assertRaisesRegex(launch.Blocked, "state"):
                self.operate(remote)
            self.assertNotIn("submit", remote.events)

    def test_terraform_or_visible_bootstrap_inputs_stop_before_submission(self):
        for index in (0, 1):
            for key, value, reason in (("category", "terraform", "Environment variables"),
                                       ("sensitive", False, "sensitive")):
                remote = Remote("bootstrap")
                remote.variables[index]["attributes"].update({key: value, "value": "private-value"})
                with self.assertRaisesRegex(launch.Blocked, reason) as exc:
                    self.operate(remote)
                self.assertNotIn("private-value", str(exc.exception))
                self.assertFalse(remote.runs)

    def test_state_metadata_counts_markers_but_excludes_data_sources(self):
        for extra in (0, 1):
            remote = Remote("foundation")
            remote.workspace["attributes"]["resource-count"] = 1
            remote.state["attributes"]["resources"] = [
                {"type": "data.aws_caller_identity", "count": 1},
                {"type": "terraform_data", "count": 1},
                {"type": "aws_budgets_budget", "count": 1 + extra},
            ]
            if extra:
                with self.assertRaises(launch.Blocked):
                    self.operate(remote)
                self.assertFalse(remote.runs)
            else:
                self.assertEqual(self.operate(remote)["status"], "no-change")

    def test_plan_exact_confirmation_and_lost_receipt(self):
        for lost in (None, "submit", "apply"):
            with self.subTest(lost=lost):
                remote = Remote(change=True)
                remote.lost = lost
                if lost == "submit":
                    with self.assertRaises(TimeoutError):
                        self.operate(remote)
                    plan = self.operate(remote, "observe")
                else:
                    plan = self.operate(remote)
                self.assertEqual(plan["status"], "review-required")
                self.assertEqual(plan, self.operate(remote, "observe"))
                rid = continuation.resolve_run_id(remote, remote.context)
                self.assertEqual(rid, plan["run"])
                with self.assertRaises(launch.Blocked):
                    self.operate(remote)
                if lost == "apply":
                    with self.assertRaises(TimeoutError):
                        self.operate(remote, "apply", rid)
                    receipt = self.operate(remote, "observe")
                else:
                    receipt = self.operate(remote, "apply", rid)
                self.assertEqual(receipt["status"], "deployed-unverified")
                self.assertEqual(receipt["receipt_sha256"], plan["receipt_sha256"])
                self.assertEqual(receipt["state_version_id"], "sv-New")
                with self.assertRaises(launch.Blocked):
                    self.operate(remote, "apply", rid)
                self.assertEqual(remote.events.count("submit"), 1)
                self.assertEqual(remote.events.count("/runs/run-New/actions/apply"), 1)

    def test_observe_bootstrap_after_provider_cleanup(self):
        remote = Remote("bootstrap")
        receipt = self.operate(remote)
        remote.variables.clear()
        self.assertEqual(self.operate(remote, "observe"), receipt)
        remote.runs.clear()
        with self.assertRaisesRegex(launch.Blocked, "missing account workspace variables"):
            self.operate(remote)
        self.assertEqual(remote.events.count("submit"), 1)

    def test_lost_apply_after_bootstrap_provider_cleanup(self):
        remote = Remote("bootstrap")
        asset = 'module.project["alpha"].tfe_project.product[0]'
        remote.expected[asset] = "create"
        remote.doc["resource_changes"].append({
            "mode": "managed", "address": asset, "change": {"actions": ["create"], "after": {}},
        })
        remote.doc["applyable"] = True
        remote.plan["attributes"].update({"has-changes": True, "resource-additions": 1})
        remote.run["attributes"].update(status="planned", actions={"is-confirmable": True})
        plan = self.operate(remote)
        remote.lost = "apply"
        with self.assertRaises(TimeoutError):
            self.operate(remote, "apply", "run-New")
        remote.variables.clear()
        observed = self.operate(remote, "observe")
        self.assertEqual(observed["status"], "deployed-unverified")
        self.assertEqual(observed["receipt_sha256"], plan["receipt_sha256"])
        self.assertEqual(remote.events.count("/runs/run-New/actions/apply"), 1)

    def test_pending_state_metadata_retries_reads_only(self):
        remote = Remote(change=True)
        self.operate(remote)
        request = remote.api

        def lag(path, payload=None):
            result = request(path, payload)
            if path.endswith("/current-state-version") and result["data"]["id"] == "sv-New":
                result["data"]["attributes"]["resources-processed"] = False
            return result

        with patch.object(remote, "api", lag), patch.object(continuation.time, "sleep"), \
                self.assertRaisesRegex(launch.Blocked, "observe this request"):
            self.operate(remote, "apply", "run-New")
        applied = remote.events.index("/runs/run-New/actions/apply")
        self.assertEqual(remote.events[applied:].count("/workspaces/ws-Account/current-state-version"), 4)
        self.assertEqual(self.operate(remote, "observe")["status"], "deployed-unverified")
        self.assertEqual(remote.events.count("/runs/run-New/actions/apply"), 1)

    def test_window_expiry_during_upload_blocks_submission(self):
        remote = release.Remote(None, expires_at="2099-01-01T00:00:00Z")
        calls = []

        def transfer(method, url, *args):
            calls.append(method)
            if method == "POST":
                return b'{"data":{"id":"cv-Example","attributes":{"upload-url":"https://example.invalid/"}}}'
            if method == "GET":
                remote.expires_at = dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)
                return b'{"data":{"attributes":{"status":"uploaded"}}}'

        with patch.object(release, "request", transfer), self.assertRaisesRegex(launch.Blocked, "window closed"):
            remote.submit("ws-Account", "fixture-0001", b"example")
        self.assertEqual(calls, ["POST", "PUT", "GET"])

    def test_preflight_is_read_only_on_bad_state_or_access(self):
        remote = Remote()
        for target, key, value in (
            (remote.context, "expires_at", "2001-01-01T00:00:00Z"),
            (remote.context, "root", "product"),
            (remote.context, "resource_count", 1),
            (remote.context, "sha", "b" * 40),
            (remote.context, "state_version_id", "sv-Other"),
            (remote.state["relationships"], "run", link("run-Other")),
            (remote.prior["attributes"], "status", "planned_and_finished"),
            (remote.workspace["attributes"], "global-remote-state", True),
            (remote.workspace["attributes"], "project-remote-state", True),
            (remote.workspace["attributes"], "auto-apply-run-trigger", True),
            (remote.workspace["attributes"], "allow-destroy-plan", True),
            (remote.workspace["attributes"], "vcs-repo", {"branch": "main"}),
            (remote.variables[0]["attributes"], "value", "false"),
            (remote.variables[0]["attributes"], "sensitive", True),
            (remote.expected, continuation.BUDGET, "update"),
        ):
            with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(launch.Blocked):
                self.operate(remote)
        for obj in (remote.consumers, remote.triggers, remote.varsets):
            obj.append({"id": "unexpected"})
            with self.assertRaises(launch.Blocked):
                self.operate(remote)
            obj.clear()
        self.assertNotIn("submit", remote.events)

    def test_bad_plan_or_inputs_never_confirm(self):
        remote = Remote(change=True)
        self.operate(remote)
        row = remote.doc["resource_changes"][0]
        for target, key, value in (
            (remote.context, "target_sha256", "b" * 64),
            (remote.context, "phase", "other"),
            (remote.workspace["relationships"], "locked-by", link("user-Owner")),
            (remote.workspace["relationships"], "current-run", link("run-Other")),
            (remote.variables[0]["attributes"], "version-id", "2"),
            (remote.plan["attributes"], "status", "skipped"),
            (remote.plan["attributes"], "resource-additions", 0),
            (remote.plan["attributes"], "resource-imports", 1),
            (remote.run["attributes"], "refresh", False),
            (remote.run["attributes"], "plan-only", True),
            (remote.run["attributes"], "allow-empty-apply", True),
            (remote.run["attributes"], "allow-config-generation", True),
            (remote.run["attributes"], "save-plan", True),
            (remote.run["relationships"], "input-state-version", link("sv-Other")),
            (remote.run["attributes"], "message", "wrong"),
            (remote.run["attributes"], "created-at", "2001-01-01T00:00:00Z"),
            (remote.doc, "resource_drift", [{}]),
            (remote.doc, "resource_changes", remote.doc["resource_changes"] + [row]),
            (remote.doc, "complete", False),
            (remote.doc, "action_invocations", [{}]),
            (row, "address", "terraform_data.foreign"),
            (row, "previous_address", "terraform_data.moved"),
            (row["change"], "actions", ["delete", "create"]),
            (row["change"], "importing", {"id": "unknown"}),
            (remote.budget, "limit_amount", "51"),
            (remote.budget["notification"][0], "subscriber_email_addresses", ["wrong@example.invalid"]),
            (remote.repository, "image_tag_mutability", "MUTABLE"),
            (remote.repository, "name", "build/neighbour"),
            (remote.repository, "force_delete", True),
            (remote.repository, "image_scanning_configuration", [{"scan_on_push": False}]),
        ):
            with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(launch.Blocked):
                self.operate(remote, "apply", "run-New")
        with self.assertRaises(launch.Blocked):
            self.operate(remote, "apply", "run-New", blob=Remote("bootstrap").payload)
        with self.assertRaises(launch.Blocked):
            self.operate(remote, "apply", "run-Other")
        remote.runs.append(remote.run)
        with self.assertRaises(launch.Blocked):
            self.operate(remote, "observe")
        self.assertNotIn("/runs/run-New/actions/apply", remote.events)

    def test_policy_expansion_only_for_approved_ecr_arns_and_unchanged_budget(self):
        config = {
            "initial": {"account_id": "111122223333", "region": "us-east-1"},
            "projects": {"alpha": {"stage": "ecr"}, "beta": {"stage": "restricted"}},
        }
        for address in continuation.POLICIES:
            budget = {"Effect": "Allow", "Action": ["budgets:ViewBudget", "budgets:ListTagsForResource"],
                      "Resource": "arn:aws:budgets::111122223333:budget/launch-account"}
            registry = {"Effect": "Allow", "Action": ["ecr:DescribeRepositories", "ecr:ListTagsForResource"],
                        "Resource": ["arn:aws:ecr:us-east-1:111122223333:repository/build/alpha"]}
            if address != 'aws_iam_policy.phase["plan"]':
                budget["Action"] += ["budgets:ModifyBudget", "budgets:TagResource"]
                registry["Action"] += ["ecr:CreateRepository", "ecr:TagResource",
                                       "ecr:PutImageScanningConfiguration", "ecr:PutImageTagMutability"]

            def inspect():
                document = {"Version": "2012-10-17", "Statement": [registry, budget]}
                continuation._check_policy(address, {"policy": json.dumps(document)}, config)

            inspect()
            for stmt, field, value in (
                (registry, "Action", [*registry["Action"], "ecr:PutImage"]),
                (registry, "Resource", registry["Resource"][0].replace("alpha", "beta")),
                (budget, "Resource", "*"),
                (budget, "Effect", "Deny"),
            ):
                with self.subTest(address=address, field=field), patch.dict(stmt, {field: value}), \
                        self.assertRaises(launch.Blocked):
                    inspect()

    def test_nested_account_modules_and_scoped_sensitive_inputs(self):
        remote = Remote("bootstrap")
        remote.context.update(phase="publisher", sensitive_inputs=["TF_VAR_github_tokens", "TF_VAR_publisher_keys"])
        remote.files["bootstrap/deployment.auto.tfvars.json"] = json.dumps({
            "initial": {"organization": "example"}, "projects": {"alpha": {"stage": "publisher"}},
        }).encode()
        for name in remote.context["sensitive_inputs"]:
            var = copy.deepcopy(remote.variables[0])
            var["attributes"]["key"] = name
            remote.variables.append(var)
        continuation._bindings(remote, remote.context)
        with patch.dict(var["attributes"], {"sensitive": False}), self.assertRaises(launch.Blocked):
            continuation._bindings(remote, remote.context)
        for name in ["aliases.tf.json", "project/main.tf", "repository/release.tf"]:
            remote.files["bootstrap/" + name] = b"fixture"
        continuation._validate(remote.context, remote.files, remote.expected)
        for name in ["../escape.tf", "project/unrelated/item.tf", "override.tf", "random.tf.json"]:
            with patch.dict(remote.files, {"bootstrap/" + name: b""}), self.assertRaises(launch.Blocked):
                continuation._validate(remote.context, remote.files, remote.expected)
        for extra in ([], ["TF_VAR_unknown"], ["TF_VAR_github_tokens"], ["TF_VAR_publisher_keys"]):
            with patch.dict(remote.context, sensitive_inputs=extra), self.assertRaises(launch.Blocked):
                continuation._validate(remote.context, remote.files, remote.expected)
        remote.files["bootstrap/deployment.auto.tfvars.json"] = json.dumps({
            "initial": {"organization": "example"}, "projects": {"alpha": {"stage": "connected"}},
        }).encode()
        with self.assertRaises(launch.Blocked):
            continuation._validate(remote.context, remote.files, remote.expected)
        remote.context["phase"] = "connect"
        with self.assertRaises(launch.Blocked):
            continuation._validate(remote.context, remote.files, remote.expected)
        remote.context["sensitive_inputs"] = ["TF_VAR_github_tokens"]
        continuation._validate(remote.context, remote.files, remote.expected)

    def test_receipt_rechecked_after_observation_before_post(self):
        remote = Remote(change=True)
        self.operate(remote)
        self.operate(remote, "observe")
        remote.review = "b" * 64
        with self.assertRaisesRegex(launch.Blocked, "receipt"):
            self.operate(remote, "apply", "run-New")
        self.assertNotIn("/runs/run-New/actions/apply", remote.events)

    def test_no_op_requires_a_fresh_finished_refresh(self):
        for target, key, bad in (
            ("run", "refresh", False), ("run", "plan-only", True),
            ("plan", "status", "skipped"), ("plan", "has-changes", True),
            ("run", "created-at", "2001-01-01T00:00:00Z"),
        ):
            remote = Remote()
            getattr(remote, target)["attributes"][key] = bad
            with self.subTest(key=key), self.assertRaises(launch.Blocked):
                self.operate(remote)

    def test_main_rechecked_just_before_confirmation(self):
        remote = Remote(change=True)
        self.operate(remote)
        self.head.side_effect = [None, launch.Blocked("main changed")]
        with self.assertRaisesRegex(launch.Blocked, "main changed"):
            self.operate(remote, "apply", "run-New")
        self.assertNotIn("/runs/run-New/actions/apply", remote.events)

    def test_legacy_and_current_apply_require_id_before_lookup(self):
        remote = Mock()
        for invoke in (
            lambda: administration.execute(remote, "apply", "fixture-0001", "", initial=True),
            lambda: release.execute(remote, "apply", "production", "fixture-0001", ""),
            lambda: continuation.execute(remote, "apply", {}, b"", {}, {}),
        ):
            with self.assertRaisesRegex(launch.Blocked, "exact HCP run ID"):
                invoke()
        self.assertFalse(remote.mock_calls)

    def test_legacy_workspace_reports_field_and_only_accepts_owner_run(self):
        remote = Remote()
        info = remote.workspace
        with patch.dict(os.environ, HCP_ORG="example", HCP_WORKSPACE=remote.context["workspace"]):
            for key, value, label in (
                ("working-directory", "", "directory"), ("terraform-version", "1.0", "version"),
                ("allow-destroy-plan", True, "destroy"), ("global-remote-state", True, "sharing"),
            ):
                with patch.dict(info["attributes"], {key: value}), self.assertRaisesRegex(launch.Blocked, label):
                    release.inspect_workspace(remote, "foundation", info["id"], initial=True)
            info["attributes"]["locked"] = True
            info["relationships"]["locked-by"] = {"data": {"type": "runs", "id": "run-Original"}}
            for initial in (True, False):
                for rid in (None, "run-Other"):
                    with self.assertRaises(launch.Blocked):
                        release.inspect_workspace(remote, "foundation", info["id"], initial=initial, lock_run=rid)
                self.assertEqual(release.inspect_workspace(
                    remote, "foundation", info["id"], initial=initial, lock_run="run-Original",
                ), "run-Original")


if __name__ == "__main__":
    unittest.main()
