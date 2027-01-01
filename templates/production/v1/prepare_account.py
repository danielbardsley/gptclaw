"""Prepare the first private account inventory on the operator's workstation.

Use AWS CLI reads only. Never dispatch a workflow or update an existing inventory.
"""
import argparse
import ipaddress
import json
import os
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

# Support Python isolated mode without importing anything from the current directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import enrol
import inventory
from launch import Blocked, require, unique

# Windows Python 3.12 cannot rely on mkdir's mode. Use the system Windows
# PowerShell and pass the new, still empty directory as data, never as code.
WINDOWS_ACL = r"""
$ErrorActionPreference = 'Stop'
$path = $env:GPTCLAW_NEW_FOLDER
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = [Security.AccessControl.DirectorySecurity]::new()
$acl.SetAccessRuleProtection($true, $false)
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
    $sid, 'FullControl', 'ContainerInherit, ObjectInherit', 'None', 'Allow'))
[IO.Directory]::SetAccessControl($path, $acl)
$actual = [IO.Directory]::GetAccessControl($path)
$rules = $actual.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])
if (!$actual.AreAccessRulesProtected -or $rules.Count -ne 1 -or
    $rules[0].IdentityReference.Value -ne $sid.Value -or
    $rules[0].AccessControlType -ne 'Allow' -or
    $rules[0].FileSystemRights -ne 'FullControl' -or
    $rules[0].InheritanceFlags -ne [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit') {
    exit 1
}
"""


def create_private(folder):
    folder.mkdir(mode=0o700)
    enrol.private(folder)
    if os.name == "nt":
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        result = subprocess.run(
            [str(shell), "-NoProfile", "-NonInteractive", "-Command", WINDOWS_ACL],
            env=dict(os.environ, GPTCLAW_NEW_FOLDER=str(folder)), stdin=subprocess.DEVNULL,
            capture_output=True, timeout=30,
        )
        require(result.returncode == 0, "unable to verify owner-only access. No private data written")


def aws(options, service, operation, *args):
    # Do not relay CLI diagnostics, request arguments or metadata to the terminal.
    result = subprocess.run(
        ["aws", service, operation, *args, "--profile", options.profile, "--region", options.region,
         "--output", "json", "--no-cli-pager", "--no-cli-auto-prompt"],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=60,
    )
    require(result.returncode == 0, "AWS read failed at " + operation + ". Check the selected sign-in")
    return json.loads(result.stdout, object_pairs_hook=unique)


def budget(options, account):
    def read(operation, *args):
        return aws(options, "budgets", operation, "--account-id", account, "--budget-name", "launch-account", *args)

    current = read("describe-budget")["Budget"]
    limit = current.get("BudgetLimit", {})
    usd = Decimal(limit.get("Amount", "0"))
    require(current["BudgetType"] == "COST" and current["TimeUnit"] == "MONTHLY" and limit.get("Unit") == "USD"
            and usd.is_finite() and usd > 0 and usd == usd.to_integral_value(), "check monthly account budget")
    alerts = read("describe-notifications-for-budget")["Notifications"]
    require(len(alerts) == 1 and alerts[0]["NotificationType"] == "ACTUAL"
            and alerts[0]["ComparisonOperator"] == "GREATER_THAN" and alerts[0]["Threshold"] == 80
            and alerts[0].get("ThresholdType", "PERCENTAGE") == "PERCENTAGE", "check budget notification")
    rule = "NotificationType=ACTUAL,ComparisonOperator=GREATER_THAN,Threshold=80,ThresholdType=PERCENTAGE"
    rows = read("describe-subscribers-for-notification", "--notification", rule)["Subscribers"]
    require(len(rows) == 1 and rows[0]["SubscriptionType"] == "EMAIL"
            and re.fullmatch(r"[^@\s]+@[^@\s]+[.][^@\s]+", rows[0]["Address"]), "check budget recipient")
    return int(usd), rows[0]["Address"]


