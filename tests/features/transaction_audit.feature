Feature: Event-Driven Transaction Audit Validation

  Scenario: Valid transaction event is processed and written to audit log
    Given a clean transaction audit platform
    When a valid transaction event "evt-1001" for account "acc-42" with amount 125.50 "CAD" is received
    Then the processing status should be "PROCESSED"
    And the audit table should contain exactly 1 record for "evt-1001"

  Scenario: Duplicate transaction event is skipped to preserve audit integrity
    Given a clean transaction audit platform
    And transaction event "evt-2001" has already been processed
    When the same transaction event "evt-2001" is published again
    Then the processing status should be "DUPLICATE_SKIPPED"
    And the audit table should contain exactly 1 record for "evt-2001"

  Scenario: Transient downstream failure succeeds within retry limit
    Given a clean transaction audit platform
    And the audit store will fail on the next 2 write attempts
    When a valid transaction event "evt-3001" for account "acc-99" with amount 50.00 "USD" is received
    Then the processing status should be "PROCESSED"
    And the audit table should contain exactly 1 record for "evt-3001"

  Scenario: Invalid negative amount fails fast without retries
    Given a clean transaction audit platform
    When an invalid transaction event "evt-4001" with amount -20.00 is received
    Then the processing status should be "FAILED_VALIDATION"
    And the audit table should contain exactly 0 record for "evt-4001"
