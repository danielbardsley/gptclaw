"""Single-attempt delivery and authenticated queue-based suppression."""

import hashlib
import json
from typing import Any

import boto3
from botocore.config import Config

from .config import Settings


def digest(value: str) -> str:
    """Fingerprint high-entropy tokens and recipient identifiers."""
    return hashlib.sha256(value.encode()).hexdigest()


def suppressed(body: str, sender: str) -> set[str]:
    """Accept only raw SES bounce and complaint events from the scoped queue."""
    data = json.loads(body)
    if data["mail"]["source"] != sender:
        raise ValueError("feedback source")
    kind = data.get("eventType") or data["notificationType"]
    section, field = {
        "Bounce": ("bounce", "bouncedRecipients"),
        "Complaint": ("complaint", "complainedRecipients"),
    }[kind]
    recipients = {
        item["emailAddress"].lower() for item in data[section][field]
    }
    if not recipients or not recipients.issubset(
        {address.lower() for address in data["mail"]["destination"]}
    ):
        raise ValueError("feedback recipients")
    return {digest(address) for address in recipients}


class Mail:
    """Only a task role with scoped SES and SQS permissions may deliver."""

    def __init__(self, settings: Settings) -> None:
        """Construct no network client for capture or disabled mail."""
        self.settings = settings
        if settings.mode in {"live", "restricted"}:
            policy = Config(
                connect_timeout=2,
                read_timeout=4,
                retries={"total_max_attempts": 1},
            )
            self.ses = boto3.client("sesv2", config=policy)
            self.sqs = boto3.client("sqs", config=policy)

    def poll(self) -> None:
        """Persist suppressions before acknowledgement; stop on backlog."""
        queue = self.settings.queue
        for _ in range(3):
            batch = self.sqs.receive_message(
                QueueUrl=queue, MaxNumberOfMessages=10, WaitTimeSeconds=1
            )
            if not batch.get("Messages"):
                return
            for event in batch["Messages"]:
                self.process(event)
        raise RuntimeError("feedback backlog")

    def process(self, event: dict[str, Any]) -> None:
        """Handle duplicate queue deliveries in a single transaction."""
        rows = suppressed(event["Body"], self.settings.sender)
        with self.settings.db.connect() as db:
            for row in rows:
                db.execute(
                    "INSERT INTO pilot.suppressions VALUES (%s) ON CONFLICT DO NOTHING",
                    (row,),
                )
        self.sqs.delete_message(
            QueueUrl=self.settings.queue, ReceiptHandle=event["ReceiptHandle"]
        )

    def deliver(self, account: str, key: str) -> str:
        """Address mail only to a verified identity. Never include user text."""
        if self.settings.mode not in {"restricted", "live"}:
            raise ValueError("mail disabled")
        to = self.settings.users[account].email
        reply = self.ses.send_email(
            FromEmailAddress=self.settings.sender,
            ConfigurationSetName=self.settings.config_set,
            Destination={"ToAddresses": [to]},
            Content={
                "Simple": {
                    "Subject": {"Data": "Your request was saved"},
                    "Body": {"Text": {"Data": self.body(key)}},
                }
            },
        )
        return str(reply["MessageId"])

    def body(self, key: str) -> str:
        """A receipt link identifies a record and grants no access."""
        return f"Sign in to reopen your request.\n{self.settings.origin}/requests/{key}"
