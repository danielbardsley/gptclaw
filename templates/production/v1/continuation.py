"""Continue an existing account workspace through HCP. Never print private receipts.

The caller verifies the operator, workflow, environment, public request pointer
and private registry, and builds the complete desired root from reviewed Git.
This adapter separately binds the resulting files, inventory, input versions,
prior state, request and main revision to one HCP run. A failed write is never
retried here. Recover it by observation under the same private request.
"""

import datetime as dt
import hashlib
import json
import os
import re
import time
from decimal import Decimal
from urllib.parse import urlencode

import release
from launch import Blocked, digest, exact, fresh, require, unique


ADMISSION = "terraform_data.admission"
GITHUB_ISSUER = "aws_iam_openid_connect_provider.github[0]"
BUDGET = 'aws_budgets_budget.limit["account"]'
AWS_ENV = ("TFC_AWS_PROVIDER_AUTH", "TFC_AWS_PLAN_ROLE_ARN", "TFC_AWS_APPLY_ROLE_ARN")
POLICIES = {"aws_iam_policy.boundary", *(f'aws_iam_policy.phase["{p}"]' for p in ("plan", "apply"))}
BOOTSTRAP = {
    ADMISSION, *POLICIES, "tfe_project.foundation", "tfe_workspace.foundation",
    "tfe_workspace_settings.foundation", *(f'tfe_variable.dynamic["{key}"]' for key in AWS_ENV),
    *(f'aws_iam_{kind}.phase["{phase}"]' for kind in ("role", "role_policy_attachment")
      for phase in ("plan", "apply")),
}
FIELDS = ("organization workspace workspace_id root request_id sha repository expires_at "
          "target_sha256 phase state_version_id prior_run_id resource_count sensitive_inputs")


def _window(context):
    end = context["expires_at"]
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", end), "invalid access deadline")
    remaining = dt.datetime.fromisoformat(end) - dt.datetime.now(dt.UTC)
    require(dt.timedelta() < remaining <= dt.timedelta(hours=2), "outside the approved access window")


