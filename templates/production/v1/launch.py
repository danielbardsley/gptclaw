"""Offline production readiness, asset reconciliation and release gates (v1)."""

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path


class Blocked(ValueError):
    """Only fixed, non-sensitive reasons may be emitted."""


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def read(path):
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 2**20,
        "missing or unsafe record",
    )
    return json.loads(
        path.read_bytes(),
        object_pairs_hook=unique,
        parse_constant=lambda _: require(False, "non-finite number"),
    )


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def exact(item, keys):
    require(isinstance(item, dict) and set(item) == set(keys.split()), "incorrect record fields")


def text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 512


def positive(value):
    return type(value) in (float, int) and 0 < value < 1e10


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9]{2,11}", value)


def timestamp(value):
    result = dt.datetime.fromisoformat(value)
    require(result.tzinfo is not None, "missing observation timezone")
    return result


def fresh(value, now, seconds):
    require(0 <= (now - timestamp(value)).total_seconds() <= seconds, "stale or future evidence")


def artifact(value):
    return isinstance(value, str) and re.fullmatch(r"sha256:[a-f0-9]{64}", value)


def target(item):
    require(
        type(item["version"]) is int
        and item["version"] == 1
        and identifier(item["project"])
        and item["environment"] in ("staging", "production")
        and item["workspace"] == item["project"] + "-" + item["environment"]
        and re.fullmatch(r"[0-9]{12}", item["account_id"]),
        "invalid release target",
    )


# This is a review aid. Never execute source, follow symlinks or echo matched data.
FLAGS = {
    "private-url": r"localhost|127\.0\.0\.1|\.ts\.net|/projects/|GPTCLAW_PROJECT_ID",
    "fake-mail": r"mailpit|mailhog|smtp4dev|fake[_-]?mail|capture[_-]?(?:inbox|mail)",
    "demo": r"demo[_/-]|/debug|mock[_/-]|fake[_-]?auth|/echo\b|test[_-]?login",
    "local-storage": r"sqlite|/uploads/|/tmp/|writeFile\(|write_bytes\(",
    "test-provider": r"sandbox\.|test[_-]?mode|stub[_-]",
}


def scan(root):
    require(root.is_dir() and not root.is_symlink(), "invalid source root")
    skipped = {".git", "node_modules", "vendor", "coverage", "dist", "tests", "__pycache__"}
    findings = {}
    for p in sorted(root.rglob("*")):
        relative = p.relative_to(root)
        if any(s.startswith(".") or s in skipped for s in relative.parts) or p.is_symlink():
            continue
        if p.suffix not in (".ts", ".tsx", ".js", ".py", ".html", ".go", ".java", ".rb", ".php"):
            continue
        require(p.is_file() and p.stat().st_size <= 2**20, "source requires manual review")
        source = p.read_bytes()
        for name, pattern in FLAGS.items():
            if re.search(pattern, source.decode("utf-8"), re.IGNORECASE):
                findings[f"{relative}:{name}"] = hashlib.sha256(source).hexdigest()
    return findings


