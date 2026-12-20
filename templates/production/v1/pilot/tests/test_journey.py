"""Real PostgreSQL and ASGI tests with entirely synthetic identities."""

import json
import os
import sys
import time
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from fixture import environment, secret, settings
from psycopg import sql

from pilot.__main__ import main
from pilot.api import Admission, create_app
from pilot.config import Database, Settings
from pilot.mail import Mail, digest, suppressed
from pilot.migrate import (
    DIGEST,
    INITIAL,
    identity,
    initialize,
    migrate,
    ready,
    rotate,
)
from pilot.service import Limit, Requests, Submission


@pytest.fixture(scope="module")
def runtime() -> Settings:
    """Bootstrap once; allocate isolated databases for irreversible tests."""
    e = environment()
    migrate(e)
    with Database.load(e).connect() as db:
        db.autocommit = True
        for suffix in (
            "_browser",
            "_upgrade",
            "_broken",
            "_limits",
            "_rotation",
        ):
            db.execute(
                sql.SQL("CREATE DATABASE {}").format(
                    sql.Identifier("pilot" + suffix)
                )
            )
    return settings(e)


def test_reopen(runtime: Settings) -> None:
    """Sign in, create, retry, reopen after logout, and deny another user."""
    app = create_app(runtime, Mail(runtime))
    assert app.openapi() == json.loads(
        Path(__file__).with_name("openapi.json").read_text()
    )
    assert set(app.openapi()["paths"]) == {
        "/api/v1/requests",
        "/api/v1/requests/{key}",
        "/api/v1/session",
    }
    client = TestClient(
        app, base_url=runtime.origin, headers={"Origin": runtime.origin}
    )
    assert client.get("/ready").is_success
    assert client.get("/health").is_success
    assert client.get("/app.js").is_success
    assert client.get("/app.css").is_success
    assert client.get("/").is_success
    assert client.get("/docs").status_code == 404
    key = str(uuid4())
    form = {"id": key, "subject": "synthetic"}
    path = "/api/v1/requests"
    detail = f"{path}/{key}"
    session = "/api/v1/session"
    first = {"account": "one", "token": secret("one")}
    second = {"account": "two", "token": secret("two")}
    assert (
        client.post(
            session, json=first, headers={"Origin": "https://wrong.invalid"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            session, json=first, headers={"Host": "wrong.invalid"}
        ).status_code
        == 404
    )
    assert client.post(session, content="{}").status_code == 415
    assert client.post(session, json={"text": "x" * 2050}).status_code == 413
    invalid = client.post(
        session, json={"account": "one", "token": "invalid-login"}
    )
    assert invalid.status_code == 422 and "invalid-login" not in invalid.text
    assert (
        client.post(
            session, json=dict(first, token=second["token"])
        ).status_code
        == 401
    )
    assert client.get(detail).status_code == 401
    assert client.post(session, json=first).status_code == 204
    assert (
        client.post(
            path, json=dict(form, to="wrong@capture.invalid")
        ).status_code
        == 422
    )
    reply = client.post(path, json=form)
    assert reply.json() == dict(form, state="captured")
    with runtime.db.connect() as db:
        rows = db.execute(
            "SELECT body FROM pilot.capture WHERE id=%s", (key,)
        ).fetchall()
        assert rows == [(Mail(runtime).body(key),)]
    assert client.post(path, json=form).json() == reply.json()
    assert (
        client.post(path, json=dict(form, subject="different")).status_code
        == 409
    )
    assert client.delete(session).status_code == 204
    assert client.get(detail).status_code == 401
    assert client.post(session, json=first).status_code == 204
    assert client.get(detail).json() == reply.json()
    assert client.delete(session).status_code == 204
    assert client.post(session, json=second).status_code == 204
    denial = client.get(detail)
    assert denial.status_code == 404 and "synthetic" not in denial.text
    assert denial.headers["cache-control"] == "private, no-store"
    assert client.post(path, json=form).status_code == 409


def cloud() -> dict[str, str]:
    """Return isolated staging configuration without any reachable AWS clients."""
    return dict(
        environment(),
        PILOT_ENV="staging",
        PILOT_RELEASE="sha256:" + "a" * 64,
        PILOT_ORIGIN="https://app.example.com",
        PILOT_DB_HOST="alpha-staging-primary.example.us-east-1.rds.amazonaws.com",
        PILOT_MAIL="restricted",
        PILOT_SES_CONFIG="alpha",
        PILOT_SENDER="no-reply@example.com",
        PILOT_FEEDBACK_QUEUE="https://sqs.us-east-1.amazonaws.com/000000000000/feedback",
        AWS_REGION="us-east-1",
    )


def test_safe_settings() -> None:
    """Fail startup for unsafe modes, domains, identities and inboxes."""
    e = cloud()
    assert Settings.load(e).mode == "restricted"
    assert Settings.load(dict(e, PILOT_MAIL="off")).mode == "off"
    assert (
        Settings.load(dict(e, PILOT_ENV="production", PILOT_MAIL="live")).mode
        == "live"
    )
    for change in [
        {"PILOT_ENV": "development"},
        {"PILOT_ENV": "unknown"},
        {"PILOT_MAIL": "capture"},
        {"PILOT_MAIL": "live"},
        {"PILOT_ORIGIN": "https://machine.ts.net"},
        {"PILOT_ORIGIN": "http://app.example.com"},
        {"PILOT_ORIGIN": "https://app.example.com/path"},
        {"PILOT_DB_HOST": "db"},
        {"PILOT_DB_USER": "-invalid"},
        {"PILOT_DB_PASSWORD": ""},
        {"PILOT_SES_CONFIG": "bad config"},
        {"PILOT_FEEDBACK_QUEUE": "https://example.com"},
        {"PILOT_USERS": "{}"},
    ]:
        with pytest.raises(ValueError):
            Settings.load(e | change)
    for key in ("email", "token_sha256"):
        users = json.loads(e["PILOT_USERS"])
        users["one"][key] = users["two"][key]
        with pytest.raises(ValueError):
            Settings.load(dict(e, PILOT_USERS=json.dumps(users)))
    with pytest.raises(ValueError):
        Settings.load(dict(environment(), PILOT_MAIL="restricted"))
    limit = Admission()
    assert all(limit.allow() for _ in range(120))
    assert not limit.allow()
    limit.start -= 60
    assert limit.allow()


def test_mail(runtime: Settings) -> None:
    """Run the real adapter against mocks, including an ambiguous outcome."""
    config = replace(Settings.load(cloud()), db=runtime.db)
    ses, queue = MagicMock(), MagicMock()
    with patch("pilot.mail.boto3.client", side_effect=[ses, queue]):
        mail = Mail(config)
    queue.receive_message.return_value = {}
    ses.send_email.return_value = {"MessageId": "synthetic-id"}
    service = Requests(config, mail)
    submission = Submission(id=uuid4(), subject="synthetic only")
    result = service.submit("one", submission)
    assert result.state == "accepted"
    assert service.submit("one", submission) == result
    assert ses.send_email.call_count == 1
    params = ses.send_email.call_args.kwargs
    assert params["Destination"] == {"ToAddresses": ["one@capture.invalid"]}
    message = params["Content"]["Simple"]["Body"]["Text"]["Data"]
    assert message.endswith(config.origin + "/requests/" + str(submission.id))
    assert "synthetic only" not in message
    ses.send_email.side_effect = TimeoutError
    ambiguous = Submission(id=uuid4(), subject="ambiguous")
    assert service.submit("one", ambiguous).state == "unknown"
    assert service.submit("one", ambiguous).state == "unknown"
    assert ses.send_email.call_count == 2
    stopped = replace(config, mode="off")
    off = Submission(id=uuid4(), subject="off")
    with pytest.raises(ValueError):
        Mail(stopped).deliver("one", str(off.id))
    assert Requests(stopped, Mail(stopped)).submit("one", off).state == "off"
    assert service.submit("one", off).state == "off"
    for kind, field in (
        ("Bounce", "bouncedRecipients"),
        ("Complaint", "complainedRecipients"),
    ):
        address = "one@capture.invalid"
        body = json.dumps(
            {
                "eventType": kind,
                "mail": {"source": config.sender, "destination": [address]},
                kind.lower(): {field: [{"emailAddress": address}]},
            }
        )
        event = {"Body": body, "ReceiptHandle": "synthetic"}
        assert suppressed(body, config.sender) == {digest(address)}
        with pytest.raises(ValueError):
            suppressed(body, "different@example.com")
        queue.receive_message.side_effect = [{"Messages": [event, event]}, {}]
        blocked = Submission(id=uuid4(), subject="suppressed")
        assert service.submit("one", blocked).state == "suppressed"
    assert queue.delete_message.call_count == 4
    assert ses.send_email.call_count == 2
    queue.receive_message.side_effect = [{"Messages": [event]}] * 3
    with pytest.raises(RuntimeError):
        mail.poll()


def test_limits(runtime: Settings) -> None:
    """Prove the durable per-recipient quota independent of process restarts."""
    e = environment("_limits")
    migrate(e)
    config = settings(e)
    for _ in range(10):
        Requests(config, Mail(config)).submit(
            "two", Submission(id=uuid4(), subject="bounded")
        )
    with pytest.raises(Limit):
        Requests(config, Mail(config)).submit(
            "two", Submission(id=uuid4(), subject="over")
        )


def test_migration_guards(runtime: Settings) -> None:
    """Verify role separation, concurrent refusal and unknown prior state."""
    e = environment()
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        runtime.db.connect() as db,
    ):
        db.execute("CREATE TABLE pilot.forbidden (id int)")
    with runtime.db.connect() as db:
        db.execute("SELECT pg_advisory_lock(5407)")
        with pytest.raises(ValueError, match="concurrent"):
            migrate(e)
    with pytest.raises(ValueError, match="occupied"):
        migrate(e)
    with pytest.raises(ValueError, match="scope"):
        migrate(dict(e, PILOT_MIGRATION_ID="wrong"))
    with pytest.raises(ValueError, match="role"):
        migrate(dict(e, PILOT_RUNTIME_USER="unsafe-role"))
    for backup, age in [("wrong-host", 0), ("127-old", 90000)]:
        with pytest.raises(ValueError, match="backup"):
            migrate(
                dict(
                    e,
                    PILOT_SCHEMA="1",
                    PILOT_BACKUP_ID=backup,
                    PILOT_BACKUP_VERIFIED_AT=str(int(time.time()) - age),
                )
            )


