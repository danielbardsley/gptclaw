"""Read-only, no-credential checks for the authorized pilot route."""

import argparse
import hashlib
import http.client
import ipaddress
import socket
import ssl
import sys
from pathlib import Path

from launch import Blocked, assess, digest, read, require


def get(hostname, address, path, slot):
    # Connect to the checked address exactly once. No proxy, DNS retry or redirect.
    context = ssl.create_default_context()
    with (
        socket.create_connection((address, 443), timeout=8) as raw,
        context.wrap_socket(raw, server_hostname=hostname) as stream,
    ):
        selector = f"X-Release-Slot: {slot}\r\n" if slot else ""
        stream.sendall(
            (
                f"GET {path} HTTP/1.1\r\nHost: {hostname}\r\n{selector}" "Connection: close\r\n\r\n"
            ).encode("ascii")
        )
        with http.client.HTTPResponse(stream) as response:
            response.begin()
            return (
                response.status,
                response.getheader("X-Release-Digest"),
                response.read(1048577),
            )


def probe(plan, config, slot):
    assess(plan)
    reg, rel = config["registration"], config["release"]
    require(
        all(reg[k] == plan[k] for k in ("project", "environment", "account_id", "region")),
        "wrong registered target",
    )
    hostname = rel["host"] + "." + reg["zone_name"]
    require(
        "https://" + hostname + "/" in plan["routes"] and rel["traffic"] != "closed",
        "missing approved public route",
    )
    answers = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    addresses = [ipaddress.ip_address(row[4][0]) for row in answers]
    require(
        addresses and all(a.is_global and not a.is_multicast for a in addresses),
        "unexpected private address",
    )
    ip = str(addresses[0])
    if rel["ingress"] == "static":
        require(not slot, "static sites have no slots")
        code, _, body = get(hostname, ip, "/", None)
        require(
            code == 200
            and len(body) <= 1048576
            and hashlib.sha256(body).hexdigest() == rel["static_files"]["index.html"]["sha256"],
            "wrong static artifact",
        )
    else:
        require(slot in ("blue", "green") and slot in rel["slots"], "select a deployed slot")
        for path in ("/health", "/ready"):
            code, observed, body = get(hostname, ip, path, slot)
            require(code == 200 and body == b"ok", "readiness failure")
            if path == "/ready":
                require(observed == rel["slots"][slot], "wrong deployed identity")
        for path in ("/docs", "/api/v1/requests"):
            require(
                get(hostname, ip, path, None)[0] in (401, 403, 404, 405), "unexpected public access"
            )
    return "Identity and routes checked. User journey and acceptance remain separate."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["staging", "production"])
    parser.add_argument("--slot", choices=["blue", "green"])
    parser.add_argument("--approved-config-sha256", required=True)
    args = parser.parse_args()
    try:
        folder = Path("environments") / args.target
        plan = read(folder / "launch.json")
        config = read(folder / "config.json")
        require(
            plan["environment"] == args.target and digest(config) == args.approved_config_sha256,
            "target configuration changed",
        )
        print(probe(plan, config, args.slot))
    except Blocked as exc:
        sys.exit(f"blocked: {exc}")
    except Exception:  # noqa: BLE001 - never expose provider or transport error details
        sys.exit("Probe failed. Recheck the authorized target.")
