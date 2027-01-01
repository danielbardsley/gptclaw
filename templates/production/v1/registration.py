"""Single-owner continuation dispatch. Never print private records or plan contents."""
import datetime as dt
import json
import os
import re
import sys

import continuation
import inert_run
import initial_access
import inventory
import publication
import release
import sole_operator
from launch import Blocked, digest, exact, fresh, require, unique

ENVIRONMENT = "foundation-registration"
WORKFLOW = "foundation-registration.yml"
REQUEST = "ENROLMENT_REQUEST"
TOKEN = "ENROLMENT_HCP_TOKEN"
SEALED = "ENROLMENT_INVENTORY_SHA256"
BASELINE = {"bootstrap-check", "foundation-check"}
ACCOUNT_PHASES = BASELINE | {"github-issuer"}
AFTER_PROOF = {"permit", "registry", "activate"}


def required_evidence(phase):
    require(phase in ACCOUNT_PHASES | set(inventory.PHASES) | {"initialize"}, "invalid phase")
    # The project owner reviews the setup once. Evidence for acceptance belongs
    # in the private project, not in a growing checklist of account inputs.
    fields = {"setup"}
    if phase in {"github-issuer", "publisher"}:
        fields |= {"bootstrap_no_change", "foundation_no_change"}
    return fields


def validate(bundle, inventory_sha, now):
    """Check fresh observations before any credential is passed to a provider."""
    exact(bundle, "version phase request_id expires_at ledger account anchors selected change evidence")
    phase, ledger, key, change = (bundle[k] for k in ("phase", "ledger", "selected", "change"))
    require(type(bundle["version"]) is int and bundle["version"] == 1
            and re.fullmatch(publication.REQUEST, bundle["request_id"])
            and digest(ledger) == inventory_sha, "wrong request or stale private registry")
    initial_access.check_window(bundle)
    inventory.validate(ledger)
    exact(bundle["account"], "administrator_arn alert_email")
    exact(bundle["anchors"], "bootstrap foundation")
    for root, anchor in bundle["anchors"].items():
        exact(anchor, "workspace_id state_version_id")
        release.safe_id(anchor["state_version_id"], "sv")
        target = {name: ledger[name] for name in ("account_id", "region", "organization")}
        target.update(expires_at=bundle["expires_at"], workspace_id=anchor["workspace_id"])
        admin = root == "bootstrap"
        if admin:
            target.update(administrator_arn=bundle["account"]["administrator_arn"])
        else:
            target.update(budget_usd=ledger["budget_usd"], alert_email=bundle["account"]["alert_email"])
        initial_access.prepare(target, "initial-trust" if admin else "initial-account", bundle["request_id"])
    for name in ("workspace_id", "state_version_id"):
        require(len({p[name] for p in bundle["anchors"].values()}) == 2, "overlapping account states")

    evidence = bundle["evidence"]
    exact(evidence, "observed_at hcp_used other_growth checks release_sha workspace_id terminal_run")
    fresh(evidence["observed_at"], now, 7200)
    exact(evidence["checks"], " ".join(required_evidence(phase)))
    # These references bind the owner's private review. Live provider checks below are independent.
    for fingerprint in evidence["checks"].values():
        require(re.fullmatch("[a-f0-9]{64}", fingerprint), "missing private observation digest")
    used, reserved = evidence["hcp_used"], evidence["other_growth"]
    require(inventory.nonnegative(used) and used >= 14 and inventory.nonnegative(reserved),
            "check organisation usage and pending growth")
    if phase in ACCOUNT_PHASES:
        require(all(evidence[k] == "" for k in ("release_sha", "workspace_id", "terminal_run")),
                "unexpected product evidence on account operation")
        if phase == "github-issuer":
            require(used + reserved + 1 <= 500, "insufficient HCP Free headroom for GitHub issuer")
    if phase == "initialize":
        require(change == {} and ledger["projects"][key]["stage"] == "connected", "wrong initialization phase")
        after = ledger
    else:
        after = inventory.advance(ledger, phase, key, change)
    if phase not in ACCOUNT_PHASES:
        # Project to the final stage, excluding the two built-in markers.
        final = dict(after, projects={**after["projects"], key: dict(after["projects"][key], stage="active")})
        growth = sum(len(inventory.assets(final, r)) - len(inventory.assets(ledger, r))
                     for r in ("bootstrap", "foundation")) + 1
        require(used + reserved + growth <= 500, "insufficient HCP Free headroom")
        if phase != "publisher":
            require(re.fullmatch(publication.SHA, evidence["release_sha"]), "missing verified release tip")
        else:
            require(not evidence["release_sha"], "unexpected existing publication")
        if phase == "initialize" or phase in AFTER_PROOF:
            ws = release.safe_id(evidence["workspace_id"], "ws")
            require(ws not in {a["workspace_id"] for a in bundle["anchors"].values()}
                    and (phase == "initialize" or ws == after["projects"][key]["workspace_id"]),
                    "wrong product workspace")
        if phase in AFTER_PROOF:
            release.safe_id(evidence["terminal_run"], "run")
    return after