def _validate(context, files, expected):
    exact(context, FIELDS)
    _window(context)
    for key, kind in (("workspace_id", "ws"), ("state_version_id", "sv"), ("prior_run_id", "run")):
        release.safe_id(context[key], kind)
    root = context["root"]
    extra = context["sensitive_inputs"]
    require(
        re.fullmatch("[A-Za-z0-9_-]+", context["organization"])
        and re.fullmatch("[a-z0-9][a-z0-9-]{7,63}", context["request_id"])
        and re.fullmatch("[a-z0-9][a-z0-9-]{0,63}", context["phase"])
        and re.fullmatch("[a-f0-9]{64}", context["target_sha256"])
        and re.fullmatch("[A-Za-z0-9-]+/gptclaw", context["repository"])
        and re.fullmatch("[a-f0-9]{40}", context["sha"])
        and root in {"bootstrap", "foundation"}
        and isinstance(extra, list) and len(extra) == len(set(extra))
        and set(extra) <= {"TF_VAR_github_tokens", "TF_VAR_publisher_keys"}
        and (not extra or root == "bootstrap"),
        "incorrect continuation scope",
    )
    require(
        isinstance(expected, dict) and set(expected.values()) <= {"create", "update", "no-op"}
        and type(context["resource_count"]) is int
        and context["resource_count"] == sum(v != "create" for v in expected.values()),
        "incorrect prior inventory or requested actions",
    )
    required = {root + "/.terraform.lock.hcl", root + "/deployment.auto.tfvars.json"}
    allowed = set(required)
    folders = [root]
    if root == "bootstrap":
        folders.extend(["bootstrap/project", "bootstrap/repository"])
        allowed.add("bootstrap/aliases.tf.json")
    for path in files.keys() - allowed:
        directory, _, name = path.rpartition("/")
        require(directory in folders and re.fullmatch(r"[A-Za-z0-9_-]+\.tf", name)
                and not name.endswith("override.tf"), "unexpected account archive paths")
    require(required <= files.keys() and any(k.endswith(".tf") for k in files),
            "incomplete account archive")
    config = json.loads(files[root + "/deployment.auto.tfvars.json"], object_pairs_hook=unique)
    if context["phase"] == "github-issuer":
        require(root == "bootstrap" and config["projects"] == {} and not extra
                and expected == {**dict.fromkeys(BOOTSTRAP, "no-op"), GITHUB_ISSUER: "create"},
                "issuer creation must be the sole addition to the original bootstrap")
    elif GITHUB_ISSUER in expected:
        require(expected[GITHUB_ISSUER] == "no-op", "preserve the managed GitHub issuer")
    if root == "bootstrap":
        require(config.get("manage_github_issuer", False) is (GITHUB_ISSUER in expected),
                "GitHub issuer ownership differs from the approved inventory")
        required_inputs = {"TF_VAR_github_tokens"} if config["projects"] else set()
        if context["phase"] == "publisher":
            require(sum(p["stage"] == "publisher" for p in config["projects"].values()) == 1,
                    "publisher material requires one new project")
            required_inputs.add("TF_VAR_publisher_keys")
        require(context["workspace"] == "gptclaw-bootstrap"
                and config["initial"]["organization"] == context["organization"]
                and set(extra) == required_inputs
                and all(expected.get(k) == "no-op" for k in BOOTSTRAP - POLICIES)
                and all(expected.get(k) in {"no-op", "update"} for k in POLICIES),
                "administrative baseline must be retained")
    else:
        account = config["account"]["account_id"]
        projects = config["projects"]
        require(re.fullmatch("[0-9]{12}", account)
                and context["workspace"] == "gptclaw-foundation-" + account
                and expected.get(BUDGET) == "no-op"
                and expected.get(ADMISSION) in {"no-op", "update"}
                and projects == sorted(set(projects))
                and all(re.fullmatch(r'[a-z][a-z0-9]{2,11}', k) for k in projects)
                and expected.keys() - {BUDGET, ADMISSION} == {f'aws_ecr_repository.build["{k}"]' for k in projects}
                and all(expected[k] in {"no-op", "create"} for k in expected.keys() - {BUDGET, ADMISSION}),
                "account budget and retained registries must be unchanged")
    return config


def _bindings(remote, context, *, observing=False):
    """Reject inherited authority and bind even opaque provider inputs by version."""
    prefix = "/workspaces/" + context["workspace_id"]

    def listed(suffix):
        doc = remote.api(prefix + suffix)
        require(not doc.get("links", {}).get("next")
                and not doc.get("meta", {}).get("pagination", {}).get("next-page"),
                "incomplete account workspace inventory")
        return doc["data"]

    require(listed("/varsets") == [], "remove inherited workspace variable sets")
    for direction in ("inbound", "outbound"):
        query = urlencode({"filter[run-trigger][type]": direction})
        require(listed("/run-triggers?" + query) == [], "remove account workspace run triggers")
    if context["root"] == "bootstrap":
        wanted = dict.fromkeys(["TF_VAR_bootstrap_session", "TFE_TOKEN", *context["sensitive_inputs"]])
    else:
        iam = "arn:aws:iam::" + context["workspace"][-12:] + ":role/gptclaw-foundation-"
        wanted = dict(zip(AWS_ENV, ("true", iam + "plan", iam + "apply"), strict=True))
    versions = {}
    for item in listed("/vars"):
        a = item.get("attributes") if isinstance(item, dict) else None
        require(isinstance(a, dict), "missing account variable metadata")
        key = a.get("key")
        require(isinstance(key, str) and key in wanted and key not in versions,
                "unexpected or duplicate account workspace variable")
        require(a.get("category") == "env", "use Environment variables for account workspace inputs")
        require(a.get("sensitive") is (wanted[key] is None),
                "check account variable sensitivity, bootstrap inputs must be sensitive")
        require((wanted[key] is None or a.get("value") == wanted[key]) and item.get("id") and a.get("version-id"),
                "unexpected account role or missing variable version")
        versions[key] = (item["id"], a["version-id"])
    if not observing or context["root"] != "bootstrap":
        require(versions.keys() == wanted.keys(), "missing account workspace variables")
    return versions


