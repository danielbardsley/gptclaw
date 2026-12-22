"""Narrow branch publications and independent proof of completion for SPEC-055."""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from launch import Blocked, digest, exact, identifier, read, require, unique

ROOT = Path(__file__).resolve().parent / "enrolment"
SHA = r"[0-9a-f]{40}"
REQUEST = r"[0-9a-f]{32}"
FIELDS = (
    "version project environment account_id region organization workspace repository github_owner "
    "owner_id repository_id operator_id publisher_app_id installation_id subject publisher_workflow "
    "hcp_app_id hcp_bot_id"
)
PHASES = {"provisional": {"provisional"}, "connected": {"registered"}, "active": {"deploy", "refresh"}}


def identity(reg):
    return digest({key: reg[key] for key in FIELDS.split()})


def validate(reg):
    exact(reg, FIELDS + " stage registration_sha256 workspace_id revision")
    owner, name, project = reg["github_owner"], reg["repository"], reg["project"]
    require(
        type(reg["version"]) is int and reg["version"] == 1 and identifier(project)
        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", owner)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", name)
        and name.lower() != "gptclaw" and reg["environment"] == "production"
        and re.fullmatch(r"[0-9]{12}", reg["account_id"])
        and re.fullmatch(r"[a-z]{2}-[a-z]+-[0-9]+", reg["region"])
        and re.fullmatch(r"[A-Za-z0-9_-]+", reg["organization"])
        and reg["workspace"] == project + "-production"
        and reg["stage"] in PHASES and reg["registration_sha256"] == identity(reg),
        "unexpected registration or target",
    )
    require(
        all(type(n) is int and n > 0 for n in [reg[k] for k in
                ("owner_id", "operator_id", "repository_id", "publisher_app_id", "installation_id", "hcp_app_id", "hcp_bot_id")])
        and reg["operator_id"] == reg["owner_id"] and reg["publisher_app_id"] != reg["hcp_app_id"]
        and reg["subject"] in {
            f"repo:{owner}/{name}:ref:refs/heads/main",
            f"repo:{owner}@{reg['owner_id']}/{name}@{reg['repository_id']}:ref:refs/heads/main",
        }
        and re.fullmatch(re.escape(owner + "/gptclaw/.github/workflows/enrolment-publish.yml@") + SHA, reg["publisher_workflow"])
        and (reg["workspace_id"] == "" if reg["stage"] == "provisional"
             else re.fullmatch("ws-[A-Za-z0-9]+", reg["workspace_id"]))
        and (reg["revision"] == "" or (reg["stage"] == "active" and (reg["revision"] == "refresh" or re.fullmatch(SHA, reg["revision"])))),
        "invalid binding, subject or revision",
    )


def operation(reg):
    if reg["stage"] == "active":
        return "refresh" if reg["revision"] == "refresh" else "deploy"
    return {"provisional": "provisional", "connected": "registered"}[reg["stage"]]


def effective(reg, source, prior, get):
    """A normal push creates once, then tags the existing group with the source commit."""
    validate(reg)
    require(re.fullmatch(SHA, source), "invalid source commit")
    if reg["stage"] != "active":
        return reg
    require(re.fullmatch(SHA, prior), "no prior release for this project")
    prior_op, _, tag = previous(reg, prior, get)
    if reg["revision"] == "refresh":
        return dict(reg, revision=tag)
    if prior_op == "registered":
        require(not reg["revision"], "first deployment must create without a tag")
        return reg
    return dict(reg, revision=reg["revision"] or source)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def files(registration, operation, source, request_id):
    validate(registration)
    require(registration["revision"] != "refresh" and operation in PHASES[registration["stage"]] and re.fullmatch(SHA, source)
            and re.fullmatch(REQUEST, request_id), "wrong phase or release identity")
    active = registration["stage"] == "active"
    directory = ROOT / ("product" if active else "inert")
    names = ["main.tf", ".terraform.lock.hcl"] if active else ["main.tf"]
    result = {}
    for name in names:
        path = directory / name
        require(path.is_file() and not any(p.is_symlink() for p in (path, directory, ROOT)),
                "missing or untrusted kit")
        result["product/" + name] = path.read_bytes()
    tfvars = {k: registration[k] for k in (
        "project", "environment", "account_id", "region", "organization", "workspace_id",
        "registration_sha256", "revision",
    )}
    tfvars["marker"] = "provisional" if operation == "provisional" else "registered"
    result["product/deployment.auto.tfvars.json"] = encode({"registration": tfvars})
    # Request metadata can change without modifying desired state.
    result["product/release.json"] = encode({
        "source": source, "request_id": request_id, "operation": operation,
        "registration_sha256": registration["registration_sha256"],
    })
    return result