def test_upgrade(runtime: Settings) -> None:
    """Retain a v1 record through a real upgrade; refuse incomplete work."""
    e = environment("_upgrade")
    admin = Database.load(e)
    owner = identity(admin, e, "MIGRATOR")
    runtime_db = settings(e).db
    with admin.connect() as db:
        initialize(db, runtime_db, owner)
    key = uuid4()
    with owner.connect() as db:
        db.execute(
            "CREATE TABLE pilot.ledger (revision int PRIMARY KEY,digest text,complete boolean)"
        )
        db.execute("INSERT INTO pilot.ledger VALUES (1,'synthetic-v1',true)")
        db.execute(INITIAL)
        db.execute(
            "INSERT INTO pilot.requests (id,account,subject,recipient_digest,state) VALUES (%s,'one','previous','synthetic','off')",
            (key,),
        )
        db.execute("GRANT USAGE ON SCHEMA pilot TO pilot_runtime_upgrade")
        db.execute("GRANT SELECT ON pilot.ledger TO pilot_runtime_upgrade")
    upgrade = dict(
        e,
        PILOT_SCHEMA="1",
        PILOT_BACKUP_ID="127-verified",
        PILOT_BACKUP_VERIFIED_AT=str(int(time.time())),
    )
    migrate(upgrade)
    with runtime_db.connect() as db:
        assert ready(db)
        assert db.execute(
            "SELECT subject FROM pilot.requests WHERE id=%s", (key,)
        ).fetchone() == ("previous",)
        assert db.execute(
            "SELECT digest FROM pilot.ledger WHERE revision=2"
        ).fetchone() == (DIGEST,)
    with pytest.raises(ValueError, match="unexpected schema"):
        migrate(upgrade)
    broken = environment("_broken")
    with (
        patch("pilot.migrate.ADDITIVE", "SELECT 1/0"),
        pytest.raises(psycopg.errors.DivisionByZero),
    ):
        migrate(broken)
    with identity(Database.load(broken), broken, "MIGRATOR").connect() as db:
        assert db.execute("SELECT complete FROM pilot.ledger").fetchall() == [
            (False,)
        ]
    with pytest.raises(ValueError, match="occupied"):
        migrate(broken)
    app = create_app(settings(broken), Mail(settings(broken)))
    assert TestClient(app).get("/ready").status_code == 503


