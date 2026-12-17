#!/usr/bin/env python3
"""Protected GitHub Actions entry point for starting an existing Android runner."""

import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from lib import android_start_api as api
from lib.android_start_plan import HOST, Refusal, digest, inspect_plan, require

ROOT = Path(__file__).resolve().parents[1]
TF_ROOT = ROOT / "infra/dev-host"
VERSION = (TF_ROOT / ".terraform-version").read_text().strip()

# SPEC-053 T5: change only by reviewed code after a protected compatibility plan.
APPLY_ENABLED = False
REVIEW_SECONDS = 15 * 60


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          timeout=30, check=True, text=True).stdout.strip()


def current_main(sha):
    require(re.fullmatch("[a-f0-9]{40}", sha) and git("rev-parse", "HEAD") == sha
            and api.github("git/ref/heads/main")["object"]["sha"] == sha,
            "Dispatch a fresh operation from current main.")


def authorize(mode):
    env = os.environ
    ordinary = mode.startswith("guard-ordinary-")
    workflow = ".github/workflows/terraform-dev-host.yml" if ordinary else api.WORKFLOW
    require(env["GITHUB_EVENT_NAME"] == "workflow_dispatch" and env["GITHUB_REPOSITORY"] == api.REPO
            and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_WORKFLOW_REF"] == f"{api.REPO}/{workflow}@refs/heads/main"
            and re.fullmatch("[1-9][0-9]{0,19}", env["GITHUB_RUN_ID"]),
            "Only a manual dispatch of the reviewed main workflow is allowed.")
    if not ordinary:
        require(env["GITHUB_RUN_ATTEMPT"] == "1" and env["START_OPERATION"] == mode,
                "Invalid operation or rerun. Create a fresh dispatch.")
        plan_id, confirmation = env["PLAN_RUN_ID"], env["APPLY_CONFIRMATION"]
        if mode == "plan":
            require(not plan_id and not confirmation, "Leave apply fields empty for a plan.")
        else:
            require(mode == "apply" and re.fullmatch("[1-9][0-9]{0,19}", plan_id)
                    and confirmation == api.WORKSPACE,
                    "Supply the reviewed GitHub plan run ID and exact confirmation.")
            require(APPLY_ENABLED, "Start apply is disabled pending protected plan verification (SPEC-053 T5).")
    current_main(env["GITHUB_SHA"])


def source_inventory(sha, deployed):
    require(re.fullmatch("[a-f0-9]{40}", deployed), "Missing deployed revision.")
    git("merge-base", "--is-ancestor", deployed, sha)
    require(git("rev-parse", deployed + ":infra/dev-host") == git("rev-parse", sha + ":infra/dev-host")
            and not git("status", "--porcelain", "--ignored", "--", "infra/dev-host"),
            "Development infrastructure differs from the deployed revision.")
    source = (TF_ROOT / "android-runner.tf").read_text()
    require(re.search(r"^    prevent_destroy = true$", source, re.M)
            and "ignore_changes = [ami, user_data_base64, associate_public_ip_address]" in source,
            "Android lifecycle guards require review.")
    # This root has no modules, counted resources or for_each instances. New
    # resource shapes require explicit review before this route can handle them.
    return {f"{kind}.{name}" for path in TF_ROOT.glob("*.tf")
            for kind, name in re.findall(r'^resource "(\w+)" "(\w+)" \{', path.read_text(), re.M)}


