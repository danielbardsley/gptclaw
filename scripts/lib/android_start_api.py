"""Small HTTPS clients for SPEC-053. Never print response bodies, URLs or errors."""

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime

from .android_start_plan import Refusal, require

REPO = "danielbardsley/gptclaw"
WORKFLOW = ".github/workflows/android-runner-start.yml"
WORKSPACE = "gptclaw-dev-host"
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


def request(url, token, *, confirm=False):
    require(token, "Missing protected credential.")
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/vnd.api+json"}
    client = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, data=b"{}" if confirm else None, headers=headers)
    try:
        response = client.open(req, timeout=20)
    except urllib.error.HTTPError as error:
        # An upstream failure can hide a successful confirmation. Reconcile
        # by reading this run, never by issuing the POST again.
        if confirm and 500 <= error.code < 600:
            raise OSError("Uncertain confirmation response.") from None
        # A redirect must never carry credentials or repeat a confirmation.
        raise Refusal(f"Remote API refused the request (HTTP {error.code}).") from None
    with response:
        require(response.status == (202 if confirm else 200), "Unexpected remote response.")
        data = response.read(MAX_JSON + 1)
        require(len(data) <= MAX_JSON, "Remote response too large.")
        return data


def github(path):
    return parse(request(f"https://api.github.com/repos/{REPO}/{path}", os.environ["GH_TOKEN"]))


def hcp(path):
    return parse(request("https://app.terraform.io/api/v2/" + path, os.environ["HCP_TOKEN"]))


def confirm_run(run_id):
    request(f"https://app.terraform.io/api/v2/runs/{run_id}/actions/apply",
            os.environ["HCP_TOKEN"], confirm=True)


def resource_id(value, prefix):
    require(re.fullmatch(prefix + r"-[A-Za-z0-9]{1,64}", value), "Invalid HCP resource identity.")
    return value


def relationship(obj, key, prefix):
    try:
        return resource_id(obj["relationships"][key]["data"]["id"], prefix)
    except (KeyError, TypeError):
        raise Refusal(f"Missing HCP relationship ({key}).") from None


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


def checked_run(run_id, ws):
    run = hcp("runs/" + run_id)["data"]
    require(run["id"] == run_id and relationship(run, "workspace", "ws") == ws,
            "Unexpected HCP run or workspace.")
    attrs = run["attributes"]
    require(not any("override" in k and v for k, v in attrs.get("status-timestamps", {}).items()),
            "Policy overrides are not allowed for Android starts.")
    return run


def saved_run(run_id, ws, state):
    """Verify HCP's run identity without depending on optional response fields."""
    run = checked_run(run_id, ws)
    a = run["attributes"]
    require(a.get("status") == "planned_and_saved" and a.get("has-changes") is True
            and a.get("actions", {}).get("is-confirmable") is True,
            "HCP has no confirmable saved start. Check the linked run and policy results.")
    # The pinned CLI created a refreshed, untargeted saved plan in this job.
    # Reject contradictory API flags. Some API responses omit inactive flags.
    flags = {"save-plan": True, "refresh": True, "refresh-only": False,
             "is-destroy": False, "auto-apply": False, "plan-only": False}
    for key, expected in flags.items():
        require(key not in a or a[key] is expected, f"Unexpected HCP run setting ({key}).")
    require(not any(a.get(k) for k in ("target-addrs", "replace-addrs", "invoke-action-addrs")),
            "HCP submitted a targeted, replacement or action run.")
    # The state version is also bound to the receipt and checked live in both
    # steps. HCP discards a saved plan if the underlying state advances.
    # A relationship can contain links without inline resource data.
    # Validate every supplied identity. Never follow links to retrieve state.
    source = run["relationships"].get("input-state-version", {})
    if source.get("data") is not None:
        require(relationship(run, "input-state-version", "sv") == state,
                "HCP planned against a different state version.")
    return relationship(run, "configuration-version", "cv"), relationship(run, "plan", "plan")
