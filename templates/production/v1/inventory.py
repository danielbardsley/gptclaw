"""Closed account inventory and deterministic Terraform continuation packages."""
import io
import ipaddress
import re
import tarfile
from pathlib import Path

import continuation
import publication
from launch import digest, exact, identifier, require

KIT = Path(__file__).resolve().parent / "enrolment"
PHASES = ("publisher", "connect", "permit", "registry", "activate")
STAGES = ("publisher", "connected", "ecr", "provisioned", "active")
CAPACITY = "vpc addresses alb rds compute certificates mail"
PROJECT = (
    "repository github_owner owner_id repository_id operator_id subject publisher_app_id "
    "installation_id hcp_installation_id notification_user_id publisher_workflow key_version "
    "hcp_app_id hcp_bot_id domain cidr allocation_usd peak"
)
TF_KEYS = PROJECT.split()[:11] + ["key_version"]
BINDINGS = ("BUILD_ROLE REGISTRY AWS_REGION PROJECT_OWNER_ID RELEASE_OPERATOR_ID RELEASE_REPOSITORY_ID "
            "PRODUCTION_HCP_ORG PRODUCTION_HCP_WORKSPACE PRODUCTION_HCP_WORKSPACE_ID PUBLISHER_APP_ID "
            "PUBLISHER_INSTALLATION_ID READBACK_ROLE_ARN ENROLMENT_BINDING_SHA256").split()
PUBLISHER = ["PUBLISHER_ROLE_ARN", "PUBLISHER_SECRET_ARN", "ENROLMENT_SHA256"]
ROOTS = {
    "bootstrap": ["projects.tf", "trust.tf", "workspace.tf", "versions.tf", "repository/release.tf",
                  "project/inputs.tf", "project/identity.tf", "project/workspace.tf", "project/policies.tf"],
    "foundation": ["account.tf", "repositories.tf"],
}


def registration(ledger, key):
    """Export no sibling, budget, administration or private capacity data."""
    p = ledger["projects"][key]
    reg = dict(version=1, project=key, environment="production", workspace=key + "-production",
               revision="", stage={"publisher": "provisional", "active": "active"}.get(p["stage"], "connected"))
    for name in ("account_id", "region", "organization"):
        reg[name] = ledger[name]
    for name in (publication.FIELDS + " workspace_id").split():
        if name not in reg:
            reg[name] = p[name]
    reg["registration_sha256"] = publication.identity(reg)
    return reg


def nonnegative(value):
    return type(value) is int and value >= 0


