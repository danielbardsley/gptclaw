"""SPEC-053 offline contracts. No cloud, Terraform or real credentials."""

import copy
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import android_start as start
from lib import android_start_api as api
from lib.android_start_plan import INSTANCE, POWER, RUNNER, Refusal, inspect_plan

SHA = "a" * 40
DEPLOYED = "b" * 40
TARGET = "i-0123456789abcdef0"
ACCOUNT = "123456789012"
WS = "ws-example"
RUN = "run-android"
STATE = "sv-input"
HOST = "aws_instance.dev_host"
INVENTORY = {INSTANCE, POWER, HOST}
RUNNER_OUTPUT = {"instance_id": TARGET, "requested_state": "stopped",
                 "automatic_stop": "4 hours after boot", "tailscale_hostname": RUNNER}
CANARY = "synthetic-private-marker"


def change(old, new):
    return {"actions": ["no-op" if old == new else "update"],
            "before": old, "after": copy.deepcopy(new), "after_unknown": False}


def resource(address, old, new):
    kind, name = address.split(".")
    return {"mode": "managed", "type": kind, "name": name, "address": address,
            "provider_name": "registry.terraform.io/hashicorp/aws", "change": change(old, new)}


def fixture(state="stopped", runner=RUNNER_OUTPUT):
    instance = {"id": TARGET, "instance_state": state, "region": "us-east-1", "tags": {"Name": RUNNER},
                "arn": f"arn:aws:ec2:us-east-1:{ACCOUNT}:instance/{TARGET}",
                "root_block_device": [{"encrypted": True, "volume_id": "vol-11111111111111111"}],
                "instance_initiated_shutdown_behavior": "stop"}
    power = {"state": state, "id": TARGET, "instance_id": TARGET, "force": False, "region": "us-east-1"}
    variables = {"android_runner_state": "running", "android_key_rotation": "none",
                 "aws_account_id": ACCOUNT, "environment": "development",
                 "deployment_revision": DEPLOYED, "aws_region": "us-east-1"}
    return {
        "terraform_version": start.VERSION, "format_version": "1.2", "complete": True,
        "errored": False, "applyable": state == "stopped", "checks": [{"status": "pass"}],
        "variables": {k: {"value": v} for k, v in variables.items()},
        "resource_changes": [resource(INSTANCE, instance, instance),
                             resource(POWER, power, dict(power, state="running")),
                             resource(HOST, {"tags": {}}, {"tags": {}})],
        "output_changes": {"android_runner": change(dict(runner), dict(runner, requested_state="running")),
                           "deployment_revision": change(DEPLOYED, DEPLOYED),
                           "android_key_rotation": change(None, None)},
    }


PROJECTS = "aws_ebs_volume.projects"
ATTACHMENT = "aws_volume_attachment.projects"
PROJECT_INVENTORY = INVENTORY | {PROJECTS, ATTACHMENT}
DEV_ID = "i-22222222222222222"
VOLUME_ID = "vol-33333333333333333"


def project_plan():
    # Synthetic shape of a timer stop and the instance's cached EBS tag view.
    plan = fixture(runner=dict(RUNNER_OUTPUT, requested_state="running"))
    tags = {"Name": CANARY, "GptClawBackup": "development-projects"}
    full = dict(tags, DeploymentRevision=DEPLOYED, ManagedBy="Terraform")
    volume = {"id": VOLUME_ID, "tags": tags, "tags_all": full, "region": "us-east-1",
              "size": 80, "type": "gp3", "encrypted": True, "kms_key_id": CANARY,
              "iops": 3000, "throughput": 125}
    attachment = {"instance_id": DEV_ID, "volume_id": VOLUME_ID, "device_name": "/dev/sdf",
                  "force_detach": False}
    disk = {"volume_id": VOLUME_ID, "device_name": "/dev/sdf", "delete_on_termination": False,
            "volume_size": 80, "volume_type": "gp3", "encrypted": True, "kms_key_id": CANARY,
            "iops": 3000, "throughput": 125, "tags": dict(tags), "tags_all": dict(full)}
    host = {"id": DEV_ID, "region": "us-east-1", "ebs_block_device": [disk]}
    old = copy.deepcopy(host)
    old["ebs_block_device"][0]["tags_all"]["DeploymentRevision"] = "c" * 40
    plan["resource_changes"][2:] = [resource(HOST, host, host), resource(PROJECTS, volume, volume),
                                    resource(ATTACHMENT, attachment, attachment)]
    plan["output_changes"].update(instance_id=change(DEV_ID, DEV_ID),
                                  data_volume_id=change(VOLUME_ID, VOLUME_ID))
    stopped = plan["resource_changes"][1]["change"]["before"]
    plan["resource_drift"] = [resource(POWER, dict(stopped, state="running"), stopped),
                              resource(HOST, old, host)]
    return plan


