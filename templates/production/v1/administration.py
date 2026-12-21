"""Bootstrap the GptClaw foundation from an independently authorized HCP workspace."""

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

import initial_access
import release
import sole_operator
from launch import Blocked, digest, exact, read, require, unique

POINTER = Path("environments/bootstrap/request.json")
# The exact addresses are reviewed inside HCP. Only aggregate counts are read here.
# Tuples are (additions, changes). Import, replacement and deletion are never allowed.
EXPECTED = {"trust": {(22, 0)}, "tokens": {(2, 0)}, "records": {(1, 0), (0, 1)}}
INITIAL_EXPECTED = {phase: {(n, 0)} for phase, n in initial_access.ADDITIONS.items()}
TERMINAL = {"applied", "canceled", "discarded", "errored", "force_canceled", "planned_and_finished"}


def prepare(target, phase, request_id):
    """Only the pointer returned by this function belongs in public Git."""
    exact(target, "workspace workspace_id management")
    m = target["management"]
    exact(
        m, "account_id region organization github_owner repository repository_id reviewers "
        "operator_id github_owner_id public_foundation hcp_issuer_arn boundary_arn "
        "plan_policy_arn apply_policy_arn",
    )
    require(
        phase in EXPECTED and re.fullmatch("[a-z0-9][a-z0-9-]{7,63}", request_id),
        "invalid administrative request",
    )
    release.safe_id(target["workspace_id"], "ws")
    require(
        re.fullmatch("[a-zA-Z0-9_-]+", target["workspace"])
        and not target["workspace"].lower().startswith(
            ("gptclaw-dev", "gptclaw-foundation", "gptclaw-tailscale")
        )
        and re.fullmatch("[a-zA-Z0-9_-]+", m["organization"])
        and re.fullmatch("[A-Za-z0-9-]+", m["github_owner"])
        and m["repository"] == "gptclaw" and m["repository_id"] == 1358399482
        and m["github_owner_id"] == m["operator_id"] == 8332832
        and m["reviewers"] == [] and m["public_foundation"] is True,
        "wrong administration workspace or repository",
    )
    iam = "arn:aws:iam::" + m["account_id"]
    grants = {m[k] for k in ("plan_policy_arn", "apply_policy_arn", "boundary_arn")}
    require(
        re.fullmatch("[0-9]{12}", m["account_id"])
        and re.fullmatch("[a-z]{2}-[a-z]+-[0-9]+", m["region"])
        and m["hcp_issuer_arn"] == iam + ":oidc-provider/app.terraform.io"
        and len(grants) == 3
        and all(re.fullmatch(iam + ":policy/[a-zA-Z0-9+=,.@_/-]+", arn) for arn in grants),
        "wrong account, region, issuer or policy reference",
    )
    return {"request_id": request_id, "phase": phase, "target_sha256": digest(target)}


def verify_plan(remote, run, phase):
    pid = release.safe_id(run["relationships"]["plan"]["data"]["id"], "plan")
    plan = remote.api("/plans/" + pid)["data"]
    attrs = plan["attributes"]
    changes = (attrs["resource-additions"], attrs["resource-changes"])
    require(
        plan["id"] == pid and attrs["status"] == "finished"
        and attrs["resource-destructions"] == 0 and attrs["resource-imports"] == 0
        and changes in (EXPECTED | INITIAL_EXPECTED)[phase],
        "unexpected administrative plan, review privately in HCP",
    )


