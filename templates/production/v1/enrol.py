"""Operator workstation helper. All mutations of infrastructure remain remote Terraform runs."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

import access_window
import initial_access
import inventory
import publication
import publisher
import registration
from access_window import gh
from launch import Blocked, digest, exact, read, require, unique

ENV = registration.ENVIRONMENT
WORKFLOW = registration.WORKFLOW


def api(path):
    return json.loads(gh("api", path), object_pairs_hook=unique)


def write_new(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as output:
        output.write(data)


def private(path):
    require(path.is_absolute() and path.is_dir() and path == path.resolve()
            and all(not (p / ".git").exists() for p in (path, *path.parents)),
            "use an absolute private directory outside Git without symlinks")
    if os.name == "posix":
        require(path.stat().st_mode & 0o077 == 0 and path.stat().st_uid == os.getuid(),
                "private folder must belong to the operator with mode 0700")


def repository(reg):
    path = "repos/" + reg["github_owner"] + "/" + reg["repository"]
    repo = api(path)
    require(repo["id"] == reg["repository_id"] and repo["owner"]["id"] == reg["owner_id"]
            and repo["owner"]["type"] == "User" and repo["visibility"] == "private"
            and repo["full_name"] == path[6:] and repo["default_branch"] == "main"
            and not repo["fork"] and not repo["archived"] and repo["permissions"]["admin"] is True,
            "check private repository identity and owner administration")
    return path


def product_review(reg, phase):
    """Read the current private release as data. Owner reviews their own commits."""
    path = repository(reg)

    def get(suffix):
        return api(path + suffix)

    tip = get("/git/ref/heads/terraform/production")
    sha = tip["object"]["sha"]
    require(tip["ref"] == publisher.RELEASE and tip["object"]["type"] == "commit"
            and re.fullmatch(publication.SHA, sha), "invalid release branch")
    source = get("/git/ref/heads/release/production")["object"]["sha"]
    initial = phase in {"initialize", "connect"}
    marker = dict(reg, stage="provisional" if initial else "connected",
                  workspace_id="" if initial else reg["workspace_id"])
    _, rid = publisher.marker_receipt(marker, get, source, sha, initial=initial)
    return sha, rid


def export(folder, ledger, project, workspace_id=""):
    """Create a new private review directory. Never edit the application checkout."""
    inventory.validate(ledger)
    reg = inventory.registration(ledger, project)
    if reg["stage"] == "connected" and not reg["workspace_id"]:
        reg["workspace_id"] = workspace_id
    publication.validate(reg)
    dest = folder / ("export-" + reg["stage"] + "-" + str(ledger["generation"]))
    if dest.exists():
        # Preserve previous exports, including any incomplete output after interruption.
        dest = dest.with_name(dest.name + "-" + uuid.uuid4().hex)
    dest.mkdir(mode=0o700)
    write_new(dest / publisher.RECORD, publication.encode(reg))
    caller = (publisher.KIT / "workflows/enrolment-deploy.yml").read_text()
    write_new(dest / publisher.CALLER, caller.replace(publisher.TEMPLATE, reg["publisher_workflow"]).encode())
    active = reg["stage"] == "active"
    root = publication.ROOT / ("product" if active else "inert")
    for filename in (["main.tf", ".terraform.lock.hcl"] if active else ["main.tf"]):
        write_new(dest / publisher.SOURCE_ROOT / filename, (root / filename).read_bytes())
    return dest


def result(repo, operation, packet, sha, review=""):
    """Bind the Actions result to the dispatch. Never resubmit an ambiguous operation."""
    request = packet["request_id"]
    inputs = dict(operation=operation, request_id=request, target_sha256=digest(packet), review=review)
    expected_title = f"Registration {operation} {request} {digest(packet)}"
    prefix = f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?branch=main&event=workflow_dispatch&per_page=100"

    def matches():
        return [run for run in api(prefix)["workflow_runs"] if run["display_title"] == expected_title]

    initial_access.check_window(packet)
    existing = {r["id"] for r in matches()}
    require(not existing or operation == "observe", "existing dispatch, reconcile by observation")
    require(api("repos/" + repo + "/commits/main")["sha"] == sha, "GptClaw main changed")
    gh("workflow", "run", WORKFLOW, "--repo", repo, "--ref", "main", "--json", data=json.dumps(inputs))
    for _ in range(125):
        initial_access.check_window(packet)
        runs = [r for r in matches() if r["id"] not in existing]
        require(len(runs) <= 1, "duplicate registration dispatch")
        if runs:
            run = runs[0]
            require(run["head_sha"] == sha and run["actor"]["id"] == 8332832
                    and run["run_attempt"] == 1, "wrong workflow run")
            if run["status"] == "completed":
                require(run["conclusion"] == "success", "workflow did not succeed, observe before proceeding")
                log = gh("run", "view", str(run["id"]), "--repo", repo, "--log")
                receipts = re.findall(r"Registration result (review-required|no-change|deployed-unverified) ([a-f0-9]{64})\s*$",
                                      log, re.MULTILINE)
                require(len(receipts) == 1, "missing registration receipt")
                return receipts[0]
        time.sleep(12)
    raise Blocked("action outcome unknown, observe only")


def pin(repo):
    return gh("variable", "get", registration.SEALED, "--repo", repo, "--env", ENV).strip()


def make_request(remote, settings, ledger, phase, deadline, checks):
    """Collect volatile provider identifiers automatically. Never transfer evidence bodies."""
    project = "" if phase in registration.ACCOUNT_PHASES else settings["selected"]
    initial_access.check_window({"expires_at": deadline})
    anchors = access_window.capture(remote, ledger["organization"], ledger["account_id"])
    change = settings["project"] if phase == "publisher" else {}
    sha = ws = rid = ""
    if project and phase != "publisher":
        reg = inventory.registration(ledger, project)
        if phase == "connect":
            reg["stage"] = "provisional"
        else:
            entry = remote.api(f"/organizations/{ledger['organization']}/workspaces/{reg['workspace']}")["data"]
            ws = entry["id"]
            require(ws == reg["workspace_id"] or not reg["workspace_id"], "product workspace changed")
            reg["workspace_id"] = ws
            if phase == "permit":
                change = {"workspace_id": ws}
        publication.validate(reg)
        sha, rid = product_review(reg, phase)
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "version": 1, "phase": phase, "request_id": uuid.uuid4().hex, "expires_at": deadline,
        "ledger": ledger, "account": settings["account"], "anchors": anchors, "selected": project,
        "change": change, "evidence": {
            "observed_at": now, "hcp_used": settings["hcp_used"], "other_growth": settings["other_growth"],
            "release_sha": sha, "workspace_id": ws, "terminal_run": rid, "checks": checks,
        },
    }


def accepted(folder, repo, packet, updated):
    """Advance the private ledger only after the owner's independent readback."""
    previous = packet["ledger"]
    if updated == previous:
        return
    require(pin(repo) == digest(previous) and read(folder / "inventory.json") == previous,
            "inventory changed during review, hold publication")
    proposal = folder / ("proposed-" + packet["request_id"] + ".json")
    if proposal.exists() or proposal.is_symlink():
        require(not proposal.is_symlink() and proposal.is_file() and read(proposal) == updated,
                "check the previous proposal before resuming")
    else:
        write_new(proposal, publication.encode(updated))
    require(input("Check the live resources and permissions against the plan. Enter ACCEPT after readback. ") == "ACCEPT",
            "registration remains pending, keep the proposed inventory for reconciliation")
    require(pin(repo) == digest(previous) and read(folder / "inventory.json") == previous
            and not proposal.is_symlink() and proposal.is_file() and read(proposal) == updated,
            "private inventory changed")
    gh("variable", "set", registration.SEALED, "--repo", repo, "--env", ENV, "--body", digest(updated))
    require(pin(repo) == digest(updated), "confirm the accepted fingerprint before advancing")
    os.replace(proposal, folder / "inventory.json")


