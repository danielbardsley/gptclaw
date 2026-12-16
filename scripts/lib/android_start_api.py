"""Small HTTPS clients for SPEC-053. Never print response bodies, URLs or errors."""

import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from urllib.parse import urlsplit

from .android_start_plan import Refusal, require

REPO = "danielbardsley/gptclaw"
WORKFLOW = ".github/workflows/android-runner-start.yml"
WORKSPACE = "gptclaw-dev-host"
RECEIPT = "android-start.json"
MAX_JSON = 16 * 1024 * 1024


def timestamp(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None, "Missing timestamp offset.")
    return dt.timestamp()


def parse(raw):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), "Duplicate JSON field.")
        return obj

    return json.loads(raw, object_pairs_hook=unique)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, token, *, confirm=False, download=False, limit=MAX_JSON):
    require(token, "Missing protected credential.")
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/vnd.api+json"}
    client = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, data=b"{}" if confirm else None, headers=headers)
    try:
        response = client.open(req, timeout=20)
    except urllib.error.HTTPError as error:
        # Never send a bearer token to signed object storage, or follow a POST.
        if confirm or not download or error.code not in (302, 307):
            raise Refusal("Remote API request refused.") from None
        location = error.headers["Location"]
        dest = urlsplit(location)
        require(dest.scheme == "https" and not dest.username and dest.port in (None, 443)
                and dest.hostname.endswith((".terraform.io", ".amazonaws.com",
                                            ".blob.core.windows.net", ".githubusercontent.com")),
                "Unrecognized download destination.")
        response = client.open(location, timeout=20)
    with response:
        require(response.status == (202 if confirm else 200), "Unexpected remote response.")
        data = response.read(limit + 1)
        require(len(data) <= limit, "Remote response too large.")
        return data


def github(path):
    return parse(request(f"https://api.github.com/repos/{REPO}/{path}", os.environ["GH_TOKEN"]))


def hcp(path):
    return parse(request("https://app.terraform.io/api/v2/" + path, os.environ["HCP_TOKEN"],
                         download=path.endswith("/plan/json-output")))


def confirm_run(run_id):
    request(f"https://app.terraform.io/api/v2/runs/{run_id}/actions/apply",
            os.environ["HCP_TOKEN"], confirm=True)


def check_latest(plan_id, sha):
    # This workflow has only dispatches. Do not query status checks or CI runs.
    runs = github("actions/workflows/android-runner-start.yml/runs"
                  "?branch=main&event=workflow_dispatch&per_page=100")["workflow_runs"]
    plan, = [r for r in runs if r["id"] == plan_id]
    require(plan["repository"]["full_name"] == plan["head_repository"]["full_name"] == REPO
            and plan["event"] == "workflow_dispatch" and plan["head_branch"] == "main"
            and plan["path"] == WORKFLOW and plan["head_sha"] == sha
            and plan["status"] == "completed" and plan["conclusion"] == "success"
            and plan["run_attempt"] == 1 and plan["display_title"] == "Android start / plan",
            "Expected a successful first-attempt start plan on current main.")
    require(not any(r["run_number"] > plan["run_number"]
                    and r["display_title"] == "Android start / plan" for r in runs),
            "A newer Android plan supersedes this one.")
    return plan


def read_receipt(plan_id, sha):
    plan = check_latest(plan_id, sha)
    result = github(f"actions/runs/{plan_id}/artifacts")
    require(result["total_count"] == 1, "Expected exactly one plan receipt.")
    artifact, = result["artifacts"]
    require(artifact["name"] == "android-start" and artifact["expired"] is False
            and artifact["workflow_run"]["id"] == plan_id
            and artifact["workflow_run"]["head_sha"] == sha
            and type(artifact["id"]) is int and 0 < artifact["size_in_bytes"] <= 16384,
            "Missing, expired or foreign plan receipt.")
    url = f"https://api.github.com/repos/{REPO}/actions/artifacts/{artifact['id']}/zip"
    blob = request(url, os.environ["GH_TOKEN"], download=True, limit=16384)
    require("sha256:" + hashlib.sha256(blob).hexdigest() == artifact["digest"],
            "Receipt archive digest mismatch.")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        item, = archive.infolist()
        require(item.filename == RECEIPT and 0 < item.file_size <= 4096,
                "Unexpected receipt contents.")
        receipt = parse(archive.read(item))
    # GitHub timestamps have second precision, unlike the receipt.
    require(timestamp(plan["created_at"]) <= timestamp(receipt["created_at"])
            < timestamp(plan["updated_at"]) + 1, "Receipt time does not match the plan job.")
    return receipt


