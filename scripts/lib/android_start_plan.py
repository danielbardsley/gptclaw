"""Fail closed on anything except a fully refreshed, retained Android start."""

import hashlib
import json
import re

INSTANCE = "aws_instance.android_runner"
POWER = "aws_ec2_instance_state.android_runner"
HOST = "aws_instance.dev_host"
PROJECT_VOLUME = "aws_ebs_volume.projects"
PROJECT_ATTACHMENT = "aws_volume_attachment.projects"
RUNNER = "forge-android-01"
REGION = "us-east-1"


class Refusal(Exception):
    """Only fixed messages and validated public labels may reach the workflow."""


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


# Only these fields are eligible for a shutdown observation. No writes are
# allowed to the observed address fields.
SHUTDOWN_FIELDS = {
    INSTANCE: {"instance_state", "public_ip", "public_dns", "associate_public_ip_address"},
    POWER: {"state"},
}

# Public diagnostics may name only reviewed labels. This set grants no
# permission to accept a change. Never print values or unreviewed keys.
DRIFT_LABELS = SHUTDOWN_FIELDS[INSTANCE] | SHUTDOWN_FIELDS[POWER] | {
    "id", "instance_id", "region", "arn", "tags", "tags_all", "ami", "user_data_base64",
    "root_block_device", "ebs_block_device", "volume_id", "network_interface", "private_ip",
    "private_dns", "security_groups", "vpc_security_group_ids", "metadata_options",
    "cpu_options", "maintenance_options", "private_dns_name_options", "instance_type",
    "primary_network_interface", "primary_network_interface_id", "secondary_network_interface",
    "iam_instance_profile", "subnet_id", "user_data", "volume_tags", "source_dest_check",
    "policy", "inline_policy", "assume_role_policy", "managed_policy_arns", "thumbprint_list",
}


# This instance has no inline EBS configuration. The provider also reports the
# separately managed projects volume in the instance's computed device list.
EBS_FIELDS = {"device_name", "volume_id", "delete_on_termination", "encrypted", "kms_key_id",
              "volume_size", "volume_type", "snapshot_id", "iops", "throughput", "tags", "tags_all"}


def changed_fields(old, new):
    return {k for k in old.keys() | new.keys()
            if k not in old or k not in new or type(old[k]) is not type(new[k]) or old[k] != new[k]}


