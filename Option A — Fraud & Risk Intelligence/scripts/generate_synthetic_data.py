"""
RiskLens Synthetic Dataset Generator
Generates five synthetic CSV datasets:
1. customer_profiles.csv
2. devices.csv
3. login_events.csv
4. transactions.csv
5. reviewed_outcomes.csv

All generated data is fictional and reproducible.
"""

from pathlib import Path
from datetime import datetime, timedelta, timezone
import random
import numpy as np
import pandas as pd
from faker import Faker

# 1. CONFIGURATION

SEED = 42

NUM_CUSTOMERS = 300
NUM_DEVICES = 50
NUM_LOGIN_EVENTS = 2000
NUM_TRANSACTIONS = 3000
NUM_REVIEWED_OUTCOMES = 45

# Synthetic behavior distribution:
# 40 suspicious-pattern customers
# 40 normal active customers
# 220 customers without activity during the simulation period
NUM_SUSPICIOUS_CUSTOMERS = 40
NUM_ACTIVE_NORMAL_CUSTOMERS = 40

# Device allocation:
# 30 personal devices, each assigned to one normal customer
# 10 shared devices, assigned to suspicious and normal customers
# 10 devices remain unused during the simulation period
NUM_PERSONAL_DEVICES = 30
NUM_SHARED_DEVICES = 10

WIB = timezone(timedelta(hours=7))

ACTIVITY_START = datetime(
    2026, 9, 1, 0, 0, 0,
    tzinfo=WIB
)

ACTIVITY_END = datetime(
    2026, 11, 1, 0, 0, 0,
    tzinfo=WIB
)

REVIEW_START = datetime(
    2026, 11, 2, 0, 0, 0,
    tzinfo=WIB
)

REVIEW_END = datetime(
    2026, 12, 1, 0, 0, 0,
    tzinfo=WIB
)

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "raw"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

random.seed(SEED)
np.random.seed(SEED)

fake = Faker("id_ID")
Faker.seed(SEED)

# 2. HELPER FUNCTIONS
def random_datetime(start, end):
    """Generate a random timezone-aware datetime."""

    total_seconds = int((end - start).total_seconds())

    random_seconds = random.randint(
        0,
        max(total_seconds - 1, 0)
    )

    return start + timedelta(seconds=random_seconds)

def format_timestamp(value):
    """
    Randomly format timestamps as:
    - UTC ISO format with Z suffix
    - Local WIB ISO format with +07:00 offset
    """

    if random.random() < 0.5:
        utc_value = value.astimezone(timezone.utc)

        return (
            utc_value
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
    return value.isoformat(timespec="seconds")

def generate_customer_id(number):
    return f"CUST{number:04d}"

def generate_device_id(number):
    return f"DEV{number:04d}"

def generate_ip_address():
    """
    Generate fictional IPv4 addresses from documentation ranges.

    These ranges are reserved for examples and documentation:
    - 192.0.2.0/24
    - 198.51.100.0/24
    - 203.0.113.0/24
    """

    network_prefix = random.choice([
        "192.0.2",
        "198.51.100",
        "203.0.113"
    ])

    last_octet = random.randint(1, 254)

    return f"{network_prefix}.{last_octet}"

def save_dataset(dataframe, filename):
    """Save a dataframe as CSV."""

    output_path = OUTPUT_DIR / filename

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8"
    )

    print(
        f"Generated {filename}: "
        f"{len(dataframe)} records"
    )

# 3. CUSTOMER PROFILES
def generate_customer_profiles():
    records = []

    for number in range(1, NUM_CUSTOMERS + 1):
        customer_id = generate_customer_id(number)

        registration_date = random_datetime(
            datetime(
                2025, 1, 1,
                tzinfo=WIB
            ),
            ACTIVITY_START
        )

        account_status = random.choices(
            ["Active", "Inactive", "Suspended"],
            weights=[85, 10, 5],
            k=1
        )[0]

        records.append({
            "customer_id": customer_id,
            "full_name": fake.name(),
            "email": fake.unique.email(),
            "phone_number": fake.phone_number(),
            "registration_date": format_timestamp(
                registration_date
            ),
            "account_status": account_status,
            "legacy_blocked": random.random() < 0.05,
        })
    return pd.DataFrame(records)

