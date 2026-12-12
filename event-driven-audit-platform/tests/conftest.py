import pytest
from src.audit_store import AuditStore
from src.processor import EventProcessor


@pytest.fixture
def db_file(tmp_path):
    return str(tmp_path / "audit_test.db")


@pytest.fixture
def store(db_file):
    return AuditStore(db_path=db_file)


@pytest.fixture
def processor(store):
    return EventProcessor(store=store, max_retries=3)
