"""Run account preparation with an isolated AWS CLI double and synthetic metadata."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[2] / "templates/production/v1"
ACCOUNT = "123456787890"
ARN = f"arn:aws:iam::{ACCOUNT}:user/fixture"
EMAIL = "fixture@example.invalid"


class AccountPreparation(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.dest = self.root / "private data"
        self.options = dict(profile="example", region="us-east-1", organization="Example", account_ending="7890",
                            hcp_used=30, other_growth=0, rehearsal="10.110.0.0/16", project_range="10.111.0.0/16",
                            range_count=3)
        self.ranges = ["10.42.0.0/16", "10.50.0.0/16", "172.31.0.0/16"]
        vpc = dict(CidrBlock=self.ranges[0], Tags=[dict(Key="TerraformWorkspace", Value="gptclaw-dev-host")],
                   CidrBlockAssociationSet=[dict(CidrBlock=n) for n in self.ranges])
        self.responses = {
            "get-caller-identity": dict(Account=ACCOUNT, Arn=ARN),
            "describe-vpcs": dict(Vpcs=[vpc]),
            "describe-budget": dict(Budget=dict(BudgetName="launch-account", TimeUnit="MONTHLY", BudgetType="COST",
                                               BudgetLimit=dict(Amount="120.00", Unit="USD"))),
            "describe-notifications-for-budget": dict(Notifications=[
                dict(ComparisonOperator="GREATER_THAN", NotificationType="ACTUAL", Threshold=80)]),
            "describe-subscribers-for-notification": dict(Subscribers=[dict(SubscriptionType="EMAIL", Address=EMAIL)]),
        }
        aws = self.root / "aws"
        aws.write_text(f"#!{sys.executable} -I\n" + """
import json, sys
from pathlib import Path
folder = Path(__file__).parent
responses = json.loads((folder / 'responses').read_text())
op, = [name for name in responses if name in sys.argv]
assert sys.argv[sys.argv.index('--profile')+1] == 'example'
assert sys.argv[sys.argv.index('--region')+1] == 'us-east-1'
if op.startswith('describe-') and op != 'describe-vpcs':
    assert sys.argv[sys.argv.index('--account-id')+1] == responses['get-caller-identity']['Account']
    assert sys.argv[sys.argv.index('--budget-name')+1] == 'launch-account'
if responses[op] is None:
    sys.exit('private AWS error detail')
print(json.dumps(responses[op]))
""")
        aws.chmod(0o700)
        self.env = dict(PATH=str(self.root), HOME=str(self.root))
        if os.name == "nt":
            self.env.update(SystemRoot=os.environ["SystemRoot"], TEMP=str(self.root), TMP=str(self.root))

    def prepare(self, success=False, **changes):
        (self.root / "responses").write_text(json.dumps(self.responses))
        args = [sys.executable, "-I", "-B", KIT / "prepare_account.py", self.dest]
        for name, value in {**self.options, **changes}.items():
            args.extend(["--" + name.replace("_", "-"), str(value)])
        if os.name == "nt":
            # Windows has no executable shebangs. Redirect just the CLI to the same Python double.
            args[3:3] = ["-c", """
import runpy, subprocess, sys
real = subprocess.run
def route(cmd, **options):
    if cmd[0] == 'aws':
        cmd = [sys.executable, '-I', '-B', 'aws', *cmd[1:]]
    return real(cmd, **options)
subprocess.run = route
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
"""]
        run = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True, timeout=45)
        for private in (ACCOUNT, EMAIL, self.ranges[0], "private AWS error detail", "Traceback"):
            self.assertNotIn(private, run.stdout + run.stderr)
        self.assertEqual(run.returncode == 0, success, run.stderr)
        if not success:
            self.assertFalse(list(self.dest.glob("*.json")))

    def test_private_inventory_and_account_only_preflight(self):
        self.prepare(success=True)
        self.assertEqual({f.name for f in self.dest.iterdir()}, {"inventory.json", "setup.json"})
        if os.name == "nt":
            check = """
$ErrorActionPreference = 'Stop'
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
foreach ($item in (Get-ChildItem -LiteralPath $env:FIXTURE)) {
    $acl = [IO.File]::GetAccessControl($item.FullName)
    $rules = $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])
    if ($rules.Count -ne 1 -or $rules[0].IdentityReference.Value -ne $sid -or
        $rules[0].AccessControlType -ne 'Allow' -or !$rules[0].IsInherited) { exit 1 }
}
"""
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", check],
                           env=dict(os.environ, FIXTURE=str(self.dest)), check=True, timeout=30)
        else:
            for path in [self.dest, *self.dest.iterdir()]:
                self.assertEqual(path.stat().st_mode & 0o077, 0)
        ledger = json.loads((self.dest / "inventory.json").read_bytes())
        self.assertEqual(set(ledger["reserved_cidrs"]), {*self.ranges, self.options["rehearsal"]})
        self.assertEqual(set(ledger["capacity"].values()), {0})
        self.assertEqual((ledger["parent_zone"], ledger["zone_id"], ledger["budget_usd"]), (None, None, 120))
        self.assertEqual((ledger["account_id"], ledger["generation"], ledger["projects"]), (ACCOUNT, 0, {}))
        self.assertEqual(json.loads((self.dest / "setup.json").read_bytes()), dict(
            account=dict(administrator_arn=ARN, alert_email=EMAIL), selected="", project={}, hcp_used=30, other_growth=0))
        run = subprocess.run([sys.executable, "-B", KIT / "enrol.py", "preflight", self.dest, "example/gptclaw"],
                             cwd=self.root, env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("GitHub issuer: 1", run.stdout)

    def test_refuses_unsafe_destinations(self):
        self.dest.mkdir()
        (self.dest / "existing").write_text("untouched")
        self.prepare()
        self.assertEqual((self.dest / "existing").read_text(), "untouched")
        if os.name == "posix":
            (self.root / "link").symlink_to(self.dest, target_is_directory=True)
            self.dest = self.root / "link" / "nested"
            self.prepare()
        (self.root / ".git").mkdir()
        self.dest = self.root / "in-repo"
        self.prepare()

    def test_wrong_target_overlap_and_limits(self):
        for change in [dict(account_ending="1234"), dict(range_count=2), dict(project_range="invalid"),
                       dict(project_range=self.ranges[1]), dict(rehearsal=self.ranges[0]),
                       dict(project_range=self.options["rehearsal"]), dict(other_growth=-1), dict(other_growth=428)]:
            with self.subTest(change=change):
                self.prepare(**change)
        self.prepare(True, other_growth=427)

    def test_bad_metadata_and_private_errors(self):
        self.responses["get-caller-identity"]["Arn"] = f"arn:aws:iam::{ACCOUNT}:root"
        self.prepare()
        self.responses["get-caller-identity"]["Arn"] = ARN
        vpc = self.responses["describe-vpcs"]["Vpcs"][0]
        tags, vpc["Tags"] = vpc["Tags"], []
        self.prepare()
        vpc["Tags"] = tags
        alert = self.responses["describe-notifications-for-budget"]["Notifications"][0]
        alert["Threshold"] = 90
        self.prepare()
        alert["Threshold"] = 80
        self.responses["describe-subscribers-for-notification"] = None
        self.prepare()
