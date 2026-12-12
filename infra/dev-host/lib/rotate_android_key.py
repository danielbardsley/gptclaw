#!/usr/bin/env python3
"""Reconcile just the two reviewed Android runner keys as forge, without sudo."""
import base64
import fcntl
import hashlib
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import sys
import tempfile

# Change this in the same review as android-runner.pub on the next rotation.
PREVIOUS = "SHA256:CL3ux1dXCHg9D/Huryz6GWkeGMbqY9V3eTi0bdtzj80"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fingerprint(blob):
    digest = hashlib.sha256(base64.b64decode(blob, validate=True)).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def reconcile(current, public, desktop_hash, phase):
    check(phase in ("stage", "retire"), "Unexpected operation")
    key = public.strip()
    check(re.fullmatch(rb"ssh-ed25519 [A-Za-z0-9+/]{68}( [ -~]+)?", key),
          "Expected one Ed25519 public key")
    blob = key.split()[1]
    check(base64.b64decode(blob, validate=True).startswith(
        b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"), "Invalid Ed25519 key")
    replacement = fingerprint(blob)
    check(replacement != PREVIOUS, "Replacement matches the old key")

    lines = current.splitlines(keepends=True)
    matches = {}
    for index, line in enumerate(lines):
        fields = line.split()
        if not fields or fields[0].startswith(b"#"):
            continue
        # Bootstrap installs ordinary public keys. Never turn an option-limited
        # entry into an unrestricted one, or discard an unrecognized entry.
        check(len(fields) >= 2 and fields[0].startswith((b"ssh-", b"ecdsa-", b"sk-")),
              "Unexpected authorized_keys format; review manually")
        fp = fingerprint(fields[1])
        desktop = hashlib.sha256(fields[1]).hexdigest() == desktop_hash
        if desktop:
            check(fp not in (PREVIOUS, replacement), "Desktop key overlaps runner keys")
        elif fp not in (PREVIOUS, replacement):
            continue
        name = "desktop" if desktop else fp
        check(name not in matches, "Ambiguous duplicate key")
        matches[name] = index

    check("desktop" in matches, "Expected desktop recovery key is missing")
    if phase == "stage":
        if replacement in matches:
            return current
        check(PREVIOUS in matches, "Unexpected runner key baseline")
        separator = b"" if current.endswith(b"\n") else b"\n"
        return current + separator + key + b"\n"
    check(replacement in matches, "Stage and test the new key before retirement")
    if PREVIOUS in matches:
        del lines[matches[PREVIOUS]]
    return b"".join(lines)


def install(directory, public, desktop_hash, phase):
    info = directory.lstat()
    check(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
          and not info.st_mode & 0o022, "Unsafe .ssh directory")
    handle = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        target = directory / "authorized_keys"
        info = target.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
              info.st_uid == os.getuid() and not info.st_mode & 0o022,
              "Unsafe authorized_keys file")
        before = target.read_bytes()
        after = reconcile(before, public, desktop_hash, phase)
        if after == before:
            return "already current"
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            try:
                tmp.write(after)
                tmp.flush()
                os.fsync(tmp.fileno())
                latest = target.lstat()
                check(os.path.samestat(info, latest) and info.st_ctime_ns == latest.st_ctime_ns,
                      "Concurrent change; review before retrying")
                os.replace(tmp.name, target)
                os.fsync(handle)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        return "updated"
    finally:
        os.close(handle)


def main(args):
    check(len(args) == 6, "Expected the six fields from the protected apply")
    phase, instance, revision, script_hash, public_hash, desktop_hash = args
    check(re.fullmatch(r"[0-9a-f]{40}", revision), "Invalid revision")
    check(pwd.getpwuid(os.getuid()).pw_name == "forge" and
          socket.gethostname().split(".")[0] == "forge-android-01" and
          Path("/var/lib/cloud/data/instance-id").read_text().strip() == instance,
          "Wrong user or runner")
    script = Path(__file__)
    public = script.with_name("android-runner.pub").read_bytes()
    check(hashlib.sha256(script.read_bytes()).hexdigest() == script_hash and
          hashlib.sha256(public).hexdigest() == public_hash, "Artifact mismatch")
    result = install(Path("/home/forge/.ssh"), public, desktop_hash, phase)
    print(f"{phase} {result} on {instance} at {revision}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError) as exc:
        sys.exit(f"Rotation stopped: {exc}")