def validate(ledger):
    fields = ("version generation account_id region organization parent_zone zone_id budget_usd "
              "capacity reserved_cidrs retired projects")
    # No ownership field on externally managed accounts. Preserve their original digests.
    if "github_issuer" in ledger:
        require(ledger["github_issuer"] == "managed" and ledger["generation"] > 0,
                "invalid GitHub issuer ownership")
        fields += " github_issuer"
    exact(ledger, fields)
    capacity, projects, retired = ledger["capacity"], ledger["projects"], ledger["retired"]
    exact(capacity, CAPACITY)
    # This registration never provisions DNS. Keep the explicit choice in the sealed inventory.
    parent, zone_id = ledger["parent_zone"], ledger["zone_id"]
    if parent is not None or zone_id is not None:
        require(isinstance(parent, str) and isinstance(zone_id, str)
                and re.fullmatch("Z[A-Z0-9]+", zone_id)
                and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?[.])+[a-z]{2,63}", parent),
                "supply both DNS zone fields or set both to null for deferred DNS")
    require(
        type(ledger["version"]) is int and ledger["version"] == 1
        and nonnegative(ledger["generation"])
        and re.fullmatch("[0-9]{12}", ledger["account_id"])
        and re.fullmatch("[a-z]{2}-[a-z]+-[0-9]+", ledger["region"])
        and re.fullmatch("[A-Za-z0-9_-]+", ledger["organization"])
        and nonnegative(ledger["budget_usd"]) and ledger["budget_usd"] > 0
        and isinstance(retired, list) and all(identifier(k) for k in retired)
        and len(set(retired)) == len(retired) and isinstance(projects, dict)
        and all(nonnegative(n) for n in capacity.values())
        and isinstance(ledger["reserved_cidrs"], list) and len(ledger["reserved_cidrs"]) >= 2,
        "invalid account, allocation limits, retired names or reservations",
    )
    ranges = []
    for value in ledger["reserved_cidrs"]:
        block = ipaddress.IPv4Network(value, strict=True)
        require(str(block) == value and not any(block.overlaps(old) for old in ranges),
                "overlapping Dev or rehearsal reservations")
        ranges.append(block)
    for key, project in projects.items():
        exact(project, PROJECT + " stage workspace_id")
        require(identifier(key) and key not in retired and project["stage"] in STAGES,
                "invalid, retired or unregistered project")
        reg = registration(ledger, key)
        # HCP assigns the workspace ID on connection.
        if project["stage"] == "connected":
            require(project["workspace_id"] == "", "workspace ID must come from connection")
            reg["workspace_id"] = "ws-pending"
        publication.validate(reg)
        exact(project["peak"], CAPACITY)
        require(
            re.fullmatch("ghain-[a-zA-Z0-9]+", project["hcp_installation_id"])
            and re.fullmatch("user-[a-zA-Z0-9]+", project["notification_user_id"])
            and type(project["key_version"]) is int and project["key_version"] == 1
            and isinstance(project["domain"], str)
            and re.fullmatch("[a-z][a-z0-9-]{0,55}[a-z0-9]", project["domain"])
            and (parent is None or len(project["domain"] + "." + parent) <= 253)
            and nonnegative(project["allocation_usd"]) and project["allocation_usd"] > 0
            and all(nonnegative(n) for n in project["peak"].values()),
            "invalid project allocation or integration",
        )
        cidr = ipaddress.IPv4Network(project["cidr"], strict=True)
        require(str(cidr) == project["cidr"] and cidr.prefixlen == 16
                and cidr.subnet_of(ipaddress.IPv4Network("10.0.0.0/8"))
                and not any(cidr.overlaps(old) for old in ranges), "invalid or overlapping project CIDR")
        ranges.append(cidr)

    for name in ("repository", "repository_id", "publisher_app_id", "installation_id", "workspace_id", "domain"):
        ids = [str(p[name]).lower() for p in projects.values() if p[name]]
        require(len(set(ids)) == len(ids), "duplicate repository, publisher, workspace or domain")
    require(sum(p["allocation_usd"] for p in projects.values()) <= ledger["budget_usd"]
            and all(sum(p["peak"][k] for p in projects.values()) <= cap for k, cap in capacity.items()),
            "insufficient quota or budget for concurrent peaks")


def advance(ledger, phase, key, change):
    """Only one reviewed delta. Omission or reordering cannot delete an accepted entry."""
    validate(ledger)
    projects = ledger["projects"]
    if phase in {"bootstrap-check", "foundation-check"}:
        require(key == "" and change == {}, "a baseline cannot include changes")
        return ledger
    if phase == "github-issuer":
        require(ledger["generation"] == 0 and not projects and key == "" and change == {},
                "issuer creation requires the original empty inventory and no project inputs")
        return dict(ledger, generation=1, github_issuer="managed")
    require(phase in PHASES and identifier(key), "unknown transition")
    index = PHASES.index(phase)
    if phase == "publisher":
        require(key not in projects and all(p["stage"] == "active" for p in projects.values()),
                "project already reserved or another registration pending")
        exact(change, PROJECT)
        p = dict(change, workspace_id="")
    else:
        require(key in projects and projects[key]["stage"] == STAGES[index-1],
                "missing prior registration step")
        exact(change, "workspace_id" if phase == "permit" else "")
        p = {**projects[key], **change}
    result = dict(ledger, generation=ledger["generation"] + 1,
                  projects={**projects, key: dict(p, stage=STAGES[index])})
    validate(result)
    return result


def project_inputs(ledger):
    values = {}
    for key, p in sorted(ledger["projects"].items()):
        reg = registration(ledger, key)
        values[key] = {k: p[k] for k in TF_KEYS}
        values[key].update(
            stage="ecr" if p["stage"] == "provisioned" else p["stage"],
            registration_sha256=reg["registration_sha256"],
            binding_sha256=digest({k: v for k, v in reg.items() if k != "revision"}),
        )
    return values


