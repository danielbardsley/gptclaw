"""Fail closed on anything except a fully refreshed, retained Android start."""

import hashlib
import json
import re

INSTANCE = "aws_instance.android_runner"
POWER = "aws_ec2_instance_state.android_runner"
RUNNER = "forge-android-01"
REGION = "us-east-1"


class Refusal(Exception):
    """Only fixed, non-sensitive messages may be displayed by the workflow."""


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def known(mask):
    if isinstance(mask, dict):
        return all(known(value) for value in mask.values())
    if isinstance(mask, list):
        return all(known(value) for value in mask)
    return mask is False


def check_change(entry):
    change = entry["change"]
    require(not any(key in entry for key in ("previous_address", "deposed"))
            and not any(key in change for key in ("importing", "replace_paths", "generated_config"))
            and known(change.get("after_unknown", False)),
            "Unresolved, imported, moved or replaced resource.")
    return change


def check_drift(entries, instance_id):
    # A timer stop can release the ephemeral public IP. Never allow a write to it.
    allowed = {
        INSTANCE: {"instance_state", "public_ip", "public_dns", "associate_public_ip_address"},
        POWER: {"state"},
    }
    for entry in entries:
        change = check_change(entry)
        before, after = change["before"], change["after"]
        address = entry["address"]
        require(address in allowed and change["actions"] == ["update"]
                and before["id"] == after["id"] == instance_id,
                "Unexpected resource drift.")
        diff = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}
        field = "state" if address == POWER else "instance_state"
        require(diff <= allowed[address] and after[field] == "stopped"
                and before[field] in ("running", "stopped")
                and not any(after.get(k) for k in diff - {field}),
                "Drift is outside a routine Android shutdown.")


def inspect_plan(plan, deployment, runner, inventory, version):
    """Return a private identity binding for a start, or None for an observed no-op."""
    require(plan["terraform_version"] == version and plan["format_version"].startswith("1.")
            and plan["complete"] is True and plan["errored"] is False
            and not plan.get("deferred_changes") and not plan.get("action_invocations")
            and plan["checks"] and all(c["status"] == "pass" for c in plan["checks"]),
            "Incomplete plan or unsuccessful Terraform checks.")
    variables = plan["variables"]
    expected = {"android_runner_state": "running", "android_key_rotation": "none",
                "deployment_revision": deployment, "aws_region": REGION,
                "environment": "development"}
    require(all(variables[k]["value"] == v for k, v in expected.items()),
            "Unexpected deployment inputs.")
    account = variables["aws_account_id"]["value"]
    target = runner["instance_id"]
    require(re.fullmatch(r"[0-9]{12}", account) and re.fullmatch(r"i-[0-9a-f]{17}", target)
            and runner["tailscale_hostname"] == RUNNER
            and runner["requested_state"] in ("running", "stopped")
            and runner["automatic_stop"] == "4 hours after boot",
            "Unrecognized Android runner identity.")
    check_drift(plan.get("resource_drift", []), target)
    resources = {}
    for entry in plan["resource_changes"]:
        address = entry["address"]
        change = check_change(entry)
        if entry["mode"] == "data":
            require(change["actions"] in (["read"], ["no-op"]), "Unexpected data action.")
            continue
        require(entry["mode"] == "managed" and address not in resources
                and address == entry["type"] + "." + entry["name"]
                and entry["provider_name"] == "registry.terraform.io/hashicorp/aws",
                "Unexpected provider or resource identity.")
        if address != POWER:
            require(change["actions"] == ["no-op"] and change["before"] == change["after"],
                    "Plan would change infrastructure outside Android power.")
        resources[address] = change
    require(resources.keys() == inventory, "Plan does not cover the deployed resource inventory.")

    instance = resources[INSTANCE]["before"]
    disk, = instance["root_block_device"]
    require(instance["id"] == target and instance["tags"]["Name"] == RUNNER
            and instance["region"] == REGION
            and instance["arn"] == f"arn:aws:ec2:{REGION}:{account}:instance/{target}"
            and instance["instance_initiated_shutdown_behavior"] == "stop"
            and disk["encrypted"] is True and re.fullmatch(r"vol-[0-9a-f]{17}", disk["volume_id"]),
            "Retained instance or encrypted disk does not match.")
    power = resources[POWER]
    before = power["before"]
    require(before["id"] == before["instance_id"] == target and before["force"] is False
            and before["region"] == REGION
            and before["state"] == instance["instance_state"]
            and before["state"] in ("running", "stopped"),
            "Runner missing, transitioning or inconsistent.")
    start = before["state"] == "stopped"
    require(power["actions"] == (["update"] if start else ["no-op"])
            and power["after"] == dict(before, state="running") and plan["applyable"] is start,
            "Unexpected power transition or plan applicability.")

    outputs = plan["output_changes"]
    require(outputs["deployment_revision"]["before"] == deployment
            and outputs["android_runner"]["before"] == runner,
            "Deployment outputs changed since inspection.")
    for key, change in outputs.items():
        old, new = change["before"], change["after"]
        require(known(change["after_unknown"]), "Unknown output value.")
        if key == "android_key_rotation":
            require(old is None and new is None, "Key rotation must use the tested workflow.")
        if key == "android_runner":
            require(new == dict(runner, requested_state="running"), "Unexpected runner output.")
            if start and old != new:
                require(change["actions"] == ["update"], "Unexpected runner output action.")
                continue
        require(change["actions"] == ["no-op"] and old == new, "Unexpected output change.")
    if start:
        return digest([account, REGION, target, disk["volume_id"], power["before"], power["after"],
                       outputs["android_runner"]["after"]])
    return None
