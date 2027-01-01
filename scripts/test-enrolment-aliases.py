"""Verify two private registrations using only the initialized local providers and mocks."""
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Timer
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1] / "templates/production/v1"
sys.path.insert(0, str(ROOT))
import continuation
import inventory

sys.path.pop(0)
ADMIN = {"alert_email": "owner@example.invalid", "administrator_arn": "arn:aws:iam::111122223333:user/operator"}
ACCOUNT = {
    "version": 1, "generation": 0, "account_id": "111122223333", "region": "us-east-1",
    "organization": "Example", "parent_zone": "example.invalid", "zone_id": "ZEXAMPLE",
    "budget_usd": 100, "capacity": dict.fromkeys(inventory.CAPACITY.split(), 10),
    "reserved_cidrs": ["10.0.0.0/16", "10.1.0.0/16"], "retired": [], "projects": {},
}


def project(name, index):
    return {
        "repository": name, "github_owner": "operator", "operator_id": 123, "owner_id": 123,
        "repository_id": 450 + index, "publisher_app_id": 560 + index, "installation_id": 670 + index,
        "hcp_installation_id": "ghain-Example", "notification_user_id": "user-Example",
        "subject": f"repo:operator@123/{name}@{450 + index}:ref:refs/heads/main",
        "publisher_workflow": "operator/gptclaw/.github/workflows/enrolment-publish.yml@" + "a" * 40,
        "key_version": 1, "hcp_app_id": 901, "hcp_bot_id": 902, "domain": name,
        "cidr": f"10.{index}.0.0/16", "allocation_usd": 20, "peak": dict.fromkeys(inventory.CAPACITY.split(), 1),
    }


def prepare(directory):
    """Each run gets the actual rendered account root sharing a synthetic in-memory state."""
    # Reuse the same mocked account providers as the root test, replacing
    # only the default GitHub provider with two isolated installation mocks.
    source = (inventory.KIT / "bootstrap/tests/bootstrap.tftest.hcl").read_text()
    test, marker, _ = source.partition('mock_provider "github" {}')
    if not marker or 'mock_provider "aws"' not in test or 'mock_provider "tfe"' not in test:
        sys.exit("Account mocks missing.")
    for name, index in (("alpha", 2), ("beta", 3)):
        test += f"""
mock_provider "github" {{
  alias = "repo_{name}"
  mock_data "github_repository" {{
    defaults = {{
      repo_id = {450 + index}
      name = "{name}"
      full_name = "operator/{name}"
      visibility = "private"
      default_branch = "main"
      archived = false
      fork = false
    }}
  }}
}}
"""
    test += """
variables {
  bootstrap_session = {
    AccessKeyId = format("%s%016d", "ASIA", 0)
    SecretAccessKey = "synthetic"
    SessionToken = "synthetic"
    Expiration = timeadd(timestamp(), "30m")
  }
}
"""
    # Start from both deployed configurations in independent mock states.
    first = directory / "initial"
    first.mkdir()
    for path in (ROOT / "initial").glob("*.tf"):
        shutil.copyfile(path, first / path.name)
    initial = {k: ACCOUNT[k] for k in ("account_id", "region", "organization")}
    initial["administrator_arn"] = ADMIN["administrator_arn"]
    test += f"""
run "existing_account" {{
  command = apply
  state_key = "bootstrap"
  module {{ source = "./initial" }}
  variables {{ initial = {json.dumps(initial)} }}
}}
"""
    foundation = directory / "initial_foundation"
    foundation.mkdir()
    shutil.copyfile(ROOT / "initial/foundation/account.tf", foundation / "account.tf")
    account = {k: ACCOUNT[k] for k in ("account_id", "region", "budget_usd")}
    account["alert_email"] = ADMIN["alert_email"]
    source = (inventory.KIT / "foundation/tests/account.tftest.hcl").read_text()
    registry, marker, _ = source.partition("variables {")
    if not marker or 'mock_provider "aws"' not in registry:
        sys.exit("Foundation mock missing.")
    registry += f"""
run "existing_budget" {{
  command = apply
  state_key = "foundation"
  module {{ source = "./initial_foundation" }}
  variables {{ account = {json.dumps(account)} }}
}}
"""
    tests = {"bootstrap": test, "foundation": registry}
    ledger = ACCOUNT
    expected = {}
    for phase, key, change in (
        ("bootstrap-check", "", {}),
        ("foundation-check", "", {}),
        ("github-issuer", "", {}),
        ("bootstrap-check", "", {}),
        ("publisher", "alpha", project("alpha", 2)),
        ("bootstrap-check", "", {}),
        ("connect", "alpha", {}),
        ("permit", "alpha", {"workspace_id": "ws-ExampleWorkspace"}),
        ("registry", "alpha", {}),
        ("activate", "alpha", {}),
        ("bootstrap-check", "", {}),
        ("foundation-check", "", {}),
        ("publisher", "beta", project("beta", 3)),
        ("connect", "beta", {}),
        ("permit", "beta", {"workspace_id": "ws-BetaWorkspace"}),
        ("registry", "beta", {}),
        ("activate", "beta", {}),
        ("bootstrap-check", "", {}),
        ("foundation-check", "", {}),
    ):
        root, ledger, _, files, actions = inventory.package(ledger, phase, key, change, ADMIN)
        step = f"{phase.replace('-', '_')}_{ledger['generation']}"
        for path, body in files.items():
            target = directory / step / Path(path).relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        config = json.loads(files[f"{root}/deployment.auto.tfvars.json"])
        data = config.copy()
        if root == "bootstrap":
            projects = data["projects"]
            rendered = json.loads(files.get("bootstrap/aliases.tf.json", b"{}"))
            if rendered != (inventory.aliases(projects) if projects else {}):
                sys.exit("Repository aliases must match the registered private repositories.")
            data["github_tokens"] = {k: "synthetic-" + k for k in projects}
            if phase == "publisher":
                data["publisher_keys"] = {key: "synthetic-new-key"}
        variables = "\n".join(f"    {k} = {json.dumps(v)}" for k, v in data.items())
        # Compare each rendered plan before advancing the shared mock state.
        commands = ["plan", "apply"] if set(actions.values()) != {"no-op"} else ["plan"]
        for command in commands:
            name = f"{command}_{step}"
            if command == "plan":
                expected[name] = (actions, config)
            tests[root] += f"""
run "{name}" {{
  command = {command}
  state_key = "{root}"
  module {{ source = "./{step}" }}
  variables {{
{variables}
  }}
}}
"""
    (directory / "tests").mkdir()
    for root, content in tests.items():
        (directory / f"tests/{root}.tftest.hcl").write_text(content)
    bootstrap = inventory.KIT / "bootstrap"
    providers, end, _ = (bootstrap / "versions.tf").read_text().partition("\n}\n")
    if not end:
        sys.exit("Missing pinned provider requirements.")
    (directory / "versions.tf").write_text(providers + end)
    shutil.copyfile(bootstrap / ".terraform.lock.hcl", directory / ".terraform.lock.hcl")
    return expected