def _workspace(remote, context, rid=None):
    return release.inspect_workspace(
        remote, context["root"], context["workspace_id"], initial=True, lock_run=rid,
        org=context["organization"], name=context["workspace"], details=True,
    )


def _related(obj, key):
    try:
        return obj["relationships"][key]["data"]["id"]
    except (KeyError, TypeError):
        raise Blocked("missing account workspace, state or run relationship") from None


def producing_run(remote, sid):
    """Bind the original state to its producer, even when observing a later apply."""
    state = remote.api("/state-versions/" + release.safe_id(sid, "sv")).get("data")
    require(isinstance(state, dict) and state.get("id") == sid, "wrong prior state")
    attrs = state.get("attributes")
    require(isinstance(attrs, dict) and attrs.get("status") == "finalized", "prior state must be finalized")
    require("intermediate" not in attrs or attrs["intermediate"] is False, "prior state marked intermediate or invalid")
    return release.safe_id(_related(state, "run"), "run")


def _inventory(remote, context, info, applied=None, additions=0):
    """Only read state *metadata*. Never follow its download links."""
    sid = release.safe_id(_related(info, "current-state-version"), "sv")
    if applied and sid == context["state_version_id"]:
        return None  # HCP has not published the new state yet.
    require(applied or sid == context["state_version_id"], "unexpected account state version")
    # The workspace endpoint identifies the current Terraform input independently
    # of whether the response also includes the intermediate flag.
    wid = release.safe_id(context["workspace_id"], "ws")
    require(info.get("id") == wid, "wrong inventory workspace")
    state = remote.api(f"/workspaces/{wid}/current-state-version").get("data")
    require(isinstance(state, dict) and state.get("id") == sid
            and _related(state, "run") == (applied or context["prior_run_id"]),
            "wrong current state version or producing run")
    a = state.get("attributes")
    require(isinstance(a, dict) and a.get("status") == "finalized", "current state must be finalized")
    require("intermediate" not in a or a["intermediate"] is False, "current state marked intermediate or invalid")
    if applied and a.get("resources-processed") is False:
        return None  # Resource metadata is extracted asynchronously.
    require(a.get("resources-processed") is True, "current state resource processing is unconfirmed")
    require(a.get("terraform-version") == "1.16.5", "current state must report Terraform 1.16.5")
    require(release.managed_count(info, state) == context["resource_count"] + additions,
            "account workspace inventory changed or not yet reconciled")
    return sid


def _run(remote, context, rid):
    run = remote.api("/runs/" + release.safe_id(rid, "run"))["data"]
    require(run["id"] == rid and _related(run, "workspace") == context["workspace_id"],
            "wrong account run")
    return run


def check_initial_metadata(remote, root, name, info):
    """Validate one existing workspace before the initial issuer token transfer."""
    require(remote.read_only, "initial metadata check requires a read-only client")
    sid = release.safe_id(_related(info, "current-state-version"), "sv")
    context = dict(root=root, workspace=name, workspace_id=info["id"], state_version_id=sid,
                   prior_run_id=producing_run(remote, sid), sensitive_inputs=[],
                   resource_count=len(BOOTSTRAP) if root == "bootstrap" else 2)
    _inventory(remote, context, info)
    # A scoped AWS session can be added after this check. Every actual plan
    # and confirmation still requires all inputs and their original versions.
    available = _bindings(remote, context, observing=True)
    if root == "bootstrap":
        require("TFE_TOKEN" in available, "set the sensitive TFE_TOKEN environment variable in bootstrap")


