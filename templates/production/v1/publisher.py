"""Pinned, single-project publisher. Read caller Git objects as data only."""

import base64
import contextlib
import datetime as dt
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

import launch
import publication
from launch import require


KIT = Path(__file__).resolve().parent
CALLER = ".github/workflows/enrolment-deploy.yml"
TEMPLATE = "OWNER/REPOSITORY/.github/workflows/enrolment-publish.yml@" + "0" * 40
RECORD = "environments/production/enrolment.json"
SOURCE = "refs/heads/release/production"
SOURCE_ROOT = "enrolment/product"
RELEASE = "refs/heads/terraform/production"
SHA = re.compile("[a-f0-9]{40}")
STAGES = {"provisional": "provisional", "registered": "connected", "deploy": "active", "refresh": "active"}
PERMISSIONS = {"contents": "write", "metadata": "read"}


def request(token, method, path, payload=None):
    """Fixed origin, no redirects or retries, bounded JSON, no response bodies in errors."""
    require(token and path.startswith("/") and not path.startswith("//"), "invalid GitHub request")
    headers = {
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
        "User-Agent": "gptclaw-enrolment", "X-GitHub-Api-Version": "2026-03-10",
    }
    body = None
    if payload is not None:
        body = json.dumps(payload, allow_nan=False).encode()
        headers["Content-Type"] = "application/json"
    with contextlib.closing(http.client.HTTPSConnection("api.github.com", timeout=20)) as conn:
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        expected = {"GET": 200, "POST": 201, "PATCH": 200, "DELETE": 204}[method]
        require(response.status == expected, "GitHub response uncertain, reconcile before retry")
        if expected != 204:
            data = response.read(8_388_609)
            require(len(data) <= 8_388_608, "oversized GitHub response")
            return json.loads(data, object_pairs_hook=launch.unique)


def read_file(get, tree, path):
    entry = tree[path]
    require(entry["type"] == "blob" and entry["mode"] == "100644"
            and 0 < entry["size"] <= 1_048_576 and SHA.fullmatch(entry["sha"]),
            "missing or unsafe committed file")
    blob = get("/git/blobs/" + entry["sha"])
    require(blob["encoding"] == "base64" and blob["sha"] == entry["sha"], "source blob mismatch")
    raw = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
    require(len(raw) == entry["size"], "source size mismatch")
    return raw


def check_identity(get, reg, env):
    repo = env["GITHUB_REPOSITORY"]
    identity = get("")
    require(
        repo == reg["github_owner"] + "/" + reg["repository"] == identity["full_name"]
        and identity["private"] is True and identity["visibility"] == "private"
        and identity["fork"] is False and identity["archived"] is False
        and identity["default_branch"] == "main"
        and identity["id"] == reg["repository_id"] and identity["owner"]["id"] == reg["owner_id"]
        and str(reg["repository_id"]) == env["GITHUB_REPOSITORY_ID"]
        and str(reg["owner_id"]) == env["GITHUB_REPOSITORY_OWNER_ID"]
        and str(reg["operator_id"]) == env["GITHUB_ACTOR_ID"]
        and env["GITHUB_TRIGGERING_ACTOR"] == env["GITHUB_ACTOR"],
        "wrong operator or private repository",
    )


def refs(get, source):
    current = get("/git/ref/heads/release/production")
    require(current["ref"] == SOURCE and current["object"]["type"] == "commit"
            and current["object"]["sha"] == source, "deployment source changed")
    branches = get("/git/matching-refs/heads/terraform/production")
    require(isinstance(branches, list) and len(branches) <= 1, "ambiguous release ref")
    if not branches:
        return ""
    obj = branches[0]["object"]
    require(branches[0]["ref"] == RELEASE and obj["type"] == "commit"
            and SHA.fullmatch(obj["sha"]), "invalid release tip")
    return obj["sha"]