def reservations(options):
    vpcs = aws(options, "ec2", "describe-vpcs")["Vpcs"]
    dev = [v for v in vpcs if any(t["Key"] == "TerraformWorkspace" and t["Value"] == "gptclaw-dev-host"
                                  for t in v.get("Tags", []))]
    require(len(dev) == 1, "expected exactly one tagged Dev VPC")
    networks = set()
    for vpc in vpcs:
        ranges = {a["CidrBlock"] for a in vpc["CidrBlockAssociationSet"]}
        require(vpc["CidrBlock"] in ranges, "incomplete VPC inventory")
        networks.update(map(ipaddress.IPv4Network, ranges))
    require(len(networks) == options.range_count, "VPC inventory changed. Recheck the distinct IPv4 ranges")
    # Existing VPCs can have overlapping ranges. Reserve the exact union.
    reserved = list(ipaddress.collapse_addresses(networks))
    for block in (options.rehearsal, options.project_range):
        require(block.prefixlen == 16 and block.subnet_of(ipaddress.IPv4Network("10.0.0.0/8"))
                and not any(block.overlaps(old) for old in reserved), "invalid or overlapping reservation")
        reserved.append(block)
    # The last candidate belongs to the future project, not the account exclusions.
    return [str(block) for block in reserved[:-1]]


def prepare(options):
    folder = options.folder
    require(folder.is_absolute() and folder == folder.resolve() and folder.parent.is_dir()
            and not folder.exists() and not folder.is_symlink()
            and not any((p / ".git").exists() for p in folder.parents),
            "use a new folder outside Git under an existing private directory. Preserve any previous files")
    require(options.hcp_used >= 14 and options.other_growth >= 0
            and options.hcp_used + options.other_growth + 1 + 42 <= 500, "check HCP usage and other growth")
    require(re.fullmatch(r"[0-9]{4}", options.account_ending) and re.fullmatch(r"[a-z]{2}-[a-z]+-[0-9]+", options.region)
            and re.fullmatch(r"[A-Za-z0-9_.-]+", options.profile), "check account suffix, region and profile")
    who = aws(options, "sts", "get-caller-identity")
    account, arn = who["Account"], who["Arn"]
    require(re.fullmatch("[0-9]{8}" + options.account_ending, account)
            and re.fullmatch(f"arn:aws:iam::{account}:user/" + r"([A-Za-z0-9+=,.@_-]+/)*[A-Za-z0-9+=,.@_-]{1,64}", arn)
            and not re.match("gptclaw-(dev|foundation|tailscale)|deploy-|build-|publish-|read-", arn.split("/")[-1], re.I),
            "check the AWS account and independent IAM user")
    usd, email = budget(options, account)
    ledger = dict(version=1, generation=0, account_id=account, organization=options.organization,
                  region=options.region, budget_usd=usd, parent_zone=None, zone_id=None,
                  capacity=dict.fromkeys(inventory.CAPACITY.split(), 0),
                  reserved_cidrs=reservations(options), retired=[], projects={})
    inventory.validate(ledger)
    setup = dict(account=dict(administrator_arn=arn, alert_email=email), selected="", project={},
                 hcp_used=options.hcp_used, other_growth=options.other_growth)
    create_private(folder)
    for name, data in (("inventory.json", ledger), ("setup.json", setup)):
        enrol.write_new(folder / name, (json.dumps(data, indent=2) + "\n").encode())
    require(enrol.validate_settings(folder) == (ledger, setup), "reconcile private files before continuing")
    print("Private account files prepared. No access or infrastructure changed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="New absolute private folder outside Git")
    for key in ("profile", "region", "organization", "account-ending"):
        parser.add_argument("--" + key, required=True)
    for key in ("hcp-used", "other-growth", "range-count"):
        parser.add_argument("--" + key, type=int, required=True)
    for key in ("rehearsal", "project-range"):
        parser.add_argument("--" + key, type=ipaddress.IPv4Network, required=True)
    prepare(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except Blocked as exc:
        sys.exit("Blocked. " + str(exc))
    except (Exception, KeyboardInterrupt):
        sys.exit("Preparation interrupted. Check AWS access and any local files before retrying.")