def test_rotation(runtime: Settings) -> None:
    """Verify fresh logins, reject stale ones and never repeat a rotation."""
    e = environment("_rotation")
    migrate(e)
    next_generation = dict(
        e,
        PILOT_SECRET_GENERATION="2",
        PILOT_SCHEMA="2",
        PILOT_PREVIOUS_RUNTIME_PASSWORD=e["PILOT_RUNTIME_PASSWORD"],
        PILOT_PREVIOUS_MIGRATOR_PASSWORD=e["PILOT_MIGRATOR_PASSWORD"],
        PILOT_RUNTIME_PASSWORD=secret("next-runtime"),
        PILOT_MIGRATOR_PASSWORD=secret("next-migrator"),
        PILOT_BACKUP_ID="127-verified",
        PILOT_BACKUP_VERIFIED_AT=str(int(time.time())),
    )
    with pytest.raises(ValueError, match="scope"):
        rotate(e)
    with pytest.raises(ValueError, match="reused"):
        rotate(
            dict(
                next_generation,
                PILOT_RUNTIME_PASSWORD=e["PILOT_RUNTIME_PASSWORD"],
            )
        )
    with pytest.raises(ValueError, match="unexpected"):
        rotate(dict(next_generation, PILOT_SECRET_GENERATION="3"))
    rotate(next_generation)
    with settings(next_generation).db.connect() as db:
        assert ready(db)
    with pytest.raises(psycopg.OperationalError):
        settings(e).db.connect()