# 4. DEVICES
def generate_devices():
    """
    Generate 50 devices.

    DEV0001-DEV0010:
        Shared devices introduced during the activity period.

    DEV0011-DEV0040:
        Personal devices used by normal active customers.

    DEV0041-DEV0050:
        Devices not used during this simulation period.
    """

    records = []

    device_types = [
        "Smartphone",
        "Tablet",
        "Desktop",
        "Laptop"
    ]

    operating_systems = [
        "Android",
        "iOS",
        "Windows",
        "macOS"
    ]

    browsers = [
        "Chrome",
        "Safari",
        "Firefox",
        "Edge"
    ]

    device_first_seen = {}

    for number in range(1, NUM_DEVICES + 1):
        device_id = generate_device_id(number)

        if number <= NUM_SHARED_DEVICES:
            # Shared devices are introduced during the
            # activity period so new-device activity can
            # be represented in the feature dataset.
            first_seen_at = random_datetime(
                ACTIVITY_START + timedelta(days=1),
                ACTIVITY_START + timedelta(days=30)
            )
        else:
            # Other devices existed before the activity period.
            first_seen_at = random_datetime(
                datetime(
                    2026, 7, 1,
                    tzinfo=WIB
                ),
                ACTIVITY_START
            )

        device_first_seen[device_id] = first_seen_at

        records.append({
            "device_id": device_id,
            "device_type": random.choice(device_types),
            "operating_system": random.choice(
                operating_systems
            ),
            "browser": random.choice(browsers),
            "first_seen_at": format_timestamp(
                first_seen_at
            ),
        })
    return pd.DataFrame(records), device_first_seen

# 5. CUSTOMER BEHAVIOR PROFILES
def generate_behavior_profiles(customer_ids, device_ids):
    """
    Create synthetic customer behavior groups.

    These groups are internal generator controls only.
    They are not stored as ground-truth labels in the datasets.

    Distribution:
    - 40 suspicious-pattern customers
    - 40 normal active customers
    - 220 customers without generated activity

    Device distribution:
    - 30 personal devices, one normal customer per device
    - 10 shared devices, used by suspicious and normal customers
    """

    shuffled_customers = customer_ids.copy()
    random.shuffle(shuffled_customers)

    suspicious_customers = set(
        shuffled_customers[:NUM_SUSPICIOUS_CUSTOMERS]
    )

    normal_active_customers = set(
        shuffled_customers[
            NUM_SUSPICIOUS_CUSTOMERS:
            NUM_SUSPICIOUS_CUSTOMERS + NUM_ACTIVE_NORMAL_CUSTOMERS
        ]
    )

    inactive_customers = set(
        shuffled_customers[
            NUM_SUSPICIOUS_CUSTOMERS + NUM_ACTIVE_NORMAL_CUSTOMERS:
        ]
    )

    active_customers = (
        suspicious_customers | normal_active_customers
    )

    personal_device_ids = device_ids[
        NUM_SHARED_DEVICES:
        NUM_SHARED_DEVICES + NUM_PERSONAL_DEVICES
    ]

    shared_device_ids = device_ids[
        :NUM_SHARED_DEVICES
    ]

    customer_devices = {}

    # Assign one personal device to 30 normal customers.
    personal_customers = sorted(normal_active_customers)
    random.shuffle(personal_customers)

    for customer_id, device_id in zip(
        personal_customers[:NUM_PERSONAL_DEVICES],
        personal_device_ids
    ):
        customer_devices[customer_id] = [device_id]

    # Assign the remaining 10 normal customers to shared devices.
    shared_normal_customers = personal_customers[
        NUM_PERSONAL_DEVICES:
    ]

    for index, customer_id in enumerate(
        shared_normal_customers
    ):
        device_id = shared_device_ids[
            index % NUM_SHARED_DEVICES
        ]

        customer_devices[customer_id] = [device_id]

    # Distribute 40 suspicious customers across 10 shared devices.
    shuffled_suspicious = sorted(suspicious_customers)
    random.shuffle(shuffled_suspicious)

    for index, customer_id in enumerate(
        shuffled_suspicious
    ):
        device_id = shared_device_ids[
            index % NUM_SHARED_DEVICES
        ]

        customer_devices[customer_id] = [device_id]

    return {
        "suspicious_customers": suspicious_customers,
        "normal_active_customers": normal_active_customers,
        "inactive_customers": inactive_customers,
        "active_customers": active_customers,
        "customer_devices": customer_devices,
    }