def assess(plan, source=None):
    exact(
        plan,
        "version project environment workspace account_id region operator audience journey "
        "clients routes access data retention capacity availability alerts cost_usd budget_usd "
        "rto_minutes rpo_minutes dependencies services reviews assets thresholds",
    )
    target(plan)
    for k in [
        "region",
        "operator",
        "audience",
        "journey",
        "access",
        "data",
        "retention",
        "capacity",
        "availability",
        "alerts",
    ]:
        require(text(plan[k]), "missing launch decision")
    for k in ("clients", "routes"):
        require(
            isinstance(plan[k], list) and plan[k] and all(map(text, plan[k])),
            "missing clients or routes",
        )
    for route in plan["routes"]:
        require(
            re.fullmatch(r"https://[a-z0-9.-]+(/[a-zA-Z0-9._/-]*)?", route)
            and not any(re.search(p, route, re.IGNORECASE) for p in FLAGS.values()),
            "unsafe public route",
        )
    require(
        all(positive(plan[k]) for k in ("budget_usd", "cost_usd", "rto_minutes", "rpo_minutes"))
        and plan["cost_usd"] <= plan["budget_usd"],
        "missing or exceeded operating limits",
    )
    exact(plan["thresholds"], "latency_ms errors_pct capacity_pct mail_failures window_minutes")
    require(
        all(map(positive, plan["thresholds"].values()))
        and max(plan["thresholds"]["errors_pct"], plan["thresholds"]["capacity_pct"]) <= 100,
        "invalid observation thresholds",
    )
    services = set(plan["services"])
    require(
        services in ({"static"}, {"api"}, {"web", "api"})
        or ("api" in services and services <= {"web", "api", "postgres", "email"}),
        "invalid service selection",
    )
    deps = plan["dependencies"]
    require(
        isinstance(deps, dict)
        and {"routing", "identity", "files", "jobs", "database", "email", "secrets", "integrations"}
        <= deps.keys(),
        "incomplete dependency review",
    )
    for item in deps.values():
        exact(item, "decision detail owner")
        require(
            item["decision"] in ("replace", "remove", "omit")
            and text(item["owner"])
            and text(item["detail"]),
            "unresolved dependency",
        )
    for service, key in (("postgres", "database"), ("email", "email")):
        require(
            (service in services) == (deps[key]["decision"] == "replace"),
            "inconsistent service choice",
        )
    required = {"aws_route53_record", "aws_acm_certificate"}
    for service, kind in (
        ("static", "aws_s3_object"),
        ("api", "aws_ecs_task_definition"),
        ("postgres", "aws_db_instance"),
        ("email", "aws_sesv2_email_identity"),
    ):
        if service in services:
            required.add(kind)
    assets = plan["assets"]
    require(
        "aws_route53_record.challenge" in assets and "aws_acm_certificate.site" in assets,
        "missing domain validation",
    )
    require(
        isinstance(assets, dict) and required <= {key.split(".")[0] for key in assets},
        "missing Terraform coverage",
    )
    for address, item in assets.items():
        exact(item, "owner protection retirement keys")
        keys = item["keys"]
        require(
            isinstance(keys, list)
            and keys
            and len(keys) == len(set(keys))
            and all(k is None or type(k) is int and k >= 0 or text(k) for k in keys),
            "invalid instance keys",
        )
        require(
            re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", address)
            and item["owner"] == plan["workspace"]
            and text(item["protection"])
            and text(item["retirement"]),
            "unmanaged asset",
        )
    if services == {"static"}:
        require(
            not any(
                k.startswith(("aws_db_", "aws_ecs_", "aws_ses", "aws_scheduler_")) for k in assets
            ),
            "unexpected service for static site",
        )
    if source is not None:
        for key, sha in scan(source).items():
            review = plan["reviews"].get(key, {})
            require(
                review.get("sha256") == sha
                and text(review.get("reason"))
                and text(review.get("owner")),
                "unreviewed development dependency",
            )
    return {"status": "assessed", "plan_sha256": digest(plan), "declarations": len(assets)}


def base(address):
    return address.split("[", 1)[0]


def addresses(plan):
    return {
        name if key is None else f"{name}[{json.dumps(key)}]"
        for name, row in plan["assets"].items()
        for key in row["keys"]
    }


def inventory(plan, observed=None):
    assess(plan)
    if observed is None:
        return {
            "root": "product",
            "workflow": ".github/workflows/launch.yml",
            "workspace": plan["workspace"],
            "addresses": sorted(addresses(plan)),
        }
    exact(observed, "workspace plan_sha256 instances")
    require(
        observed["workspace"] == plan["workspace"] and observed["plan_sha256"] == digest(plan),
        "wrong observed target",
    )
    seen = set()
    for row in observed["instances"].values():
        exact(row, "id github_run hcp_run")
        require(
            text(row["id"])
            and row["id"] not in seen
            and re.fullmatch(r"[1-9][0-9]*", row["github_run"])
            and re.fullmatch(r"run-[A-Za-z0-9]+", row["hcp_run"]),
            "invalid creation evidence",
        )
        seen.add(row["id"])
    require(set(observed["instances"]) == addresses(plan), "asset drift")
    return {"status": "reconciled", "instances": len(seen)}


