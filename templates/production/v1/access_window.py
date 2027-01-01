"""Manage temporary GitHub registration inputs on the project owner's trusted computer."""

import argparse
import getpass
import json
import os
import re
import subprocess
import sys
import warnings
from contextlib import contextmanager
from pathlib import Path

import continuation
import release
from launch import Blocked, exact, read, require, unique


ENVIRONMENT = "foundation-registration"
TOKEN = "ENROLMENT_HCP_TOKEN"
REQUEST = "ENROLMENT_REQUEST"
NAMES = {TOKEN, REQUEST}
OLD_SWITCHES = {"INITIAL_FOUNDATION", "BOOTSTRAP_ENABLED", "PUBLIC_FOUNDATION"}
INITIAL_SECRETS = {"INITIAL_TARGET", "INITIAL_HCP_TOKEN"}


def gh(*args, data=None):
    """Use the locally authenticated github.com CLI. Never echo errors or secret input."""
    env = os.environ.copy()
    for key in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN",
                "GH_DEBUG", "DEBUG", "GH_FORCE_TTY", "GH_REPO", *INITIAL_SECRETS, *NAMES):
        env.pop(key, None)
    env.update(GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1")
    if isinstance(data, str):
        data = data.encode("utf-8")
    try:
        result = subprocess.run(
            ["gh", *args], input=data if data is not None else b"", capture_output=True,
            env=env, timeout=45, check=False,
        )
        require(result.returncode == 0, "GitHub CLI failed, verify owner access and reconcile settings")
        return result.stdout.decode("utf-8")
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise Blocked("unable to verify GitHub response, reconcile settings") from None


def _get(path):
    try:
        return json.loads(gh("api", path), object_pairs_hook=unique)
    except json.JSONDecodeError:
        raise Blocked("invalid GitHub metadata") from None


def _list(prefix, kind):
    response = _get(prefix + "/" + kind + "?per_page=100")
    entries = response[kind]
    require(isinstance(entries, list) and response["total_count"] == len(entries),
            "incomplete GitHub settings inventory")
    return entries


def _owner(repo):
    require(re.fullmatch(r"[A-Za-z0-9-]+/gptclaw", repo), "expected the GptClaw repository")
    user = _get("user")
    require(user["id"] == 8332832 and user["login"] == repo.split("/")[0],
            "sign in to GitHub CLI as the project owner")
    prefix = "repos/" + repo
    metadata = _get(prefix)
    require(metadata["id"] == 1358399482 and metadata["full_name"] == repo
            and metadata["owner"]["type"] == "User" and metadata["owner"]["id"] == user["id"]
            and metadata["visibility"] == "public" and metadata["default_branch"] == "main"
            and metadata["fork"] is False and metadata["archived"] is False,
            "wrong GptClaw repository identity or visibility")
    return prefix


def _secrets(prefix):
    return {item["name"] for item in _list(prefix, "secrets")}


def check(repo):
    """Read settings and secret names only. Return the active registration names."""
    prefix = _owner(repo)
    env = prefix + "/environments/" + ENVIRONMENT
    info = _get(env)
    policy = info["deployment_branch_policy"] or {}
    rules = _get(env + "/deployment-branch-policies?per_page=100")
    branches = rules["branch_policies"]
    require(info["name"] == ENVIRONMENT and policy.get("custom_branch_policies") is True
            and policy.get("protected_branches") is False
            and rules["total_count"] == len(branches) == 1
            and branches[0]["name"] == "main" and branches[0].get("type") == "branch",
            "restrict foundation-registration to exactly the main branch and no tags")
    actions = prefix + "/actions"
    require(not (_secrets(actions) & (NAMES | INITIAL_SECRETS)),
            "remove repository copies of temporary environment secrets")
    require(not _secrets(prefix + "/environments/foundation-initial"),
            "initial setup secrets are still present")
    for container in (actions, env):
        for variable in _list(container, "variables"):
            name = variable["name"].upper()
            require(name not in NAMES | INITIAL_SECRETS, "temporary inputs must be environment secrets")
            if name in OLD_SWITCHES:
                require(variable["value"].lower() == "false", "disable the earlier foundation workflows")
    active = _secrets(env)
    require(active <= NAMES, "unexpected registration environment secret")
    return active


def close_window(repo):
    # A changed branch rule or switch must not prevent removal. Still verify
    # ownership, and never delete an unrelated secret or another environment.
    env = _owner(repo) + "/environments/" + ENVIRONMENT
    stored = _secrets(env)
    for name in (TOKEN, REQUEST):
        if name in stored:
            try:
                gh("secret", "delete", name, "--repo", repo, "--env", ENVIRONMENT)
            except Blocked:
                # A lost response is ambiguous. Continue cleanup, then read back.
                pass
    require(not (_secrets(env) & NAMES), "registration cleanup incomplete, revoke access and check GitHub")


def capture(remote, organization, account_id, *, verify_initial=False):
    """Read non-secret anchors without following any state download links."""
    require(re.fullmatch("[A-Za-z0-9_-]+", organization)
            and re.fullmatch("[0-9]{12}", account_id), "invalid account capture target")
    result = {}
    for root, name in (("bootstrap", "gptclaw-bootstrap"), ("foundation", "gptclaw-foundation-" + account_id)):
        path = f"/organizations/{organization}/workspaces/{name}"
        ws = remote.api(path)["data"]
        wid = release.safe_id(ws["id"], "ws")
        verified = release.inspect_workspace(remote, root, wid, initial=True, details=True,
                                             org=organization, name=name)
        state = verified["relationships"]["current-state-version"]["data"]
        require(state and state == ws["relationships"]["current-state-version"]["data"]
                and verified["attributes"]["resource-count"] > 0,
                "missing or changed account baseline")
        result[root] = {"workspace_id": wid, "state_version_id": release.safe_id(state["id"], "sv")}
        if verify_initial:
            continuation.check_initial_metadata(remote, root, name, verified)
    for field in ("workspace_id", "state_version_id"):
        require(result["bootstrap"][field] != result["foundation"][field], "overlapping account anchors")
    return result


def _capture_file(source, remote):
    source = source.absolute()
    output = source.with_name("anchors.json")
    require(source == source.resolve() and not any((p / ".git").exists() for p in source.parents)
            and not output.exists() and not output.is_symlink(),
            "use a private directory outside Git and a new anchors.json")
    if os.name == "posix":
        require(source.parent.stat().st_mode & 0o077 == 0 and source.parent.stat().st_uid == os.getuid(),
                "private folder must belong to the operator with mode 0700")
    target = read(source)
    exact(target, "organization account_id")
    result = capture(remote, **target)
    # On Windows the private parent directory must have an owner-only ACL.
    with open(output, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as handle:
        json.dump(result, handle, sort_keys=True)
        handle.write("\n")


def _open(repo, capture_file=None, *, initial_account=None):
    require(not check(repo), "registration inputs already present, reconcile before opening access")
    require(sys.stdin.isatty(), "use an interactive terminal on the trusted owner workstation")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("New temporary HCP owners team token (hidden) ")
    require(16 <= len(token) <= 4096 and token.isascii() and token.isprintable() and " " not in token,
            "invalid token input")
    remote = release.Remote(token, minimum_interval=2.2, read_only=True)
    if initial_account is not None:
        print("Checking both existing HCP workspaces before transferring the token. No plan will run yet.", flush=True)
        try:
            capture(remote, *initial_account, verify_initial=True)
        except (Exception, KeyboardInterrupt):
            remote.token = None
            raise
        print("Both workspace metadata checks passed. Terraform plans are still required.", flush=True)
    if capture_file is not None:
        _capture_file(capture_file, remote)
    require(not check(repo), "registration changed before transfer")
    try:
        gh("secret", "set", TOKEN, "--repo", repo, "--env", ENVIRONMENT, data=token)
        require(check(repo) == {TOKEN}, "registration token was not confirmed")
    except (Exception, KeyboardInterrupt):
        close_window(repo)
        raise Blocked("registration interrupted, revoke the temporary HCP token now") from None
    return remote


def open_window(repo, capture_file=None):
    """Standalone CLI opening. No owner workstation token persists between commands."""
    _open(repo, capture_file).token = None


@contextmanager
def window(repo, *, initial_account=None):
    """Keep one metadata-only client for a guided window and close even on interruption."""
    remote = _open(repo, initial_account=initial_account)
    try:
        yield remote
    finally:
        remote.token = None
        close_window(repo)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["open", "check", "close"])
    parser.add_argument("repo", help="OWNER/gptclaw")
    parser.add_argument("--capture", type=Path, help="On open, read a private account JSON file and create anchors.json")
    args = parser.parse_args()
    require(args.operation == "open" or not args.capture, "only open can capture account metadata")
    if args.operation == "close":
        close_window(args.repo)
        print("Both temporary GitHub inputs are absent. Verify issuer revocation and HCP variable removal.")
    elif args.operation == "open":
        open_window(args.repo, args.capture)
        print("GitHub token name confirmed. Close access at completion, interruption or expiry.")
    else:
        active = check(args.repo)
        print("GitHub controls verified. Temporary input names present", len(active))


if __name__ == "__main__":
    try:
        main()
    except Blocked as exc:
        sys.exit(f"Blocked. {exc}")
    except (Exception, KeyboardInterrupt):
        sys.exit("Unable to verify registration. Revoke any temporary access and reconcile GitHub settings.")