def source_registration(get, source):
    """Verify a release tree as data, without trusting code from that repository."""
    require(SHA.fullmatch(source), "invalid source SHA")
    listing = get(f"/git/trees/{source}?recursive=1")
    require(listing["truncated"] is False, "incomplete source tree")
    tree = launch.unique([(entry["path"], entry) for entry in listing["tree"]])
    reg = json.loads(read_file(get, tree, RECORD), object_pairs_hook=launch.unique)
    publication.validate(reg)
    caller = (KIT / "workflows/enrolment-deploy.yml").read_text().replace(TEMPLATE, reg["publisher_workflow"])
    require(read_file(get, tree, CALLER) == caller.encode(), "caller workflow changed")
    active = reg["stage"] == "active"
    root = KIT / "enrolment" / ("product" if active else "inert")
    allow = {"main.tf", ".terraform.lock.hcl"} if active else {"main.tf"}
    # The caller's top-level product/ can hold the full application infrastructure.
    prefix = SOURCE_ROOT + "/"
    require(tree.get(SOURCE_ROOT, {}).get("type") == "tree" and
            {p for p in tree if p.startswith(prefix)} == {prefix + p for p in allow},
            "unexpected enrolment product tree")
    for path in allow:
        require(read_file(get, tree, prefix + path) == (root / path).read_bytes(),
                "product configuration differs from pinned kit")
    return reg


def marker_receipt(reg, get, source, generated, *, initial=False):
    """Tie one private registration to both branch tips and the automatic HCP result."""
    publication.validate(reg)
    expected = "provisional" if initial else "registered"
    require(publication.operation(reg) == expected and SHA.fullmatch(generated)
            and SHA.fullmatch(source) and source != generated, "wrong proof target")
    require(refs(get, source) == generated, "unexpected generated commit")
    require(source_registration(get, source) == reg, "unexpected release registration")
    op, request_id, _ = publication.previous(reg, generated, get, expected_source=source)
    require(op == expected, "wrong marker operation")
    rid = ""
    if not initial:
        result = publication.receipt(reg, generated, get)
        require(result and result[1] == "applied", "missing explicit automatic apply result")
        rid = result[0]
    require(refs(get, source) == generated, "publication changed during verification")
    return request_id, rid


def prepare(get, env, *, readback=False):
    source = env["GITHUB_SHA"]
    require(
        env["GITHUB_EVENT_NAME"] == "push"
        and env["GITHUB_REF"] == SOURCE and env["GITHUB_RUN_ATTEMPT"] == "1"
        and env["GITHUB_WORKFLOW_REF"] == f"{env['GITHUB_REPOSITORY']}/{CALLER}@{SOURCE}"
        and env["GITHUB_WORKFLOW_SHA"] == source and SHA.fullmatch(source)
        and SHA.fullmatch(env["KIT_SHA"])
        and env["KIT_REF"].endswith("/.github/workflows/enrolment-publish.yml@" + env["KIT_SHA"]),
        "require first owner push on release/production with a pinned publisher",
    )
    reg = source_registration(get, source)
    op = publication.operation(reg)
    require(reg["stage"] == STAGES[op] and env["KIT_REF"] == reg["publisher_workflow"]
            and env["ENROLMENT_SHA256"] == reg["registration_sha256"], "registration mismatch")
    check_identity(get, reg, env)
    active = reg["stage"] == "active"
    if active:
        binding = launch.digest({k: v for k, v in reg.items() if k != "revision"})
        require(binding == env["ENROLMENT_BINDING_SHA256"], "registration bindings changed")
    account, region, project = reg["account_id"], reg["region"], reg["project"]
    iam = f"arn:aws:iam::{account}:role/"
    secret = f"arn:aws:secretsmanager:{region}:{account}:secret:gptclaw/publisher/{project}-"
    require(env["PUBLISHER_ROLE_ARN"] == f"{iam}publish-{project}-production"
            and re.fullmatch(re.escape(secret) + "[A-Za-z0-9]{6}", env["PUBLISHER_SECRET_ARN"])
            and (not active or env["READBACK_ROLE_ARN"] == f"{iam}read-{project}-production"),
            "invalid AWS bindings")
    previous = refs(get, source)
    require(bool(previous) == (op != "provisional"), "unexpected publication history")
    if readback:
        require(active and previous == env["RELEASE_SHA"], "readback no longer matches publication")
        prior, _, revision = publication.previous(reg, previous, get)
        require(prior == op, "incorrect readback operation")
        reg = dict(reg, revision=revision)
    else:
        reg = publication.effective(reg, source, previous, get)
    return reg, previous, op