class WorkflowTests(unittest.TestCase):
    @staticmethod
    def workflow(name):
        return yaml.safe_load((ROOT / ".github/workflows" / (name + ".yml")).read_text())

    def test_only_dedicated_manual_start_bypasses_tests(self):
        fast = self.workflow("android-runner-start")
        trigger = fast[True]  # YAML 1.1 parses "on" as True.
        self.assertEqual(set(trigger), {"workflow_dispatch"})
        inputs = trigger["workflow_dispatch"]["inputs"]
        self.assertEqual(set(inputs), {"confirmation"})
        self.assertTrue(inputs["confirmation"]["required"])
        self.assertNotIn("default", inputs["confirmation"])
        self.assertEqual(fast["permissions"], {"contents": "read"})
        self.assertEqual(set(fast["jobs"]), {"start"})
        job = fast["jobs"]["start"]
        self.assertNotIn("needs", job)
        self.assertNotIn("permissions", job)
        self.assertEqual(job["environment"], "development")
        self.assertEqual(job["if"], "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'")
        self.assertEqual([s["run"] for s in job["steps"] if "run" in s],
                         ["python3 -B scripts/android_start.py " + mode
                          for mode in ("preflight", "plan", "apply", "cleanup")])
        steps = job["steps"]
        self.assertEqual([i for i, s in enumerate(steps) if "secrets." in str(s)], [3, 4])
        self.assertEqual(steps[3]["env"]["HCP_TOKEN"], "${{ secrets.TF_API_TOKEN_PLAN }}")
        self.assertEqual(steps[4]["env"]["HCP_TOKEN"], "${{ secrets.TF_API_TOKEN_APPLY }}")
        self.assertEqual(steps[3]["id"], "plan")
        self.assertEqual(steps[4]["if"], "steps.plan.outputs.receipt != ''")
        self.assertEqual(steps[4]["env"]["START_RECEIPT"], "${{ steps.plan.outputs.receipt }}")
        self.assertEqual(steps[-1]["if"], "always()")
        self.assertEqual(steps[2]["with"]["terraform_version"], start.VERSION)
        for step in steps:
            if "uses" in step:
                self.assertRegex(step["uses"], r"^(actions/checkout|hashicorp/setup-terraform)@[0-9a-f]{40}$")

    def test_runner_arms_a_four_hour_shutdown_on_boot(self):
        template = (start.TF_ROOT / "templates/android-runner.yaml.tftpl").read_text()
        timer = template.split("/etc/systemd/system/gptclaw-android-stop.timer", 1)[1].split("  - path:", 1)[0]
        service = template.split("/etc/systemd/system/gptclaw-android-stop.service", 1)[1].split("  - path:", 1)[0]
        self.assertIn("OnBootSec=4h\n", timer)
        self.assertIn("Unit=gptclaw-android-stop.service", timer)
        self.assertIn("ExecStart=/sbin/shutdown -h now", service)
        self.assertIn("systemctl enable --now gptclaw-android-stop.timer", template)

    def test_other_operations_always_require_successful_quality(self):
        fast = self.workflow("android-runner-start")
        dev = self.workflow("terraform-dev-host")
        federation = self.workflow("terraform-tailscale-federation")
        for workflow in (dev, federation):
            jobs = workflow["jobs"]
            quality = jobs["quality"]
            self.assertNotIn("if", quality)
            self.assertNotIn("secrets.", str(quality))
            self.assertNotIn("continue-on-error", str(quality))
            self.assertIn("./scripts/check-repository.sh", str(quality))
            self.assertIn("terraform test", str(quality))
            for mode in ("plan", "apply"):
                job = jobs[mode]
                # Without an explicit status function GitHub requires success()
                # of every need for all inputs, even running/none.
                self.assertEqual(job["needs"], "quality")
                self.assertEqual(job["if"], f"github.event_name == 'workflow_dispatch' && inputs.operation == '{mode}'")
                self.assertEqual(job["environment"], "development" if workflow is dev else "federation-bootstrap")
        for workflow in (fast, dev):
            self.assertNotIn("concurrency", workflow)
            for op in (("start",) if workflow is fast else ("plan", "apply")):
                self.assertEqual(workflow["jobs"][op]["concurrency"],
                                 {"group": "terraform-gptclaw-dev-host",
                                  "cancel-in-progress": False, "queue": "max"})
        self.assertNotIn("concurrency", dev["jobs"]["quality"])
        self.assertNotIn("TF_VAR_android_runner_state", dev["env"])
        self.assertNotIn("TF_VAR_android_key_rotation", dev["env"])
        self.assertEqual(dev[True]["workflow_dispatch"]["inputs"]["android_runner_state"]["default"], "stopped")
        for event in ("pull_request", "push"):
            self.assertIn(api.WORKFLOW, dev[True][event]["paths"])
        for mode in ("plan", "apply"):
            steps = dev["jobs"][mode]["steps"]
            self.assertIn(f"guard-ordinary-{mode}", steps[-2]["run"])
            self.assertIn(f"terraform {mode} ", steps[-1]["run"])