def _check_budget(after, account):
    notifications = after["notification"]
    require(after["name"] == "launch-account" and after["budget_type"] == "COST"
            and after["limit_unit"] == "USD" and after["time_unit"] == "MONTHLY"
            and Decimal(after["limit_amount"]) == account["budget_usd"]
            and len(notifications) == 1, "unexpected account budget")
    n = notifications[0]
    require(n["notification_type"] == "ACTUAL" and n["threshold"] == 80
            and n["threshold_type"] == "PERCENTAGE" and n["comparison_operator"] == "GREATER_THAN"
            and n["subscriber_email_addresses"] == [account["alert_email"]]
            and not n.get("subscriber_sns_topic_arns"), "unexpected account alert")


def _check_policy(address, after, config):
    """Review the actual delegation independently of the generated Terraform."""
    initial = config["initial"]
    account, region = initial["account_id"], initial["region"]
    budget = f"arn:aws:budgets::{account}:budget/launch-account"
    repositories = {f"arn:aws:ecr:{region}:{account}:repository/build/{key}"
                    for key, p in config["projects"].items() if p["stage"] in {"ecr", "active"}}
    budget_actions = {"budgets:ViewBudget", "budgets:ListTagsForResource"}
    ecr_actions = {"ecr:DescribeRepositories", "ecr:ListTagsForResource"}
    if address != 'aws_iam_policy.phase["plan"]':
        budget_actions.update({"budgets:ModifyBudget", "budgets:TagResource"})
        ecr_actions.update({"ecr:CreateRepository", "ecr:TagResource",
                            "ecr:PutImageScanningConfiguration", "ecr:PutImageTagMutability"})
    policy = json.loads(after["policy"], object_pairs_hook=unique)
    exact(policy, "Version Statement")
    require(repositories and policy["Version"] == "2012-10-17" and len(policy["Statement"]) == 2,
            "unexpected foundation policy structure")
    allowed = {frozenset({budget}): budget_actions, frozenset(repositories): ecr_actions}
    for stmt in policy["Statement"]:
        exact(stmt, "Effect Resource Action")
        resources = stmt["Resource"]
        key = frozenset([resources] if isinstance(resources, str) else resources)
        require(stmt["Effect"] == "Allow" and key in allowed and set(stmt["Action"]) == allowed[key],
                "unexpected foundation policy scope")
        del allowed[key]


def _check_repository(address, after):
    key = address.split('"')[1]
    encryption = after["encryption_configuration"]
    require(after["name"] == "build/" + key and after["tags"]["Project"] == key
            and after["image_tag_mutability"] == "IMMUTABLE" and after["force_delete"] is False
            and after["image_scanning_configuration"] == [{"scan_on_push": True}]
            and len(encryption) == 1 and encryption[0]["encryption_type"] == "AES256",
            "unexpected build registry settings")


