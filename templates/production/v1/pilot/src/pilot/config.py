"""Only explicit, environment-specific configuration can enable delivery."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import psycopg
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

ADDRESS = r"^[a-z0-9][a-z0-9._+-]{0,62}@[a-z0-9.-]+\.[a-z]{2,24}$"
HOST = r"[a-z0-9-]+(?:\.[a-z0-9-]+)+"


class User(BaseModel):
    """One consented controlled recipient with a random, high-entropy login."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    email: str = Field(pattern=ADDRESS, max_length=254)
    token_sha256: str = Field(pattern="^[0-9a-f]{64}$")


@dataclass(frozen=True)
class Database:
    """Require an authenticated TLS connection outside isolated development."""

    host: str
    name: str
    user: str
    password: str = field(repr=False)
    development: bool = False

    @classmethod
    def load(cls, e: Mapping[str, str]) -> "Database":
        """Reject unknown environments and non-RDS remote targets."""
        dev = e["PILOT_ENV"] == "development"
        host = e["PILOT_DB_HOST"]
        if e["PILOT_ENV"] not in {"development", "production", "staging"}:
            raise ValueError("environment")
        if dev and host not in {"db", "127.0.0.1"}:
            raise ValueError("development host")
        if not dev and not re.fullmatch(
            r"[a-z0-9-]+\.[a-z0-9]+\.[a-z0-9-]+\.rds\.amazonaws\.com", host
        ):
            raise ValueError("RDS host")
        names = (e["PILOT_DB_NAME"], e["PILOT_DB_USER"])
        if not all(re.fullmatch(r"[a-z][a-z0-9_]{0,47}", x) for x in names):
            raise ValueError("database identifiers")
        password = e["PILOT_DB_PASSWORD"]
        if not password:
            raise ValueError("database credential")
        return cls(host, *names, password, dev)

    def connect(self) -> psycopg.Connection:
        """Bound connection and query waits, ignore any ambient search path."""
        return psycopg.connect(
            host=self.host,
            dbname=self.name,
            user=self.user,
            password=self.password,
            port=5432,
            connect_timeout=4,
            sslmode="disable" if self.development else "verify-full",
            sslrootcert="/app/rds.pem",
            options="-c search_path=pg_catalog,pilot -c statement_timeout=5000 -c lock_timeout=2000",
        )


@dataclass(frozen=True)
class Settings:
    """Private, immutable per-release configuration."""

    db: Database
    origin: str
    mode: str
    users: dict[str, User] = field(repr=False)
    sender: str = ""
    config_set: str = ""
    queue: str = ""
    release: str = ""

    @classmethod
    def load(cls, e: Mapping[str, str]) -> "Settings":
        """Fail closed on unsafe combinations. Identities are the allowlist."""
        db = Database.load(e)
        origin, mode = e["PILOT_ORIGIN"], e["PILOT_MAIL"]
        users = TypeAdapter(dict[str, User]).validate_json(e["PILOT_USERS"])
        if not 2 <= len(users) <= 10 or not all(
            re.fullmatch("[a-z][a-z0-9-]{0,31}", key) for key in users
        ):
            raise ValueError("controlled accounts")
        if len({u.token_sha256 for u in users.values()}) != len(users):
            raise ValueError("reused credential")
        if len({u.email for u in users.values()}) != len(users):
            raise ValueError("shared recipient")
        if db.development:
            if (
                mode != "capture"
                or not re.fullmatch(
                    r"http://127\.0\.0\.1:[1-9][0-9]{0,4}", origin
                )
                or not all(
                    u.email.endswith(".invalid") for u in users.values()
                )
            ):
                raise ValueError("development isolation")
            return cls(db, origin, mode, users)
        release = e["PILOT_RELEASE"]
        if not re.fullmatch("sha256:[0-9a-f]{64}", release):
            raise ValueError("release")
        host = urlsplit(origin).hostname or ""
        if (
            origin != "https://" + host
            or not re.fullmatch(HOST, host)
            or host.endswith((".ts.net", ".local", ".internal"))
        ):
            raise ValueError("public origin")
        if mode == "off":
            return cls(db, origin, mode, users, release=release)
        if mode != "restricted" and not (
            e["PILOT_ENV"] == "production" and mode == "live"
        ):
            raise ValueError("mail mode")
        sender = e["PILOT_SENDER"]
        config_set, queue = e["PILOT_SES_CONFIG"], e["PILOT_FEEDBACK_QUEUE"]
        region = re.escape(e["AWS_REGION"])
        if (
            not re.fullmatch(ADDRESS, sender)
            or not re.fullmatch("[A-Za-z0-9_-]{1,64}", config_set)
            or not re.fullmatch(
                rf"https://sqs\.{region}\.amazonaws\.com/[0-9]{{12}}/[A-Za-z0-9_-]+",
                queue,
            )
        ):
            raise ValueError("SES configuration")
        return cls(db, origin, mode, users, sender, config_set, queue, release)
