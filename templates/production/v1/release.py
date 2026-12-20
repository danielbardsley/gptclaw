"""GitHub Actions adapter for the reviewed HCP run. Never persist credentials or plans."""

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from launch import (
    Blocked,
    addresses,
    assess,
    base,
    check,
    digest,
    exact,
    fresh,
    read,
    require,
)

API = "https://app.terraform.io/api/v2"
WORKFLOW = ".github/workflows/launch.yml"
LIMIT = 64 * 1024 * 1024


def safe_id(value, prefix):
    require(
        isinstance(value, str) and re.fullmatch(prefix + r"-[A-Za-z0-9]+", value),
        "invalid provider identity",
    )
    return value


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(method, url, data=None, token=None):
    """Only HCP API requests get a bearer token. Signed blob transfers get none."""
    uri = urlsplit(url)
    require(
        uri.scheme == "https"
        and uri.hostname
        and not uri.username
        and not uri.password
        and uri.port in (None, 443),
        "unexpected transfer target",
    )
    headers = {}
    if token:
        require(url.startswith(API + "/"), "invalid credential destination")
        headers["Authorization"] = "Bearer " + token
    if isinstance(data, dict):
        data = json.dumps(data).encode()
    headers["Content-Type"] = (
        "application/octet-stream" if method == "PUT" else "application/vnd.api+json"
    )
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(
            urllib.request.Request(url, data, headers, method=method), timeout=30
        ) as r:
            payload = r.read(LIMIT + 1)
            require(len(payload) <= LIMIT, "response too large")
            return payload
    except urllib.error.HTTPError as err:
        if method == "GET" and token and err.code in (302, 307):
            return request("GET", err.headers["Location"])
        raise Blocked("provider request failed, reconcile before retry") from None


class Remote:
    def __init__(self, token):
        self.token = token

    def api(self, path, payload=None):
        raw = request("GET" if payload is None else "POST", API + path, payload, self.token)
        return json.loads(raw) if raw else {}

    def lookup(self, workspace, key):
        query = urlencode({"search[basic]": key, "page[size]": 100})
        result = self.api(f"/workspaces/{workspace}/runs?{query}")
        require(not result["meta"]["pagination"]["next-page"], "ambiguous run lookup")
        return [v for v in result["data"] if v["attributes"]["message"].startswith(key + " ")]

    def submit(self, workspace, message, payload):
        attrs = {"auto-queue-runs": False, "speculative": False}
        cv = self.api(
            f"/workspaces/{workspace}/configuration-versions",
            {"data": {"type": "configuration-versions", "attributes": attrs}},
        )["data"]
        cid = safe_id(cv["id"], "cv")
        request("PUT", cv["attributes"]["upload-url"], payload)
        for _ in range(20):
            status = self.api(f"/configuration-versions/{cid}")["data"]["attributes"]["status"]
            if status == "uploaded":
                break
            require(status in ("pending", "fetching"), "configuration upload failed")
            time.sleep(3)
        else:
            raise Blocked("configuration upload outcome unknown")
        doc = {
            "type": "runs",
            "attributes": {"message": message, "auto-apply": False, "refresh": True},
            "relationships": {
                "workspace": {"data": {"type": "workspaces", "id": workspace}},
                "configuration-version": {"data": {"type": "configuration-versions", "id": cid}},
            },
        }
        return safe_id(self.api("/runs", {"data": doc})["data"]["id"], "run")


def archive(root, config):
    """Package only reviewed declarations, exact public bytes and validated public inputs."""
    path = Path(root)
    require(not path.is_symlink(), "symlinked Terraform root")
    files = {}
    for p in sorted(path.glob("*.tf")) + [path / ".terraform.lock.hcl"]:
        require(
            p.is_file()
            and not p.is_symlink()
            and re.fullmatch(r"[A-Za-z0-9_.-]+", p.name)
            and not p.name.endswith("override.tf"),
            "unsafe configuration path",
        )
        data = p.read_bytes()
        if p.suffix == ".tf":
            require(
                not re.search(rb'\b(provisioner|external|local-exec|remote-exec)\s*"', data),
                "imperative provisioning is forbidden",
            )
        files[p.as_posix()] = data
    if root == "product":
        for name, obj in config["release"].get("static_files", {}).items():
            p = path / "public" / name
            require(
                re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_/.-]*", name)
                and ".." not in name
                and p.is_file()
                and all(not q.is_symlink() for q in (p, *p.parents))
                and p.stat().st_size <= LIMIT,
                "untrusted asset path",
            )
            content = p.read_bytes()
            require(hashlib.sha256(content).hexdigest() == obj["sha256"], "static content mismatch")
            files[p.as_posix()] = content
    files[f"{root}/deployment.auto.tfvars.json"] = json.dumps(config, sort_keys=True).encode()
    dest = io.BytesIO()
    with tarfile.open(fileobj=dest, mode="w:gz", compresslevel=6) as tf:
        for name, data in files.items():
            meta = tarfile.TarInfo(name)
            meta.size = len(data)
            tf.addfile(meta, io.BytesIO(data))
    return dest.getvalue(), files