class ScopeTests(unittest.TestCase):
    @staticmethod
    def inspect(plan, runner=RUNNER_OUTPUT):
        return inspect_plan(plan, DEPLOYED, runner, INVENTORY, start.VERSION)

    def test_start_and_timer_stop_with_stale_output(self):
        self.assertTrue(self.inspect(fixture()))
        runner = dict(RUNNER_OUTPUT, requested_state="running")
        plan = fixture(runner=runner)
        old = plan["resource_changes"][0]["change"]["before"]
        plan["resource_drift"] = [resource(INSTANCE, dict(old, public_ip="192.0.2.1",
                                              instance_state="running"), old)]
        self.assertTrue(self.inspect(plan, runner))
        self.assertIsNone(self.inspect(fixture("running", runner), runner))

    def test_refuse_mixed_destructive_ambiguous_or_wrong_target(self):
        for mutation in (
            lambda p, i, s, h: p.update(complete=False),
            lambda p, i, s, h: p.update(errored=True),
            lambda p, i, s, h: p.update(checks=[{"status": "unknown"}]),
            lambda p, i, s, h: p.update(action_invocations=[{}]),
            lambda p, i, s, h: p.update(deferred_changes=[{}]),
            lambda p, i, s, h: p.update(resource_drift=[resource(HOST, {}, {"tags": {}})]),
            lambda p, i, s, h: p["variables"]["android_key_rotation"].update(value="stage"),
            lambda p, i, s, h: p["variables"]["android_runner_state"].update(value="stopped"),
            lambda p, i, s, h: p["resource_changes"].pop(),
            lambda p, i, s, h: p["resource_changes"].append(copy.deepcopy(p["resource_changes"][1])),
            lambda p, i, s, h: p["resource_changes"][1].update(previous_address="old"),
            lambda p, i, s, h: p["output_changes"].update(extra=change(1, 2)),
            lambda p, i, s, h: p["output_changes"]["android_runner"]["after"].update(instance_id="i-other"),
            lambda p, i, s, h: i.update(actions=["delete", "create"]),
            lambda p, i, s, h: i["after"]["root_block_device"][0].update(volume_id="vol-other"),
            lambda p, i, s, h: i["before"]["root_block_device"][0].update(encrypted=False),
            lambda p, i, s, h: i["after"].update(instance_state="pending"),
            lambda p, i, s, h: s.update(after_unknown={"state": True}),
            lambda p, i, s, h: s.update(importing={"id": TARGET}),
            lambda p, i, s, h: s["after"].update(instance_id="i-other"),
            lambda p, i, s, h: s["after"].update(state="stopped"),
            lambda p, i, s, h: s["after"].update(force=True),
            lambda p, i, s, h: h.update(actions=["delete"]),
            lambda p, i, s, h: h.update(actions=["update"], after={"tags": {"DeploymentRevision": SHA}}),
        ):
            with self.subTest(line=mutation.__code__.co_firstlineno):
                plan = fixture()
                mutation(plan, *(entry["change"] for entry in plan["resource_changes"]))
                with self.assertRaises(Refusal):
                    self.inspect(plan)

    def test_explicit_region_and_unchanged_disk_are_required(self):
        for position, attribute, value in ((0, "region", "us-west-2"), (1, "region", "us-east-2"),
                                           (0, "id", "i-00000000000000000")):
            plan = fixture()
            change = plan["resource_changes"][position]["change"]
            for side in ("before", "after"):
                change[side][attribute] = value
            with self.assertRaises(Refusal):
                self.inspect(plan)
        plan = fixture()
        before = copy.deepcopy(plan["resource_changes"][0]["change"]["before"])
        before["root_block_device"][0]["volume_id"] = "vol-22222222222222222"
        plan["resource_drift"] = [resource(INSTANCE, before, plan["resource_changes"][0]["change"]["before"])]
        with self.assertRaises(Refusal):
            self.inspect(plan)

    def test_changed_tree_and_dirty_checkout_are_blocked(self):
        for values in (["", "one", "two"], ["", "one", "one", "?? unexpected"]):
            with patch.object(start, "git", side_effect=values), self.assertRaises(Refusal):
                start.source_inventory(SHA, DEPLOYED)
        with patch.object(start, "git", side_effect=["", "one", "one", ""]):
            self.assertTrue(INVENTORY <= start.source_inventory(SHA, DEPLOYED))


