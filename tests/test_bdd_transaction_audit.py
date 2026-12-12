import pytest
from pytest_bdd import scenarios, given, when, then, parsers
from src.audit_store import AuditStore
from src.processor import EventProcessor

scenarios("features/transaction_audit.feature")


@pytest.fixture
def ctx():
    return {}


@given("a clean transaction audit platform")
def clean_platform(ctx, db_file):
    store = AuditStore(db_path=db_file)
    ctx["store"] = store
    ctx["processor"] = EventProcessor(store=store, max_retries=3)


@given(parsers.parse('transaction event "{event_id}" has already been processed'))
def already_processed(ctx, event_id):
    res = ctx["processor"].process(
        {"event_id": event_id, "account_id": "acc-1", "amount": 100.0, "currency": "CAD"}
    )
    assert res.status == "PROCESSED"


@given(parsers.parse("the audit store will fail on the next {n:d} write attempts"))
def inject_failures(ctx, n):
    ctx["store"].inject_transient_failures(n)


@when(
    parsers.parse(
        'a valid transaction event "{event_id}" for account "{account_id}" with amount {amount:f} "{currency}" is received'
    )
)
def publish_valid(ctx, event_id, account_id, amount, currency):
    ctx["result"] = ctx["processor"].process(
        {"event_id": event_id, "account_id": account_id, "amount": amount, "currency": currency}
    )


@when(parsers.parse('the same transaction event "{event_id}" is published again'))
def publish_duplicate(ctx, event_id):
    ctx["result"] = ctx["processor"].process(
        {"event_id": event_id, "account_id": "acc-1", "amount": 100.0, "currency": "CAD"}
    )


@when(parsers.parse('an invalid transaction event "{event_id}" with amount {amount:f} is received'))
def publish_invalid(ctx, event_id, amount):
    ctx["result"] = ctx["processor"].process(
        {"event_id": event_id, "account_id": "acc-1", "amount": amount, "currency": "CAD"}
    )


@then(parsers.parse('the processing status should be "{expected}"'))
def assert_status(ctx, expected):
    assert ctx["result"].status == expected


@then(parsers.parse('the audit table should contain exactly {count:d} record for "{event_id}"'))
def assert_audit_count(ctx, count, event_id):
    assert ctx["store"].count_audit_records(event_id) == count
