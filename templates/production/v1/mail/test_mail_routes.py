"""Synthetic rehearsal scenarios for optional inbox and receiving adapters."""

import unittest
from dataclasses import replace

from review import Decision, Envelope, MailReview, Reply


class MailRoutesTest(unittest.TestCase):
    """Fixtures grant no network or provider access."""

    def setUp(self) -> None:
        """Only the simulated verifier may return a trusted envelope."""
        self.valid = Envelope(
            project="alpha",
            environment="staging",
            source="alpha-staging-receipts",
            recipient="ingest@inbound.alpha.invalid",
            message_id="message-1",
            size_bytes=512,
            content_type="text/plain",
            scan_verdict="clean",
        )
        self.verified = {b"first": self.valid, b"retry": self.valid}
        self.review = MailReview(
            self.verified.get, lambda session: session == b"staff-session"
        )
        self.reply = Reply(
            "support@alpha.invalid", "case-1", "tester@controlled.invalid"
        )

    def test_unverified_claims_and_other_sources_do_not_reserve_ids(self) -> None:
        """Reject forged metadata even with matching public labels."""
        forged = b'{"authenticated":true,"source":"alpha-staging-receipts"}'
        self.assertEqual(self.review.receive(forged), Decision.REJECT)
        for envelope in (
            replace(self.valid, project="bravo"),
            replace(self.valid, environment="production"),
            replace(self.valid, source="unknown"),
            replace(self.valid, recipient="support@alpha.invalid"),
            replace(self.valid, message_id=""),
        ):
            self.verified[b"unexpected"] = envelope
            self.assertEqual(self.review.receive(b"unexpected"), Decision.REJECT)
        self.assertFalse(self.review.seen)
        self.assertEqual(self.review.receive(b"first"), Decision.ACCEPT)

    def test_redelivery_and_mismatched_identity(self) -> None:
        """Only one accepted delivery may reach the simulated consumer."""
        self.assertEqual(self.review.receive(b"first"), Decision.ACCEPT)
        self.assertEqual(self.review.receive(b"retry"), Decision.DUPLICATE)
        self.verified[b"changed"] = replace(self.valid, size_bytes=256)
        self.assertEqual(self.review.receive(b"changed"), Decision.QUARANTINE)
        self.assertEqual(self.review.quarantine, {"message-1"})
        self.assertEqual(len(self.review.seen), 1)

    def test_quarantine_and_replay(self) -> None:
        """Do not open, forward or release untrusted content on retry."""
        for index, envelope in enumerate((
            replace(self.valid, scan_verdict="unknown"),
            replace(self.valid, scan_verdict="failed"),
            replace(self.valid, attachments=1),
            replace(self.valid, content_type="text/html"),
            replace(self.valid, size_bytes=0),
            replace(self.valid, size_bytes=65537),
        )):
            key = f"case-{index}"
            self.verified[b"unsafe"] = replace(envelope, message_id=key)
            self.assertEqual(self.review.receive(b"unsafe"), Decision.QUARANTINE)
            self.assertEqual(self.review.receive(b"unsafe"), Decision.DUPLICATE)
            self.assertIn(key, self.review.quarantine)

    def test_monitored_replies_require_scope_and_explicit_enablement(self) -> None:
        """A valid receipt never grants the right to send a reply."""
        staff = b"staff-session"
        self.assertEqual(self.review.receive(b"first"), Decision.ACCEPT)
        self.assertEqual(self.review.reply(staff, self.reply), Decision.REJECT)
        self.review.replies_enabled = True
        self.assertEqual(self.review.reply(b"guest", self.reply), Decision.REJECT)
        for denied in (
            replace(self.reply, mailbox="unmonitored@alpha.invalid"),
            replace(self.reply, conversation="case-2"),
            replace(self.reply, recipient="other@controlled.invalid"),
            replace(self.reply, automatic=True),
        ):
            self.assertEqual(self.review.reply(staff, denied), Decision.REJECT)
        self.assertEqual(self.review.reply(staff, self.reply), Decision.ACCEPT)
        self.review.replies_enabled = False
        self.assertEqual(self.review.reply(staff, self.reply), Decision.REJECT)
