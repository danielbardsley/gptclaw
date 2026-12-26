"""Initialize a connected product workspace from its one inert VCS revision.

The caller owns the account lock, private registration and bounded access window.
Never upload a product configuration or fall back to the console on a failed check.
"""

import datetime as dt
import hashlib
import io
import os
import re
import tarfile
import time
from urllib.parse import urlencode

import publication
import release
from launch import Blocked, digest, require


def _list(remote, path):
    result = remote.api(path)
    require(not result.get("links", {}).get("next")
            and not result.get("meta", {}).get("pagination", {}).get("next-page"),
            "incomplete inert workspace inventory")
    return result["data"]


def _id(item, key):
    return (item["relationships"][key]["data"] or {}).get("id")


def _workspace(remote, reg, installation, rid):
    ws = reg["workspace_id"]
    prefix = "/workspaces/" + ws
    data = remote.api(f"/organizations/{reg['organization']}/workspaces/{reg['workspace']}")["data"]
    a, current = data["attributes"], _id(data, "current-run")
    require(data["id"] == ws and current == rid, "wrong product workspace or outstanding run")
    if a["locked"]:
        lock = data["relationships"]["locked-by"]["data"]
        require(rid and lock["type"] == "runs" and lock["id"] == rid, "foreign product lock")
    require(a["execution-mode"] == "remote" and a["working-directory"] == "product"
            and a["terraform-version"] == "1.16.5" and a["auto-apply"] is True
            and a["allow-destroy-plan"] is False and a["speculative-enabled"] is False
            and a["file-triggers-enabled"] is True and not a.get("trigger-patterns")
            and not a.get("trigger-prefixes") and not a.get("auto-apply-run-trigger")
            and a["global-remote-state"] is False and not a.get("project-remote-state")
            and (rid or a["queue-all-runs"] is False),
            "wrong execution, sharing or run settings")
    vcs = a["vcs-repo"]
    require(vcs["identifier"] == reg["github_owner"] + "/" + reg["repository"]
            and vcs["branch"] == "terraform/production" and vcs["github-app-installation-id"] == installation
            and not any(vcs.get(k) for k in ("tags-regex", "oauth-token-id", "ingress-submodules")),
            "unexpected VCS connection")
    pid = release.safe_id(_id(data, "project"), "prj")
    project = remote.api("/projects/" + pid)["data"]
    require(project["id"] == pid and project["attributes"]["name"] == "launch-" + reg["project"]
            and _id(project, "organization") == reg["organization"], "unexpected HCP project")
    paths = ["/varsets", "/relationships/remote-state-consumers"]
    for side in ("inbound", "outbound"):
        paths.append("/run-triggers?" + urlencode({"filter[run-trigger][type]": side}))
    for path in paths:
        require(_list(remote, prefix + path) == [], "inherited variables, trigger or state consumer")
    role = f"arn:aws:iam::{reg['account_id']}:role/deploy-{reg['workspace']}-"
    expected = {"TFC_AWS_PROVIDER_AUTH": "true", "TFC_AWS_PLAN_ROLE_ARN": role + "plan",
                "TFC_AWS_APPLY_ROLE_ARN": role + "apply"}
    versions = {}
    for row in _list(remote, prefix + "/vars"):
        v = row["attributes"]
        key = v["key"]
        require(key in expected and key not in versions and v["value"] == expected[key]
                and v["category"] == "env" and v["sensitive"] is False and v["version-id"],
                "unexpected product credentials")
        versions[key] = (row["id"], v["version-id"])
    require(versions.keys() == expected.keys(), "missing product role bindings")
    return data, versions