def check(record, now=None, *, single_operator=False):
    exact(
        record,
        "version project environment workspace account_id request_id source digest "
        "plan_sha256 config_sha256 evidence recovery history stage effects replacements "
        "health operation" + ("" if single_operator else " gates"),
    )
    target(record)
    require(
        re.fullmatch(r"[a-z0-9][a-z0-9-]{7,63}", record["request_id"])
        and re.fullmatch("[a-f0-9]{40}", record["source"])
        and artifact(record["digest"])
        and all(re.fullmatch("[a-f0-9]{64}", record[k]) for k in ("plan_sha256", "config_sha256")),
        "unbound candidate",
    )
    require(record["operation"] == "idle", "reconcile outstanding operation")
    require(
        record["stage"]
        in ("first", "rehearse", "upgrade", "cutover", "recover", "withdraw", "retire"),
        "unknown release stage",
    )
    old = record["history"]
    exact(old, "at artifact traffic mail database")
    require(
        old["traffic"] in ("closed", "restricted", "public")
        and old["mail"] in ("off", "restricted", "live")
        and old["database"] in ("absent", "empty", "retained"),
        "unknown prior state",
    )
    timestamp(old["at"])
    if now:
        fresh(old["at"], now, 3600)
    if record["stage"] == "first":
        require(
            old["artifact"] == "verified-empty"
            and old["traffic"] == "closed"
            and old["mail"] == "off"
            and old["database"] in ("empty", "absent"),
            "unverified first launch",
        )
    else:
        require(artifact(old["artifact"]), "prior digest required")
    proof = record["evidence"]
    exact(proof, "build tests scan rehearsal" + ("" if single_operator else " attestation"))
    if single_operator:
        require(isinstance(proof["build"], str) and re.fullmatch("[1-9][0-9]*", proof["build"]), "expected build run ID")
    require(all(text(v) for k, v in proof.items() if k != "rehearsal"), "missing evidence")
    if record["stage"] == "rehearse":
        require(record["environment"] == "staging", "rehearsal must be isolated")
    if record["environment"] == "production" or record["stage"] == "cutover":
        require(proof["rehearsal"] == record["digest"], "candidate not rehearsed")
    rec = record["recovery"]
    exact(rec, "owner procedure schema backup withdrawal")
    require(
        text(rec["owner"])
        and text(rec["procedure"])
        and rec["withdrawal"] is True
        and rec["schema"] in ("compatible", "forward-only")
        and (old["database"] != "retained" or text(rec["backup"])),
        "missing recovery safeguards",
    )
    require(text(record["health"]), "missing health observation")
    if not single_operator:
        gates = record["gates"]
        exact(gates, "security privacy cost capacity recovery alerts")
        require(all(v is True for v in gates.values()), "launch checks incomplete")
    require(
        isinstance(record["effects"], list)
        and "infrastructure" in record["effects"]
        and set(record["effects"])
        <= {"infrastructure", "traffic", "sending", "migration", "recovery", "retirement"},
        "invalid effects",
    )
    require(
        isinstance(record["replacements"], list) and all(map(text, record["replacements"])),
        "invalid replacement list",
    )
    return {"status": "prepared", "candidate": record["digest"], "authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("assess", "inventory", "check", "scan", "fingerprint"):
        cmd = commands.add_parser(action)
        cmd.add_argument("path", type=Path)
        if action == "assess":
            cmd.add_argument("--source", type=Path, required=True)
        if action == "check":
            cmd.add_argument("--single-operator", action="store_true")
        if action == "inventory":
            cmd.add_argument("--observed", type=Path)
    args = parser.parse_args()
    if args.command == "scan":
        return scan(args.path)
    item = read(args.path)
    if args.command == "fingerprint":
        return {"sha256": digest(item)}
    if args.command == "assess":
        return assess(item, args.source)
    if args.command == "inventory":
        return inventory(item, read(args.observed) if args.observed else None)
    return check(item, single_operator=args.single_operator)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), sort_keys=True))
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except (ValueError, OSError, TypeError, KeyError, AttributeError, RecursionError):
        sys.exit("blocked: malformed record or unreadable source")