def sign(key, app_id):
    def encode(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b"=")

    now = int(time.time())
    claims = {"iat": now - 60, "exp": now + 300, "iss": str(app_id)}
    msg = encode(b'{"alg":"RS256","typ":"JWT"}') + b"." + encode(json.dumps(claims).encode())
    # Linux memory-backed descriptor. No private key in argv, environment or a workspace file.
    with os.fdopen(os.memfd_create("publisher"), "w+b") as fd:
        fd.write(key)
        fd.seek(0)
        signature = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", f"/proc/self/fd/{fd.fileno()}"],
            pass_fds=(fd.fileno(),), input=msg, capture_output=True, timeout=10, check=True,
        ).stdout
    return (msg + b"." + encode(signature)).decode("ascii")


def app_identity(reg, env):
    def aws(*args):
        return json.loads(subprocess.run(
            ["aws", *args, "--output", "json", "--region", reg["region"], "--no-cli-pager"],
            timeout=30, capture_output=True, check=True,
        ).stdout)

    session = f"publish-{reg['project']}-production/publisher-{env['GITHUB_RUN_ID']}"
    require(aws("sts", "get-caller-identity")["Arn"] ==
            f"arn:aws:sts::{reg['account_id']}:assumed-role/{session}", "incorrect AWS publisher")
    arn = env["PUBLISHER_SECRET_ARN"]
    value = aws("secretsmanager", "get-secret-value", "--secret-id", arn,
                "--version-stage", "AWSCURRENT")
    require(value["ARN"] == arn, "incorrect publisher secret")
    return sign(value["SecretString"].encode(), reg["publisher_app_id"])


def check_app(jwt, reg):
    apps = request(jwt, "GET", "/app/installations?per_page=2")
    require(len(apps) == 1, "expected dedicated publisher")
    app = apps[0]
    require(
        app["app_id"] == reg["publisher_app_id"] and app["id"] == reg["installation_id"]
        and app["target_id"] == reg["owner_id"] and app["suspended_at"] is None
        and app["repository_selection"] == "selected" and app["permissions"] == PERMISSIONS,
        "unexpected app installation or permissions",
    )


@contextlib.contextmanager
def installation(jwt, reg):
    check_app(jwt, reg)
    grant = request(jwt, "POST", f"/app/installations/{reg['installation_id']}/access_tokens",
                    {"repository_ids": [reg["repository_id"]], "permissions": {"contents": "write"}})
    token = grant["token"]
    try:
        ttl = (launch.timestamp(grant["expires_at"]) - dt.datetime.now(dt.timezone.utc)).total_seconds()
        require(0 < ttl <= 3600 and grant["permissions"] == PERMISSIONS, "incorrect token grant")
        repos = request(token, "GET", "/installation/repositories?per_page=2")
        require(repos["total_count"] == 1 and [r["id"] for r in repos["repositories"]] ==
                [reg["repository_id"]], "wrong installation repository")
        yield token
    finally:
        request(token, "DELETE", "/installation/token")


def manifest_digest(files):
    return launch.digest({path: hashlib.sha256(data).hexdigest() for path, data in files.items()})


