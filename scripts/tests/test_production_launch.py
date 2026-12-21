"""Exercise the launch kit without GitHub, HCP, AWS, credentials or public probes."""

import contextlib
import copy
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
sys.path.insert(0, str(KIT))
import launch
import probe
import release
import sole_operator
import static_candidate

sys.path.pop(0)


class Kit(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(KIT))
        self.plan, self.record, self.config, self.observed = (
            launch.read(Path("examples") / f"{key}.json")
            for key in ("launch", "release", "config", "observed")
        )
        self.now = launch.timestamp(self.record["history"]["at"])
        self.reg = launch.digest(self.config["registration"])

    def verify(self):
        release.verify_product(self.plan, self.record, self.config, self.reg, self.now)

    def rebind(self):
        self.record["config_sha256"] = launch.digest(self.config)
        self.record["plan_sha256"] = launch.digest(self.plan)

    def test_closed_initial_migration_and_source(self):
        self.assertEqual(launch.assess(self.plan, Path("pilot"))["status"], "assessed")
        self.assertFalse(launch.check(self.record)["authorized"])
        self.verify()
        self.assertNotIn("aws_ecs_service.app", self.plan["assets"])
        for key in (
            "db_instance.database",
            "sesv2_email_identity.sender",
            "route53_record.challenge",
        ):
            broken = copy.deepcopy(self.plan)
            del broken["assets"]["aws_" + key]
            with self.assertRaises(launch.Blocked):
                launch.assess(broken)

    def test_static_publication_requires_matching_attested_bytes(self):
        files = launch.read(Path("examples/static-files.json"))
        manifest = static_candidate.static_candidate(
            files, "example/bravo", self.record["source"], "tree"
        )
        config = {"release": {"ingress": "static", "static_files": files}}
        self.record["digest"] = manifest["digest"]
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            release.subprocess, "check_output", return_value=b"tree"
        ), patch.object(release.subprocess, "run") as check:
            (Path(tmp) / "candidate.json").write_text(json.dumps(manifest))
            release.verify_attestation(Path(tmp), self.record, config, "example/bravo")
            self.assertIn("example/bravo/.github/workflows/build.yml", check.call_args.args[0])
            self.record["digest"] = "sha256:" + "a" * 64
            with self.assertRaises(launch.Blocked):
                release.verify_attestation(Path(tmp), self.record, config, "example/bravo")
            check.assert_called_once()
        files["index.html"]["sha256"] = "f" * 64
        with self.assertRaises(launch.Blocked):
            static_candidate.static_candidate(files, "example/bravo", self.record["source"], "tree")

    def test_static_has_no_database_or_senders(self):
        static = launch.read(Path("examples/static.json"))
        launch.assess(static, Path("product/public"))
        static["assets"]["aws_db_instance.database"] = dict(
            self.plan["assets"]["aws_db_instance.database"], owner="bravo-staging"
        )
        with self.assertRaises(launch.Blocked):
            launch.assess(static)

    def test_unreviewed_source_and_stale_disposition(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "src.py"
            p.write_text("localhost mailhog /demo/login sqlite sandbox.example")
            findings = launch.scan(Path(tmp))
            self.assertEqual(len(findings), 5)
            with self.assertRaises(launch.Blocked):
                launch.assess(self.plan, Path(tmp))
            self.plan["reviews"] = {
                k: {"sha256": v, "owner": "operator", "reason": "isolated"}
                for k, v in findings.items()
            }
            launch.assess(self.plan, Path(tmp))
            p.write_text("localhost")
            with self.assertRaises(launch.Blocked):
                launch.assess(self.plan, Path(tmp))

    def test_asset_instances_not_just_types(self):
        launch.inventory(self.plan, self.observed)
        rows = self.observed["instances"]
        rows['aws_subnet.tier["foreign"]'] = rows.pop('aws_subnet.tier["tasks-0"]')
        with self.assertRaises(launch.Blocked):
            launch.inventory(self.plan, self.observed)

    def test_history_guards(self):
        for key, val in [
            ("artifact", None),
            ("database", "unknown"),
            ("traffic", "public"),
            ("mail", "live"),
        ]:
            with self.subTest(key=key), self.assertRaises(launch.Blocked):
                launch.check(dict(self.record, history=dict(self.record["history"], **{key: val})))
        for key, val in [
            ("stage", "upgrade"),
            ("operation", "pending"),
            ("digest", "latest"),
            ("recovery", dict(self.record["recovery"], withdrawal=False)),
            ("gates", dict(self.record["gates"], privacy=False)),
        ]:
            with self.subTest(key=key), self.assertRaises(launch.Blocked):
                launch.check(dict(self.record, **{key: val}))
        with self.assertRaises(launch.Blocked):
            launch.check(self.record, self.now + dt.timedelta(hours=2))

    def test_binding_and_bootstrap(self):
        self.config["release"]["traffic"] = "public"
        with self.assertRaises(launch.Blocked):
            self.verify()
        self.rebind()
        with self.assertRaises(launch.Blocked):
            self.verify()
        self.config["release"]["traffic"] = "closed"
        self.config["registration"]["zone_id"] = "ZNEIGHBOR"
        self.rebind()
        with self.assertRaises(launch.Blocked):
            self.verify()

    def prepare_live(self):
        del self.config["migration"]
        self.plan["assets"]["aws_ecs_service.app"] = self.plan["assets"][
            "aws_ecs_task_definition.app"
        ]
        self.config["release"].update(traffic="restricted", mail="restricted", probe_ip="192.0.2.1")
        self.record["history"].update(artifact=self.record["digest"], database="retained")
        self.record["recovery"]["backup"] = "alpha-staging-primary-verified"
        self.record.update(stage="rehearse", effects=["infrastructure", "traffic", "sending"])
        self.rebind()
        self.verify()

    def test_remove_completed_job_and_start_closed_before_rehearsal(self):
        self.prepare_live()
        self.config["release"].update(traffic="closed", mail="off")
        self.record.update(effects=["infrastructure"])
        self.rebind()
        self.verify()
        self.record["stage"] = "first"
        self.record["history"].update(artifact="verified-empty", database="empty")
        with self.assertRaisesRegex(launch.Blocked, "initialize"):
            self.verify()

    def test_first_rehearsal_and_separate_cutover(self):
        self.prepare_live()
        self.config["release"]["traffic"] = "public"
        self.rebind()
        with self.assertRaises(launch.Blocked):
            self.verify()
        self.record["stage"] = "cutover"
        with self.assertRaises(launch.Blocked):
            self.verify()
        self.record["evidence"]["rehearsal"] = self.record["digest"]
        self.verify()

    def test_candidate_cannot_take_traffic_during_upgrade(self):
        self.prepare_live()
        self.record["history"].update(traffic="restricted", mail="restricted")
        self.record.update(stage="upgrade", digest="sha256:" + "c" * 64)
        self.config["release"]["slots"]["green"] = self.record["digest"]
        self.plan["assets"]["aws_ecs_service.app"]["keys"].append("green")
        self.rebind()
        self.verify()
        self.config["release"]["active"] = "green"
        self.rebind()
        with self.assertRaises(launch.Blocked):
            self.verify()

    def test_unsafe_configuration_and_credential_redaction(self):
        self.config["secrets"] = {"runtime": "sentinel"}
        self.rebind()
        with self.assertRaises(launch.Blocked) as exc:
            self.verify()
        self.assertNotIn("sentinel", str(exc.exception))
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "bad.json"
            raw.write_text('{"danger":1,"danger":2}')
            with self.assertRaises(launch.Blocked):
                launch.read(raw)

    def test_guarded_probe(self):
        self.prepare_live()

        def response(host, ip, path, slot):
            self.assertEqual(host, "app.alpha-test.example.com")
            if not slot:
                return (403, None, b"")
            return (200, self.record["digest"], b"ok")

        with patch.object(
            probe.socket, "getaddrinfo", return_value=[(None, None, None, None, ("192.0.2.1", 443))]
        ), patch.object(probe, "get") as get:
            with self.assertRaises(launch.Blocked):
                probe.probe(self.plan, self.config, "blue")
            get.assert_not_called()
        with patch.object(
            probe.socket, "getaddrinfo", return_value=[(None, None, None, None, ("1.1.1.1", 443))]
        ), patch.object(probe, "get", side_effect=response) as get:
            probe.probe(self.plan, self.config, "blue")
            get.side_effect = None
            get.return_value = 200, "sha256:wrong", b"ok"
            with self.assertRaises(launch.Blocked):
                probe.probe(self.plan, self.config, "blue")

    def test_only_reviewed_files_enter_configuration(self):
        payload, files = release.archive("product", self.config)
        self.assertIn("product/.terraform.lock.hcl", files)
        self.assertFalse(any("/.terraform/" in k or "tests/" in k for k in files))
        run = {"relationships": {"configuration-version": {"data": {"id": "cv-123"}}}}
        with patch.object(release, "request", return_value=payload):
            release.confirm_archive(Mock(), run, files)
            with self.assertRaises(launch.Blocked):
                release.confirm_archive(Mock(), run, dict(files, extra=b"missing"))

    def test_workflow_restricted_to_manual_remote_operations(self):
        raw = Path("workflows/launch.yml").read_text()
        data = yaml.load(raw, Loader=yaml.BaseLoader)
        self.assertEqual(set(data["on"]), {"workflow_dispatch"})
        self.assertEqual(data["permissions"], {"contents": "read", "attestations": "read"})
        job = data["jobs"]["release"]
        self.assertIn("github.ref_protected", job["if"])
        self.assertEqual(
            [x["run"] for x in job["steps"] if "run" in x],
            ['python3 -B release.py "$OPERATION" "$TARGET" "$REQUEST_ID" "$RUN_ID"'],
        )
        for step in job["steps"]:
            if "uses" in step:
                self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
        self.assertNotIn("AWS_", raw)

    def test_confirmation_requires_current_exact_run(self):
        attrs = {
            "source": "tfe-api",
            "message": "expected",
            "status": "planned",
            "actions": {"is-confirmable": True},
            "auto-apply": False,
            "is-destroy": False,
            "refresh": True,
            "created-at": self.now.isoformat(),
        }
        run = {"attributes": attrs, "relationships": {"workspace": {"data": {"id": "ws-123"}}}}
        release.validate_run(run, "ws-123", "expected", self.now)
        for key, value in (
            ("variables", [{}]),
            ("auto-apply", True),
            ("is-destroy", True),
            ("status", "applied"),
            ("message", "other"),
            ("refresh", False),
            ("replace-addrs", ["db"]),
        ):
            with self.assertRaises(launch.Blocked):
                release.validate_run(
                    dict(run, attributes=dict(attrs, **{key: value})),
                    "ws-123",
                    "expected",
                    self.now,
                )

    def test_foundation_plan_apply_and_resume(self):
        self.exercise_foundation()

    def test_private_foundation_plan_apply_and_resume(self):
        self.exercise_foundation(single_operator=True)

    def test_gptclaw_foundation_plan_apply_and_resume(self):
        self.exercise_foundation(single_operator=True, public=True)

    def exercise_foundation(self, single_operator=False, public=False):
        repo = "fixture/gptclaw" if public else "fixture/foundation"
        env = {
            "GITHUB_REPOSITORY": repo,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_WORKFLOW_REF": repo + "/.github/workflows/launch.yml@refs/heads/main",
            "GITHUB_REF_PROTECTED": "true",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": "f" * 40,
            "HCP_WORKSPACE": "account",
            "HCP_WORKSPACE_ID": "ws-123",
            "HCP_ORG": "fixture",
            "FOUNDATION_REGION": "us-east-1",
            "FOUNDATION_ACCOUNT": "000000000000",
        }
        if single_operator:
            owner, repo_id = ("8332832", "1358399482") if public else ("21", "22")
            env.update(
                RELEASE_PROFILE="gptclaw-foundation" if public else "single-operator",
                RELEASE_OPERATOR_ID=owner, PROJECT_OWNER_ID=owner,
                GITHUB_ACTOR_ID=owner, GITHUB_REPOSITORY_OWNER_ID=owner,
                GITHUB_REPOSITORY_ID=repo_id, RELEASE_REPOSITORY_ID=repo_id,
                GITHUB_REF_PROTECTED="false", GITHUB_WORKFLOW_SHA=env["GITHUB_SHA"],
            )
            self.enterContext(patch.object(sole_operator, "github_json", return_value={
                "id": int(repo_id), "owner": {"id": int(owner), "type": "User"}, "full_name": repo,
                "default_branch": "main", "visibility": "public" if public else "private",
                "fork": False, "archived": False,
            }))
        if public:
            env["HCP_ORG"] = "example"
            env["GITHUB_WORKFLOW_REF"] = repo + "/.github/workflows/foundation.yml@refs/heads/main"
            fields = ["FOUNDATION_ACCOUNT", "FOUNDATION_REGION", "HCP_ORG", "HCP_WORKSPACE", "HCP_WORKSPACE_ID"]
            target = "\n".join(env.pop(k) for k in fields)
            env["FOUNDATION_TARGET_SHA"] = hashlib.sha256(target.encode()).hexdigest()
        config = {"registry": launch.read(Path("foundation/tests/registry.json"))}
        addr = "terraform_data.admission"
        record = {
            "workspace": "account",
            "request_id": "fixture-001",
            "version": 1,
            "config_sha256": launch.digest(config),
            "assets": [addr],
            "replacements": [],
        }
        remote = Mock()
        remote.lookup.return_value = []
        remote.submit.return_value = "run-123"
        workspace = {
            "id": "ws-123",
            "attributes": {
                "terraform-version": "1.16.5",
                "execution-mode": "remote",
                "working-directory": "foundation",
                "auto-apply": False,
            },
            "relationships": {"current-run": {"data": None}},
        }
        run = {
            "id": "run-123",
            "attributes": {
                "source": "tfe-api",
                "status": "planned",
                "actions": {"is-confirmable": True},
                "auto-apply": False,
                "is-destroy": False,
                "refresh": True,
                "created-at": dt.datetime.now(dt.UTC).isoformat(),
            },
            "relationships": {
                k: {"data": {"id": v}}
                for k, v in {
                    "workspace": "ws-123",
                    "plan": "plan-123",
                    "configuration-version": "cv-123",
                }.items()
            },
        }
        run["relationships"]["task-stages"] = {"data": [{"id": "ts-123"}]}
        policy = {
            "policy_name": "gptclaw-foundation-v1",
            "enforcement_level": "mandatory",
            "query": "data.gptclaw.deny",
            "status": "passed",
        }
        actions = []

        def api(path, payload=None):
            if path == ("/organizations/example/workspaces/account" if public else "/organizations/fixture/workspaces/account"):
                return {"data": workspace}
            if path == "/runs/run-123":
                run["attributes"]["message"] = remote.submit.call_args.args[1]
                return {"data": run}
            if path == "/task-stages/ts-123/policy-evaluations":
                return {"data": [{"id": "poleval-123", "attributes": {"status": "passed"}}]}
            if path == "/policy-evaluations/poleval-123/policy-set-outcomes":
                return {
                    "data": [
                        {
                            "attributes": {
                                "policy-set-name": "gptclaw-foundation-v1",
                                "overridable": False,
                                "outcomes": [policy],
                            }
                        }
                    ]
                }
            if path == "/runs/run-123/actions/apply":
                actions.append(payload)
                run["attributes"].update(status="applied", actions={"is-confirmable": False})
                raise TimeoutError("lost receipt")
            raise AssertionError(path)

        remote.api.side_effect = api

        bundle = {"workspace_id": "ws-123", "release": record, "config": config}

        def operate(operation, rid=""):
            if public:
                os.environ["FOUNDATION_RECORDS"] = json.dumps(bundle)
            return release.execute(remote, operation, "foundation", "fixture-001", rid)

        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), patch.dict(
            os.environ, env
        ), patch.object(release, "current_main"), patch("builtins.print"):
            directory = Path("environments/foundation")
            directory.mkdir(parents=True)
            if public:
                request = directory / "request.json"
                request.write_text(json.dumps({"request_id": "fixture-001", "sha256": launch.digest(bundle)}))
                with patch.dict(bundle, workspace_id="ws-999"), self.assertRaises(launch.Blocked):
                    operate("plan")
                with patch.dict(os.environ, FOUNDATION_TARGET_SHA="f" * 64), self.assertRaises(launch.Blocked):
                    operate("plan")
                with self.assertRaises(launch.Blocked):
                    release.execute(remote, "plan", "production", "fixture-001", "")
                self.assertFalse(remote.mock_calls)
            else:
                for name, obj in (("config", config), ("release", record)):
                    (directory / (name + ".json")).write_text(json.dumps(obj))
            Path("foundation").mkdir()
            Path("foundation/.terraform.lock.hcl").write_text("# fixture")
            Path("foundation/launch.rego").write_text("package gptclaw")
            Path("foundation/main.tf").write_text('resource "terraform_data" "admission" {}')
            self.assertEqual(operate("plan")["status"], "review-required")
            workspace["relationships"]["current-run"]["data"] = {"id": "run-123"}
            remote.lookup.return_value = [run]
            with self.assertRaises(launch.Blocked):
                operate("plan")
            with self.assertRaises(launch.Blocked):
                operate("apply", "run-456")
            with patch.object(release, "request", return_value=remote.submit.call_args.args[2]):
                for key, bad in [
                    ("policy_name", "foreign"),
                    ("status", "failed"),
                    ("enforcement_level", "advisory"),
                    ("query", "other"),
                ]:
                    with self.subTest(key=key), patch.dict(policy, {key: bad}), self.assertRaises(
                        launch.Blocked
                    ):
                        operate("apply", "run-123")
                self.assertFalse(actions)
                with self.assertRaises(TimeoutError):
                    operate("apply", "run-123")
                self.assertEqual(operate("observe")["status"], "deployed-unverified")
                with self.assertRaises(launch.Blocked):
                    operate("apply", "run-123")
            remote.submit.assert_called_once()
            self.assertEqual(len(actions), 1)

    def test_lost_receipt_lookup_and_unknown_runs(self):
        repo = "fixture/alpha"
        env = {
            "GITHUB_REPOSITORY": repo,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_WORKFLOW_REF": repo + "/.github/workflows/launch.yml@refs/heads/main",
            "GITHUB_REF_PROTECTED": "true",
            "HCP_WORKSPACE_ID": "ws-123",
        }
        remote = Mock()
        run = {
            "id": "run-123",
            "attributes": {"message": "launch-req-1234 exact", "status": "applied"},
            "relationships": {"workspace": {"data": {"id": "ws-123"}}},
        }
        with patch.dict(os.environ, env), patch.object(
            release, "inspect_workspace", return_value="run-123"
        ):
            remote.lookup.return_value = [run]
            remote.api.return_value = {"data": run}
            self.assertEqual(
                release.execute(remote, "observe", "staging", "req-1234", "")["status"],
                "deployed-unverified",
            )
            for matches in ([], [run, run]):
                remote.lookup.return_value = matches
                with self.assertRaises(launch.Blocked):
                    release.execute(remote, "observe", "staging", "req-1234", "")
            remote.submit.assert_not_called()
            remote.api.assert_called_once_with("/runs/run-123")


if __name__ == "__main__":
    unittest.main()