def receipt(reg, sha, get):
    """Return only an explicit HCP outcome on this release, never a green plan.

    A conservative capability probe. Native records must demonstrate these
    fields in an inert trial. Unknown formats stay pending.
    """
    require(re.fullmatch(SHA, sha), "invalid release commit")
    prefix = f"https://app.terraform.io/app/{reg['organization']}/workspaces/{reg['workspace']}/runs/"
    results = []
    checks = get(f"/commits/{sha}/check-runs?filter=all&per_page=100")
    rows = checks["check_runs"]
    require(len(rows) == checks["total_count"] < 100, "incomplete check history")
    for row in rows:
        if (row.get("app") or {}).get("id") != reg["hcp_app_id"]:
            continue
        require(row["head_sha"] == sha, "wrong check revision")
        state = row["conclusion"] if row["status"] == "completed" else "pending"
        results.append((row["details_url"], state, row["output"]["title"]))
    statuses = get(f"/commits/{sha}/statuses?per_page=100")
    require(isinstance(statuses, list) and len(statuses) < 100, "incomplete status history")
    for row in statuses:
        actor = row.get("creator") or {}
        if actor.get("type") == "Bot" and actor.get("id") == reg["hcp_bot_id"]:
            repo = reg["github_owner"] + "/" + reg["repository"]
            require(row.get("url") == f"https://api.github.com/repos/{repo}/statuses/{sha}",
                    "wrong status revision")
            results.append((row["target_url"], row["state"], row["description"]))
    runs, terminal = set(), []
    for url, outcome, label in results:
        if not isinstance(url, str) or not url.startswith(prefix):
            continue
        rid = url[len(prefix):]
        require(re.fullmatch("run-[A-Za-z0-9]+", rid), "unexpected run URL")
        runs.add(rid)
        require(outcome in {"pending", "success"}, "conflicting or failed HCP result")
        state = str(label).strip().lower()
        if state in {"errored", "canceled", "discarded", "force_canceled", "apply failed"}:
            raise Blocked("release failed, reconcile before publishing")
        if state in {"applied", "planned_and_finished"}:
            require(outcome == "success", "failed release status")
            terminal.append((rid, state))
    require(len(runs) <= 1 and len(terminal) <= 1, "multiple or replayed release results")
    return terminal[0] if terminal else None


def previous(reg, sha, get, *, expected_source=None):
    """Trust only the exact minimal tree from the previous fast-forward publication."""
    commit = get("/git/commits/" + sha)
    values = commit["message"].strip().split(" ")
    require(commit["sha"] == sha and len(values) == 6 and values[0] == "enrolment"
            and values[4] == reg["registration_sha256"], "foreign release tip")
    _, op, request, source, _, manifest = values
    require(expected_source is None or source == expected_source, "wrong publication source")
    tree = get(f"/git/trees/{sha}?recursive=1")
    require(tree["truncated"] is False and len(tree["tree"]) <= 5, "incomplete or oversized release")
    actual = {}
    for entry in tree["tree"]:
        if entry["type"] == "tree" and entry["path"] == "product":
            continue
        require(entry["type"] == "blob" and entry["mode"] == "100644" and entry["size"] <= 65536
                and re.fullmatch(SHA, entry["sha"]) and entry["path"] not in actual,
                "unexpected release entry")
        blob = get("/git/blobs/" + entry["sha"])
        require(blob["sha"] == entry["sha"] and blob["encoding"] == "base64", "wrong release blob")
        actual[entry["path"]] = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
    phase = {"provisional": "provisional", "registered": "connected", "deploy": "active", "refresh": "active"}
    require(op in phase, "unknown prior operation")
    old = dict(reg, stage=phase[op])
    if op == "provisional":
        old["workspace_id"] = ""
    old["revision"] = json.loads(actual["product/deployment.auto.tfvars.json"],
                                 object_pairs_hook=unique)["registration"]["revision"]
    require(actual == files(old, op, source, request)
            and digest({k: hashlib.sha256(v).hexdigest() for k, v in actual.items()}) == manifest,
            "unrecognized release manifest")
    return op, request, old["revision"]


