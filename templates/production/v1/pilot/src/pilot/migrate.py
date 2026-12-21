"""Serialized, forward-only setup of an isolated pilot database."""

import hashlib
import re
import time
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import psycopg
from psycopg import sql

from .config import Database

SCRIPT = Path(__file__).with_name("migration.sql").read_bytes()
DIGEST = hashlib.sha256(SCRIPT).hexdigest()
INITIAL, ADDITIVE = SCRIPT.decode().split("-- upgrade\n")


def identity(db: Database, e: Mapping[str, str], role: str) -> Database:
    """Validate isolated credentials injected only in the migration task."""
    user = e[f"PILOT_{role}_USER"]
    password = e[f"PILOT_{role}_PASSWORD"]
    if not re.fullmatch("[a-z][a-z0-9_]{0,47}", user) or len(password) < 20:
        raise ValueError("role")
    return replace(db, user=user, password=password)


def initialize(
    admin: psycopg.Connection, runtime: Database, owner: Database
) -> None:
    """Bootstrap only on a dedicated, empty target. Never reset a role."""
    objects = admin.execute(
        "SELECT 1 FROM pg_namespace WHERE nspname NOT LIKE 'pg\\_%' "
        "AND nspname NOT IN ('information_schema','public') "
        "UNION ALL SELECT 1 FROM pg_class WHERE relnamespace='public'::regnamespace"
    ).fetchone()
    if objects:
        raise ValueError("occupied target")
    for role in (runtime, owner):
        verifier = admin.pgconn.encrypt_password(
            role.password.encode(), role.user.encode(), b"scram-sha-256"
        ).decode()
        admin.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS PASSWORD {}"
            ).format(sql.Identifier(role.user), sql.Literal(verifier))
        )
    administrator = sql.Identifier(admin.info.user)
    migrator = sql.Identifier(owner.user)
    admin.execute(
        sql.SQL(
            "GRANT {} TO {} WITH ADMIN TRUE, INHERIT FALSE, SET TRUE"
        ).format(migrator, administrator)
    )
    admin.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    admin.execute(
        sql.SQL("CREATE SCHEMA pilot AUTHORIZATION {}").format(migrator)
    )


def check_backup(admin: Database, e: Mapping[str, str]) -> None:
    """Reject stale or mismatched evidence before touching existing data."""
    backup = e["PILOT_BACKUP_ID"].split(":")[-1]
    age = time.time() - int(e["PILOT_BACKUP_VERIFIED_AT"])
    if (
        not backup.startswith(admin.host.split(".")[0] + "-")
        or not 0 <= age <= 86400
    ):
        raise ValueError("backup evidence")


def migrate(e: Mapping[str, str]) -> None:
    """Require the reviewed migration and baseline; persist interrupted work."""
    admin = Database.load(e)
    owner = identity(admin, e, "MIGRATOR")
    runtime = identity(admin, e, "RUNTIME")
    prior = e["PILOT_SCHEMA"]
    if prior not in {"0", "1"} or e["PILOT_MIGRATION_ID"] != DIGEST:
        raise ValueError("migration scope")
    if prior == "1":
        check_backup(admin, e)
    with admin.connect() as gate:
        if gate.execute("SELECT pg_try_advisory_lock(5407)").fetchone() != (
            True,
        ):
            raise ValueError("concurrent operation")
        if prior == "0":
            initialize(gate, runtime, owner)
            gate.commit()
        with runtime.connect() as client, owner.connect() as db:
            if prior == "0":
                db.execute(
                    "CREATE TABLE pilot.ledger (revision int PRIMARY KEY, "
                    "digest text NOT NULL, complete boolean NOT NULL)"
                )
                db.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA pilot TO {}").format(
                        sql.Identifier(runtime.user)
                    )
                )
                db.execute(
                    sql.SQL("GRANT SELECT ON pilot.ledger TO {}").format(
                        sql.Identifier(runtime.user)
                    )
                )
            elif db.execute(
                "SELECT revision,complete FROM pilot.ledger"
            ).fetchall() != [(1, True)]:
                raise ValueError("unexpected schema")
            db.execute(
                "INSERT INTO pilot.ledger VALUES(2,%s,false)", (DIGEST,)
            )
            db.commit()
            if prior == "0":
                db.execute(INITIAL)
            db.execute(ADDITIVE)
            db.execute(
                "INSERT INTO pilot.secret_generations VALUES (%s,true)",
                (int(e["PILOT_SECRET_GENERATION"]),),
            )
            db.execute(
                sql.SQL(
                    "GRANT SELECT ON pilot.secret_generations TO {}"
                ).format(sql.Identifier(runtime.user))
            )
            if admin.development:
                db.execute(
                    "CREATE TABLE pilot.capture(id uuid PRIMARY KEY, body text NOT NULL)"
                )
                db.execute(
                    sql.SQL(
                        "GRANT INSERT,SELECT ON pilot.capture TO {}"
                    ).format(sql.Identifier(runtime.user))
                )
            user = sql.Identifier(runtime.user)
            db.execute(
                sql.SQL(
                    "GRANT SELECT,INSERT ON pilot.requests,pilot.suppressions,pilot.sessions TO {}"
                ).format(user)
            )
            db.execute(
                sql.SQL(
                    "GRANT UPDATE(state,provider_id) ON pilot.requests TO {}"
                ).format(user)
            )
            db.execute(
                sql.SQL("GRANT DELETE ON pilot.sessions TO {}").format(user)
            )
            db.execute(
                "UPDATE pilot.ledger SET complete=true WHERE revision=2"
            )
            db.commit()
            if not ready(client):
                raise ValueError("verification")


