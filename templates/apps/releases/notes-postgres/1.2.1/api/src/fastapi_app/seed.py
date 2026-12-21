"""Application-owned synthetic seed for the disposable example."""

from fastapi_app.domain.notes import NoteInput
from fastapi_app.services.notes import NotesService


def seed() -> None:
    """Seed only an empty application fixture."""
    service = NotesService()
    if service.list(1, 0).total:
        raise ValueError("Synthetic seed requires an empty database.")
    service.create(
        NoteInput(title="Synthetic example", body="Development fixture only.")
    )