def confirm_archive(remote, run, files):
    cid = safe_id(run["relationships"]["configuration-version"]["data"]["id"], "cv")
    raw = request("GET", f"{API}/configuration-versions/{cid}/download", token=remote.token)
    pending = dict(files)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive_file:
        for member in archive_file:
            require(
                member.name in pending
                and member.isfile()
                and member.size == len(pending[member.name])
                and archive_file.extractfile(member).read() == pending.pop(member.name),
                "configuration is different from approved Git content",
            )
    require(not pending, "incomplete configuration")


def validate_plan(plan, expected, replacements, record=None):
    require(
        not plan.get("errored")
        and not plan.get("resource_drift")
        and not plan.get("deferred_changes")
        and plan.get("complete", True),
        "drift or incomplete plan",
    )
    previous = set()
    if record:
        before = plan.get("output_changes", {}).get("deployment", {}).get("before")
        if record["stage"] == "first":
            require(before is None, "prior deployment exists")
        else:
            history = record["history"]
            require(
                isinstance(before, dict)
                and all(
                    before.get(k) == record[k] for k in ("account_id", "project", "environment")
                )
                and all(before.get(k) == history[k] for k in ("traffic", "mail")),
                "prior deployment changed",
            )
            active = before["active"]
            if active is not None:
                require(before["slots"][active] == history["artifact"], "wrong prior active slot")
    changed = {}
    destructive = set()
    managed = set()
    for row in plan["resource_changes"]:
        if row["mode"] == "data":
            continue
        addr = row["address"]
        actions = row["change"]["actions"]
        require(
            row["mode"] == "managed"
            and (addr in expected or addr in replacements and actions == ["delete"])
            and not row.get("previous_address")
            and not row["change"].get("importing"),
            "unmanaged resource, move or import",
        )
        if record and record["stage"] == "first":
            require(
                actions == ["create"] and row["change"].get("before") is None,
                "first launch target is not empty",
            )
        if record and row["change"].get("before"):
            prior = row["change"]["before"]
            if base(addr) == "aws_ecs_task_definition.app":
                app = json.loads(prior["container_definitions"])
                previous.update(c["image"].split("@")[-1] for c in app if c["name"] == "app")
            if base(addr) == "aws_s3_object.site":
                previous.add("sha256:" + prior["key"].split("/")[0])
        if actions != ["delete"]:
            managed.add(addr)
        if actions != ["no-op"]:
            require(
                actions
                in (["create"], ["update"], ["delete"], ["create", "delete"], ["delete", "create"]),
                "unsupported plan action",
            )
            changed[addr] = actions
        if "delete" in actions:
            destructive.add(addr)
    if record and record["stage"] != "first":
        require(
            record["history"]["artifact"] in previous, "prior release missing from provider plan"
        )
    require(destructive == set(replacements), "unreviewed destruction or replacement")
    require(managed == set(expected), "inventory does not match planned resources")
    return digest(changed)