def check_plan(plan, actions, config):
    # terraform test supplies the actual resource changes, but omits the
    # HCP envelope and saved-plan status flags. Mock only those fields.
    counts = Counter(action for item in plan["resource_changes"] if item["mode"] == "managed"
                     for action in item["change"]["actions"])
    changing = bool(counts.keys() - {"no-op"})
    responses = {
        "/plans/plan-Mock": {"data": {"id": "plan-Mock", "attributes": {
            "status": "finished", "has-changes": changing, "resource-additions": counts["create"],
            "resource-changes": counts["update"], "resource-destructions": counts["delete"],
            "resource-imports": 0,
        }}},
        "/plans/plan-Mock/json-output": {
            "terraform_version": "1.16.5", "format_version": plan["plan_format_version"],
            "complete": True, "errored": False, "applyable": changing, **plan,
        },
    }
    continuation._plan(SimpleNamespace(api=responses.__getitem__), "plan-Mock", actions, config)


def main():
    mirror = inventory.KIT / "bootstrap/.terraform/providers"
    if not mirror.is_dir():
        sys.exit("Initialize enrolment/bootstrap with its read-only lockfile first.")
    with tempfile.TemporaryDirectory(prefix="enrolment-aliases-") as scratch:
        directory = Path(scratch)
        expected = prepare(directory)
        env = {
            "PATH": os.environ["PATH"], "HOME": scratch, "CHECKPOINT_DISABLE": "1",
            "AWS_EC2_METADATA_DISABLED": "true", "HTTPS_PROXY": "http://127.0.0.1:1",
            "HTTP_PROXY": "http://127.0.0.1:1",
        }

        init = subprocess.run(
            ["terraform", "init", "-input=false", "-backend=false", "-lockfile=readonly",
             f"-plugin-dir={mirror}", "-no-color"],
            cwd=directory, env=env, capture_output=True, timeout=240,
        )
        if init.returncode:
            sys.exit("Initialize the exact provider versions in enrolment/bootstrap before this test.")
        # Each verbose event includes large provider schemas. Stream events
        # without retaining the schemas, synthetic state or test plans.
        with subprocess.Popen(["terraform", "test", "-no-color", "-json", "-verbose"],
                              cwd=directory, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True) as proc:
            timeout = Timer(240, proc.kill)
            timeout.start()
            try:
                for line in proc.stdout:
                    if any(value in line for value in ("synthetic-new-key", "synthetic-alpha", "synthetic-beta")):
                        sys.exit("Ephemeral mock input leaked into test output.")
                    if '"test_plan"' not in line and '"diagnostic"' not in line:
                        continue
                    event = json.loads(line)
                    if event["type"] == "diagnostic":
                        print(event["diagnostic"]["summary"])
                    elif event["type"] == "test_plan":
                        name = event["@testrun"]
                        try:
                            check_plan(event["test_plan"], *expected.pop(name))
                        except continuation.Blocked as exc:
                            sys.exit(f"Unexpected mocked plan for {name}. {exc}")
                    del event
                if proc.wait():
                    sys.exit("Mocked registration failed.")
            finally:
                timeout.cancel()
                if proc.poll() is None:
                    proc.kill()
        if expected:
            sys.exit("Missing mocked plans.")
        print("Both account roots passed plan checks for two isolated registrations, including unchanged neighbours.")


if __name__ == "__main__":
    main()