def resource_id(value, prefix):
    require(re.fullmatch(prefix + r"-[A-Za-z0-9]{1,64}", value), "Invalid HCP resource identity.")
    return value


def relationship(obj, key, prefix):
    return resource_id(obj["relationships"][key]["data"]["id"], prefix)


def workspace(org, version):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", org) and os.environ["TF_WORKSPACE"] == WORKSPACE,
            "Wrong HCP organization or workspace.")
    data = hcp(f"organizations/{org}/workspaces/{WORKSPACE}")["data"]
    attrs = data["attributes"]
    require(attrs["name"] == WORKSPACE and attrs["execution-mode"] == "remote"
            and attrs["auto-apply"] is False and attrs["locked"] is False
            and attrs["terraform-version"] == version and not attrs.get("vcs-repo")
            and not attrs.get("working-directory"), "Workspace configuration or lock prevents deployment.")
    return resource_id(data["id"], "ws")


def require_idle(ws):
    pending = hcp(f"workspaces/{ws}/runs?filter%5Bstatus_group%5D=non_final&page%5Bsize%5D=100")
    require(not pending["meta"]["pagination"]["next-page"]
            and all(run["attributes"]["status"] == "planned_and_saved"
                    and run["attributes"]["save-plan"] is True for run in pending["data"]),
            "Unresolved HCP operation. Reconcile it before proceeding.")


class OutputsPending(Refusal):
    """HCP is still deriving outputs from the new state version."""


def current_state(ws):
    state = hcp(f"workspaces/{ws}/current-state-version")["data"]
    resource_id(state["id"], "sv")
    if state["attributes"]["resources-processed"] is not True:
        raise OutputsPending("State outputs not ready.")
    return state


def deployment(ws):
    state = current_state(ws)
    run_id = relationship(state, "run", "run")
    applied = hcp(f"runs/{run_id}")["data"]
    require(applied["id"] == run_id and applied["attributes"]["status"] == "applied"
            and relationship(applied, "workspace", "ws") == ws, "Missing successful deployment.")
    result = hcp(f"state-versions/{state['id']}/outputs?page%5Bsize%5D=100")
    require(not result["meta"]["pagination"]["next-page"], "Incomplete deployment outputs.")
    outputs = {}
    for entry in result["data"]:
        a = entry["attributes"]
        name = a["name"]
        if name in ("android_runner", "deployment_revision", "android_key_rotation"):
            require(name not in outputs and a["sensitive"] is False, "Ambiguous deployment outputs.")
            outputs[name] = a["value"]
    require(outputs.get("android_key_rotation") is None, "Resolve the pending key handoff first.")
    return state["id"], outputs["deployment_revision"], outputs["android_runner"]


def saved_run(run_id, ws, state, *, start):
    run = hcp(f"runs/{run_id}")["data"]
    a = run["attributes"]
    require(run["id"] == run_id and relationship(run, "workspace", "ws") == ws
            and relationship(run, "input-state-version", "sv") == state
            and a["save-plan"] is True and a["refresh"] is True
            and all(a[k] is False for k in ("refresh-only", "is-destroy", "auto-apply", "plan-only"))
            and not any(a.get(k) for k in ("target-addrs", "replace-addrs", "invoke-action-addrs"))
            and not any("override" in k and v for k, v in a["status-timestamps"].items()),
            "Wrong HCP run, mode, policy history or state version.")
    expected = "planned_and_saved" if start else "planned_and_finished"
    require(a["status"] == expected and a["actions"]["is-confirmable"] is start
            and a["has-changes"] is start, "HCP plan is stale, already used or not ready.")
    return relationship(run, "configuration-version", "cv"), relationship(run, "plan", "plan")
