"""Isolate tests using the actual disposable PostgreSQL fixture."""

from collections.abc import Iterator

import pytest
from sqlalchemy import text

from fastapi_app.services.database import Database


@pytest.fixture
def clean_example_data() -> Iterator[None]:
    """Delete only fixture rows between tests; preserve schema and lock row."""
    database = Database()
    try:
        with database.engine.begin() as connection:
            connection.execute(text("DELETE FROM notes"))
        yield
    finally:
        try:
            with database.engine.begin() as connection:
                connection.execute(text("DELETE FROM notes"))
        finally:
            database.close()