def dispatch_identity(repo, env):
    require(re.fullmatch("[A-Za-z0-9-]+/gptclaw", repo)
            and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
            and env["GITHUB_RUN_ATTEMPT"] == "1" and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_WORKFLOW_REF"] == f"{repo}/.github/workflows/{WORKFLOW}@refs/heads/main"
            and re.fullmatch(publication.SHA, env["GITHUB_SHA"])
            and env["GITHUB_WORKFLOW_SHA"] == env["GITHUB_SHA"]
            and env["GITHUB_REPOSITORY_ID"] == "1358399482"
            and env["GITHUB_ACTOR_ID"] == env["GITHUB_REPOSITORY_OWNER_ID"] == "8332832",
            "registration requires the original GptClaw owner on current main")
    entry = sole_operator.github_json(repo, "")
    require(entry["id"] == 1358399482 and entry["owner"]["id"] == 8332832
            and entry["full_name"] == repo and entry["visibility"] == "public"
            and not entry["archived"] and not entry["fork"] and entry["default_branch"] == "main",
            "wrong registration repository")
    path = "environments/" + ENVIRONMENT
    env_rule = sole_operator.github_json(repo, path)["deployment_branch_policy"]
    policy = sole_operator.github_json(repo, path + "/deployment-branch-policies")
    require(env_rule["custom_branch_policies"] is True and env_rule["protected_branches"] is False
            and policy["total_count"] == len(policy["branch_policies"]) == 1
            and policy["branch_policies"][0]["type"] == "branch"
            and policy["branch_policies"][0]["name"] == "main", "registration environment must allow main only")
    release.current_main(repo)


def execute(remote, bundle, operation, review, repo, sha, sealed):
    require(operation in {"plan", "observe", "apply"}
            and (re.fullmatch("[a-f0-9]{64}", review) if operation == "apply" else not review),
            "apply requires the exact reviewed receipt")
    updated = validate(bundle, sealed, dt.datetime.now(dt.UTC))
    phase, key, ledger, evidence = (bundle[k] for k in ("phase", "selected", "ledger", "evidence"))
    for p in updated["projects"].values():
        require(p["github_owner"] == repo.split("/")[0] and p["owner_id"] == 8332832
                and p["repository_id"] != 1358399482, "different project owner or account repository")
    os.environ["ENROLMENT_EXPIRES_AT"] = bundle["expires_at"]

    if phase == "initialize":
        for root, anchor in bundle["anchors"].items():
            name = "gptclaw-bootstrap" if root == "bootstrap" else "gptclaw-foundation-" + ledger["account_id"]
            info = release.inspect_workspace(remote, root, anchor["workspace_id"], initial=True, details=True,
                                             org=ledger["organization"], name=name)
            require(info["relationships"]["current-state-version"]["data"]["id"] == anchor["state_version_id"],
                    "account changed before marker initialization")
        reg = inventory.registration(updated, key)
        reg["workspace_id"] = evidence["workspace_id"]

        def run(action):
            return inert_run.execute(remote, reg, evidence["release_sha"], bundle["request_id"], action,
                                     installation_id=ledger["projects"][key]["hcp_installation_id"],
                                     target_sha256=digest(bundle), review=review if action == "apply" else "")
    else:
        root, _, payload, files, expected = inventory.package(
            ledger, phase, key, bundle["change"], bundle["account"])
        if phase in AFTER_PROOF:
            reg = inventory.registration(updated, key)
            applied = inert_run.verify_registered(
                remote, reg, evidence["release_sha"], installation_id=updated["projects"][key]["hcp_installation_id"])
            require(evidence["terminal_run"] == applied, "terminal result differs from HCP")
        anchor = bundle["anchors"][root]
        sid = anchor["state_version_id"]
        state = remote.api("/state-versions/" + sid)["data"]
        require(state["id"] == sid, "wrong prior state")
        prior = release.safe_id(state["relationships"]["run"]["data"]["id"], "run")
        extra = []
        if root == "bootstrap" and updated["projects"]:
            extra.append("TF_VAR_github_tokens")
            if phase == "publisher":
                extra.append("TF_VAR_publisher_keys")
        context = dict(
            anchor, prior_run_id=prior, organization=ledger["organization"], repository=repo, sha=sha,
            workspace="gptclaw-bootstrap" if root == "bootstrap" else "gptclaw-foundation-" + ledger["account_id"],
            phase=phase, root=root, request_id=bundle["request_id"], target_sha256=digest(bundle),
            resource_count=len(inventory.assets(ledger, root)), sensitive_inputs=extra,
            expires_at=bundle["expires_at"],
        )
        rid = "" if operation == "plan" else continuation.resolve_run_id(remote, context)

        def run(action):
            return continuation.execute(remote, action, context, payload, files, expected, rid=rid,
                                        review=review if action == "apply" else "")

    if operation == "apply":
        result = run("observe")
        require(result["status"] == "review-required" and result["receipt_sha256"] == review,
                "reviewed run changed or already confirmed, observe only")
        initial_access.check_window(bundle)
        release.current_main(repo)
    return run(operation)


def main():
    env = os.environ
    raw = env.pop(REQUEST, "")
    token = env.pop(TOKEN, "")
    require(token and raw and len(raw.encode()) <= 45000, "missing or oversized private registration")
    bundle = json.loads(raw, object_pairs_hook=unique)
    require(bundle["request_id"] == env["REQUEST_ID"] and digest(bundle) == env["TARGET_SHA256"],
            "registration fingerprint mismatch")
    repo = env["GITHUB_REPOSITORY"]
    dispatch_identity(repo, env)
    result = execute(release.Remote(token, minimum_interval=2.2, expires_at=bundle["expires_at"]), bundle, env["OPERATION"],
                     env["REVIEW"], repo, env["GITHUB_SHA"], env[SEALED])
    # The owner's helper reads just this line. Never emit names, totals, IDs, payloads or plans.
    print("Registration result", result["status"], result["receipt_sha256"])


if __name__ == "__main__":
    try:
        main()
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except Exception:
        sys.exit("Unable to verify registration. Reconcile by observation before any further action.")