def remote_plan(sha, deployed, org, ws, record):
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as tmp:
        bookmark = Path(tmp) / "start.tfplan"
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "TF_DATA_DIR": tmp + "/data",
               "TF_CLOUD_ORGANIZATION": org, "TF_WORKSPACE": api.WORKSPACE,
               "TF_TOKEN_app_terraform_io": os.environ["HCP_TOKEN"], "TF_INPUT": "false",
               "TF_IN_AUTOMATION": "true", "CHECKPOINT_DISABLE": "1"}

        def terraform(*args, **inputs):
            return subprocess.run(["terraform", *args], cwd=TF_ROOT, env={**env, **inputs},
                                  capture_output=True, check=True, timeout=420).stdout

        terraform("init", "-input=false", "-lockfile=readonly")
        require(api.workspace(org, VERSION) == ws, "Workspace changed during initialization.")
        api.require_idle(ws)
        current_main(sha)
        terraform("plan", "-input=false", "-out=" + str(bookmark),
                  TF_VAR_android_runner_state="running", TF_VAR_android_key_rotation="none",
                  TF_VAR_deployment_revision=deployed)
        require(bookmark.stat().st_size < 1024, "Not an HCP saved plan reference.")
        ref = api.parse(bookmark.read_bytes())
        require(ref["remote_plan_format"] == 1 and ref["hostname"] == "app.terraform.io",
                "Unexpected plan location.")
        record["run"] = api.resource_id(ref["run_id"], "run")
        return api.parse(terraform("show", "-json", str(bookmark)))


def guard_ordinary(mode, ws):
    if mode == "guard-ordinary-apply":
        dispatch = api.github("actions/runs/" + os.environ["GITHUB_RUN_ID"])
        state = api.current_state(ws)
        require(api.timestamp(state["attributes"]["created-at"]) < api.timestamp(dispatch["created_at"]),
                "Workspace changed during checks. Review a new tested plan before applying.")
    current_main(os.environ["GITHUB_SHA"])
    return "Workspace ready for the tested operation."


def submit_once(run_id, ws, deployed, runner):
    # The POST may have succeeded even if the response was lost. Only read
    # this run afterwards. HCP, not a local retry loop, owns the transition.
    try:
        api.confirm_run(run_id)
    except (OSError, http.client.HTTPException, Refusal):
        pass
    deadline = time.monotonic() + 420
    while time.monotonic() < deadline:
        try:
            run = api.hcp("runs/" + run_id)["data"]
            require(run["id"] == run_id and api.relationship(run, "workspace", "ws") == ws,
                    "Unexpected HCP response while reconciling the start.")
            status = run["attributes"]["status"]
            if status == "applied":
                state = api.current_state(ws)
                if api.relationship(state, "run", "run") == run_id:
                    state_id, rev, current = api.deployment(ws)
                    require(state_id == state["id"] and deployed == rev
                            and current == dict(runner, requested_state="running"),
                            "Applied run needs retained identity verification.")
                    return "HCP applied the retained start. Verify private SSH, timer and Android boot from forge-dev."
            else:
                require(status in ("confirmed", "apply_queued", "applying", "planned_and_saved"),
                        "Start did not complete. Review this HCP run before another operation.")
        except (OSError, http.client.HTTPException, api.OutputsPending):
            pass
        time.sleep(5)
    raise Refusal("Start outcome uncertain. Reconcile this HCP run before any further action.")


