
## Feature Engineering Service Foundation

### Implementation

Implemented the shared feature engineering service in:

`app/feature_engineering/feature_engineering_service.py`

The service provides:

1. UTC normalization for all `as_of` timestamps.
2. Rejection of timezone-naive datetime values.
3. Creation of half-open time windows `[as_of - N days, as_of)`.
4. Activity dataset coverage validation.
5. Shared feature calculation context for 7-day and 30-day windows.
6. Feature pipeline versioning using `feature_pipeline_v1.0`.

### Activity Data Coverage

The synthetic activity dataset covers:

- Start: 2026-09-01 00:00 WIB.
- End: before 2026-11-01 00:00 WIB.

UTC boundaries:

- Start: 2026-08-31 17:00:00 UTC.
- End: 2026-10-31 17:00:00 UTC (exclusive).

### Technical Decisions and Rationale

- UTC is used as the internal timezone to avoid inconsistent timestamp comparisons.
- Timezone-naive `as_of` values are rejected to prevent ambiguous time interpretation.
- Half-open intervals are used to avoid double-counting events at adjacent window boundaries.
- History coverage is checked before calculating features.
- Incomplete history is represented as `insufficient_history`, not zero.
- A shared service centralizes time handling so all features use consistent calculation rules.

### Testing

Test file:

`test_feature_engineering_service.py`

Test coverage:

- UTC normalization.
- Naive datetime rejection.
- Time window creation.
- Invalid window rejection.
- Complete history coverage.
- Insufficient history detection.
- Future data window detection.
- Feature context generation.

## Feature Engineering Service Foundation

### Implementation

Implemented the shared feature engineering service in:

`app/feature_engineering/feature_engineering_service.py`

The service provides:

1. UTC normalization for all `as_of` timestamps.
2. Rejection of timezone-naive datetime values.
3. Creation of half-open time windows `[as_of - N days, as_of)`.
4. Activity dataset coverage validation.
5. Shared feature calculation context for 7-day and 30-day windows.
6. Feature pipeline versioning using `feature_pipeline_v1.0`.

### Activity Data Coverage

The synthetic activity dataset covers:

- Start: 2026-09-01 00:00 WIB.
- End: before 2026-11-01 00:00 WIB.

UTC boundaries:

- Start: 2026-08-31 17:00:00 UTC.
- End: 2026-10-31 17:00:00 UTC (exclusive).

### Technical Decisions and Rationale

- UTC is used as the internal timezone to avoid inconsistent timestamp comparisons.
- Timezone-naive `as_of` values are rejected to prevent ambiguous time interpretation.
- Half-open intervals are used to avoid double-counting events at adjacent window boundaries.
- History coverage is checked before calculating features.
- Incomplete history is represented as `insufficient_history`, not zero.
- A shared service centralizes time handling so all features use consistent calculation rules.

### Testing

Test file:

`test_feature_engineering_service.py`

Test coverage:

- UTC normalization.
- Naive datetime rejection.
- Time window creation.
- Invalid window rejection.
- Complete history coverage.
- Insufficient history detection.
- Future data window detection.
- Feature context generation.


## Transaction Feature Engineering

### Implementation

Implemented transaction feature calculation in:

`app/feature_engineering/transaction_feature_service.py`

The service calculates four transaction features:

| Feature | Calculation |
|---|---|
| transaction_count_7d | Count of valid transactions within 7 days |
| transaction_count_30d | Count of valid transactions within 30 days |
| average_transaction_amount_30d | Average of positive transaction amounts within 30 days |
| max_transaction_amount_30d | Maximum positive transaction amount within 30 days |

### Data Source

Source table: `transactions`

The service uses SQLAlchemy queries to retrieve and aggregate transaction records from SQLite.

### Transaction Status Handling

All valid transaction statuses are included in transaction counts:

- Success
- Failed
- Pending

Transaction status is not used as a filter because failed and pending transactions are still valid behavioral activity.

### Customer History Validation

Feature calculation checks two conditions:

1. The requested window is fully covered by the available activity dataset.
2. The customer's registration date is on or before the beginning of the requested window.

If either condition is not satisfied, the affected feature is marked as `insufficient_history`.

### Missing Transaction Handling

- Complete history with no transactions: transaction count = 0.
- No transactions available for amount statistics: average and maximum = null, status = `no_transactions`.
- Incomplete history: affected feature values = null, status = `insufficient_history`.

### Technical Decisions and Rationale

- SQLAlchemy is used for database-level filtering and aggregation.
- Transaction counts include Success, Failed, and Pending statuses.
- Only positive transaction amounts are included in amount statistics.
- Customer registration date is used to validate customer-specific history coverage.
- Missing history is not interpreted as zero activity.
- Reviewed outcomes and legacy_blocked are excluded from feature calculation.

### Testing

Test file:

`test_transaction_feature_service.py`

Test coverage:

- Complete transaction history.
- Transaction counts across different statuses.
- Average and maximum transaction amount.
- Customer with complete history but no transactions.
- Customer with incomplete history.
- Unknown customer handling.
- Feature metadata validation.