def run_step(folder, repo, packet, sha, *, observe=False):
    expected = pin(repo)
    updated = registration.validate(packet, expected, dt.datetime.now(dt.UTC))
    require(access_window.check(repo) == {registration.TOKEN}, "reconcile the previous request")
    payload = publication.encode(packet)
    require(len(payload) <= 45000, "registration exceeds protected input size")
    ticket = folder / ("request-" + packet["request_id"] + ".json")
    if not observe:
        write_new(ticket, publication.encode({"sha": sha, "packet": packet}))
    gh("secret", "set", registration.REQUEST, "--repo", repo, "--env", ENV, data=payload)
    require(access_window.check(repo) == access_window.NAMES, "temporary transfer incomplete")
    phase = packet["phase"]
    operation = "observe" if observe else "plan"
    print(phase, operation, "via GitHub Actions. Waiting for the result.", flush=True)
    status, receipt = result(repo, operation, packet, sha)
    print(phase, status)
    review = ticket.with_suffix(".review")
    if status == "review-required" and not observe:
        write_new(review, publication.encode({"receipt": receipt}))
        require(input("Inspect this exact HCP plan. Enter APPLY to confirm it through Actions. ") == "APPLY",
                "confirmation declined, preserve the request")
        if phase not in registration.ACCOUNT_PHASES | {"publisher"}:
            reg = inventory.registration(updated, packet["selected"])
            if phase == "connect":
                reg["stage"] = "provisional"
            else:
                reg["workspace_id"] = packet["evidence"]["workspace_id"]
            require(product_review(reg, phase) == (packet["evidence"]["release_sha"], packet["evidence"]["terminal_run"]),
                    "publication changed before confirmation")
        require(pin(repo) == expected, "registry changed during review")
        print(phase, "apply via GitHub Actions. Waiting for the result.", flush=True)
        status, receipt = result(repo, "apply", packet, sha, receipt)
    if status == "deployed-unverified":
        require(read(review)["receipt"] == receipt, "unexpected applied run")
        accepted(folder, repo, packet, updated)
    elif status != "no-change":
        raise Blocked("review pending, do not replay a previous dispatch")
    write_new(folder / ("result-" + packet["request_id"] + "-" + uuid.uuid4().hex + ".json"),
              publication.encode(dict(phase=phase, sha=sha, receipt=receipt, status=status)))
    gh("secret", "delete", registration.REQUEST, "--repo", repo, "--env", ENV)
    require(access_window.check(repo) == {registration.TOKEN}, "check temporary input cleanup")
    return receipt