def verify_product(plan, record, config, reg_sha, now):
    check(record, now)
    require(
        set(config) <= {"registration", "release", "migration", "database"},
        "unknown or secret input",
    )
    reg, rel = config["registration"], config["release"]
    # Terraform converts objects by dropping extra attributes. Reject them
    # here so undeclared values cannot ride along in the uploaded archive.
    for item, allowed in [
        (
            rel,
            "ingress host traffic probe_ip slots active database email_enabled mail secret_generation count max_count rate_limit static_files",
        ),
        (
            config.get("database", {}),
            "version instance_class multi_az storage_gib backup_days restores selected",
        ),
        (
            config.get("migration", {}),
            "digest slot at prior_schema rotate backup_id backup_verified_at",
        ),
    ]:
        require(
            isinstance(item, dict) and set(item) <= set(allowed.split()), "unapproved release input"
        )
    for obj in rel.get("static_files", {}).values():
        exact(obj, "sha256 content_type")
    require(
        digest(reg) == reg_sha
        and all(reg[k] == plan[k] for k in ("project", "environment", "account_id", "region")),
        "wrong project registration",
    )
    require(
        record["plan_sha256"] == digest(plan)
        and record["config_sha256"] == digest(config)
        and record["workspace"] == plan["workspace"]
        and record["account_id"] == reg["account_id"],
        "stale planning records",
    )
    hostname = rel["host"] + "." + reg["zone_name"]
    require(
        all(urlsplit(route).hostname == hostname for route in plan["routes"]), "unapproved domain"
    )
    require(
        rel.get("database", False) == ("postgres" in plan["services"])
        and rel.get("email_enabled", False) == ("email" in plan["services"])
        and (rel["ingress"] == "static") == ("static" in plan["services"]),
        "wrong service selection",
    )
    traffic, mail = rel["traffic"], rel["mail"]
    effects = set(record["effects"])
    stage = record["stage"]
    history = record["history"]
    if stage == "recover" and record["recovery"]["schema"] == "forward-only":
        require(traffic == "closed" and mail == "off", "incompatible recovery must remain isolated")
    if traffic == "public" or mail == "live":
        require(record["evidence"]["rehearsal"] == record["digest"], "missing isolated rehearsal")
    if stage == "rehearse":
        require(traffic == "restricted" and mail in ("restricted", "off"), "isolated traffic only")
    if stage in ("first", "withdraw", "retire"):
        require((traffic, mail) == ("closed", "off"), "first launch or withdrawal must be closed")
    if stage in ("recover", "withdraw", "retire"):
        require(
            "recovery" in effects and (stage != "retire" or "retirement" in effects),
            "recovery scope missing",
        )
    if traffic != "closed" or history["traffic"] != traffic:
        require("traffic" in effects, "traffic scope missing")
    if mail != "off" or history["mail"] != mail:
        require("sending" in effects, "mail scope missing")
    if config.get("migration"):
        schedule = dt.datetime.fromisoformat(config["migration"]["at"] + "+00:00")
        require(60 <= (schedule - now).total_seconds() <= 86400, "review migration schedule")
        require(
            hashlib.sha256(Path("pilot/src/pilot/migration.sql").read_bytes()).hexdigest()
            == config["migration"]["digest"],
            "migration fingerprint mismatch",
        )
        require(
            "migration" in effects
            and (history["database"] == "retained") == (config["migration"]["prior_schema"] > 0),
            "wrong migration target",
        )
        if history["database"] == "retained":
            require(
                config["migration"]["backup_id"] == record["recovery"]["backup"],
                "migration backup mismatch",
            )
            fresh(
                dt.datetime.fromtimestamp(
                    config["migration"]["backup_verified_at"], dt.UTC
                ).isoformat(),
                now,
                86400,
            )
    if rel["ingress"] == "static":
        require(
            stage != "upgrade"
            and (traffic == "closed" or stage in ("cutover", "rehearse", "recover")),
            "static publication requires separate cutover",
        )
        require(
            "sha256:" + digest(rel["static_files"]) == record["digest"], "static digest mismatch"
        )
        return
    migration = config.get("migration")
    slots = rel["slots"]
    running = (
        set(slots)
        if not migration
        else ({rel["active"]} if migration["prior_schema"] == 1 else set())
    )
    require(
        {a for a in addresses(plan) if base(a) == "aws_ecs_service.app"}
        == {f'aws_ecs_service.app["{k}"]' for k in running},
        "unreviewed active services",
    )
    active = slots[rel["active"]]
    candidate = record["digest"]
    if stage == "upgrade":
        require(
            active == history["artifact"]
            and candidate != active
            and candidate in slots.values()
            and (traffic, mail) == (history["traffic"], history["mail"]),
            "unsafe candidate switch",
        )
    else:
        require(active == candidate, "wrong active release")
    require(set(slots.values()) <= {candidate, history["artifact"]}, "unreviewed slot")
    if config.get("migration"):
        require(slots[config["migration"]["slot"]] == candidate, "wrong migration image")