def rel(id_):
    return {"data": {"id": id_}}


def stamp(offset=0):
    return datetime.fromtimestamp(time.time() + offset, timezone.utc).isoformat()


class DispatchTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(tmp)
        self.enterContext(patch.dict(os.environ, {
            "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_REPOSITORY": api.REPO,
            "GITHUB_WORKFLOW_REF": f"{api.REPO}/{api.WORKFLOW}@refs/heads/main",
            "GITHUB_REF": "refs/heads/main", "GITHUB_SHA": SHA, "GITHUB_RUN_ATTEMPT": "1",
            "APPLY_CONFIRMATION": api.WORKSPACE,
            "TF_WORKSPACE": api.WORKSPACE, "TF_CLOUD_ORGANIZATION": "example",
            "GITHUB_RUN_ID": "12", "RUNNER_TEMP": tmp, "GITHUB_ACTOR": "operator",
            "GITHUB_OUTPUT": tmp + "/outputs", "GITHUB_STEP_SUMMARY": tmp + "/summary",
            "GH_TOKEN": CANARY, "HCP_TOKEN": CANARY, "PATH": "/usr/bin",
        }, clear=True))
        self.enterContext(patch.object(start, "git", return_value=SHA))
        self.enterContext(patch.object(start, "source_inventory", return_value=INVENTORY))
        self.enterContext(patch.object(start.subprocess, "run", side_effect=self.terraform))
        self.http = self.enterContext(patch.object(api, "request", side_effect=self.request))
        self.plan = fixture()
        self.head = SHA
        self.runner = dict(RUNNER_OUTPUT)
        self.version = STATE
        self.deploy_time = stamp(-300)
        self.submissions = []
        self.active = []
        self.commands = []
        self.status = "planned_and_saved"
        self.sparse_run = False
        self.flags = {}
        self.relations = {}

    def terraform(self, args, **kwargs):
        self.commands.append(args[1])
        self.assertEqual(args[0], "terraform")
        self.assertNotIn("GH_TOKEN", kwargs["env"])
        if args[1] == "plan":
            self.assertEqual(args[2], "-input=false")
            self.assertEqual(len(args), 4)
            self.assertEqual(kwargs["env"]["TF_VAR_android_runner_state"], "running")
            self.assertEqual(kwargs["env"]["TF_VAR_android_key_rotation"], "none")
            self.assertEqual(kwargs["env"]["TF_VAR_deployment_revision"], DEPLOYED)
            Path(args[3].removeprefix("-out=")).write_text(json.dumps(
                {"run_id": RUN, "hostname": "app.terraform.io", "remote_plan_format": 1}))
        else:
            self.assertIn(args[1], ("init", "show"))
            self.assertNotIn("TF_VAR_android_runner_state", kwargs["env"])
        return start.subprocess.CompletedProcess(args, 0, stdout=json.dumps(self.plan).encode())

    def request(self, url, token, *, confirm=False, **kwargs):
        if confirm:
            self.submissions.append(url)
            self.status = "applied"
            self.version = "sv-result"
            self.runner["requested_state"] = "running"
            raise TimeoutError(CANARY)  # Response lost after server accepted the POST.
        return json.dumps(self.reply(url)).encode()

    def reply(self, url):
        page = {"meta": {"pagination": {"next-page": None}}}
        if url.endswith("git/ref/heads/main"):
            return {"object": {"sha": self.head}}
        if url.endswith("actions/runs/12"):
            return {"created_at": stamp(-60)}
        if url.endswith("workspaces/" + api.WORKSPACE):
            return {"data": {"id": WS, "attributes": {"execution-mode": "remote",
                             "auto-apply": False, "locked": False, "terraform-version": start.VERSION,
                             "name": api.WORKSPACE}}}
        if "status_group" in url:
            return dict(page, data=self.active)
        if url.endswith("current-state-version"):
            return {"data": {"id": self.version, "attributes": {"resources-processed": True,
                             "created-at": self.deploy_time},
                             "relationships": {"run": rel("run-previous" if self.version == STATE else RUN)}}}
        if "/outputs?" in url:
            return dict(page, data=[{"attributes": {"name": k, "value": v, "sensitive": False}}
                                    for k, v in {"deployment_revision": DEPLOYED,
                                                 "android_runner": self.runner}.items()])
        if url.endswith("run-previous"):
            return {"data": {"id": "run-previous", "attributes": {"status": "applied"},
                             "relationships": {"workspace": rel(WS)}}}
        if url.endswith("/" + RUN):
            eligible = self.status == "planned_and_saved"
            flags = {"status": self.status, "has-changes": eligible, "actions": {"is-confirmable": eligible}}
            relations = {"workspace": rel(WS), "configuration-version": rel("cv-start"), "plan": rel("plan-start")}
            if not self.sparse_run:
                flags.update({"save-plan": True, "refresh": True, "refresh-only": False, "plan-only": False,
                              "auto-apply": False, "is-destroy": False, "status-timestamps": {}})
                relations["input-state-version"] = rel(STATE)
            return {"data": {"id": RUN, "attributes": flags | self.flags, "relationships": relations | self.relations}}
        self.fail("Unexpected API call")

    def prepare_apply(self):
        self.assertEqual(start.execute("preflight", {}), "Start authorized.")
        self.assertIn("Verified", start.execute("plan", {}))
        output = (self.folder / "outputs").read_text()
        self.assertTrue(output.startswith("receipt="))
        for value in (TARGET, ACCOUNT, CANARY, "root_block_device", "remote_plan_format", RUN):
            self.assertNotIn(value, output)
        os.environ["START_RECEIPT"] = output.removeprefix("receipt=").strip()
        self.reference = self.folder / "android-start-12" / "start.tfplan"
        self.assertTrue(self.reference.is_file())
        self.assertFalse(self.submissions)

    def test_confirmation_required_before_hcp(self):
        for value in ("", "GptClaw-dev-host", "gptclaw-dev-host "):
            with patch.dict(os.environ, APPLY_CONFIRMATION=value), self.assertRaises(Refusal):
                start.execute("plan", {})
        self.http.assert_not_called()
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_one_job_confirms_only_the_inspected_run_and_reconciles_a_lost_response(self):
        self.prepare_apply()
        self.assertIn("HCP applied", start.execute("apply", {}))
        self.assertEqual(self.commands, ["init", "plan", "show", "init", "show"])
        with self.assertRaises(Refusal):
            start.execute("apply", {})
        self.assertEqual(self.submissions, [f"https://app.terraform.io/api/v2/runs/{RUN}/actions/apply"])
        self.assertEqual(start.main("cleanup"), 0)
        self.assertFalse(self.reference.exists())

    @patch.object(start, "APPLY_ENABLED", True)
    def test_bad_dispatch_receipt_plan_or_provenance_cannot_apply(self):
        self.prepare_apply()
        for field, value in (("GITHUB_REF", "refs/tags/main"), ("GITHUB_RUN_ATTEMPT", "2"),
                             ("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_RUN_ID", "13"),
                             ("GITHUB_REPOSITORY", "other/repo"), ("GITHUB_WORKFLOW_REF", "other"),
                             ("START_RECEIPT", ""), ("APPLY_CONFIRMATION", "other"), ("TF_WORKSPACE", "other")):
            with patch.dict(os.environ, {field: value}), self.assertRaises(Refusal):
                start.execute("apply", {})
        receipt = json.loads(os.environ["START_RECEIPT"])
        for key in ("reference", "binding", "repository", "workflow", "attempt", "job", "sha", "workspace"):
            with patch.dict(os.environ, START_RECEIPT=json.dumps(dict(receipt, **{key: "other"}))):
                with self.assertRaises(Refusal):
                    start.execute("apply", {})
        for changes in ({"head": DEPLOYED}, {"status": "discarded"}, {"status": "applied"},
                        {"version": "sv-other"}, {"active": [{"attributes": {"status": "applying"}}]}):
            with patch.multiple(self, **changes), self.assertRaises(Refusal):
                start.execute("apply", {})
        with patch.object(time, "time", return_value=time.time() + 901), self.assertRaisesRegex(Refusal, "expired"):
            start.execute("apply", {})
        self.plan["resource_changes"][2]["change"]["actions"] = ["update"]
        with self.assertRaises(Refusal):
            start.execute("apply", {})
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_missing_or_substituted_reference_and_altered_plan_are_refused(self):
        self.prepare_apply()
        self.plan["timestamp"] = CANARY
        with self.assertRaisesRegex(Refusal, "changed"):
            start.execute("apply", {})
        self.plan.pop("timestamp")
        self.reference.write_text(self.reference.read_text().replace(RUN, "run-other"))
        with self.assertRaisesRegex(Refusal, "reference"):
            start.execute("apply", {})
        self.assertEqual(start.main("cleanup"), 0)
        with self.assertRaisesRegex(Refusal, "reference"):
            start.execute("apply", {})
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_saved_plan_without_optional_metadata_and_conflicting_modes(self):
        self.sparse_run = True
        self.prepare_apply()
        self.relations["input-state-version"] = {"links": {"related": CANARY}}
        for flags in ({"refresh": False}, {"refresh-only": True}, {"is-destroy": True}, {"save-plan": False},
                      {"auto-apply": True}, {"plan-only": True}, {"target-addrs": [POWER]},
                      {"replace-addrs": [POWER]}, {"actions": {"is-confirmable": False}},
                      {"status-timestamps": {"policy-override-at": stamp()}}):
            with patch.dict(self.flags, flags), self.assertRaises(Refusal):
                start.execute("apply", {})
        for relation, value in (("workspace", "ws-other"), ("configuration-version", "cv-other"),
                                ("plan", "plan-other"), ("input-state-version", "sv-other")):
            with patch.dict(self.relations, {relation: rel(value)}), self.assertRaises(Refusal):
                start.execute("apply", {})
        self.assertFalse(self.submissions)
        self.assertIn("HCP applied", start.execute("apply", {}))
        self.assertEqual(len(self.submissions), 1)

    def test_required_hcp_identity_is_named_without_leaking_response_details(self):
        self.relations["configuration-version"] = {"links": {"related": CANARY}}
        with patch("sys.stdout", new_callable=io.StringIO) as log:
            self.assertEqual(start.main("plan"), 1)
        self.assertIn("Missing HCP relationship (configuration-version)", log.getvalue())
        self.assertNotIn(CANARY, log.getvalue() + (self.folder / "summary").read_text())
        self.assertFalse((self.folder / "outputs").exists())
        self.assertFalse(self.submissions)

    def test_already_running_never_issues_receipt(self):
        self.runner["requested_state"] = "running"
        self.plan = fixture("running", self.runner)
        self.status = "planned_and_finished"
        self.assertIn("Already running", start.execute("plan", {}))
        self.assertFalse((self.folder / "outputs").exists())
        self.assertEqual(start.main("cleanup"), 0)
        self.assertFalse(list(self.folder.iterdir()))
        self.assertFalse(self.submissions)

    def use_project_volume(self):
        start.source_inventory.return_value = PROJECT_INVENTORY
        self.runner["requested_state"] = "running"
        self.plan = project_plan()

    def test_project_tag_refresh_with_timer_stop_has_a_safe_summary(self):
        self.use_project_volume()
        with patch("sys.stdout", new_callable=io.StringIO) as log:
            self.assertEqual(start.main("plan"), 0)
        summary = (self.folder / "summary").read_text()
        self.assertIn("Verified a tag-only refresh", summary)
        self.assertIn("Android power from stopped", summary)
        public = log.getvalue() + summary + (self.folder / "outputs").read_text()
        for private in (CANARY, VOLUME_ID, DEV_ID, TARGET, "c" * 40):
            self.assertNotIn(private, public)
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_project_default_tag_projection_and_exact_receipt(self):
        self.use_project_volume()
        old = self.plan["resource_drift"][1]["change"]["before"]["ebs_block_device"][0]
        old["tags_all"]["DeploymentRevision"] = DEPLOYED
        old["tags"] = dict(old["tags_all"])
        self.prepare_apply()
        old["tags"].pop("ManagedBy")  # Another valid projection, different receipt.
        with self.assertRaisesRegex(Refusal, "changed"):
            start.execute("apply", {})
        self.assertFalse(self.submissions)
        old["tags"] = dict(old["tags_all"])
        self.assertIn("HCP applied", start.execute("apply", {}))
        self.assertEqual(len(self.submissions), 1)

    def test_non_tag_device_drift_or_untrusted_field_never_issues_receipt(self):
        for key, value in (("volume_id", CANARY), ("device_name", CANARY), ("encrypted", False),
                           ("volume_size", 40), ("kms_key_id", "other"), ("iops", 1000),
                           ("throughput", 250), ("volume_type", "gp2"), ("snapshot_id", CANARY),
                           ("delete_on_termination", True), (CANARY, CANARY)):
            with self.subTest(field=key):
                self.assertEqual(start.main("cleanup"), 0)
                self.use_project_volume()
                self.plan["resource_drift"][1]["change"]["before"]["ebs_block_device"][0][key] = value
                with self.assertRaisesRegex(Refusal, "non-tag drift") as refusal:
                    start.execute("plan", {})
                reason = str(refusal.exception)
                self.assertIn(key if key != CANARY else "unlisted field", reason)
                self.assertNotIn(CANARY, reason)
        self.assertFalse((self.folder / "outputs").exists())
        self.assertEqual(start.main("cleanup"), 0)
        self.assertFalse(list(self.folder.iterdir()))
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_project_mismatch_or_real_writes_block_confirmation(self):
        def set_noop(change, **values):
            for side in ("before", "after"):
                change[side].update(values)

        self.use_project_volume()
        self.prepare_apply()
        for mutation in (
            lambda p, d, h, v, a: d["before"]["ebs_block_device"].clear(),
            lambda p, d, h, v, a: d["after"]["ebs_block_device"].append({}),
            lambda p, d, h, v, a: d["before"].update(id=TARGET),
            lambda p, d, h, v, a: d["before"]["ebs_block_device"][0]["tags_all"].update(Name="other"),
            lambda p, d, h, v, a: d["before"]["ebs_block_device"][0]["tags"].update(extra=CANARY),
            lambda p, d, h, v, a: d["before"]["ebs_block_device"][0].pop("tags_all"),
            lambda p, d, h, v, a: d.update(after_unknown={"ebs_block_device": [True]}),
            lambda p, d, h, v, a: p["resource_drift"].append(copy.deepcopy(p["resource_drift"][1])),
            lambda p, d, h, v, a: p["resource_drift"].append(resource(PROJECTS, {}, v["before"])),
            lambda p, d, h, v, a: p["output_changes"].pop("data_volume_id"),
            lambda p, d, h, v, a: p["output_changes"].update(instance_id=change(TARGET, TARGET)),
            lambda p, d, h, v, a: h.update(actions=["update"]),
            lambda p, d, h, v, a: v.update(actions=["update"]),
            lambda p, d, h, v, a: a.update(actions=["delete", "create"]),
            lambda p, d, h, v, a: set_noop(a, force_detach=True),
            lambda p, d, h, v, a: set_noop(a, instance_id=TARGET),
            lambda p, d, h, v, a: set_noop(a, device_name=CANARY),
            lambda p, d, h, v, a: set_noop(v, encrypted=False),
            lambda p, d, h, v, a: set_noop(v, id=CANARY),
            lambda p, d, h, v, a: set_noop(v, size=40),
            lambda p, d, h, v, a: set_noop(v, tags_all=dict(v["before"]["tags_all"], DeploymentRevision=SHA)),
            lambda p, d, h, v, a: v["after"]["tags"].update(Name="other"),
            lambda p, d, h, v, a: d["before"]["ebs_block_device"][0]["tags_all"].update(DeploymentRevision=CANARY),
        ):
            with self.subTest(line=mutation.__code__.co_firstlineno):
                self.plan = project_plan()
                mutation(self.plan, self.plan["resource_drift"][1]["change"],
                         *(e["change"] for e in self.plan["resource_changes"][2:]))
                with self.assertRaises(Refusal) as refusal:
                    start.execute("apply", {})
                self.assertNotIn(CANARY, str(refusal.exception))
        self.assertFalse(self.submissions)

    def test_timer_stop_and_dev_host_drift_with_only_one_proposed_update(self):
        # The trial log reported these two observations but no field names.
        # Use a synthetic host change. The normal shutdown must not be blamed.
        self.runner["requested_state"] = "running"
        self.plan = fixture(runner=self.runner)
        stopped = self.plan["resource_changes"][1]["change"]["before"]
        refreshed = self.plan["resource_changes"][2]["change"]["before"]
        self.plan["resource_drift"] = [
            resource(POWER, dict(stopped, state="running"), stopped),
            resource(HOST, {"tags": {"Name": CANARY}}, refreshed),
        ]
        with self.assertRaisesRegex(Refusal, "Unexpected resource drift") as refusal:
            start.execute("plan", {})
        reason = str(refusal.exception)
        self.assertIn(HOST + " (tags)", reason)
        self.assertNotIn(POWER, reason)
        self.assertNotIn(CANARY, reason)
        self.assertFalse((self.folder / "outputs").exists())
        self.assertEqual(start.main("cleanup"), 0)
        self.assertFalse(list(self.folder.iterdir()))
        self.assertFalse(self.submissions)

    def test_plan_drift_reports_only_public_labels_and_never_issues_receipt(self):
        self.plan["resource_drift"] = [
            resource(HOST, {"tags": {}}, {"tags": {CANARY: TARGET}, CANARY: ACCOUNT}),
            resource(INSTANCE, {"id": TARGET, "root_block_device": []},
                     {"id": TARGET, "root_block_device": [{"volume_id": CANARY}]}),
        ]
        with patch("sys.stdout", new_callable=io.StringIO) as log:
            self.assertEqual(start.main("plan"), 1)
        for message in (log.getvalue(), (self.folder / "summary").read_text()):
            self.assertIn(HOST + " (tags, unlisted field)", message)
            self.assertIn(INSTANCE + " (root_block_device)", message)
            self.assertIn("Inspect the HCP run", message)
            for secret in (CANARY, TARGET, ACCOUNT):
                self.assertNotIn(secret, message)
        self.assertFalse((self.folder / "outputs").exists())
        self.assertFalse(self.submissions)

    @patch.object(start, "APPLY_ENABLED", True)
    def test_drift_refusals_distinguish_untrusted_address_action_and_identity(self):
        self.prepare_apply()
        for entry, reason in (
            (resource("aws_instance." + CANARY, {}, {"id": TARGET}), "outside the deployed inventory"),
            (dict(resource(POWER, {}, {}), change={"actions": ["delete"]}), "Unexpected drift action"),
            (resource(POWER, {"id": TARGET}, {"id": CANARY}), "inconsistent with the retained instance ID"),
            (resource(POWER, {"id": TARGET, "state": "stopped"},
                      {"id": TARGET, "state": "running"}), "outside a routine Android shutdown"),
        ):
            with self.subTest(reason=reason):
                self.plan["resource_drift"] = [entry]
                with self.assertRaisesRegex(Refusal, reason) as refusal:
                    start.execute("apply", {})
                self.assertNotIn(CANARY, str(refusal.exception))
                self.assertNotIn(TARGET, str(refusal.exception))
        self.assertFalse(self.submissions)

    def test_ordinary_apply_overtaken_during_tests(self):
        os.environ["GITHUB_WORKFLOW_REF"] = f"{api.REPO}/.github/workflows/terraform-dev-host.yml@refs/heads/main"
        self.assertIn("ready", start.execute("guard-ordinary-apply", {}))
        self.deploy_time = stamp()
        with self.assertRaisesRegex(Refusal, "during checks"):
            start.execute("guard-ordinary-apply", {})

    @patch.object(start, "APPLY_ENABLED", True)
    def test_state_outputs_can_lag_the_apply(self):
        self.prepare_apply()
        original = api.current_state
        pending = [True]

        def state(ws):
            if self.submissions and pending:
                pending.pop()
                raise api.OutputsPending()
            return original(ws)

        with patch.object(api, "current_state", side_effect=state), patch.object(time, "sleep"):
            self.assertIn("HCP applied", start.execute("apply", {}))
        self.assertEqual(len(self.submissions), 1)
        self.assertEqual(pending, [])

    @patch.object(start, "APPLY_ENABLED", True)
    def test_unresolved_confirmation_has_deadline_and_no_resubmission(self):
        self.prepare_apply()
        with patch.object(api, "confirm_run", side_effect=TimeoutError) as submit, \
                patch.object(time, "monotonic", side_effect=[0, 1, 421]), patch.object(time, "sleep"):
            with self.assertRaisesRegex(Refusal, "uncertain"):
                start.execute("apply", {})
            submit.assert_called_once_with(RUN)

    def test_api_errors_fail_closed_without_printing_diagnostics(self):
        for failure in (TimeoutError(CANARY), PermissionError(CANARY), ValueError(CANARY)):
            self.http.side_effect = failure
            with patch("sys.stdout", new_callable=io.StringIO) as log:
                self.assertEqual(start.main("plan"), 1)
            self.assertNotIn(CANARY, log.getvalue() + (self.folder / "summary").read_text())
        self.assertFalse(self.submissions)


class TransportTests(unittest.TestCase):
    def test_only_uncertain_confirmation_requests_trigger_reconciliation(self):
        for confirm, code, failure in ((True, 502, OSError), (True, 403, Refusal), (False, 503, Refusal)):
            with self.subTest(confirm=confirm, code=code), patch.object(urllib.request, "build_opener") as build:
                url = "https://invalid.example/confirm"
                client = build.return_value
                client.open.side_effect = urllib.error.HTTPError(url, code, CANARY, {}, None)
                with self.assertRaises(failure) as error:
                    api.request(url, CANARY, confirm=confirm)
                self.assertNotIn(CANARY, str(error.exception))
                self.assertEqual(client.open.call_count, 1)

    def test_duplicate_keys_and_untrusted_redirects(self):
        with self.assertRaises(Refusal):
            api.parse(b'{"sha":0,"sha":1}')
        with patch.object(urllib.request, "build_opener") as build:
            client = build.return_value
            error = urllib.error.HTTPError("https://api.github.com", 302, "redirect",
                                           {"Location": "https://invalid.example/token"}, None)
            client.open.side_effect = error
            with self.assertRaises(Refusal):
                api.request("https://api.github.com", CANARY)
            self.assertEqual(client.open.call_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