def _plan(remote, pid, expected, config):
    changes = list(expected.values())
    changing = set(changes) != {"no-op"}
    plan = remote.api("/plans/" + pid)["data"]
    a = plan["attributes"]
    require(plan["id"] == pid and a["status"] == "finished" and a["has-changes"] is changing
            and a["resource-additions"] == changes.count("create")
            and a["resource-changes"] == changes.count("update")
            and a["resource-destructions"] == a["resource-imports"] == 0
            and not a.get("action-invocations") and not a.get("generated-configuration"),
            "unexpected account plan totals or status")
    # May include sensitive values. Do not persist, print or include this in a receipt.
    doc = remote.api("/plans/" + pid + "/json-output")
    require(doc["terraform_version"] == "1.16.5" and doc["format_version"].startswith("1.")
            and doc["complete"] is True and doc["errored"] is False
            and doc["applyable"] is changing and not doc.get("deferred_changes")
            and not doc.get("resource_drift") and not doc.get("action_invocations")
            and all(c["actions"] == ["no-op"] for c in doc.get("output_changes", {}).values()),
            "incomplete account plan, drift or extra actions")
    seen = set()
    for item in doc["resource_changes"]:
        address, change = item["address"], item["change"]
        require(not item.get("deposed") and not item.get("previous_address")
                and change.get("importing") is None and not change.get("replace_paths"),
                "replacement, move or import in account plan")
        if item["mode"] == "data":
            require(change["actions"] in (["no-op"], ["read"]), "invalid data source action")
            continue
        require(item["mode"] == "managed" and address in expected and address not in seen
                and change["actions"] == [expected[address]], "unapproved account resource or action")
        seen.add(address)
        if address == GITHUB_ISSUER:
            after = change["after"]
            host = "token.actions.githubusercontent.com"
            urls = {"https://" + host}
            if expected[address] == "no-op":
                # IAM GetOpenIDConnectProvider can return the host without the HTTPS scheme.
                urls.add(host)
                arn = f"arn:aws:iam::{config['initial']['account_id']}:oidc-provider/{host}"
                require(after.get("arn") == arn, "wrong retained GitHub issuer ARN")
            require(after.get("url") in urls and after.get("client_id_list") == ["sts.amazonaws.com"],
                    "unexpected GitHub issuer or STS audience")
        if address == BUDGET:
            _check_budget(change["after"], config["account"])
        if address in POLICIES and expected[address] == "update":
            _check_policy(address, change["after"], config)
        if address.startswith("aws_ecr_repository.build["):
            _check_repository(address, change["after"])
        if address == ADMISSION and "account" in config:
            require(change["after"]["input"] == config["projects"], "incorrect registry admission")
    require(seen == expected.keys(), "incomplete managed resource inventory")
    return changing


def _key(context):
    return "continue-" + context["request_id"]


def resolve_run_id(remote, context):
    """Private lookup only. Always revalidate the returned ID in execute."""
    return release.observation_id(remote, release.safe_id(context["workspace_id"], "ws"), _key(context), "")


def _ready(context):
    require(os.environ["GITHUB_REPOSITORY"] == context["repository"]
            and os.environ["GITHUB_SHA"] == context["sha"]
            and os.environ["GITHUB_RUN_ATTEMPT"] == "1", "incorrect workflow revision or retry")
    release.current_main(context["repository"])
    _window(context)


def _await(remote, context, rid, message, *, applying=False):
    for _ in range(30):
        _window(context)
        run = _run(remote, context, rid)
        release.check_run_scope(run, context["workspace_id"], message)
        a = run["attributes"]
        if a["status"] in {"errored", "canceled", "force_canceled", "discarded",
                           "policy_override", "policy_soft_failed"}:
            raise Blocked("account run failed, reconcile privately")
        if a["status"] in {"applied", "planned_and_finished"} or (
            not applying and a["actions"]["is-confirmable"] is True
        ):
            require(_related(run, "input-state-version") == context["state_version_id"],
                    "account run used a different state version")
            return run
        time.sleep(10)
    raise Blocked("outcome unknown, observe this request only")


