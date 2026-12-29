# RiskLens Data Dictionary
## 1. customer_profiles.csv
| Column | Data Type | Description |
|---|---|---|
| customer_id | string | Unique customer identifier |
| full_name | string | Synthetic customer name |
| email | string | Synthetic email address |
| phone_number | string | Synthetic phone number |
| registration_date | datetime | Customer registration timestamp |
| account_status | string | Active, Inactive, or Suspended |
| legacy_blocked | boolean | Historical legacy blocking flag |

## 2. devices.csv
| Column | Data Type | Description |
|---|---|---|
| device_id | string | Unique device identifier |
| device_type | string | Type of device |
| operating_system | string | Device operating system |
| browser | string | Browser information |
| first_seen_at | datetime | First recorded device timestamp |

## 3. login_events.csv
| Column | Data Type | Description |
|---|---|---|
| event_id | string | Unique login event identifier |
| customer_id | string | Customer identifier |
| device_id | string | Device identifier |
| event_timestamp | datetime | Login event timestamp |
| ip_address | string | Synthetic IP address |
| location | string | Approximate synthetic location |
| login_status | string | Success or Failed |

## 4. transactions.csv
| Column | Data Type | Description |
|---|---|---|
| transaction_id | string | Unique transaction identifier |
| customer_id | string | Customer identifier |
| device_id | string | Device identifier |
| transaction_timestamp | datetime | Transaction timestamp |
| amount | numeric | Transaction amount |
| transaction_type | string | Type of transaction |
| transaction_status | string | Success, Failed, or Pending |
| merchant_id | string | Synthetic merchant identifier |

## 5. reviewed_outcomes.csv
| Column | Data Type | Description |
|---|---|---|
| review_id | string | Unique review identifier |
| customer_id | string | Customer identifier |
| review_timestamp | datetime | Investigation review timestamp |
| outcome | string | confirmed_fraud, confirmed_legitimate, or inconclusive |
| analyst_note | string | Synthetic investigation note |

## Dataset Generation Rules
- All generated records must be synthetic.
- Customer and device identifiers must use consistent formats.
- The four main activity datasets must cover September–October 2026.
- Review timestamps must be after the activity period.
- Login status must use Success or Failed.
- Transaction status must use Success, Failed, or Pending.
- Reviewed outcomes must use the three defined outcome categories.
- Random generation must use a fixed seed for reproducibility.
- Some records must intentionally contain data quality issues.
- Timestamp fields must include at least two formats:
  - UTC format with Z suffix.
  - Local WIB format with timezone offset or local timestamp representation.
- Shared devices must exist in both normal and suspicious usage scenarios.
- `legacy_blocked` must not be treated as ground truth for fraud.
- Reviewed outcomes must not be used as model input features.