# 6. LOGIN EVENTS
def generate_login_events(
    active_customers,
    suspicious_customers,
    customer_devices,
    device_first_seen
):
    records = []

    active_customer_list = list(active_customers)

    for number in range(1, NUM_LOGIN_EVENTS + 1):
        customer_id = random.choice(active_customer_list)

        if customer_id in suspicious_customers:
            event_status = random.choices(
                ["Success", "Failed"],
                weights=[55, 45],
                k=1
            )[0]
        else:
            event_status = random.choices(
                ["Success", "Failed"],
                weights=[90, 10],
                k=1
            )[0]

        device_id = random.choice(
            customer_devices[customer_id]
        )

        # An event must not occur before the device's first
        # recorded appearance.
        event_start = max(
            ACTIVITY_START,
            device_first_seen[device_id]
        )

        event_timestamp = random_datetime(
            event_start,
            ACTIVITY_END
        )

        records.append({
            "event_id": f"LOGIN{number:06d}",
            "customer_id": customer_id,
            "device_id": device_id,
            "event_timestamp": format_timestamp(
                event_timestamp
            ),
            "ip_address": generate_ip_address(),
            "location": random.choice([
                "Jakarta",
                "Bandung",
                "Surabaya",
                "Yogyakarta",
                "Semarang",
                "Medan",
                "Makassar",
                "Denpasar"
            ]),
            "login_status": event_status,
        })

    return pd.DataFrame(records)

# 7. TRANSACTIONS
def generate_transactions(
    active_customers,
    suspicious_customers,
    customer_devices,
    device_first_seen
):
    records = []

    active_customer_list = list(active_customers)

    for number in range(1, NUM_TRANSACTIONS + 1):
        customer_id = random.choice(active_customer_list)

        if customer_id in suspicious_customers:
            amount = round(
                np.random.lognormal(
                    mean=12.0,
                    sigma=0.8
                ),
                2
            )

            transaction_status = random.choices(
                ["Success", "Failed", "Pending"],
                weights=[70, 20, 10],
                k=1
            )[0]

        else:
            amount = round(
                np.random.lognormal(
                    mean=10.0,
                    sigma=0.6
                ),
                2
            )

            transaction_status = random.choices(
                ["Success", "Failed", "Pending"],
                weights=[90, 7, 3],
                k=1
            )[0]

        device_id = random.choice(
            customer_devices[customer_id]
        )

        transaction_start = max(
            ACTIVITY_START,
            device_first_seen[device_id]
        )

        transaction_timestamp = random_datetime(
            transaction_start,
            ACTIVITY_END
        )

        records.append({
            "transaction_id": f"TXN{number:06d}",
            "customer_id": customer_id,
            "device_id": device_id,
            "transaction_timestamp": format_timestamp(
                transaction_timestamp
            ),
            "amount": amount,
            "transaction_type": random.choice([
                "Transfer",
                "Payment",
                "TopUp",
                "Withdrawal"
            ]),
            "transaction_status": transaction_status,
            "merchant_id": f"MER{random.randint(1, 100):04d}",
        })

    return pd.DataFrame(records)