def _configuration(remote, reg, sha, current=None, prior=None):
    versions = _list(remote, "/workspaces/" + reg["workspace_id"] + "/configuration-versions")
    if current:
        require(len(versions) == 2 and current != prior
                and {version["id"] for version in versions} == {current, prior},
                "additional VCS configuration or missing history")
        version = next(row for row in versions if row["id"] == current)
        operation = "registered"
    else:
        require(len(versions) == 1, "expected one initial VCS configuration, no manual fallback")
        version, operation = versions[0], "provisional"
    cid = release.safe_id(version["id"], "cv")
    a = version["attributes"]
    require(a["status"] == "uploaded" and a["speculative"] is False
            and a["source"] == "github", "invalid VCS configuration")
    info = remote.api(f"/configuration-versions/{cid}/ingress-attributes")["data"]["attributes"]
    require(info["commit-sha"] == sha and info["branch"] == "terraform/production"
            and info["identifier"] == reg["github_owner"] + "/" + reg["repository"]
            and info["is-pull-request"] is False and not info.get("tag"),
            "VCS revision or branch changed")
    fields = info["commit-message"].strip().split(" ")
    require(len(fields) == 6 and fields[:2] == ["enrolment", operation]
            and fields[4] == reg["registration_sha256"], "unexpected initialization message")
    record = dict(reg, stage="connected", revision="") if current else dict(reg, stage="provisional", workspace_id="")
    files = publication.files(record, operation, fields[3], fields[2])
    manifest = digest({k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
    require(manifest == fields[5], "unrecognized marker manifest")
    raw = release.request("GET", f"{release.API}/configuration-versions/{cid}/download",
                          token=remote.token)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for index, member in enumerate(archive):
            require(index < 5, "unexpected marker archive entries")
            name = member.name.removeprefix("./")
            if member.isdir() and name in {".", "product"}:
                continue
            require(member.isfile() and not member.mode & 0o111 and name in files
                    and member.size == len(files[name])
                    and archive.extractfile(member).read() == files.pop(name),
                    "untrusted VCS archive")
    require(not files, "incomplete VCS archive")
    return cid, manifest


def _check_plan(remote, pid, reg, *, update=False):
    plan = remote.api("/plans/" + pid)["data"]
    a = plan["attributes"]
    require(plan["id"] == pid and a["status"] == "finished" and a["has-changes"] is True
            and a["resource-additions"] == int(not update) and a["resource-changes"] == int(update)
            and a["resource-destructions"] == a["resource-imports"] == 0
            and not a.get("action-invocations") and not a.get("generated-configuration"),
            "expected one built-in marker operation")
    doc = remote.api(f"/plans/{pid}/json-output")
    require(doc["terraform_version"] == "1.16.5" and doc["format_version"].startswith("1.")
            and doc["complete"] is True and doc["errored"] is False and doc["applyable"] is True
            and not any(doc.get(k) for k in ("resource_drift", "output_changes", "deferred_changes",
                                              "action_invocations"))
            and len(doc["resource_changes"]) == 1, "unexpected inert plan")
    item = doc["resource_changes"][0]
    change = item["change"]
    initial = {"registration": reg["registration_sha256"], "marker": "provisional"}
    if update:
        require(change["before"]["input"] == initial, "missing provisional marker")
    require(item["address"] == "terraform_data.enrolment" and item["mode"] == "managed"
            and item["provider_name"] == "terraform.io/builtin/terraform"
            and not item.get("deposed") and not item.get("previous_address")
            and change.get("importing") is None and not change.get("replace_paths")
            and change["actions"] == ["update" if update else "create"]
            and (update or change["before"] is None)
            and change["after"]["input"] == (dict(initial, marker="registered") if update else initial),
            "unapproved inert change")


def _run(remote, rid, ws, cid, message, applying=False):
    for _ in range(30):
        run = remote.api("/runs/" + rid)["data"]
        release.check_run_scope(run, ws, message)
        a = run["attributes"]
        require(run["id"] == rid and _id(run, "configuration-version") == cid
                and not a.get("allow-empty-apply") and not a.get("allow-config-generation")
                and not a.get("save-plan") and _id(run, "input-state-version") is None,
                "incorrect initialization run or prior state")
        if a["status"] == "applied":
            return run
        if not applying and a["actions"]["is-confirmable"]:
            release.validate_run(run, ws, message, dt.datetime.now(dt.UTC))
            return run
        require(a["status"] not in {"errored", "canceled", "discarded", "force_canceled",
                                    "policy_override", "policy_soft_failed", "planned_and_finished"},
                "initialization failed or skipped")
        time.sleep(5)
    raise Blocked("inert run uncertain, observe the existing request")


def _ready():
    repo = os.environ["GITHUB_REPOSITORY"]
    require(os.environ["GITHUB_RUN_ATTEMPT"] == "1" and re.fullmatch("[a-zA-Z0-9-]+/gptclaw", repo),
            "wrong initialization repository or attempt")
    release.current_main(repo)
    expiry = os.environ["ENROLMENT_EXPIRES_AT"]
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", expiry)
            and dt.timedelta() < dt.datetime.fromisoformat(expiry) - dt.datetime.now(dt.UTC)
            <= dt.timedelta(hours=2), "invalid or expired initialization window")


def execute(remote, registration, sha, request_id, operation, *, installation_id, target_sha256,
            review=""):
    """Bind one manually confirmed API run to a VCS-created provisional configuration."""
    reg = registration
    publication.validate(reg)
    require(re.fullmatch("[0-9a-f]{64}", target_sha256), "invalid private request fingerprint")
    require(reg["stage"] == "connected" and not reg["revision"] and re.fullmatch(publication.SHA, sha)
            and re.fullmatch("[a-z0-9][a-z0-9-]{7,63}", request_id)
            and operation in {"plan", "apply", "observe"}, "invalid initialization request")
    release.safe_id(installation_id, "ghain")
    ws = reg["workspace_id"]
    key = "inert-" + request_id
    if operation == "plan":
        require(not remote.lookup(ws, key), "duplicate request, observe only")
        rid = None
    else:
        rid = release.observation_id(remote, ws, key, "")
    info, versions = _workspace(remote, reg, installation_id, rid)
    if operation != "observe":
        require(_id(info, "current-state-version") is None and info["attributes"]["resource-count"] == 0,
                "inert workspace already has state")
    cid, manifest = _configuration(remote, reg, sha)
    fingerprint = digest([reg, installation_id, versions, sha, cid, manifest, target_sha256,
                          os.environ["GITHUB_SHA"]])
    message = f"{key} {sha} {fingerprint}"
    if operation == "plan":
        _ready()
        doc = {"type": "runs", "attributes": {"message": message, "auto-apply": False, "refresh": True},
               "relationships": {"workspace": {"data": {"type": "workspaces", "id": ws}},
                                 "configuration-version": {"data": {"type": "configuration-versions",
                                                                     "id": cid}}}}
        rid = release.safe_id(remote.api("/runs", {"data": doc})["data"]["id"], "run")
    run = _run(remote, rid, ws, cid, message)
    pid = release.safe_id(_id(run, "plan"), "plan")
    _check_plan(remote, pid, reg)
    receipt = digest([fingerprint, rid, pid, cid])
    if operation == "apply":
        require(review == receipt, "reviewed inert run changed")
        latest, checked = _workspace(remote, reg, installation_id, rid)
        require(_id(latest, "current-state-version") is None and latest["attributes"]["resource-count"] == 0
                and versions == checked
                and (cid, manifest) == _configuration(remote, reg, sha)
                and rid == release.observation_id(remote, ws, key, ""), "inert request changed")
        check = _run(remote, rid, ws, cid, message)
        release.validate_run(check, ws, message, dt.datetime.now(dt.UTC))
        require(_id(check, "plan") == pid, "inert plan changed")
        _ready()
        remote.api(f"/runs/{rid}/actions/apply", {"comment": "Reviewed inert revision " + fingerprint})
        run = _run(remote, rid, ws, cid, message, applying=True)
    applied = run["attributes"]["status"] == "applied"
    require(_id(run, "plan") == pid and (not applied or operation != "plan"), "unexpected marker apply")
    latest, now = _workspace(remote, reg, installation_id, rid)
    sid = _id(latest, "current-state-version")
    require(versions == now and bool(sid) == applied and (applied or latest["attributes"]["resource-count"] == 0),
            "unexpected final inventory")
    if applied:
        state = remote.api("/state-versions/" + release.safe_id(sid, "sv"))["data"]
        require(state["id"] == sid and _id(state, "run") == rid
                and state["attributes"]["status"] == "finalized" and release.managed_count(latest, state) == 1,
                "unverified marker state")
    return {"run": rid, "plan": pid, "provider": run["attributes"]["status"],
            "status": "deployed-unverified" if applied else "review-required", "state_version_id": sid,
            "receipt_sha256": receipt}


def verify_registered(remote, reg, sha, *, installation_id):
    """Authenticate the automatic registered-marker update independently of GitHub."""
    publication.validate(reg)
    require(reg["stage"] in {"connected", "active"} and re.fullmatch(publication.SHA, sha),
            "unapproved registry or release SHA")
    release.safe_id(installation_id, "ghain")
    ws = reg["workspace_id"]
    runs = _list(remote, f"/workspaces/{ws}/runs")
    require(len(runs) == 2, "require only initialization and one automatic marker run")
    by_source = {run["attributes"]["source"]: release.safe_id(run["id"], "run") for run in runs}
    require(set(by_source) == {"tfe-api", "tfe-configuration-version"}, "missing automatic VCS run")
    prior_id, rid = by_source["tfe-api"], by_source["tfe-configuration-version"]
    info, versions = _workspace(remote, reg, installation_id, rid)
    require(not info["attributes"]["locked"], "registered workspace has outstanding operations")
    prior = remote.api("/runs/" + prior_id)["data"]
    release.check_run_scope(prior, ws, prior["attributes"]["message"])
    require(prior["id"] == prior_id and prior["attributes"]["status"] == "applied"
            and prior["attributes"]["message"].startswith("inert-"), "unverified initial run")
    _check_plan(remote, release.safe_id(_id(prior, "plan"), "plan"), reg)
    run = remote.api("/runs/" + rid)["data"]
    a = run["attributes"]
    require(run["id"] == rid and _id(run, "workspace") == ws and a["status"] == "applied"
            and a["source"] == "tfe-configuration-version" and a["auto-apply"] is True
            and a["is-destroy"] is False and a["refresh"] is True
            and not any(a.get(k) for k in ("variables", "target-addrs", "replace-addrs",
                                           "invoke-action-addrs", "refresh-only", "plan-only",
                                           "save-plan", "allow-empty-apply", "allow-config-generation")),
            "unapproved VCS run or missing terminal apply")
    cid = release.safe_id(_id(run, "configuration-version"), "cv")
    old = release.safe_id(_id(prior, "configuration-version"), "cv")
    _configuration(remote, reg, sha, cid, old)
    _check_plan(remote, release.safe_id(_id(run, "plan"), "plan"), reg, update=True)
    for state_id, producer in ((_id(run, "input-state-version"), prior_id),
                               (_id(info, "current-state-version"), rid)):
        state = remote.api("/state-versions/" + release.safe_id(state_id, "sv"))["data"]
        require(state["id"] == state_id and _id(state, "run") == producer
                and state["attributes"]["status"] == "finalized" and release.managed_count(info, state) == 1,
                "wrong marker state producer or inventory")
    latest, checked = _workspace(remote, reg, installation_id, rid)
    require(versions == checked and _id(info, "current-state-version") == _id(latest, "current-state-version")
            and not latest["attributes"]["locked"], "product workspace changed during verification")
    return rid
