from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Fresh app with fresh static data for every test."""
    with TestClient(create_app()) as test_client:
        yield test_client