def ready(db: psycopg.Connection) -> bool:
    """Check exact migration receipt and read access as the runtime identity."""
    latest = db.execute(
        "SELECT revision,digest,complete FROM pilot.ledger ORDER BY revision DESC LIMIT 1"
    ).fetchone()
    db.execute("SELECT provider_id FROM pilot.requests LIMIT 0")
    pending = db.execute(
        "SELECT 1 FROM pilot.secret_generations WHERE NOT complete"
    ).fetchone()
    return latest == (2, DIGEST, True) and not pending


def rotate(e: Mapping[str, str]) -> None:
    """Perform one closed-traffic rotation and verify the old logins fail."""
    admin = Database.load(e)
    generation = int(e["PILOT_SECRET_GENERATION"])
    if (
        e["PILOT_SCHEMA"] != "2"
        or e["PILOT_MIGRATION_ID"] != DIGEST
        or generation < 2
    ):
        raise ValueError("rotation scope")
    check_backup(admin, e)
    runtime, owner = (identity(admin, e, r) for r in ("RUNTIME", "MIGRATOR"))
    old_runtime = replace(
        runtime, password=e["PILOT_PREVIOUS_RUNTIME_PASSWORD"]
    )
    old_owner = replace(owner, password=e["PILOT_PREVIOUS_MIGRATOR_PASSWORD"])
    if (
        len(
            {
                old_runtime.password,
                old_owner.password,
                owner.password,
                runtime.password,
            }
        )
        != 4
    ):
        raise ValueError("reused credentials")
    with admin.connect() as gate:
        if gate.execute("SELECT pg_try_advisory_lock(5407)").fetchone() != (
            True,
        ):
            raise ValueError("concurrent operation")
        with old_owner.connect() as db, old_runtime.connect() as app:
            if not ready(app) or db.execute(
                "SELECT max(generation) FROM pilot.secret_generations"
            ).fetchone() != (generation - 1,):
                raise ValueError("unexpected secret generation")
            db.execute(
                "INSERT INTO pilot.secret_generations VALUES (%s,false)",
                (generation,),
            )
        for role in (runtime, owner):
            verifier = gate.pgconn.encrypt_password(
                role.password.encode(), role.user.encode(), b"scram-sha-256"
            ).decode()
            gate.execute(
                sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    sql.Identifier(role.user), sql.Literal(verifier)
                )
            )
        gate.commit()
        for previous in (old_owner, old_runtime):
            try:
                with previous.connect():
                    raise ValueError("old credential accepted")
            except psycopg.OperationalError as failure:
                if "password authentication failed" not in str(failure):
                    raise
        with owner.connect() as db, runtime.connect() as app:
            db.execute(
                "UPDATE pilot.secret_generations SET complete=true WHERE generation=%s",
                (generation,),
            )
            db.commit()
            if not ready(app):
                raise ValueError("rotation verification")