def publish(get, reg, env, previous, op):
    source = env["GITHUB_SHA"]
    require(previous == env["PREVIOUS_TIP"], "release changed after preflight")
    publication.authorize(reg, op, previous, get)
    request_id = uuid.uuid4().hex
    files = publication.files(reg, op, source, request_id)
    expected = {"product/main.tf", "product/deployment.auto.tfvars.json", "product/release.json"}
    if reg["stage"] == "active":
        expected.add("product/.terraform.lock.hcl")
    require(set(files) == expected, "unexpected publication content")
    message = " ".join(("enrolment", op, request_id, source, reg["registration_sha256"],
                        manifest_digest(files)))
    repo = "/repos/" + env["GITHUB_REPOSITORY"]
    jwt = app_identity(reg, env)
    with installation(jwt, reg) as token:
        entries = [{"path": path, "mode": "100644", "type": "blob", "content": data.decode()}
                   for path, data in sorted(files.items())]
        tree = request(token, "POST", repo + "/git/trees", {"tree": entries})["sha"]
        require(SHA.fullmatch(tree), "invalid tree")
        created = request(token, "GET", repo + "/git/trees/" + tree + "?recursive=1")
        indexed = launch.unique([(e["path"], e) for e in created["tree"]])
        require(created["truncated"] is False and created["sha"] == tree
                and set(indexed) == expected | {"product"} and indexed["product"]["type"] == "tree",
                "published tree mismatch")
        for path, data in files.items():
            require(read_file(get, indexed, path) == data, "published bytes changed")
        parents = [previous] if previous else []
        commit = request(token, "POST", repo + "/git/commits",
                         {"message": message, "tree": tree, "parents": parents})
        sha = commit["sha"]
        require(SHA.fullmatch(sha) and commit["tree"]["sha"] == tree
                and [p["sha"] for p in commit["parents"]] == parents
                and commit["message"] == message, "unexpected publication commit")
        check_app(jwt, reg)
        check_identity(get, reg, env)
        require(refs(get, source) == previous, "release changed during publication")
        if previous:
            response = request(token, "PATCH", repo + "/git/" + RELEASE, {"sha": sha, "force": False})
        else:
            response = request(token, "POST", repo + "/git/refs", {"ref": RELEASE, "sha": sha})
        require(response["ref"] == RELEASE and response["object"]["sha"] == sha,
                "publication uncertain, observe exact commit")
    # Never hold a write token while waiting for HCP. A dropped response is observation-only.
    require(refs(get, source) == sha, "verify publication manually, never replay")
    print(f"Published {sha} from {source}, request {request_id}")
    publication.observe(reg, op, sha, request_id, get, source=source)
    return sha


def main(command, env):
    token = env.pop("GH_TOKEN")
    repo = env["GITHUB_REPOSITORY"]
    require(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo), "invalid repository")

    def get(path):
        return request(token, "GET", "/repos/" + repo + path)

    reg, previous, op = prepare(get, env, readback=command == "readback")
    if command == "preflight":
        publication.authorize(reg, op, previous, get)
    elif command == "readback":
        path = Path(env["RUNNER_TEMP"]) / "registration.json"
        with path.open("x") as file:
            json.dump(reg, file)
    elif command == "publish":
        release = publish(get, reg, env, previous, op)
        with open(env["GITHUB_OUTPUT"], "a") as output:
            print(f"release={release}", f"operation={op}", sep="\n", file=output)
        return
    else:
        raise launch.Blocked("unknown publisher operation")
    with open(env["GITHUB_OUTPUT"], "a") as output:
        print(f"previous={previous}", f"account={reg['account_id']}", f"region={reg['region']}",
              sep="\n", file=output)


if __name__ == "__main__":
    try:
        main(sys.argv[1], os.environ)
    except launch.Blocked as error:
        sys.exit(str(error))
    except Exception:
        sys.exit("Publisher stopped. Check access and reconcile the branch and run before proceeding.")