# 8. REVIEWED OUTCOMES
def generate_reviewed_outcomes(
    suspicious_customers,
    normal_active_customers
):
    """
    Generate 45 reviewed outcomes.

    Outcomes are probabilistically aligned with the synthetic
    behavior groups to make evaluation more meaningful.

    These outcomes are for evaluation only. They must not be
    used as input features or as direct risk-scoring rules.
    """

    suspicious_sample = random.sample(
        sorted(suspicious_customers),
        20
    )

    normal_sample = random.sample(
        sorted(normal_active_customers),
        NUM_REVIEWED_OUTCOMES - len(suspicious_sample)
    )

    reviewed_customers = (
        [(customer_id, "suspicious") for customer_id in suspicious_sample]
        +
        [(customer_id, "normal") for customer_id in normal_sample]
    )

    random.shuffle(reviewed_customers)

    records = []

    for number, (customer_id, behavior_group) in enumerate(
        reviewed_customers,
        start=1
    ):
        review_timestamp = random_datetime(
            REVIEW_START,
            REVIEW_END
        )

        if behavior_group == "suspicious":
            outcome = random.choices(
                [
                    "confirmed_fraud",
                    "confirmed_legitimate",
                    "inconclusive"
                ],
                weights=[75, 10, 15],
                k=1
            )[0]

        else:
            outcome = random.choices(
                [
                    "confirmed_fraud",
                    "confirmed_legitimate",
                    "inconclusive"
                ],
                weights=[8, 77, 15],
                k=1
            )[0]

        if outcome == "confirmed_fraud":
            analyst_note = (
                "Synthetic investigation note: "
                "Suspicious activity pattern confirmed."
            )
        elif outcome == "confirmed_legitimate":
            analyst_note = (
                "Synthetic investigation note: "
                "Activity appears consistent with legitimate use."
            )
        else:
            analyst_note = (
                "Synthetic investigation note: "
                "Additional investigation required."
            )

        records.append({
            "review_id": f"REV{number:04d}",
            "customer_id": customer_id,
            "review_timestamp": format_timestamp(
                review_timestamp
            ),
            "outcome": outcome,
            "analyst_note": analyst_note,
        })

    return pd.DataFrame(records)

# 9. INTENTIONAL DATA QUALITY ISSUES
def introduce_data_quality_issues(
    login_df,
    transaction_df
):
    """
    Add intentional imperfections to source datasets.

    These records are retained in raw CSV files and will be
    handled during the validation and cleaning phase.
    """

    login_df = login_df.copy()
    transaction_df = transaction_df.copy()

    # Login events
    # Missing source identifier
    login_df.loc[0, "event_id"] = None

    # Inconsistent customer identifier
    login_df.loc[1, "customer_id"] = (
        " " + login_df.loc[1, "customer_id"].lower()
    )

    # Unknown customer reference
    login_df.loc[2, "customer_id"] = "CUST9999"

    # Unknown device reference
    login_df.loc[3, "device_id"] = "DEV9999"

    # Invalid login status
    login_df.loc[4, "login_status"] = "Unknown"

    # Malformed timestamp
    login_df.loc[5, "event_timestamp"] = "invalid_timestamp"

    # Duplicate record
    login_df = pd.concat(
        [
            login_df,
            login_df.iloc[[10]]
        ],
        ignore_index=True
    )

    # Transactions
    # Missing source identifier
    transaction_df.loc[0, "transaction_id"] = None

    # Inconsistent customer identifier
    transaction_df.loc[1, "customer_id"] = (
        " " + transaction_df.loc[1, "customer_id"].lower()
    )

    # Unknown customer reference
    transaction_df.loc[2, "customer_id"] = "CUST9999"

    # Unknown device reference
    transaction_df.loc[3, "device_id"] = "DEV9999"

    # Invalid negative transaction amount
    transaction_df.loc[4, "amount"] = -50000

    # Invalid transaction status
    transaction_df.loc[5, "transaction_status"] = "Reversed"

    # Malformed timestamp
    transaction_df.loc[6, "transaction_timestamp"] = (
        "invalid_timestamp"
    )

    # Duplicate record
    transaction_df = pd.concat(
        [
            transaction_df,
            transaction_df.iloc[[10]]
        ],
        ignore_index=True
    )

    return login_df, transaction_df

