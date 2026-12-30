# RiskLens — Rule-Based Risk Scoring Design

## 1. Overview

Rule-Based Risk Scoring evaluates customer behavioral activities using five predefined risk rules.

The scoring system produces:
- Risk score (0–100)
- Risk category
- Activated rule reason codes
- Supporting evidence
- Scoring method version
- Evaluation timestamp (`as_of`)

The risk score represents a relative risk assessment, not a probability of fraud.

Method version: `rules_v1.0`

## 2. Input Data

### Customer Features

Source: `customer_features`

Required features:
- `transaction_count_7d`
- `transaction_count_30d`
- `average_transaction_amount_30d`
- `max_transaction_amount_30d`
- `failed_login_count_7d`
- `distinct_devices_30d`
- `new_device_count_7d`
- `distinct_ip_count_30d`

The feature snapshot must match the requested customer, `as_of`, and feature pipeline version.

### Operational Activity Data

Additional queries are required for:
- Transaction baseline over the previous non-overlapping 30-day window.
- Failed login events over the previous 24 hours.
- Shared device usage across distinct customers over the previous 30 days.

Sources:
- `transactions`
- `login_events`

`reviewed_outcomes` and `legacy_blocked` must not be used as scoring inputs.

## 3. Risk Rules

| Rule Code | Activation Condition | Weight |
|---|---|---:|
| TRANSACTION_SPIKE | 7-day transaction count >= 5 and >= 2 times expected transaction count | 25 |
| REPEATED_FAILED_LOGINS | At least 3 failed login events in 24 hours | 25 |
| NEW_DEVICE_ACTIVITY | At least 1 new device in 7 days | 15 |
| UNUSUAL_TRANSACTION_AMOUNT | At least 3 valid transactions in 30 days and maximum amount > 3 times average amount | 20 |
| SUSPICIOUS_SHARED_DEVICE_PATTERN | Device used by at least 3 other distinct customers in 30 days, and the customer has at least one of the first four behavioral indicators | 15 |

### 3.1 Transaction Spike

Recent window:

`[as_of - 7 days, as_of)`

Baseline window:

`[as_of - 37 days, as_of - 7 days)`

Expected transaction count:

`(baseline transaction count / 30) * 7`

The rule is triggered when:
- Recent transaction count >= 5
- Recent transaction count >= 2 * expected transaction count

### 3.2 Repeated Failed Logins

Window:

`[as_of - 24 hours, as_of)`

The rule is triggered when failed login count >= 3.

Only events with `login_status = Failed` are counted.

### 3.3 New Device Activity

The rule is triggered when:

`new_device_count_7d >= 1`

The feature must have sufficient history to establish device novelty.

### 3.4 Unusual Transaction Amount

The rule is triggered when:
- `transaction_count_30d >= 3`
- `max_transaction_amount_30d > 3 * average_transaction_amount_30d`

Only valid positive transaction amounts are used for amount statistics.

### 3.5 Suspicious Shared Device Pattern

A device qualifies when it is used by at least three other distinct customers during the 30-day observation window.

The rule additionally requires at least one of the first four behavioral rules to be triggered for the customer being evaluated.

Device usage is derived from login and transaction activity.

## 4. Rule Evaluation Status

Each rule must return one of three statuses:

- `triggered`: the activation condition is satisfied.
- `not_triggered`: sufficient evidence exists, but the activation condition is not satisfied.
- `insufficient_evidence`: available data is insufficient for a reliable evaluation.

Rules with `insufficient_evidence` contribute zero points.

Missing values must not be silently converted to zero.

## 5. Risk Score Calculation

Risk score:

`min(100, sum of weights for triggered rules)`

Weights:
- Transaction spike: 25
- Repeated failed logins: 25
- New device activity: 15
- Unusual transaction amount: 20
- Suspicious shared device pattern: 15

Weights are fixed and are not renormalized when evidence is insufficient.

## 6. Risk Categories

| Category | Score Range |
|---|---:|
| Low | 0–29 |
| Medium | 30–59 |
| High | 60–79 |
| Critical | 80–100 |

## 7. Evidence and Explainability

Each rule evaluation must retain:
- Rule code
- Evaluation status
- Actual observed value
- Threshold or comparison condition
- Observation window
- `as_of`
- Rule weight

The final assessment must contain:
- Customer ID
- Risk score
- Risk category
- Reason codes
- Evidence
- Method version
- `as_of`

## 8. Technical Principles

1. All evaluations use an explicit `as_of` timestamp.
2. All timestamps are normalized to UTC.
3. Observation windows use half-open intervals `[start, end)`.
4. Evaluation is deterministic for the same inputs and method version.
5. Risk scores are not fraud probabilities.
6. Insufficient evidence does not award points or trigger weight normalization.
7. Reviewed outcomes are reserved for evaluation and are excluded from scoring inputs.
8. `legacy_blocked` is not treated as fraud ground truth.
9. Every activated rule must provide explainable evidence.

## 9. Method Version

Current method version:

`rules_v1.0`

Any future changes to rule definitions, thresholds, or weights should be tracked through a new method version.

## 10. Baseline Execution Evidence

The baseline Rule-Based batch evaluation processed 300 customers and evaluated five rules per customer, producing 1,500 rule evaluations.

Observed rule evaluation statuses:

| Status | Evaluations |
|---|---:|
| `insufficient_evidence` | 785 |
| `not_triggered` | 653 |
| `triggered` | 62 |
| **Total** | **1,500** |

Observed customer risk categories:

| Category | Customers |
|---|---:|
| Low | 273 |
| Medium | 27 |
| High | 0 |
| Critical | 0 |
| **Total** | **300** |

A score of zero was produced for 265 customers; 35 customers received a non-zero score. These are baseline observations for the supplied synthetic dataset, not performance guarantees.

The Phase 6 unit and integration tests verified rule conditions, rule status, evidence, deterministic aggregation, score range, reason codes, and method version. The Phase 8 Rule-Based batch integration also exercised the real database snapshot.
