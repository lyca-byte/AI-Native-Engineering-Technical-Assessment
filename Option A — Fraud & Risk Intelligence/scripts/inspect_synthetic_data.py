
"""
RiskLens Synthetic Dataset Inspection

Inspects generated datasets without modifying source CSV files.
"""

from pathlib import Path
import json

import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data" / "raw"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

ACTIVITY_START = pd.Timestamp(
    "2026-09-01T00:00:00+07:00"
)

ACTIVITY_END = pd.Timestamp(
    "2026-11-01T00:00:00+07:00"
)

REVIEW_START = pd.Timestamp(
    "2026-11-02T00:00:00+07:00"
)

REVIEW_END = pd.Timestamp(
    "2026-12-01T00:00:00+07:00"
)


# ============================================================
# 2. LOAD DATASETS
# ============================================================

def load_datasets():
    datasets = {}

    filenames = {
        "customers": "customer_profiles.csv",
        "devices": "devices.csv",
        "logins": "login_events.csv",
        "transactions": "transactions.csv",
        "reviews": "reviewed_outcomes.csv",
    }

    for name, filename in filenames.items():
        path = DATA_DIR / filename

        if not path.exists():
            raise FileNotFoundError(
                f"Dataset not found: {path}"
            )

        datasets[name] = pd.read_csv(
            path,
            dtype=str
        )

    return datasets


# ============================================================
# 3. TIMESTAMP PARSING
# ============================================================

def parse_timestamps(series):
    """
    Parse mixed UTC and WIB timestamp representations.

    Invalid values become NaT.
    All valid timestamps are normalized to UTC.
    """

    return pd.to_datetime(
        series,
        format="mixed",
        utc=True,
        errors="coerce"
    )


def count_timestamp_issues(series):
    parsed = parse_timestamps(series)

    return {
        "total": len(series),
        "valid": int(parsed.notna().sum()),
        "invalid": int(parsed.isna().sum()),
    }


def count_out_of_period(series, start, end):
    parsed = parse_timestamps(series)

    start_utc = start.tz_convert("UTC")
    end_utc = end.tz_convert("UTC")

    valid = parsed.notna()

    return int(
        (
            valid
            & (
                (parsed < start_utc)
                | (parsed >= end_utc)
            )
        ).sum()
    )


# ============================================================
# 4. BASIC DATASET SUMMARY
# ============================================================

def inspect_dataset_structure(datasets):
    print("\n" + "=" * 65)
    print("DATASET STRUCTURE")
    print("=" * 65)

    results = {}

    for name, df in datasets.items():
        results[name] = {
            "record_count": len(df),
            "column_count": len(df.columns),
            "columns": list(df.columns),
        }

        print(f"\n{name.upper()}")
        print(f"Records : {len(df)}")
        print(f"Columns : {len(df.columns)}")
        print(f"Fields  : {', '.join(df.columns)}")

    return results


# ============================================================
# 5. STATUS DISTRIBUTION
# ============================================================

def inspect_status_distribution(datasets):
    print("\n" + "=" * 65)
    print("STATUS DISTRIBUTION")
    print("=" * 65)

    results = {}

    for name, column in [
        ("logins", "login_status"),
        ("transactions", "transaction_status"),
        ("customers", "account_status"),
        ("reviews", "outcome"),
    ]:
        distribution = (
            datasets[name][column]
            .fillna("<MISSING>")
            .value_counts()
            .to_dict()
        )

        results[name] = distribution

        print(f"\n{name.upper()}")

        for status, count in distribution.items():
            print(f"{status}: {count}")

    return results


# ============================================================
# 6. TRANSACTION AMOUNT DISTRIBUTION
# ============================================================

