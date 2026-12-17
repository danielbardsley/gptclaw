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
        require(env["GITHUB_RUN_ATTEMPT"] == "1", "Dispatch a fresh start instead of rerunning a job.")
        require(env.get("APPLY_CONFIRMATION") == api.WORKSPACE,
                "Enter gptclaw-dev-host to confirm the Android start.")
        if mode == "apply":
            require(APPLY_ENABLED, "Start apply is disabled pending reviewed activation.")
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


def plan_reference(job):
    return Path(os.environ["RUNNER_TEMP"]) / ("android-start-" + job) / "start.tfplan"


def remote_plan(sha, deployed, org, ws, record, bookmark, receipt):
    # HCP retains the actual plan. Only its small reference lives between
    # steps on this runner. Each step gets a fresh CLI home and its own token.
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as tmp:
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "TF_DATA_DIR": tmp + "/data",
               "TF_CLOUD_ORGANIZATION": org, "TF_WORKSPACE": api.WORKSPACE,
               "TF_TOKEN_app_terraform_io": os.environ["HCP_TOKEN"], "TF_INPUT": "false",
               "TF_IN_AUTOMATION": "true", "CHECKPOINT_DISABLE": "1"}

        def terraform(*args, **inputs):
            record["stage"] = "terraform " + args[0]
            return subprocess.run(["terraform", *args], cwd=TF_ROOT, env={**env, **inputs},
                                  capture_output=True, check=True, timeout=420).stdout

        terraform("init", "-input=false", "-lockfile=readonly")
        if receipt is None:
            require(api.workspace(org, VERSION) == ws, "Workspace changed during initialization.")
            api.require_idle(ws)
            current_main(sha)
            bookmark.parent.mkdir(mode=0o700)
            terraform("plan", "-input=false", "-out=" + str(bookmark),
                      TF_VAR_android_runner_state="running", TF_VAR_android_key_rotation="none",
                      TF_VAR_deployment_revision=deployed)
        record["stage"] = "saved plan reference"
        require(not bookmark.parent.is_symlink() and bookmark.is_file()
                and not bookmark.is_symlink() and bookmark.stat().st_size < 1024,
                "Missing or invalid HCP saved plan reference.")
        ref = api.parse(bookmark.read_bytes())
        reference = digest(ref)
        if receipt is not None:
            require(reference == receipt.get("reference"), "Saved plan reference changed between steps.")
        require(ref["remote_plan_format"] == 1 and ref["hostname"] == "app.terraform.io",
                "Unexpected plan location.")
        record["run"] = api.resource_id(ref["run_id"], "run")
        return api.parse(terraform("show", "-json", str(bookmark))), reference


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
    except (OSError, http.client.HTTPException):
        pass
    deadline = time.monotonic() + 420
    while time.monotonic() < deadline:
        try:
            status = api.checked_run(run_id, ws)["attributes"]["status"]
            if status == "applied":
                state = api.current_state(ws)
                if api.relationship(state, "run", "run") == run_id:
                    state_id, rev, current = api.deployment(ws)
                    require(state_id == state["id"] and deployed == rev
                            and current == dict(runner, requested_state="running"),
                            "Applied run needs retained identity verification.")
                    return ("HCP applied the Android start. Shutdown is scheduled four hours after boot. "
                            "Verify Android readiness from forge-dev.")
            else:
                require(status in ("confirmed", "apply_queued", "applying", "planned_and_saved"),
                        "Start did not complete. Review this HCP run before another operation.")
        except (OSError, http.client.HTTPException, api.OutputsPending):
            pass
        time.sleep(5)
    raise Refusal("Start outcome uncertain. Reconcile this HCP run before any further action.")


