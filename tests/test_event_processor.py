from concurrent.futures import ThreadPoolExecutor
from src.audit_store import AuditStore
from src.processor import EventProcessor


def test_idempotency_persists_across_processor_restart(db_file):
    """Proves deduplication relies on SQL UNIQUE(event_id), not in-memory state."""
    event = {"event_id": "evt-restart-1", "account_id": "acc-7", "amount": 42.0, "currency": "CAD"}

    store1 = AuditStore(db_path=db_file)
    p1 = EventProcessor(store=store1)
    assert p1.process(event).status == "PROCESSED"

    # Simulate fresh container/process restart with brand-new instances against same DB
    store2 = AuditStore(db_path=db_file)
    p2 = EventProcessor(store=store2)
    res2 = p2.process(event)

    assert res2.status == "DUPLICATE_SKIPPED"
    assert store2.count_audit_records("evt-restart-1") == 1


def test_concurrent_duplicate_events_insert_only_once(db_file):
    """Simulates concurrent duplicate deliveries hitting UNIQUE(event_id) simultaneously."""
    store = AuditStore(db_path=db_file)
    processor = EventProcessor(store=store)
    event = {"event_id": "evt-concurrent-1", "account_id": "acc-9", "amount": 75.0, "currency": "USD"}

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda _: processor.process(event), range(5)))

    statuses = [r.status for r in results]
    assert statuses.count("PROCESSED") == 1
    assert statuses.count("DUPLICATE_SKIPPED") == 4
    assert store.count_audit_records("evt-concurrent-1") == 1


def test_exhausting_max_retries_records_failure(store, processor):
    """When transient failures exceed max_retries, stop looping and record failure."""
    store.inject_transient_failures(5)
    event = {"event_id": "evt-fail-retry", "account_id": "acc-3", "amount": 10.0, "currency": "EUR"}

    res = processor.process(event)
    assert res.status == "FAILED_MAX_RETRIES"
    assert res.attempts == 3
    assert store.count_audit_records("evt-fail-retry") == 0
    assert len(store.get_failed_events()) == 1


def test_validation_error_fails_fast_with_zero_retries(store, processor):
    """Malformed/invalid business events must not be retried."""
    bad_event = {"event_id": "evt-bad-1", "account_id": "", "amount": 25.0, "currency": "CAD"}

    res = processor.process(bad_event)
    assert res.status == "FAILED_VALIDATION"
    assert res.attempts == 0
    assert store.count_audit_records("evt-bad-1") == 0