def aliases(projects):
    providers, modules = [], {}
    for key, p in sorted(projects.items()):
        require(identifier(key), "invalid provider key")
        providers.append({"alias": "repo_" + key, "owner": p["github_owner"],
                          "token": '${var.github_tokens["' + key + '"]}'})
        modules["repository_" + key] = {
            "source": "./repository", "providers": {"github": "github.repo_" + key},
            "project": '${var.projects["' + key + '"]}',
            "bindings": '${module.project["' + key + '"].bindings}',
        }
    return {"provider": {"github": providers}, "module": modules}


def admitted(ledger):
    return sorted(k for k, p in ledger["projects"].items() if p["stage"] in {"provisioned", "active"})


def assets(ledger, root):
    if root == "foundation":
        return {continuation.ADMISSION, continuation.BUDGET,
                *(f'aws_ecr_repository.build["{k}"]' for k in admitted(ledger))}
    inventory = set(continuation.BOOTSTRAP)
    if "github_issuer" in ledger:
        inventory.add(continuation.GITHUB_ISSUER)
    for key, p in ledger["projects"].items():
        stage = p["stage"]
        repo = "module.repository_" + key + "."
        inventory.update(repo + f'github_actions_variable.registration["{name}"]'
                         for name in PUBLISHER + (BINDINGS if stage == "active" else []))
        module = f'module.project["{key}"].'
        names = ["aws_secretsmanager_secret.publisher", "aws_secretsmanager_secret_version.publisher"]
        roles = ["publisher"]
        if stage != "publisher":
            roles += ["plan", "apply"]
            names += ["tfe_project.product[0]", "tfe_workspace.product[0]", "tfe_workspace_settings.product[0]",
                      "tfe_notification_configuration.owner[0]"]
            names += [f'tfe_variable.dynamic["{v}"]' for v in continuation.AWS_ENV]
        if stage == "active":
            roles += ["read", "build"]
        for role in roles:
            names += [f'aws_iam_policy.boundary["{role}"]', f'aws_iam_role.identity["{role}"]']
            if role == "publisher" or stage == "active":
                names.append(f'aws_iam_role_policy.grant["{role}"]')
        inventory.update(module + name for name in names)
    return inventory


def package(ledger, phase, key, change, account):
    updated = advance(ledger, phase, key, change)
    root = "foundation" if phase in {"registry", "foundation-check"} else "bootstrap"
    before, after = assets(ledger, root), assets(updated, root)
    require(before <= after, "registration would remove managed addresses")
    expected = {a: "no-op" if a in before else "create" for a in after}
    if phase == "registry":
        expected[continuation.ADMISSION] = "update"
    elif phase == "permit":
        expected.update(dict.fromkeys(continuation.POLICIES, "update"))
    elif phase == "activate":
        for role in ("plan", "apply"):
            expected[f'module.project["{key}"].aws_iam_policy.boundary["{role}"]'] = "update"
    files = {}
    for name in ROOTS[root] + [".terraform.lock.hcl"]:
        path = KIT / root / name
        require(path.is_file() and not any(p.is_symlink() for p in (path, path.parent, KIT / root, KIT)),
                "missing or unsafe account configuration")
        data = path.read_bytes()
        require(not re.search(rb'\b(provisioner|external|local-exec|remote-exec)\s*"', data),
                "imperative provisioning is forbidden")
        files[root + "/" + name] = data
    base = {k: ledger[k] for k in ("account_id", "region")}
    if root == "bootstrap":
        projects = project_inputs(updated)
        config = {"initial": dict(base, organization=ledger["organization"],
                                  administrator_arn=account["administrator_arn"]), "projects": projects,
                  "manage_github_issuer": "github_issuer" in updated}
        if projects:
            files["bootstrap/aliases.tf.json"] = publication.encode(aliases(projects))
    else:
        config = {"account": dict(base, budget_usd=ledger["budget_usd"], alert_email=account["alert_email"]),
                  "projects": admitted(updated)}
    files[root + "/deployment.auto.tfvars.json"] = publication.encode(config)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for name, data in sorted(files.items()):
            meta = tarfile.TarInfo(name)
            meta.size = len(data)
            archive.addfile(meta, io.BytesIO(data))
    return root, updated, buf.getvalue(), files, expected
