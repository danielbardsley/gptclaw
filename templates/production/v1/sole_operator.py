"""Owner-dispatched private products and the public GptClaw account foundation."""

import hashlib
import json
import os
import re
import subprocess

from launch import digest, exact, read, require, unique


def github_json(repo, path):
    """Read only the current repository with the workflow token."""
    result = subprocess.run(
        ["gh", "api", f"repos/{repo}" + ("/" + path if path else "")],
        timeout=30, capture_output=True, check=True,
    )
    return json.loads(result.stdout)


def verify_dispatch(repo, *, public_foundation=False, bootstrap=False):
    """Check the enrolled repository and operator before any HCP request."""
    env = os.environ
    owner, repo_id = env["PROJECT_OWNER_ID"], env["RELEASE_REPOSITORY_ID"]
    workflow = "foundation" if public_foundation else "launch"
    if bootstrap:
        require(public_foundation, "bootstrap is limited to GptClaw")
        workflow = "foundation-bootstrap"
    if public_foundation:
        require(
            repo_id == "1358399482" and owner == "8332832" and repo.endswith("/gptclaw"),
            "only the original GptClaw repository may dispatch the public foundation",
        )
    require(
        re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+", repo)
        and re.fullmatch("[1-9][0-9]*", owner)
        and re.fullmatch("[1-9][0-9]*", repo_id)
        and env["GITHUB_REPOSITORY_ID"] == repo_id
        and env["GITHUB_ACTOR_ID"] == env["RELEASE_OPERATOR_ID"] == owner
        and env["GITHUB_REPOSITORY_OWNER_ID"] == owner
        and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
        and env["GITHUB_REF"] == "refs/heads/main"
        and env["GITHUB_RUN_ATTEMPT"] == "1"
        and env["GITHUB_WORKFLOW_REF"] == f"{repo}/.github/workflows/{workflow}.yml@refs/heads/main"
        and re.fullmatch("[a-f0-9]{40}", env["GITHUB_SHA"])
        and env["GITHUB_WORKFLOW_SHA"] == env["GITHUB_SHA"],
        "invalid owner dispatch",
    )
    info = github_json(repo, "")
    require(
        info["visibility"] == ("public" if public_foundation else "private")
        and info["owner"]["type"] == "User"
        and str(info["owner"]["id"]) == owner and str(info["id"]) == repo_id
        and info["full_name"] == repo and info["default_branch"] == "main"
        and info["fork"] is False and info["archived"] is False,
        "wrong repository, owner or visibility",
    )


def foundation_records(directory, request_id, raw):
    """Bind the issuer's private inventory to a public commit and the enrolled target."""
    public = read(directory / "request.json")
    exact(public, "request_id sha256")
    require(raw and len(raw.encode()) <= 32768, "missing or oversized foundation records")
    bundle = json.loads(raw, object_pairs_hook=unique)
    exact(bundle, "release config workspace_id")
    record, config = bundle["release"], bundle["config"]
    require(
        request_id == public["request_id"] == record["request_id"]
        and digest(bundle) == public["sha256"]
        and digest(config) == record["config_sha256"],
        "incorrect foundation request or fingerprint",
    )
    registry = config["registry"]
    fields = {
        "FOUNDATION_ACCOUNT": registry["account_id"],
        "FOUNDATION_REGION": registry["region"],
        "HCP_ORG": registry["organization"],
        "HCP_WORKSPACE": record["workspace"],
        "HCP_WORKSPACE_ID": bundle["workspace_id"],
    }
    require(
        all(isinstance(v, str) and re.fullmatch("[a-zA-Z0-9_-]+", v) for v in fields.values())
        and hashlib.sha256("\n".join(fields.values()).encode()).hexdigest()
        == os.environ["FOUNDATION_TARGET_SHA"],
        "wrong administrative target",
    )
    os.environ.update(fields)
    return record, config


def successful_run(run, repo, run_id, workflow):
    """A run is evidence only for its original manual invocation by the owner."""
    return (
        str(run["id"]) == run_id
        and run["repository"]["full_name"] == repo
        and str(run["repository"]["id"]) == os.environ["RELEASE_REPOSITORY_ID"]
        and str(run["actor"]["id"]) == os.environ["RELEASE_OPERATOR_ID"]
        and run["event"] == "workflow_dispatch" and run["path"] == workflow
        and run["head_branch"] == "main" and run["run_attempt"] == 1
        and run["conclusion"] == "success"
    )


def verify_build(directory, record, config, repo, subtree):
    """Match the source tree and immutable ECR digest to the successful build."""
    env = os.environ
    run_id = record["evidence"]["build"]
    require(isinstance(run_id, str) and re.fullmatch("[1-9][0-9]*", run_id), "expected build run ID")
    tree = subprocess.check_output(
        ["git", "rev-parse", "HEAD:" + subtree], timeout=10, text=True
    ).strip()
    expected = {
        "repository": repo, "source_tree": tree, "source": record["source"],
        "registry": config["registration"]["registry_url"], "digest": record["digest"],
        "build_run": run_id, "repository_id": env["RELEASE_REPOSITORY_ID"],
        "operator_id": env["RELEASE_OPERATOR_ID"], "owner_id": env["PROJECT_OWNER_ID"],
    }
    require(read(directory / "candidate.json") == expected, "incorrect candidate manifest")
    path = "actions/runs/" + run_id
    run = github_json(repo, path)
    require(
        successful_run(run, repo, run_id, ".github/workflows/build.yml")
        and run["head_sha"] == record["source"],
        "wrong build run or source",
    )
    source = github_json(repo, "git/trees/" + record["source"])
    require(
        not source["truncated"] and any(
            item["path"] == subtree and item["type"] == "tree" and item["sha"] == tree
            for item in source["tree"]
        ),
        "application source changed since the build",
    )
    jobs = github_json(repo, path + "/jobs")
    require(
        jobs["total_count"] == len(jobs["jobs"]) == 2
        and {job["name"] for job in jobs["jobs"]} == {"verify", "build"}
        and all(job["conclusion"] == "success" for job in jobs["jobs"])
        and any(
            step["name"] == "Record release " + record["digest"]
            and step["conclusion"] == "success"
            for job in jobs["jobs"] if job["name"] == "build" for step in job["steps"]
        ),
        "build did not publish the selected digest",
    )