def authorize(registration, operation, previous_sha, get):
    validate(registration)
    require(operation in PHASES[registration["stage"]], "unsupported publication stage")
    if operation == "provisional":
        require(not previous_sha, "release already exists")
        return
    require(re.fullmatch(SHA, previous_sha), "missing previous release")
    prior, _, revision = previous(registration, previous_sha, get)
    if operation == "registered":
        require(prior == "provisional", "registration must follow the inert initial run")
        # Initialization uses the manual HCP API. Registration verifies both HCP runs before any AWS grant.
        return
    elif operation == "refresh":
        require(prior in {"deploy", "refresh"} and registration["revision"] == revision,
                "refresh may not change desired values")
    elif prior == "registered":
        require(not registration["revision"], "first deployment must create an untagged group")
    else:
        require(prior in {"deploy", "refresh"} and registration["revision"]
                and registration["revision"] != revision, "require one new revision tag")
    proof = receipt(registration, previous_sha, get)
    require(proof and proof[1] == ("planned_and_finished" if prior == "refresh" else "applied"),
            "previous release is unresolved")


def observe(registration, operation, release_sha, request_id, get, *, source):
    op, request, _ = previous(registration, release_sha, get, expected_source=source)
    require(op == operation and request_id == request, "unexpected published request")
    if op == "provisional":
        return  # No workspace yet. Initialization must separately prove this exact commit.
    for _ in range(40):
        result = receipt(registration, release_sha, get)
        if result:
            require(result[1] == ("planned_and_finished" if op == "refresh" else "applied"),
                    "unexpected terminal result")
            print("HCP run", *result, flush=True)
            return
        time.sleep(15)
    raise Blocked("publication pending, observe this commit without dispatching again")


def readback(reg, sha, invoke):
    validate(reg)
    require(reg["stage"] == "active" and re.fullmatch(SHA, sha), "no approved product")
    region, account, project = reg["region"], reg["account_id"], reg["project"]
    role = "read-" + project + "-production"
    session = f"arn:aws:sts::{account}:assumed-role/{role}/readback-" + os.environ["GITHUB_RUN_ID"]
    require(invoke("sts", "get-caller-identity")["Arn"] == session, "unexpected read session")
    name = f"/ecs/{project}-production"
    arn = f"arn:aws:logs:{region}:{account}:log-group:{name}"
    rows = invoke("logs", "describe-log-groups", "--log-group-name-prefix", name)["logGroups"]
    group = [row for row in rows if row["logGroupName"] == name]
    require(len(group) == 1 and group[0]["arn"] == arn + ":*" and group[0]["retentionInDays"] == 30,
            "log group identity or retention mismatch")
    tags = {"Project": project, "Environment": "production", "Workload": project + "-production",
            "ManagedBy": "Terraform"}
    if reg["revision"]:
        tags["Revision"] = reg["revision"]
    require(invoke("logs", "list-tags-for-resource", "--resource-arn", arn)["tags"] == tags,
            "log group tags differ from the approved inventory")
    return {"release": sha, "role_session": session, "identity": arn, "created": group[0]["creationTime"],
            "result": "metadata verified"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["readback"])
    parser.add_argument("path", type=Path)
    parser.add_argument("sha")
    args = parser.parse_args()
    try:
        reg = read(args.path)

        def aws(*args):
            return json.loads(subprocess.check_output(
                ["aws", *args, "--no-cli-pager", "--region", reg["region"], "--output", "json"],
                stderr=subprocess.DEVNULL, timeout=30,
            ))

        print(json.dumps(readback(reg, args.sha, aws)))
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except Exception:
        sys.exit("Unable to verify metadata. Keep the deployment pending.")