def inspect_transaction_amounts(transactions):
    print("\n" + "=" * 65)
    print("TRANSACTION AMOUNT DISTRIBUTION")
    print("=" * 65)

    amounts = pd.to_numeric(
        transactions["amount"],
        errors="coerce"
    )

    valid_amounts = amounts.dropna()

    results = {
        "total_records": len(amounts),
        "valid_amounts": int(amounts.notna().sum()),
        "invalid_amounts": int(amounts.isna().sum()),
        "negative_amounts": int((amounts < 0).sum()),
        "zero_amounts": int((amounts == 0).sum()),
    }

    if not valid_amounts.empty:
        results.update({
            "minimum": float(valid_amounts.min()),
            "maximum": float(valid_amounts.max()),
            "mean": float(valid_amounts.mean()),
            "median": float(valid_amounts.median()),
            "standard_deviation": float(
                valid_amounts.std()
            ),
            "percentile_95": float(
                valid_amounts.quantile(0.95)
            ),
            "percentile_99": float(
                valid_amounts.quantile(0.99)
            ),
        })

    for key, value in results.items():
        print(f"{key}: {value}")

    return results


# ============================================================
# 7. CUSTOMER ACTIVITY
# ============================================================

def inspect_customer_activity(datasets):
    print("\n" + "=" * 65)
    print("CUSTOMER ACTIVITY")
    print("=" * 65)

    customers = datasets["customers"]
    logins = datasets["logins"]
    transactions = datasets["transactions"]

    login_counts = (
        logins.groupby("customer_id")
        .size()
        .rename("login_count")
    )

    transaction_counts = (
        transactions.groupby("customer_id")
        .size()
        .rename("transaction_count")
    )

    activity = (
        customers[["customer_id"]]
        .set_index("customer_id")
        .join(login_counts)
        .join(transaction_counts)
        .fillna(0)
    )

    activity["total_activity"] = (
        activity["login_count"]
        + activity["transaction_count"]
    )

    results = {
        "customer_count": len(activity),
        "customers_with_login": int(
            (activity["login_count"] > 0).sum()
        ),
        "customers_with_transactions": int(
            (activity["transaction_count"] > 0).sum()
        ),
        "customers_without_activity": int(
            (activity["total_activity"] == 0).sum()
        ),
        "average_logins": float(
            activity["login_count"].mean()
        ),
        "average_transactions": float(
            activity["transaction_count"].mean()
        ),
        "maximum_logins": int(
            activity["login_count"].max()
        ),
        "maximum_transactions": int(
            activity["transaction_count"].max()
        ),
    }

    for key, value in results.items():
        print(f"{key}: {value}")

    print("\nTop 10 customers by total activity:")

    print(
        activity.sort_values(
            "total_activity",
            ascending=False
        ).head(10).to_string()
    )

    activity.reset_index().to_csv(
        REPORT_DIR / "customer_activity_summary.csv",
        index=False
    )

    return results


# ============================================================
# 8. SHARED DEVICE ANALYSIS
# ============================================================

def inspect_shared_devices(datasets):
    print("\n" + "=" * 65)
    print("SHARED DEVICE ANALYSIS")
    print("=" * 65)

    logins = datasets["logins"]
    transactions = datasets["transactions"]

    login_usage = logins[
        ["customer_id", "device_id"]
    ]

    transaction_usage = transactions[
        ["customer_id", "device_id"]
    ]

    usage = pd.concat(
        [login_usage, transaction_usage],
        ignore_index=True
    )

    usage = usage.dropna(
        subset=["customer_id", "device_id"]
    )

    # Unique customer count per device.
    shared = (
        usage.groupby("device_id")["customer_id"]
        .nunique()
        .sort_values(ascending=False)
    )

    results = {
        "devices_used": int(len(shared)),
        "shared_devices": int((shared > 1).sum()),
        "devices_used_by_3_or_more_customers": int(
            (shared >= 3).sum()
        ),
        "maximum_customers_per_device": (
            int(shared.max()) if not shared.empty else 0
        ),
    }

    for key, value in results.items():
        print(f"{key}: {value}")

    print("\nTop 10 devices by distinct customer count:")

    print(shared.head(10).to_string())

    shared.rename(
        "distinct_customer_count"
    ).to_csv(
        REPORT_DIR / "shared_device_summary.csv"
    )

    return results


# ============================================================
# 9. DATA QUALITY ISSUES
# ============================================================