def check_project_disk(change, resources, outputs, deployment, runner_id):
    """Prove a tag-only refresh against the independent, unchanged volume and attachment."""
    prefix = "Unexpected resource drift. aws_instance.dev_host.ebs_block_device"
    old, host = change["before"], change["after"]
    previous, current = old["ebs_block_device"], host["ebs_block_device"]
    require(isinstance(previous, list) and isinstance(current, list)
            and len(previous) == len(current) == 1
            and isinstance(previous[0], dict) and isinstance(current[0], dict),
            f"{prefix} requires exactly one retained device.")
    prior, disk = previous[0], current[0]
    diff = changed_fields(prior, disk)
    labels = sorted(diff & EBS_FIELDS)
    if diff - EBS_FIELDS:
        labels.append("unlisted field")
    prefix += " (" + ", ".join(labels) + ")"
    require(diff and diff <= {"tags", "tags_all"}, f"{prefix} has non-tag drift.")

    # All managed resources except Android power have already passed the
    # no-op check. Refuse any disagreement with their refreshed identities.
    volume = resources[PROJECT_VOLUME]["before"]
    attachment = resources[PROJECT_ATTACHMENT]["before"]
    require(host == resources[HOST]["before"]
            and host["id"] == attachment["instance_id"] == outputs["instance_id"]["before"]
            and host["id"] != runner_id and re.fullmatch(r"i-[0-9a-f]{17}", host["id"])
            and disk["volume_id"] == volume["id"] == attachment["volume_id"]
            and volume["id"] == outputs["data_volume_id"]["before"]
            and re.fullmatch(r"vol-[0-9a-f]{17}", volume["id"])
            and host["region"] == volume["region"] == REGION
            and disk["device_name"] == attachment["device_name"] == "/dev/sdf"
            and attachment["force_detach"] is False and disk["delete_on_termination"] is False
            and disk["encrypted"] is volume["encrypted"] is True
            and disk["volume_type"] == volume["type"] == "gp3"
            and disk["volume_size"] == volume["size"]
            and all(disk[k] == volume[k] for k in ("kms_key_id", "iops", "throughput")),
            f"{prefix} does not match the protected projects volume and attachment.")

    # The provider can include or deduplicate defaults in 'tags'. The full
    # refreshed map must equal the authoritative volume's 'tags_all'. Only
    # a previous revision in the cached copy may differ in value.
    explicit, full = volume["tags"], volume["tags_all"]
    cached = prior.get("tags_all")
    require(isinstance(cached, dict) and isinstance(full, dict) and isinstance(explicit, dict)
            and full.get("DeploymentRevision") == deployment
            and explicit.get("GptClawBackup") == "development-projects" and explicit.get("Name")
            and disk.get("tags_all") == full
            and changed_fields(cached, full) <= {"DeploymentRevision"}
            and re.fullmatch(r"[0-9a-f]{40}", cached.get("DeploymentRevision") or "")
            and all(isinstance(block.get("tags"), dict)
                    and explicit.items() <= block["tags"].items() <= block["tags_all"].items()
                    for block in (prior, disk)),
            f"{prefix} cannot be verified against the deployed project tags.")
    return digest([host["id"], prior, disk])


def check_drift(entries, instance_id, resources, outputs, deployment):
    project_disk = None
    seen = set()
    failures = []
    for entry in entries:
        change = check_change(entry)
        address = entry["address"]
        # Resources have already been matched against the checked-in inventory.
        require(address in resources, "Unexpected resource drift outside the deployed inventory.")
        require(address not in seen, "Duplicate resource drift observation.")
        seen.add(address)
        require(change["actions"] == ["update"], f"Unexpected drift action on {address}.")
        before, after = change["before"], change["after"]
        diff = changed_fields(before, after)
        if address == HOST and diff == {"ebs_block_device"}:
            require(entry["mode"] == "managed" and entry["provider_name"] == "registry.terraform.io/hashicorp/aws"
                    and entry["type"] + "." + entry["name"] == HOST, "Unexpected development host source.")
            try:
                project_disk = check_project_disk(change, resources, outputs, deployment, instance_id)
            except (KeyError, TypeError, AttributeError, ValueError):
                raise Refusal("Incomplete aws_instance.dev_host.ebs_block_device evidence.") from None
            continue
        field = "state" if address == POWER else "instance_state"
        if address not in SHUTDOWN_FIELDS:
            reason = "outside the Android runner"
        elif before.get("id") != instance_id or after.get("id") != instance_id:
            reason = "inconsistent with the retained instance ID"
        elif (diff <= SHUTDOWN_FIELDS[address] and after.get(field) == "stopped"
              and before.get(field) in ("running", "stopped")
              and not any(after.get(k) for k in diff - {field})):
            continue
        else:
            reason = "outside a routine Android shutdown"

        labels = sorted(diff & DRIFT_LABELS)
        if diff - DRIFT_LABELS:
            labels.append("unlisted field")
        fields = ", ".join(labels) or "no visible field difference"
        failures.append(f"{address} ({fields}) is {reason}.")
    if failures:
        raise Refusal("Unexpected resource drift. " + " ".join(failures)
                      + " Inspect the HCP run before any apply.")
    return project_disk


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

    outputs = plan["output_changes"]
    project_disk = check_drift(plan.get("resource_drift", []), target, resources, outputs, deployment)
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
                       outputs["android_runner"]["after"], project_disk])
    return None