def execute(mode, record):
    operation = mode.removeprefix("preflight-")
    require(operation in ("plan", "apply", "guard-ordinary-plan", "guard-ordinary-apply"),
            "Invalid workflow operation.")
    authorize(operation)
    if mode.startswith("preflight-"):
        return "Dispatch authorized."
    env = os.environ
    sha, org = env["GITHUB_SHA"], env["TF_CLOUD_ORGANIZATION"]
    ws = api.workspace(org, VERSION)
    api.require_idle(ws)
    if mode.startswith("guard-ordinary-"):
        return guard_ordinary(mode, ws)

    state, deployed, runner = api.deployment(ws)
    inventory = source_inventory(sha, deployed)
    record["deployed"] = deployed
    if mode == "plan":
        plan_id = int(env["GITHUB_RUN_ID"])
        plan = remote_plan(sha, deployed, org, ws, record)
    else:
        plan_id = int(env["PLAN_RUN_ID"])
        receipt = api.read_receipt(plan_id, sha)
        created = receipt["created_at"]
        record["run"] = api.resource_id(receipt["hcp_run"], "run")
        # Verify HCP workspace and state before reading sensitive plan data.
        config, plan_ref = api.saved_run(record["run"], ws, state, start=True)
        plan = api.hcp(f"runs/{record['run']}/plan/json-output")

    binding = inspect_plan(plan, deployed, runner, inventory, VERSION)
    run_id = record["run"]
    if mode == "plan":
        if any(entry["address"] == HOST for entry in plan.get("resource_drift", [])):
            record["project_tags_verified"] = True
        config, plan_ref = api.saved_run(run_id, ws, state, start=binding is not None)
        created = datetime.now(timezone.utc).isoformat()
    require(api.current_state(ws)["id"] == state, "State changed since the start plan.")
    if binding is None:
        require(mode == "plan", "An already-running instance cannot be applied.")
        return "Already running. No apply needed. Verify Android readiness from forge-dev."

    expected = {"schema": 1, "repository": api.REPO, "workflow": api.WORKFLOW,
                "run_id": plan_id, "attempt": 1, "sha": sha, "deployment": deployed,
                "workspace": api.WORKSPACE, "hcp_run": run_id, "created_at": created,
                "binding": digest([org, ws, state, config, plan_ref, binding])}
    if mode == "plan":
        with (Path(env["RUNNER_TEMP"]) / api.RECEIPT).open("x") as receipt_file:
            receipt_file.write(json.dumps(expected))
        with open(env["GITHUB_OUTPUT"], "a") as output:
            print("eligible=true", file=output)
        next_step = (f"After review, dispatch apply with plan run ID {plan_id} within 15 minutes."
                     if APPLY_ENABLED else "Apply remains disabled for the SPEC-053 compatibility trial.")
        return "Only Android stopped → running. Review the HCP plan. " + next_step

    require(digest(receipt) == digest(expected), "Plan receipt does not match the reviewed operation.")
    api.check_latest(plan_id, sha)
    require(api.workspace(org, VERSION) == ws, "Workspace identity changed.")
    api.require_idle(ws)
    current_main(sha)
    require(0 <= time.time() - api.timestamp(created) <= REVIEW_SECONDS,
            "Plan review expired. Request a fresh start plan.")
    record["submitted"] = True
    return submit_once(run_id, ws, deployed, runner)


def main(mode):
    started = time.monotonic()
    record = {}
    success = False
    try:
        result = execute(mode, record)
        success = True
    except Refusal as exc:
        result = str(exc)
    except Exception:
        # Exception text may include plan data, signed URLs or credentials.
        result = "Cannot verify deployment metadata, checkout or Terraform result."
    if record.get("project_tags_verified"):
        result = ("Verified a tag-only refresh of aws_instance.dev_host.ebs_block_device. "
                  "No host, volume or attachment changes proposed. " + result)
    if not success:
        if record.get("submitted"):
            result += " Check this run in HCP. Do not retry an uncertain start."
        else:
            result += " No apply submitted. Review the tested development host workflow."
    if not success or not mode.startswith("preflight-"):
        env = os.environ
        summary = [f"## Development host — {mode}", result,
                   f"Actor {env['GITHUB_ACTOR']} · revision {env['GITHUB_SHA']}",
                   f"[GitHub run](https://github.com/{api.REPO}/actions/runs/{env['GITHUB_RUN_ID']})",
                   f"Operation elapsed {time.monotonic() - started:.1f}s"]
        if "deployed" in record:
            summary.append("Deployment revision " + record["deployed"])
        if "run" in record:
            summary.append(f"[HCP run](https://app.terraform.io/app/{env['TF_CLOUD_ORGANIZATION']}/"
                           f"{api.WORKSPACE}/runs/{record['run']})")
        with open(env["GITHUB_STEP_SUMMARY"], "a") as output:
            print("\n\n".join(summary), file=output)
    print(result)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