def validate_settings(folder):
    ledger, settings = read(folder / "inventory.json"), read(folder / "setup.json")
    inventory.validate(ledger)
    exact(settings, "account selected project hcp_used other_growth")
    exact(settings["account"], "administrator_arn alert_email")
    key = settings["selected"]
    if key == "":
        require(not ledger["projects"] and settings["project"] == {},
                "account-only setup cannot include a project")
    elif key not in ledger["projects"]:
        inventory.advance(ledger, "publisher", key, settings["project"])
    else:
        require(settings["project"] == {k: ledger["projects"][key][k] for k in inventory.PROJECT.split()},
                "registration differs from the accepted project")
    return ledger, settings


def register(folder, repo, resume=None):
    ledger, settings = validate_settings(folder)
    require(not access_window.check(repo) and pin(repo) == digest(ledger),
            "check the live control fingerprint and close any previous window")
    require(gh("variable", "get", "REGISTRATION_ENABLED", "--repo", repo).strip() == "true",
            "enable the registration workflow for this authorised window")
    sha = api("repos/" + repo + "/commits/main")["sha"]
    deadline = (dt.datetime.now(dt.UTC) + dt.timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("Temporary access deadline (UTC)", deadline, flush=True)
    initial_account = None
    if not resume and not settings["selected"] and ledger["generation"] == 0:
        initial_account = ledger["organization"], ledger["account_id"]
    try:
        with access_window.window(repo, initial_account=initial_account) as remote:
            if resume:
                require(re.fullmatch(publication.REQUEST, resume), "invalid observation reference")
                pending = read(folder / ("request-" + resume + ".json"))
                require(sha == pending["sha"], "changed control revision, reconcile privately")
                run_step(folder, repo, pending["packet"], sha, observe=True)
                return
            checks = {"setup": digest(settings)}
            while True:
                ledger, settings = validate_settings(folder)
                options = ["bootstrap-check", "foundation-check"]
                if settings["selected"]:
                    stage = ledger["projects"].get(settings["selected"], {}).get("stage")
                    options += {None: ["publisher"], "publisher": ["connect"], "connected": ["initialize", "permit"],
                                "ecr": ["registry"], "provisioned": ["activate"], "active": []}[stage]
                elif ledger["generation"] == 0:
                    options.append("github-issuer")
                phase = input("Select " + ", ".join(options) + " or close. ").strip()
                if phase == "close":
                    return
                require(phase in options, "choose a valid next phase")
                require(checks["setup"] == digest(settings), "setup changed during registration")
                # Close both pre-existing states with a real refresh before changing access.
                if phase in {"github-issuer", "publisher"}:
                    for root in ("bootstrap", "foundation"):
                        label = root + "_no_change"
                        if label not in checks:
                            baseline = make_request(remote, settings, ledger, root + "-check", deadline,
                                                    {"setup": checks["setup"]})
                            checks[label] = run_step(folder, repo, baseline, sha)
                if phase == "publisher":
                    answer = input("Both baselines are clean. Set sensitive TF_VAR_github_tokens and "
                                   "TF_VAR_publisher_keys in bootstrap. Press Enter when saved or type close. ")
                    if answer == "close":
                        return
                    require(answer == "", "check publisher inputs before proceeding")
                wanted = {k: checks[k] for k in registration.required_evidence(phase)}
                packet = make_request(remote, settings, ledger, phase, deadline, wanted)
                receipt = run_step(folder, repo, packet, sha)
                if phase == "github-issuer":
                    # The existing observations and HCP usage now predate the new issuer.
                    # Refresh the accepted address before closing this account-only window.
                    current = read(folder / "inventory.json")
                    refresh = make_request(remote, settings, current, "bootstrap-check", deadline,
                                           {"setup": checks["setup"]})
                    run_step(folder, repo, refresh, sha)
                    return
                if phase in registration.BASELINE:
                    checks[phase.split("-")[0] + "_no_change"] = receipt
                if phase == "publisher":
                    print("Remove TF_VAR_publisher_keys now. Use read-only repository tokens until activation.")
                    print("Review and push the provisional files", export(
                        folder, read(folder / "inventory.json"), settings["selected"]))
                if phase == "activate":
                    print("After removing registration credentials, push the active files", export(
                        folder, read(folder / "inventory.json"), settings["selected"]))
                if phase == "connect":
                    name = settings["selected"] + "-production"
                    ws = remote.api(f"/organizations/{ledger['organization']}/workspaces/{name}")["data"]["id"]
                    print("Run initialize before pushing the connected marker export",
                          export(folder, read(folder / "inventory.json"), settings["selected"], ws))
    finally:
        print("Revoke temporary issuer tokens now and verify bootstrap variable removal, even on interruption.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["fingerprint", "preflight", "register", "observe", "export"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("repo", help="OWNER/gptclaw")
    parser.add_argument("--request", help="Opaque request from the local receipt, only for observation")
    parser.add_argument("--workspace-id", default="")
    args = parser.parse_args()
    private(args.folder)
    if args.operation in {"register", "observe"}:
        require((args.operation == "observe") == bool(args.request), "observation needs the original request")
        register(args.folder, args.repo, args.request)
        return
    ledger, settings = validate_settings(args.folder)
    print("Accepted inventory fingerprint", digest(ledger))
    key = settings["selected"]
    if args.operation == "export":
        require(key, "account-only setup has no project export")
        print("Review the private files in", export(args.folder, ledger, key, args.workspace_id))
    if args.operation == "preflight":
        if key:
            target = inventory.advance(ledger, "publisher", key, settings["project"]) if key not in ledger["projects"] else ledger
            repository(inventory.registration(target, key))
            growth = 42 if key not in ledger["projects"] else 0
        else:
            growth = int(ledger["generation"] == 0)
        used, reserved = settings["hcp_used"], settings["other_growth"]
        require(inventory.nonnegative(used) and used >= 14 and inventory.nonnegative(reserved)
                and used + reserved + growth <= 500, "check HCP usage and remaining headroom")
        if ledger["parent_zone"] is None:
            print("DNS deferred. Verify and bind a zone before provisioning hostnames.")
        if not key:
            print("Account only. Additional HCP resources for GitHub issuer:", growth)
            return
        print("First registration needs 42 HCP-managed resources and one publisher secret.")
        print("Check budget, temporary grant scope, issuer ownership, quota and costs in the runbook.")
        print("Registration creates no public service or database.")


if __name__ == "__main__":
    try:
        main()
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except (Exception, KeyboardInterrupt):
        sys.exit("Unknown outcome. Revoke temporary access and reconcile privately.")
