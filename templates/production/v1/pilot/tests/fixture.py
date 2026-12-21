"""Synthetic isolated cluster configuration for the pilot tests."""

import json
from pathlib import Path

import uvicorn

from pilot.api import create_app
from pilot.config import Settings
from pilot.mail import Mail, digest
from pilot.migrate import DIGEST, migrate


def secret(name: str) -> str:
    """Derive fresh test-only credentials inside a disposable fixture."""
    return digest(Path("/fixture/password").read_text().strip() + name)


def environment(suffix: str = "") -> dict[str, str]:
    """No environment or cloud credentials enter this isolated cluster."""
    return {
        "PILOT_DB_HOST": "127.0.0.1",
        "PILOT_DB_NAME": "pilot" + suffix,
        "PILOT_DB_USER": "pilot_admin",
        "PILOT_DB_PASSWORD": Path("/fixture/password").read_text().strip(),
        "PILOT_ENV": "development",
        "PILOT_RUNTIME_USER": "pilot_runtime" + suffix,
        "PILOT_RUNTIME_PASSWORD": secret("runtime"),
        "PILOT_MIGRATOR_USER": "pilot_migrator" + suffix,
        "PILOT_MIGRATOR_PASSWORD": secret("migrator"),
        "PILOT_ORIGIN": "http://127.0.0.1:8080",
        "PILOT_SCHEMA": "0",
        "PILOT_SECRET_GENERATION": "1",
        "PILOT_MIGRATION_ID": DIGEST,
        "PILOT_MAIL": "capture",
        "PILOT_USERS": json.dumps(
            {
                key: {
                    "email": f"{key}@capture.invalid",
                    "token_sha256": digest(secret(key)),
                }
                for key in ["one", "two"]
            }
        ),
    }


def settings(e: dict[str, str]) -> Settings:
    """Switch from the migration task to the less privileged app role."""
    return Settings.load(
        dict(
            e,
            PILOT_DB_USER=e["PILOT_RUNTIME_USER"],
            PILOT_DB_PASSWORD=e["PILOT_RUNTIME_PASSWORD"],
        )
    )


if __name__ == "__main__":
    config = environment("_browser")
    migrate(config)
    app = settings(config)
    uvicorn.run(
        create_app(app, Mail(app)),
        host="127.0.0.1",
        port=8080,
        access_log=False,
    )