def validate_run(run, workspace, message, now):
    a = run["attributes"]
    require(
        run["relationships"]["workspace"]["data"]["id"] == workspace
        and a["message"] == message
        and a["source"] == "tfe-api"
        and a["status"] in {"planned", "policy_checked", "cost_estimated", "post_plan_completed"}
        and a["actions"]["is-confirmable"]
        and not a["auto-apply"]
        and not a["is-destroy"]
        and not a.get("plan-only")
        and not a.get("invoke-action-addrs")
        and not a.get("target-addrs")
        and not a.get("replace-addrs")
        and not a.get("variables")
        and not a.get("refresh-only")
        and a.get("refresh") is True,
        "run is not the expected confirmable plan",
    )
    fresh(a["created-at"], now, 3600)


def verify_attestation(directory, record, config, repo):
    manifest = directory / "candidate.json"
    static = config["release"]["ingress"] == "static"
    subtree = "product/public" if static else "pilot"
    tree = (
        subprocess.check_output(["git", "rev-parse", "HEAD:" + subtree], timeout=10)
        .decode()
        .strip()
    )
    expected = {
        "source_tree": tree,
        "source": record["source"],
        "repository": repo,
        "digest": record["digest"],
    }
    if not static:
        expected["registry"] = config["registration"]["registry_url"]
    require(read(manifest) == expected, "incorrect candidate manifest")
    subprocess.run(
        [
            "gh",
            "attestation",
            "verify",
            str(manifest),
            "--repo",
            repo,
            "--source-ref",
            "refs/heads/main",
            "--source-digest",
            record["source"],
            "--signer-workflow",
            repo + "/.github/workflows/build.yml",
        ],
        check=True,
        timeout=45,
        capture_output=True,
    )


def current_main(repo):
    head = (
        subprocess.check_output(
            ["gh", "api", "repos/" + repo + "/commits/main", "--jq", ".sha"],
            timeout=15,
            stderr=subprocess.DEVNULL,
        )
        .decode()
        .strip()
    )
    require(head == os.environ["GITHUB_SHA"], "main changed")


def inspect_workspace(remote, root, workspace):
    org = os.environ["HCP_ORG"]
    name = os.environ["HCP_WORKSPACE"]
    require(re.fullmatch(r"[\w-]+", org) and re.fullmatch(r"[\w-]+", name), "invalid workspace")
    info = remote.api(f"/organizations/{org}/workspaces/{name}")["data"]
    a = info["attributes"]
    require(
        info["id"] == workspace
        and a["execution-mode"] == "remote"
        and a["auto-apply"] is False
        and a["working-directory"] == root
        and a["terraform-version"] == "1.16.5"
        and not a.get("vcs-repo")
        and not a.get("locked"),
        "ineligible workspace",
    )
    return (info["relationships"]["current-run"]["data"] or {}).get("id")


def observe(remote, rid, workspace, key):
    for _ in range(30):
        run = remote.api("/runs/" + rid)["data"]
        require(
            run["relationships"]["workspace"]["data"]["id"] == workspace
            and run["attributes"]["message"].startswith(key + " "),
            "wrong operation",
        )
        status = run["attributes"]["status"]
        if status in (
            "errored",
            "canceled",
            "force_canceled",
            "discarded",
            "policy_override",
            "policy_soft_failed",
        ):
            raise Blocked("provider did not complete successfully")
        if (
            status
            in (
                "applied",
                "planned_and_finished",
                "planned",
                "policy_checked",
                "post_plan_completed",
            )
            or run["attributes"]["actions"]["is-confirmable"]
        ):
            return {
                "run": rid,
                "status": "deployed-unverified" if status == "applied" else "review-required",
                "provider": status,
            }
        time.sleep(10)
    raise Blocked("observation deadline reached, reconcile existing run")