def execute(mode, record):
    require(mode in ("preflight", "plan", "apply", "guard-ordinary-plan", "guard-ordinary-apply"),
            "Invalid workflow operation.")
    record["stage"] = "dispatch verification"
    authorize(mode)
    if mode == "preflight":
        return "Start authorized."
    env = os.environ
    sha, org = env["GITHUB_SHA"], env["TF_CLOUD_ORGANIZATION"]
    record["stage"] = "workspace verification"
    ws = api.workspace(org, VERSION)
    api.require_idle(ws)
    if mode.startswith("guard-ordinary-"):
        return guard_ordinary(mode, ws)

    record["stage"] = "deployment lookup"
    state, deployed, runner = api.deployment(ws)
    record["stage"] = "deployed configuration check"
    inventory = source_inventory(sha, deployed)
    record["deployed"] = deployed

    # The receipt is passed directly to the next step. No public artifact,
    # operator-supplied run ID or separate workflow dispatch.
    job = env["GITHUB_RUN_ID"]
    receipt = None
    if mode == "apply":
        record["stage"] = "start receipt"
        receipt = api.parse(env.get("START_RECEIPT") or "{}")
        require(receipt.get("job") == job and receipt.get("sha") == sha
                and receipt.get("attempt") == 1 and receipt.get("workflow") == api.WORKFLOW
                and receipt.get("repository") == api.REPO and receipt.get("workspace") == api.WORKSPACE,
                "Missing or foreign start receipt.")

    plan, reference = remote_plan(sha, deployed, org, ws, record, plan_reference(job), receipt)
    record["stage"] = "start-only plan inspection"
    binding = inspect_plan(plan, deployed, runner, inventory, VERSION)
    if any(entry["address"] == HOST for entry in plan.get("resource_drift", [])):
        record["project_tags_verified"] = True
    record["stage"] = "state freshness check"
    require(api.current_state(ws)["id"] == state, "State changed during the start.")
    if binding is None:
        require(mode == "plan", "An already-running instance cannot be applied.")
        return "Already running. The four-hour shutdown timer is unchanged."

    run_id = record["run"]
    record["stage"] = "HCP saved run verification"
    config, plan_ref = api.saved_run(run_id, ws, state)
    created = int(time.time()) if mode == "plan" else receipt["created"]
    expected = {"job": job, "attempt": 1, "sha": sha, "repository": api.REPO,
                "workflow": api.WORKFLOW, "workspace": api.WORKSPACE, "created": created,
                "reference": reference,
                "binding": digest([org, ws, state, deployed, run_id, config, plan_ref, binding, plan])}
    if mode == "plan":
        with open(env["GITHUB_OUTPUT"], "a") as output:
            print("receipt=" + json.dumps(expected, separators=(",", ":")), file=output)
        return "Verified the only proposed change is Android power from stopped to running."

    require(digest(receipt) == digest(expected), "The inspected plan or deployment changed between steps.")
    record["stage"] = "final workspace check"
    require(api.workspace(org, VERSION) == ws, "Workspace identity changed.")
    api.require_idle(ws)
    current_main(sha)
    require(0 <= time.time() - created <= REVIEW_SECONDS, "Start plan expired. Dispatch a fresh start.")
    record["stage"] = "HCP start confirmation"
    record["submitted"] = True
    return submit_once(run_id, ws, deployed, runner)


def main(mode):
    if mode == "cleanup":
        job = os.environ["GITHUB_RUN_ID"]
        if not re.fullmatch("[1-9][0-9]{0,19}", job):
            return 1
        bookmark = plan_reference(job)
        if bookmark.parent.is_dir() and not bookmark.parent.is_symlink():
            bookmark.unlink(missing_ok=True)
            bookmark.parent.rmdir()
        return 0
    started = time.monotonic()
    record = {}
    success = False
    try:
        result = execute(mode, record)
        success = True
    except Refusal as exc:
        result = str(exc)
    except Exception as exc:
        # Report the failing stage, never raw exceptions or plan contents.
        result = f"Could not complete {record.get('stage', 'the operation')} ({type(exc).__name__})."
    if record.get("project_tags_verified"):
        result = ("Verified a tag-only refresh of aws_instance.dev_host.ebs_block_device. "
                  "No host, volume or attachment changes proposed. " + result)
    if not success:
        if record.get("submitted"):
            result += " Check this run in HCP. Do not retry an uncertain start."
        else:
            result += " No apply submitted. Review the tested development host workflow."
    if not success or mode != "preflight":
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