# 10. GENERATE ALL DATASETS
def main():
    print("=" * 60)
    print("RiskLens Synthetic Dataset Generator")
    print("=" * 60)

    print("\nGenerating customer profiles...")
    customer_df = generate_customer_profiles()

    customer_ids = customer_df[
        "customer_id"
    ].tolist()

    print("Generating devices...")
    device_df, device_first_seen = generate_devices()

    device_ids = device_df[
        "device_id"
    ].tolist()

    print("Generating behavior profiles...")
    behavior_profiles = generate_behavior_profiles(
        customer_ids,
        device_ids
    )

    suspicious_customers = behavior_profiles[
        "suspicious_customers"
    ]

    normal_active_customers = behavior_profiles[
        "normal_active_customers"
    ]

    inactive_customers = behavior_profiles[
        "inactive_customers"
    ]

    active_customers = behavior_profiles[
        "active_customers"
    ]

    customer_devices = behavior_profiles[
        "customer_devices"
    ]

    print("Generating login events...")
    login_df = generate_login_events(
        active_customers,
        suspicious_customers,
        customer_devices,
        device_first_seen
    )

    print("Generating transactions...")
    transaction_df = generate_transactions(
        active_customers,
        suspicious_customers,
        customer_devices,
        device_first_seen
    )

    print("Generating reviewed outcomes...")
    reviewed_df = generate_reviewed_outcomes(
        suspicious_customers,
        normal_active_customers
    )

    print("Introducing intentional data quality issues...")
    login_df, transaction_df = (
        introduce_data_quality_issues(
            login_df,
            transaction_df
        )
    )

    # Save datasets
    print("\nSaving datasets...")

    save_dataset(
        customer_df,
        "customer_profiles.csv"
    )

    save_dataset(
        device_df,
        "devices.csv"
    )

    save_dataset(
        login_df,
        "login_events.csv"
    )

    save_dataset(
        transaction_df,
        "transactions.csv"
    )

    save_dataset(
        reviewed_df,
        "reviewed_outcomes.csv"
    )

    # Summary
    print("\nGeneration summary")
    print("-" * 60)

    print(f"Customers: {len(customer_df)}")
    print(f"Devices: {len(device_df)}")
    print(f"Login events: {len(login_df)}")
    print(f"Transactions: {len(transaction_df)}")
    print(f"Reviewed outcomes: {len(reviewed_df)}")

    print("\nSynthetic behavior groups")
    print("-" * 60)

    print(
        f"Suspicious-pattern customers: "
        f"{len(suspicious_customers)}"
    )

    print(
        f"Normal active customers: "
        f"{len(normal_active_customers)}"
    )

    print(
        f"Customers without generated activity: "
        f"{len(inactive_customers)}"
    )

    print("\nDevice allocation")
    print("-" * 60)

    print(
        f"Personal devices: "
        f"{NUM_PERSONAL_DEVICES}"
    )

    print(
        f"Shared devices: "
        f"{NUM_SHARED_DEVICES}"
    )

    print(
        f"Unused devices: "
        f"{NUM_DEVICES - NUM_PERSONAL_DEVICES - NUM_SHARED_DEVICES}"
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nDataset generation completed.")

if __name__ == "__main__":
    main()