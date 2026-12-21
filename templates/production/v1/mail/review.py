"""Offline examples of mail policy decisions. No provider or delivery code."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class Decision(StrEnum):
    """Sanitized results suitable for a rehearsal summary."""

    ACCEPT = "accept"
    REJECT = "reject"
    QUARANTINE = "quarantine"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class Envelope:
    """Synthetic metadata passed by the simulated provider verifier."""

    project: str
    environment: str
    source: str
    recipient: str
    message_id: str
    size_bytes: int
    content_type: str
    scan_verdict: str
    attachments: int = 0


@dataclass(frozen=True)
class Reply:
    """A proposed human reply to a previously verified support conversation."""

    mailbox: str
    conversation: str
    recipient: str
    automatic: bool = False


class MailReview:
    """Model a single synthetic project's isolated rehearsal. No raw content."""

    def __init__(
        self,
        verify_event: Callable[[bytes], Envelope | None],
        authorize_operator: Callable[[bytes], bool],
    ) -> None:
        """Inject test doubles for authenticated transport and mailbox access."""
        self.verify_event = verify_event
        self.authorize_operator = authorize_operator
        self.seen: dict[str, Envelope] = {}
        self.quarantine: set[str] = set()
        self.replies_enabled = False
        self.threads = {"case-1": "tester@controlled.invalid"}

    def receive(self, event: bytes) -> Decision:
        """Classify one verified envelope before any simulation of processing."""
        envelope = self.verify_event(event)
        if (
            envelope is None
            or envelope.project != "alpha"
            or envelope.environment != "staging"
            or envelope.source != "alpha-staging-receipts"
            or envelope.recipient != "ingest@inbound.alpha.invalid"
            or not envelope.message_id
        ):
            return Decision.REJECT

        # Message identity is stable over provider delivery attempts. This
        # fixture owns precisely one project, environment, source and recipient.
        key = envelope.message_id
        if key in self.seen:
            if self.seen[key] != envelope:
                self.quarantine.add(key)
                return Decision.QUARANTINE
            return Decision.DUPLICATE

        self.seen[key] = envelope
        if (
            not 0 < envelope.size_bytes <= 64 * 1024
            or envelope.attachments != 0
            or envelope.content_type != "text/plain"
            or envelope.scan_verdict != "clean"
        ):
            self.quarantine.add(key)
            return Decision.QUARANTINE
        return Decision.ACCEPT

    def reply(self, session: bytes, request: Reply) -> Decision:
        """Check a staffed mailbox separately from automated inbound events."""
        if (
            self.replies_enabled
            and self.authorize_operator(session)
            and not request.automatic
            and request.mailbox == "support@alpha.invalid"
            and self.threads.get(request.conversation) == request.recipient
        ):
            return Decision.ACCEPT
        return Decision.REJECT