def execute(remote, operation, context, payload, files, expected, rid="", *, review=""):
    """Validate a fresh scan or advance precisely one serialised account request."""
    release.check_operation(operation, rid)
    require(re.fullmatch("[a-f0-9]{64}", review) if operation == "apply" else not review,
            "apply requires a reviewed account receipt")
    context = {"sensitive_inputs": [], **context}
    config = _validate(context, files, expected)
    release.check_archive(payload, files)
    workspace = context["workspace_id"]
    if operation != "observe":
        _ready(context)
    if operation == "plan":
        require(not remote.lookup(workspace, _key(context)), "duplicate request, observe instead")
    else:
        rid = release.observation_id(remote, workspace, _key(context), rid)
    info = _workspace(remote, context, rid or None)
    current = _related(info, "current-run")
    prior = context["prior_run_id"]
    previous = _run(remote, context, prior)
    prior_message = previous["attributes"]["message"]
    release.check_run_scope(previous, workspace, prior_message)
    require(previous["attributes"]["status"] == "applied"
            and prior_message.startswith(("bootstrap-", "continue-")), "prior account apply not verified")
    if operation == "plan":
        if current != prior:
            require(_run(remote, context, current)["attributes"]["status"] == "planned_and_finished",
                    "reconcile the outstanding account run")
    else:
        require(current == rid, "request is not the current account run")
    if operation != "observe":
        _inventory(remote, context, info)
    versions = _bindings(remote, context, observing=operation == "observe")
    scope = digest({
        "context": context, "expected": expected,
        "files": {path: hashlib.sha256(content).hexdigest() for path, content in files.items()},
    })
    prefix = f"{_key(context)} {context['sha']} {scope} "
    if operation == "observe":
        # Cleanup can remove temporary inputs after an interrupted confirmation.
        # Recover their original version digest only for read-only reconciliation.
        message = _run(remote, context, rid)["attributes"]["message"]
        require(message.startswith(prefix) and re.fullmatch("[a-f0-9]{64}", message[len(prefix):]),
                "incorrect account observation scope")
    else:
        message = prefix + digest(versions)
    fingerprint = digest(message)
    if operation == "plan":
        _ready(context)
        rid = remote.submit(workspace, message, payload)
    run = _await(remote, context, rid, message)
    fresh(run["attributes"]["created-at"], dt.datetime.now(dt.UTC), 7200)
    pid = release.safe_id(_related(run, "plan"), "plan")
    cid = release.safe_id(_related(run, "configuration-version"), "cv")
    receipt = digest([fingerprint, rid, pid, cid])
    release.confirm_archive(remote, run, files)
    changing = _plan(remote, pid, expected, config)
    require(changing == (run["attributes"]["status"] != "planned_and_finished"),
            "wrong terminal status for account plan")
    if operation == "apply":
        require(changing, "a no-change plan must never be applied")
        release.validate_run(run, workspace, message, dt.datetime.now(dt.UTC))
        require(versions == _bindings(remote, context), "account inputs changed")
        latest = _workspace(remote, context, rid)
        require(_related(latest, "current-run") == rid and resolve_run_id(remote, context) == rid,
                "account workspace or request changed")
        _inventory(remote, context, latest)
        check = _run(remote, context, rid)
        release.validate_run(check, workspace, message, dt.datetime.now(dt.UTC))
        require(_related(check, "plan") == pid and _related(check, "configuration-version") == cid
                and _related(check, "input-state-version") == context["state_version_id"]
                and review == receipt, "account plan or receipt changed before confirmation")
        _ready(context)
        remote.api("/runs/" + rid + "/actions/apply", {"comment": "Reviewed account request " + fingerprint})
        run = _await(remote, context, rid, message, applying=True)
    provider = run["attributes"]["status"]
    require(_related(run, "plan") == pid and _related(run, "configuration-version") == cid,
            "account run relationships changed")
    applied = provider == "applied"
    if applied:
        require(changing and operation != "plan", "unexpected apply")
    elif changing:
        release.validate_run(run, workspace, message, dt.datetime.now(dt.UTC))
    for attempt in range(4):
        if attempt:
            time.sleep(3)
        _window(context)
        latest = _workspace(remote, context, rid)
        require(_related(latest, "current-run") == rid, "account workspace changed")
        sid = _inventory(remote, context, latest, rid if applied else None,
                         list(expected.values()).count("create") if applied else 0)
        if sid:
            break
    else:
        raise Blocked("account state metadata pending, observe this request only")
    _window(context)
    status = "deployed-unverified" if applied else "review-required" if changing else "no-change"
    return {"run": rid, "plan": pid, "provider": provider, "status": status, "state_version_id": sid,
            "receipt_sha256": receipt}
