# Event-Driven Transaction & Audit Platform (Pytest + Gherkin BDD + Docker + CI)

Automated test suite validating asynchronous transaction event processing, SQL `UNIQUE(event_id)` idempotency, bounded retry handling for transient failures, and fail-fast validation.

## Quick Start
```bash
pip install -r requirements.txt
pytest -v
```

## Run in Docker Compose
```bash
docker compose up --build --abort-on-container-exit
docker compose down -v
```