def execute(remote, operation, request_id, rid, *, initial=False):
    raw = os.environ.pop("INITIAL_TARGET" if initial else "BOOTSTRAP_TARGET", "")
    repo = os.environ["GITHUB_REPOSITORY"]
    sole_operator.verify_dispatch(repo, public_foundation=True, bootstrap=True)
    require(operation in {"plan", "apply", "observe"}, "unexpected operation")
    require(raw and len(raw.encode()) <= 32768, "missing administrative target")
    target = json.loads(raw, object_pairs_hook=unique)
    pointer = read(POINTER)
    phase = pointer["phase"]
    validate = initial_access.prepare if initial else prepare
    require(pointer == validate(target, phase, request_id), "administrative target or request changed")
    if initial:
        initial_access.check_environment(repo)
        name, root, config = initial_access.configuration(target, phase)
        org = target["organization"]
    else:
        management = target["management"]
        require(repo == management["github_owner"] + "/gptclaw", "unexpected owner")
        org, name, root = management["organization"], target["workspace"], "bootstrap"
        config = {
            "management": management,
            "bootstrap_request": {"phase": phase, "management_sha256": digest(management)},
        }
    workspace = target["workspace_id"]
    os.environ.update(HCP_ORG=org, HCP_WORKSPACE=name)
    key = "bootstrap-" + request_id

    def inspect():
        return release.inspect_workspace(
            remote, root, workspace, initial=initial, empty=operation != "observe",
            lock_run=rid if operation in {"apply", "observe"} else None,
        )

    current = inspect()
    matches = remote.lookup(workspace, key)
    if operation == "observe":
        require(len(matches) == 1 and (not rid or matches[0]["id"] == rid), "unknown operation")
        return release.observe(remote, release.safe_id(matches[0]["id"], "run"), workspace, key)

    release.current_main(repo)
    payload, files = release.archive(root, config, initial=initial)
    message = f"{key} {repo} {phase} {os.environ['GITHUB_SHA']} {digest(pointer)}"
    if operation == "plan":
        require(not rid and not matches, "reconcile existing request before retry")
        if current:
            previous = remote.api("/runs/" + release.safe_id(current, "run"))["data"]
            require(previous["attributes"]["status"] in TERMINAL, "outstanding operation")
        if initial:
            initial_access.check_window(target)
        rid = remote.submit(workspace, message, payload)
    else:
        release.safe_id(rid, "run")
        require(
            len(matches) == 1 and matches[0]["id"] == current == rid,
            "no unique current administrative run",
        )
        run = remote.api("/runs/" + rid)["data"]
        release.validate_run(run, workspace, message, dt.datetime.now(dt.UTC))
        release.confirm_archive(remote, run, files)
        verify_plan(remote, run, phase)
        release.current_main(repo)
        require(inspect() == rid, "workspace changed")
        latest = remote.api("/runs/" + rid)["data"]
        release.validate_run(latest, workspace, message, dt.datetime.now(dt.UTC))
        for field in ("plan", "configuration-version"):
            require(latest["relationships"][field] == run["relationships"][field], "plan changed")
        if initial:
            initial_access.check_environment(repo)
            initial_access.check_window(target)
        remote.api("/runs/" + rid + "/actions/apply", {"comment": "Reviewed bootstrap " + request_id})
    print("HCP run", rid, flush=True)
    return release.observe(remote, rid, workspace, key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--initial", action="store_true", help="Use only the initial HCP Free environment")
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser("session-policy").add_argument("path", type=Path)
    local = commands.add_parser("prepare")
    local.add_argument("path", type=Path)
    local.add_argument("phase", choices=[*EXPECTED, *initial_access.ADDITIONS])
    local.add_argument("request_id")
    for name in ("plan", "apply", "observe"):
        cmd = commands.add_parser(name)
        cmd.add_argument("request_id")
        cmd.add_argument("run_id", nargs="?", default="")
    args = parser.parse_args()
    if args.operation == "session-policy":
        return initial_access.session_policy(read(args.path))
    if args.operation == "prepare":
        validate = initial_access.prepare if args.phase in initial_access.ADDITIONS else prepare
        return validate(read(args.path), args.phase, args.request_id)
    token = os.environ.pop("INITIAL_HCP_TOKEN" if args.initial else "HCP_TOKEN", "")
    require(token, "missing administrative phase credential")
    return execute(release.Remote(token), args.operation, args.request_id, args.run_id, initial=args.initial)


if __name__ == "__main__":
    try:
        result = main()
        print(result if isinstance(result, str) else json.dumps(result, sort_keys=True))
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except Exception:  # Never report private input, credentials or provider errors.
        sys.exit("Unable to verify the request. Reconcile any existing run before retrying.")
