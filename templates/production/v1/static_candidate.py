"""Identify reviewed static bytes. Publication belongs to Terraform."""

import json
import os
import subprocess
from pathlib import Path

from launch import digest, exact, read, require, scan
from release import archive


def static_candidate(files, repo, source, tree):
    public = Path("product/public")
    require("index.html" in files and not scan(public), "review public dependencies")
    for entry in files.values():
        exact(entry, "sha256 content_type")
    require(
        {p.relative_to(public).as_posix() for p in public.rglob("*") if not p.is_dir()}
        == set(files),
        "unlisted or missing static content",
    )
    archive("product", {"release": {"static_files": files}})
    return {
        "digest": "sha256:" + digest(files),
        "source_tree": tree,
        "source": source,
        "repository": repo,
    }


if __name__ == "__main__":
    commit = os.environ["GITHUB_SHA"]
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == commit,
        "wrong checkout",
    )
    revision = subprocess.check_output(["git", "rev-parse", "HEAD:product/public"]).decode().strip()
    print(
        json.dumps(
            static_candidate(
                read(Path("static-files.json")), os.environ["GITHUB_REPOSITORY"], commit, revision
            )
        )
    )