def inspect_data_quality(datasets):
    print("\n" + "=" * 65)
    print("DATA QUALITY INSPECTION")
    print("=" * 65)

    results = {}

    source_id_columns = {
        "customers": "customer_id",
        "devices": "device_id",
        "logins": "event_id",
        "transactions": "transaction_id",
        "reviews": "review_id",
    }

    for name, id_column in source_id_columns.items():
        df = datasets[name]

        results[name] = {
            "missing_identifiers": int(
                df[id_column].isna().sum()
            ),
            "duplicate_identifiers": int(
                df[id_column].dropna().duplicated().sum()
            ),
            "duplicate_rows": int(
                df.duplicated().sum()
            ),
        }

        print(f"\n{name.upper()}")

        for key, value in results[name].items():
            print(f"{key}: {value}")

    # Reference integrity
    valid_customers = set(
        datasets["customers"]["customer_id"].dropna()
    )

    valid_devices = set(
        datasets["devices"]["device_id"].dropna()
    )

    for name in ["logins", "transactions"]:
        df = datasets[name]

        unknown_customers = (
            df["customer_id"].notna()
            & ~df["customer_id"].isin(valid_customers)
        )

        unknown_devices = (
            df["device_id"].notna()
            & ~df["device_id"].isin(valid_devices)
        )

        results[name]["unknown_customer_references"] = (
            int(unknown_customers.sum())
        )

        results[name]["unknown_device_references"] = (
            int(unknown_devices.sum())
        )

        print(f"\n{name.upper()} REFERENCES")

        print(
            "Unknown customer references:",
            int(unknown_customers.sum())
        )

        print(
            "Unknown device references:",
            int(unknown_devices.sum())
        )

    return results


# ============================================================
# 10. TIMESTAMP INSPECTION
# ============================================================

def inspect_all_timestamps(datasets):
    print("\n" + "=" * 65)
    print("TIMESTAMP INSPECTION")
    print("=" * 65)

    timestamp_columns = {
        "customers": "registration_date",
        "devices": "first_seen_at",
        "logins": "event_timestamp",
        "transactions": "transaction_timestamp",
        "reviews": "review_timestamp",
    }

    results = {}

    for name, column in timestamp_columns.items():
        series = datasets[name][column]

        results[name] = count_timestamp_issues(series)

        print(f"\n{name.upper()}: {column}")

        for key, value in results[name].items():
            print(f"{key}: {value}")

    # Activity-period validation
    for name, column in [
        ("logins", "event_timestamp"),
        ("transactions", "transaction_timestamp"),
    ]:
        count = count_out_of_period(
            datasets[name][column],
            ACTIVITY_START,
            ACTIVITY_END
        )

        results[name]["out_of_activity_period"] = count

        print(
            f"{name} outside activity period: {count}"
        )

    review_count = count_out_of_period(
        datasets["reviews"]["review_timestamp"],
        REVIEW_START,
        REVIEW_END
    )

    results["reviews"]["outside_review_period"] = (
        review_count
    )

    print(
        "Reviews outside review period:",
        review_count
    )

    return results


# ============================================================
# 11. MAIN
# ============================================================

def main():
    print("=" * 65)
    print("RISKLENS DATASET QUALITY INSPECTION")
    print("=" * 65)

    datasets = load_datasets()

    report = {
        "dataset_structure": inspect_dataset_structure(
            datasets
        ),
        "status_distribution": inspect_status_distribution(
            datasets
        ),
        "transaction_amounts": inspect_transaction_amounts(
            datasets["transactions"]
        ),
        "customer_activity": inspect_customer_activity(
            datasets
        ),
        "shared_devices": inspect_shared_devices(
            datasets
        ),
        "data_quality": inspect_data_quality(
            datasets
        ),
        "timestamps": inspect_all_timestamps(
            datasets
        ),
    }

    report_path = REPORT_DIR / "dataset_quality_report.json"

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 65)
    print("INSPECTION COMPLETED")
    print("=" * 65)

    print(f"JSON report: {report_path}")

    print(
        "Customer activity report: "
        f"{REPORT_DIR / 'customer_activity_summary.csv'}"
    )

    print(
        "Shared device report: "
        f"{REPORT_DIR / 'shared_device_summary.csv'}"
    )


if __name__ == "__main__":
    main()
