"""Write the offline AWS session policy for the first GitHub issuer only."""

import json
import re
import sys
from pathlib import Path

from enrol import private, write_new
from launch import require


def session_policy(account):
    require(re.fullmatch(r"[0-9]{12}", account), "invalid account")
    iam = f"arn:aws:iam::{account}:"
    github = iam + "oidc-provider/token.actions.githubusercontent.com"
    phases = ("plan", "apply")
    tags = {"ManagedBy": "Terraform", "Scope": "administration"}

    # The pinned provider reads tags with Get* and resolves issuers by ARN.
    # Neither existing foundation role should have any inline policies.
    statements = [
        {
            "Effect": "Allow",
            "Action": ["iam:GetOpenIDConnectProvider"],
            "Resource": [iam + "oidc-provider/app.terraform.io", github],
        },
        {
            "Effect": "Allow",
            "Action": ["iam:GetPolicy", "iam:GetPolicyVersion"],
            "Resource": [iam + "policy/gptclaw-foundation-" + p for p in (*phases, "boundary")],
        },
        {
            "Effect": "Allow",
            "Action": ["iam:GetRole", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies"],
            "Resource": [iam + "role/gptclaw-foundation-" + p for p in phases],
        },
        {
            "Effect": "Allow",
            "Action": ["iam:CreateOpenIDConnectProvider", "iam:TagOpenIDConnectProvider"],
            "Resource": github,
            "Condition": {
                "StringEquals": {"aws:RequestTag/" + k: v for k, v in tags.items()},
                "ForAllValues:StringEquals": {"aws:TagKeys": list(tags)},
            },
        },
    ]
    policy = json.dumps({"Version": "2012-10-17", "Statement": statements}, separators=(",", ":"))
    require(len(policy) <= 2048, "scope exceeds AWS session policy limit")
    return policy


def main():
    if len(sys.argv) != 2 or sys.stdin.isatty():
        sys.exit("Pipe one account ID to issuer_access.py POLICY_PATH in a private folder.")
    dest = Path(sys.argv[1])
    private(dest.parent)
    # Accept a single value with or without the newline from PowerShell.
    account = sys.stdin.buffer.read(15).decode("ascii").removesuffix("\n").removesuffix("\r")
    write_new(dest, session_policy(account).encode("ascii"))
    print("GitHub issuer policy written. No AWS session requested.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError):
        sys.exit("Check the account ID and use a new file in an absolute private folder outside Git.")
