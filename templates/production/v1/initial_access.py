"""Temporary HCP Free access for the two initial, create-only account runs."""

import datetime as dt
import json
import re

import release
import sole_operator
from launch import digest, exact, require

ENVIRONMENT = "foundation-initial"
ADDITIONS = {"initial-trust": 14, "initial-account": 2}


def check_environment(repo):
    path = "environments/" + ENVIRONMENT
    env = sole_operator.github_json(repo, path)
    rules = sole_operator.github_json(repo, path + "/deployment-branch-policies")
    policies = rules["branch_policies"]
    require(
        env["name"] == ENVIRONMENT
        and env["deployment_branch_policy"]["custom_branch_policies"] is True
        and env["deployment_branch_policy"]["protected_branches"] is False
        and rules["total_count"] == len(policies) == 1
        and policies[0]["name"] == "main"
        and policies[0].get("type", "branch") == "branch",
        "initial access requires an environment restricted to main",
    )


def check_window(target):
    # This is a dispatch deadline. HCP token expiry and revocation are separate.
    deadline = dt.datetime.strptime(target["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC)
    require(
        dt.timedelta() < deadline - dt.datetime.now(dt.UTC) <= dt.timedelta(hours=2),
        "initial access must expire within two hours",
    )


def prepare(target, phase, request_id):
    require(
        phase in ADDITIONS and re.fullmatch("[a-z0-9][a-z0-9-]{7,63}", request_id),
        "invalid initial request",
    )
    extra = "administrator_arn" if phase == "initial-trust" else "budget_usd alert_email"
    exact(target, "account_id region organization workspace_id expires_at " + extra)
    check_window(target)
    release.safe_id(target["workspace_id"], "ws")
    account = target["account_id"]
    require(
        re.fullmatch("[0-9]{12}", account)
        and re.fullmatch("[a-z]{2}-[a-z]+-[0-9]+", target["region"])
        and re.fullmatch("[A-Za-z0-9_-]+", target["organization"]),
        "invalid account, region or organization",
    )
    if phase == "initial-trust":
        arn = target["administrator_arn"]
        name = r"[A-Za-z0-9+=,.@_-]{1,64}"
        role = re.fullmatch(f"arn:aws:sts::{account}:assumed-role/({name})/" + r"[A-Za-z0-9+=,.@_-]{2,64}", arn)
        user = re.fullmatch(f"arn:aws:iam::{account}:user/(?:[A-Za-z0-9+=,.@_-]+/)*({name})", arn)
        principal = role or user
        require(
            principal and not re.match(r"gptclaw-(dev|foundation|tailscale)|deploy-|build-", principal[1], re.I),
            "expected the independent administrator identity",
        )
    else:
        require(
            type(target["budget_usd"]) is int and target["budget_usd"] > 0
            and re.fullmatch(r"[^@\s]+@[^@\s]+[.][^@\s]+", target["alert_email"]),
            "specify the approved account budget and recipient",
        )
    return {"request_id": request_id, "phase": phase, "target_sha256": digest(target)}


def configuration(target, phase):
    if phase == "initial-trust":
        values = {k: target[k] for k in ("account_id", "region", "organization", "administrator_arn")}
        return "gptclaw-bootstrap", "bootstrap", {"initial": values}
    require(phase == "initial-account", "unknown initial phase")
    values = {k: target[k] for k in ("account_id", "region", "budget_usd", "alert_email")}
    return "gptclaw-foundation-" + target["account_id"], "foundation", {"account": values}


def session_policy(target):
    """Offline scope reduction for an existing, temporary AWS session."""
    prepare(target, "initial-trust", "scope-only")
    iam = "arn:aws:iam::" + target["account_id"]
    roles = [iam + ":role/gptclaw-foundation-" + phase for phase in ("plan", "apply")]
    grants = [iam + ":policy/gptclaw-foundation-" + phase for phase in ("plan", "apply")]
    boundary = iam + ":policy/gptclaw-foundation-boundary"

    def allow(actions, resources, **conditions):
        statement = {"Effect": "Allow", "Action": ["iam:" + a for a in actions], "Resource": resources}
        if conditions:
            statement["Condition"] = {"ArnEquals": {"iam:" + k: v for k, v in conditions.items()}}
        return statement

    statements = [
        allow(["GetOpenIDConnectProvider"], iam + ":oidc-provider/app.terraform.io"),
        allow(["CreatePolicy", "TagPolicy", "GetPolicy", "GetPolicyVersion", "ListPolicyTags"], grants + [boundary]),
        allow(["CreateRole"], roles, PermissionsBoundary=boundary),
        allow(["TagRole", "GetRole", "ListRolePolicies", "ListAttachedRolePolicies", "ListRoleTags"], roles),
        *[allow(["AttachRolePolicy"], role, PermissionsBoundary=boundary, PolicyARN=grant)
          for role, grant in zip(roles, grants, strict=True)],
    ]
    policy = json.dumps({"Version": "2012-10-17", "Statement": statements}, separators=(",", ":"))
    require(len(policy) <= 2048, "scope exceeds AWS session policy limit")
    return policy