def execute(remote, operation, target, request_id, rid):
    repo = os.environ["GITHUB_REPOSITORY"]
    require(
        os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch"
        and os.environ["GITHUB_REF"] == "refs/heads/main"
        and os.environ["GITHUB_WORKFLOW_REF"] == repo + "/" + WORKFLOW + "@refs/heads/main"
        and os.environ["GITHUB_REF_PROTECTED"] == "true",
        "protected main workflow required",
    )
    require(
        target in ("staging", "production", "foundation")
        and re.fullmatch(r"[a-z0-9][a-z0-9-]{7,63}", request_id),
        "invalid dispatch arguments",
    )
    root = "foundation" if target == "foundation" else "product"
    workspace = safe_id(os.environ["HCP_WORKSPACE_ID"], "ws")
    key = f"launch-{request_id}"
    current = inspect_workspace(remote, root, workspace)
    matches = remote.lookup(workspace, key)
    if operation == "observe":
        require(len(matches) == 1 and (not rid or matches[0]["id"] == rid), "unknown operation")
        return observe(remote, safe_id(matches[0]["id"], "run"), workspace, key)
    current_main(repo)
    require(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "reconcile before retry")
    directory = Path("environments") / target
    record, config = (read(directory / f"{name}.json") for name in ("release", "config"))
    require(
        record["request_id"] == request_id
        and record["workspace"] == os.environ["HCP_WORKSPACE"]
        and record["config_sha256"] == digest(config),
        "wrong operation scope",
    )
    if root == "product":
        plan = read(directory / "launch.json")
        require(target == record["environment"], "wrong environment")
        static = config["release"]["ingress"] == "static"
        assess(plan, Path("product/public" if static else "pilot"))
        verify_product(
            plan, record, config, os.environ["REGISTRATION_SHA"], dt.datetime.now(dt.UTC)
        )
        verify_attestation(directory, record, config, repo)
        expected = addresses(plan)
    else:
        exact(record, "version workspace request_id config_sha256 assets replacements")
        exact(config, "registry")
        require(
            record["version"] == 1
            and config["registry"]["account_id"] == os.environ["FOUNDATION_ACCOUNT"]
            and config["registry"]["region"] == os.environ["FOUNDATION_REGION"],
            "wrong foundation target",
        )
        expected = record["assets"]
        require(
            isinstance(expected, list)
            and expected
            and len(set(expected)) == len(expected)
            and isinstance(record["replacements"], list),
            "invalid foundation inventory",
        )
    payload, files = archive(root, config)
    message = f"{key} {repo} {target} {os.environ['GITHUB_SHA']} {digest(record)}"
    if operation == "plan":
        require(not rid and not matches, "request already submitted, observe existing run")
        if current:
            last = remote.api("/runs/" + safe_id(current, "run"))["data"]
            require(
                last["attributes"]["status"]
                in (
                    "applied",
                    "canceled",
                    "discarded",
                    "errored",
                    "force_canceled",
                    "planned_and_finished",
                ),
                "outstanding operation",
            )
        rid = remote.submit(workspace, message, payload)
    else:
        safe_id(rid, "run")
        require(
            operation == "apply"
            and len(matches) == 1
            and matches[0]["id"] == rid
            and current == rid,
            "no unique current run",
        )
        run = remote.api("/runs/" + rid)["data"]
        validate_run(run, workspace, message, dt.datetime.now(dt.UTC))
        confirm_archive(remote, run, files)
        pid = safe_id(run["relationships"]["plan"]["data"]["id"], "plan")
        summary = validate_plan(
            remote.api("/plans/" + pid + "/json-output"),
            expected,
            record["replacements"],
            record if root == "product" else None,
        )
        current_main(repo)
        require(inspect_workspace(remote, root, workspace) == rid, "workspace changed")
        validate_run(
            remote.api("/runs/" + rid)["data"], workspace, message, dt.datetime.now(dt.UTC)
        )
        remote.api("/runs/" + rid + "/actions/apply", {"comment": "Verified release " + summary})
    print("HCP run", rid, flush=True)
    return observe(remote, rid, workspace, key)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("operation", choices=["plan", "apply", "observe"])
    args.add_argument("target", choices=["foundation", "staging", "production"])
    args.add_argument("request_id")
    args.add_argument("run_id", nargs="?", default="")
    options = args.parse_args()
    try:
        token = os.environ.pop("HCP_TOKEN")
        require(token, "missing protected credential")
        print(
            json.dumps(
                execute(
                    Remote(token),
                    options.operation,
                    options.target,
                    options.request_id,
                    options.run_id,
                )
            )
        )
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except Exception:  # noqa: BLE001 - never expose provider or transport error details
        sys.exit("Unknown outcome. Reconcile the request before any further action.")