def test_release(runtime: Settings) -> None:
    """Check the restricted readiness digest and secure cookie attributes."""
    config = replace(runtime, release="sha256:" + "a" * 64)
    registry = replace(config.db, development=False)
    with patch.object(Database, "connect", side_effect=config.db.connect):
        client = TestClient(
            create_app(replace(config, db=registry), Mail(runtime)),
            base_url="https://127.0.0.1:8080",
        )
        assert (
            client.get("/ready").headers["X-Release-Digest"] == config.release
        )
        response = client.post(
            "/api/v1/session",
            headers={"Origin": config.origin},
            json={"account": "one", "token": secret("one")},
        )
        assert "Secure" in response.headers["Set-Cookie"]
        assert "HttpOnly" in response.headers["Set-Cookie"]
        assert "SameSite=strict" in response.headers["Set-Cookie"]


def test_entrypoints() -> None:
    """Exercise container dispatch without running any service or job."""
    with (
        patch.object(sys, "argv", ["pilot", "serve"]),
        patch("pilot.__main__.uvicorn.run") as run,
    ):
        with patch.dict(os.environ, environment(), clear=True):
            main()
            assert run.call_args.kwargs["host"] == "127.0.0.1"
        with patch.dict(
            os.environ, dict(cloud(), PILOT_MAIL="off"), clear=True
        ):
            main()
            assert not run.call_args.kwargs["access_log"]
    for command in ["migrate", "rotate"]:
        with (
            patch.object(sys, "argv", ["pilot", command]),
            patch(f"pilot.__main__.{command}") as method,
        ):
            main()
            method.assert_called_once()
    with (
        patch.object(sys, "argv", ["pilot", "unexpected"]),
        pytest.raises(ValueError),
    ):
        main()
