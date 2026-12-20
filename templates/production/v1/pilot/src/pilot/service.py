"""Account-bound requests and one durable mail reservation per UUID."""

import hmac
import secrets
from uuid import UUID

from pydantic import UUID4, BaseModel, ConfigDict, Field

from .config import Settings
from .mail import Mail, digest


class Submission(BaseModel):
    """Client-selected idempotency key and a short synthetic subject."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: UUID4
    subject: str = Field(min_length=1, max_length=160)


class Receipt(Submission):
    """Status never asserts delivery based on a provider acknowledgment."""

    state: str


class Denied(Exception):
    """A missing identity or invalid account credential."""


class Conflict(Exception):
    """A previously used key with a different request."""


class Limit(Exception):
    """The current account has reached the pilot submission cap."""


class Requests:
    """Domain interactions shared by the browser and versioned API."""

    def __init__(self, settings: Settings, mail: Mail) -> None:
        """Use a single immutable configuration for all interactions."""
        self.settings = settings
        self.mail = mail
        # Changing the approved login set invalidates all prior sessions.
        self.auth_generation = digest(
            "".join(
                sorted(user.token_sha256 for user in settings.users.values())
            )
        )

    def login(self, account: str, token: str) -> str:
        """Issue an opaque 15-minute session bound to a configured account."""
        user = self.settings.users.get(account)
        expected = user.token_sha256 if user else "0" * 64
        if not hmac.compare_digest(digest(token), expected) or not user:
            raise Denied
        session = secrets.token_urlsafe(32)
        with self.settings.db.connect() as db:
            db.execute("DELETE FROM pilot.sessions WHERE expires <= now()")
            db.execute(
                "INSERT INTO pilot.sessions VALUES (%s,%s,now()+interval '15 minutes')",
                (digest(session + self.auth_generation), account),
            )
        return session

    def logout(self, session: str) -> None:
        """Invalidate this token across all tasks."""
        with self.settings.db.connect() as db:
            db.execute(
                "DELETE FROM pilot.sessions WHERE digest=%s",
                (digest(session + self.auth_generation),),
            )

    def who(self, session: str) -> str:
        """Resolve an active session, checking the current account allowlist."""
        if not session:
            raise Denied
        with self.settings.db.connect() as db:
            row = db.execute(
                "SELECT account FROM pilot.sessions WHERE digest=%s AND expires>now()",
                (digest(session + self.auth_generation),),
            ).fetchone()
        if not row or row[0] not in self.settings.users:
            raise Denied
        return str(row[0])

    def read(self, account: str, key: UUID) -> Receipt | None:
        """Apply ownership in the query so absent and foreign IDs look alike."""
        with self.settings.db.connect() as db:
            row = db.execute(
                "SELECT subject,state FROM pilot.requests WHERE id=%s AND account=%s",
                (key, account),
            ).fetchone()
        return Receipt(id=key, subject=row[0], state=row[1]) if row else None

    def submit(self, account: str, item: Submission) -> Receipt:
        """Commit before sending. Retries return existing state, never resend."""
        mode = self.settings.mode
        state = {"off": "off", "capture": "captured"}.get(mode, "reserved")
        recipient = digest(self.settings.users[account].email)
        if state == "reserved":
            self.mail.poll()
        with self.settings.db.connect() as db:
            db.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (recipient,)
            )
            previous = db.execute(
                "SELECT account,subject,state FROM pilot.requests WHERE id=%s",
                (item.id,),
            ).fetchone()
            if previous:
                if previous[:2] != (account, item.subject):
                    raise Conflict
                return Receipt(**item.model_dump(), state=previous[2])
            limit = db.execute(
                "SELECT count(*) >= 10 FROM pilot.requests WHERE recipient_digest=%s "
                "AND created > now()-interval '24 hours'",
                (recipient,),
            ).fetchone()
            if limit == (True,):
                raise Limit
            if db.execute(
                "SELECT 1 FROM pilot.suppressions WHERE recipient_digest=%s",
                (recipient,),
            ).fetchone():
                state = "suppressed"
            created = db.execute(
                "INSERT INTO pilot.requests(id,account,subject,recipient_digest,state) "
                "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
                (item.id, account, item.subject, recipient, state),
            ).fetchone()
            if not created:
                raise Conflict
            if state == "captured":
                db.execute(
                    "INSERT INTO pilot.capture VALUES (%s,%s)",
                    (item.id, self.mail.body(str(item.id))),
                )
        if state == "reserved":
            state = self._send(account, item.id)
        return Receipt(**item.model_dump(), state=state)

    def _send(self, account: str, key: UUID) -> str:
        provider_id: str | None = None
        try:
            provider_id = self.mail.deliver(account, str(key))
            state = "accepted"
        except Exception:
            state = "unknown"
            print('{"event":"receipt_outcome_unknown"}', flush=True)
        with self.settings.db.connect() as db:
            db.execute(
                "UPDATE pilot.requests SET state=%s,provider_id=%s WHERE id=%s AND state='reserved'",
                (state, provider_id, key),
            )
        return state
