# RiskLens Data Dictionary

Dokumen ini menjelaskan kolom pada lima file CSV sumber, kategori yang diterima validasi, serta jumlah record pada baseline dataset yang disertakan dalam project archive.

## 1. `customer_profiles.csv`

| Column | Data Type | Description |
|---|---|---|
| `customer_id` | string | Unique customer identifier |
| `full_name` | string | Synthetic customer name |
| `email` | string | Synthetic email address |
| `phone_number` | string | Synthetic phone number |
| `registration_date` | timestamp | Customer registration timestamp |
| `account_status` | string | `Active`, `Inactive`, or `Suspended` |
| `legacy_blocked` | boolean-like | Historical legacy blocking flag; not fraud ground truth |

Baseline raw records: **300**.

## 2. `devices.csv`

| Column | Data Type | Description |
|---|---|---|
| `device_id` | string | Unique device identifier |
| `device_type` | string | `Smartphone`, `Tablet`, `Desktop`, or `Laptop` |
| `operating_system` | string | `Android`, `iOS`, `Windows`, or `macOS` |
| `browser` | string | `Chrome`, `Safari`, `Firefox`, or `Edge` |
| `first_seen_at` | timestamp | First recorded device timestamp |

Baseline raw records: **50**.

## 3. `login_events.csv`

| Column | Data Type | Description |
|---|---|---|
| `event_id` | string | Unique login event identifier |
| `customer_id` | string | Customer identifier |
| `device_id` | string | Device identifier |
| `event_timestamp` | timestamp | Login event timestamp |
| `ip_address` | string | Synthetic IPv4 address |
| `location` | string | Approximate synthetic location |
| `login_status` | string | `Success` or `Failed` |

Baseline raw records: **2,001**; cleaned records: **1,995**.

Observed raw status distribution: `Success` 1,447, `Failed` 553, `Unknown` 1. `Unknown` is an intentionally invalid category and is quarantined; it is not an accepted status.

## 4. `transactions.csv`

| Column | Data Type | Description |
|---|---|---|
| `transaction_id` | string | Unique transaction identifier |
| `customer_id` | string | Customer identifier |
| `device_id` | string | Device identifier |
| `transaction_timestamp` | timestamp | Transaction timestamp |
| `amount` | numeric | Transaction amount |
| `transaction_type` | string | `Transfer`, `Payment`, `TopUp`, or `Withdrawal` |
| `transaction_status` | string | `Success`, `Failed`, or `Pending` |
| `merchant_id` | string | Synthetic merchant identifier |

Baseline raw records: **3,001**; cleaned records: **2,994**.

Observed raw status distribution: `Success` 2,371, `Failed` 420, `Pending` 209, `Reversed` 1. `Reversed` is an intentionally invalid category in this dataset version and is quarantined.

The raw dataset contains one negative amount (`-50,000`), which fails the `amount > 0` validation rule and is quarantined. Transaction feature amount statistics use positive amounts only.

## 5. `reviewed_outcomes.csv`

| Column | Data Type | Description |
|---|---|---|
| `review_id` | string | Unique review identifier |
| `customer_id` | string | Customer identifier |
| `review_timestamp` | timestamp | Review timestamp |
| `outcome` | string | `confirmed_fraud`, `confirmed_legitimate`, or `inconclusive` |
| `analyst_note` | string | Synthetic investigation note |

Baseline raw and cleaned records: **45**.

Outcome distribution:

| Outcome | Records |
|---|---:|
| `confirmed_fraud` | 20 |
| `confirmed_legitimate` | 21 |
| `inconclusive` | 4 |

These labels are evaluation-only. They are not feature inputs, Isolation Forest training labels, or Rule-Based scoring evidence.

## 6. Dataset Baseline Summary

| Dataset | Raw records | Cleaned records |
|---|---:|---:|
| `customer_profiles.csv` | 300 | 300 |
| `devices.csv` | 50 | 50 |
| `login_events.csv` | 2,001 | 1,995 |
| `transactions.csv` | 3,001 | 2,994 |
| `reviewed_outcomes.csv` | 45 | 45 |
| **Total** | **5,397** | **5,384** |

Across the raw datasets, the baseline includes **11 rejected records** and **2 exact duplicate records skipped**. Rejected login and transaction records are retained in quarantine with rejection reasons and raw-record content. The two exact duplicates are counted as skipped rather than accepted or quarantined.

## 7. Dataset Generation and Interpretation Rules

- All generated records are synthetic.
- Generator random seed: `42`.
- Customer activity period: September–October 2026.
- Reviewed outcomes are dated after the activity period, during November 2026.
- Timestamp source formats include UTC values with a `Z` suffix and WIB values with a `+07:00` offset.
- Identifier normalization trims whitespace and converts identifiers to uppercase; the original raw files remain unchanged.
- Shared devices occur in both normal and suspicious activity scenarios.
- `legacy_blocked` is not fraud ground truth.
- No reviewed outcome does not mean a customer is legitimate.
- `Unknown` login status, `Reversed` transaction status, invalid timestamps, unknown references, missing identifiers, and non-positive transaction amounts are data-quality test cases, not valid business categories.

## 8. Operational Investigation Records

The dashboard stores analyst-created records in the SQLite table `investigation_reviews`. This is not another CSV dataset and must not be confused with `reviewed_outcomes.csv`.

`investigation_reviews` stores `review_id`, `customer_id`, `outcome`, optional `analyst_note`, and `review_timestamp`. Its purpose is to preserve operational investigation activity. It does not modify the evaluation-only labels in `reviewed_outcomes`.
