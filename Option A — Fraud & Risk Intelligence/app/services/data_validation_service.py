
from pathlib import Path
from ipaddress import ip_address

import pandas as pd


class DatasetStructureError(Exception):
    """Raised when a CSV dataset does not match its required structure."""

    def __init__(self, dataset_name: str, missing_columns: list[str]):
        self.dataset_name = dataset_name
        self.missing_columns = missing_columns

        message = (
            f"Dataset '{dataset_name}' is missing required columns: "
            f"{', '.join(missing_columns)}"
        )
        super().__init__(message)


class DataValidationService:
    """
    Provides CSV loading, structure validation, normalization,
    record-level validation, and referential integrity validation.
    """

    REQUIRED_COLUMNS = {
        "customer_profiles": [
            "customer_id",
            "full_name",
            "email",
            "phone_number",
            "registration_date",
            "account_status",
            "legacy_blocked",
        ],
        "devices": [
            "device_id",
            "device_type",
            "operating_system",
            "browser",
            "first_seen_at",
        ],
        "login_events": [
            "event_id",
            "customer_id",
            "device_id",
            "event_timestamp",
            "ip_address",
            "location",
            "login_status",
        ],
        "transactions": [
            "transaction_id",
            "customer_id",
            "device_id",
            "transaction_timestamp",
            "amount",
            "transaction_type",
            "transaction_status",
            "merchant_id",
        ],
        "reviewed_outcomes": [
            "review_id",
            "customer_id",
            "review_timestamp",
            "outcome",
            "analyst_note",
        ],
    }

    IDENTIFIER_COLUMNS = {
        "customer_profiles": ["customer_id"],
        "devices": ["device_id"],
        "login_events": ["event_id", "customer_id", "device_id"],
        "transactions": [
            "transaction_id",
            "customer_id",
            "device_id",
            "merchant_id",
        ],
        "reviewed_outcomes": ["review_id", "customer_id"],
    }

    TIMESTAMP_COLUMNS = {
        "customer_profiles": ["registration_date"],
        "devices": ["first_seen_at"],
        "login_events": ["event_timestamp"],
        "transactions": ["transaction_timestamp"],
        "reviewed_outcomes": ["review_timestamp"],
    }

    ACTIVITY_START = pd.Timestamp(
        "2026-09-01 00:00:00",
        tz="Asia/Jakarta",
    ).tz_convert("UTC")

    ACTIVITY_END = pd.Timestamp(
        "2026-11-01 00:00:00",
        tz="Asia/Jakarta",
    ).tz_convert("UTC")

    REVIEW_START = pd.Timestamp(
        "2026-11-02 00:00:00",
        tz="Asia/Jakarta",
    ).tz_convert("UTC")

    REVIEW_END = pd.Timestamp(
        "2026-12-01 00:00:00",
        tz="Asia/Jakarta",
    ).tz_convert("UTC")

    ALLOWED_VALUES = {
        "customer_profiles": {
            "account_status": {
                "Active",
                "Inactive",
                "Suspended",
            },
        },
        "devices": {
            "device_type": {
                "Smartphone",
                "Tablet",
                "Desktop",
                "Laptop",
            },
            "operating_system": {
                "Android",
                "iOS",
                "Windows",
                "macOS",
            },
            "browser": {
                "Chrome",
                "Safari",
                "Firefox",
                "Edge",
            },
        },
        "login_events": {
            "login_status": {
                "Success",
                "Failed",
            },
        },
        "transactions": {
            "transaction_type": {
                "Transfer",
                "Payment",
                "TopUp",
                "Withdrawal",
            },
            "transaction_status": {
                "Success",
                "Failed",
                "Pending",
            },
        },
        "reviewed_outcomes": {
            "outcome": {
                "confirmed_fraud",
                "confirmed_legitimate",
                "inconclusive",
            },
        },
    }

    def validate_dataset_structure(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
    ) -> list[str]:
        """Checks whether all required columns exist."""

        if dataset_name not in self.REQUIRED_COLUMNS:
            raise ValueError(f"Unsupported dataset: '{dataset_name}'")

        required_columns = self.REQUIRED_COLUMNS[dataset_name]

        return [
            column
            for column in required_columns
            if column not in dataframe.columns
        ]

    def load_csv(
        self,
        file_path: str | Path,
        dataset_name: str,
    ) -> pd.DataFrame:
        """Loads a CSV file and validates its required columns."""

        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Dataset file not found: {file_path}"
            )

        if dataset_name not in self.REQUIRED_COLUMNS:
            raise ValueError(f"Unsupported dataset: '{dataset_name}'")

        dataframe = pd.read_csv(
            file_path,
            dtype="string",
            keep_default_na=True,
        )

        missing_columns = self.validate_dataset_structure(
            dataset_name,
            dataframe,
        )

        if missing_columns:
            raise DatasetStructureError(
                dataset_name,
                missing_columns,
            )

        return dataframe

    @staticmethod
    def normalize_identifier(series: pd.Series) -> pd.Series:
        """Trims whitespace and converts identifier values to uppercase."""

        normalized = series.astype("string").str.strip().str.upper()
        return normalized.replace("", pd.NA)

    @staticmethod
    def normalize_timestamp(series: pd.Series) -> pd.Series:
        """Parses mixed timestamp formats and converts them to UTC."""

        return pd.to_datetime(
            series,
            format="mixed",
            errors="coerce",
            utc=True,
        )

    def normalize_dataset(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Creates normalized identifier and timestamp columns.
        Original source columns are preserved.
        """

        if dataset_name not in self.REQUIRED_COLUMNS:
            raise ValueError(f"Unsupported dataset: '{dataset_name}'")

        missing_columns = self.validate_dataset_structure(
            dataset_name,
            dataframe,
        )

        if missing_columns:
            raise DatasetStructureError(
                dataset_name,
                missing_columns,
            )

        normalized_df = dataframe.copy()

        for column in self.IDENTIFIER_COLUMNS[dataset_name]:
            normalized_df[f"{column}_normalized"] = (
                self.normalize_identifier(normalized_df[column])
            )

        for column in self.TIMESTAMP_COLUMNS[dataset_name]:
            normalized_df[f"{column}_utc"] = (
                self.normalize_timestamp(normalized_df[column])
            )

        return normalized_df

    @staticmethod
    def _is_missing(value) -> bool:
        """Checks whether a scalar value is missing or empty."""

        if pd.isna(value):
            return True

        if isinstance(value, str) and not value.strip():
            return True

        return False

    @staticmethod
    def _is_valid_ipv4(value) -> bool:
        """Checks whether a value is a valid IPv4 address."""

        try:
            return ip_address(str(value).strip()).version == 4
        except ValueError:
            return False

    def validate_record_fields(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Validates individual record fields.

        Adds:
            validation_issues: List of validation rejection reasons.
            validation_valid: Boolean validation result.

        Original columns are preserved.
        Records are not removed.
        """

        if dataset_name not in self.REQUIRED_COLUMNS:
            raise ValueError(f"Unsupported dataset: '{dataset_name}'")

        missing_columns = self.validate_dataset_structure(
            dataset_name,
            dataframe,
        )

        if missing_columns:
            raise DatasetStructureError(
                dataset_name,
                missing_columns,
            )

        result = dataframe.copy()

        required_fields = {
            "customer_profiles": [
                "customer_id",
                "full_name",
                "email",
                "phone_number",
                "registration_date",
                "account_status",
                "legacy_blocked",
            ],
            "devices": [
                "device_id",
                "device_type",
                "operating_system",
                "browser",
                "first_seen_at",
            ],
            "login_events": [
                "event_id",
                "customer_id",
                "device_id",
                "event_timestamp",
                "ip_address",
                "location",
                "login_status",
            ],
            "transactions": [
                "transaction_id",
                "customer_id",
                "device_id",
                "transaction_timestamp",
                "amount",
                "transaction_type",
                "transaction_status",
                "merchant_id",
            ],
            "reviewed_outcomes": [
                "review_id",
                "customer_id",
                "review_timestamp",
                "outcome",
            ],
        }

        timestamp_periods = {
            "login_events": (
                "event_timestamp_utc",
                self.ACTIVITY_START,
                self.ACTIVITY_END,
            ),
            "transactions": (
                "transaction_timestamp_utc",
                self.ACTIVITY_START,
                self.ACTIVITY_END,
            ),
            "reviewed_outcomes": (
                "review_timestamp_utc",
                self.REVIEW_START,
                self.REVIEW_END,
            ),
        }

        issues_per_row = []

        for _, row in result.iterrows():
            issues = []

            # 1. Required field validation
            for column in required_fields[dataset_name]:
                if self._is_missing(row[column]):
                    issues.append(f"missing_required_field:{column}")

            # 2. Identifier validation
            for column in self.IDENTIFIER_COLUMNS[dataset_name]:
                normalized_column = f"{column}_normalized"

                if normalized_column in result.columns:
                    if self._is_missing(row[normalized_column]):
                        issues.append(f"missing_identifier:{column}")

            # 3. Timestamp validation
            for column in self.TIMESTAMP_COLUMNS[dataset_name]:
                normalized_column = f"{column}_utc"

                if normalized_column not in result.columns:
                    raise ValueError(
                        f"Missing normalized timestamp column: "
                        f"{normalized_column}"
                    )

                if pd.isna(row[normalized_column]):
                    issues.append(f"invalid_timestamp:{column}")

            # 4. Allowed category validation
            for column, allowed_values in (
                self.ALLOWED_VALUES.get(dataset_name, {}).items()
            ):
                value = row[column]

                if not self._is_missing(value):
                    if str(value).strip() not in allowed_values:
                        issues.append(f"invalid_category:{column}")

            # 5. Legacy blocked boolean validation
            if dataset_name == "customer_profiles":
                value = row["legacy_blocked"]

                if not self._is_missing(value):
                    normalized_value = str(value).strip().lower()

                    if normalized_value not in {
                        "true",
                        "false",
                        "1",
                        "0",
                    }:
                        issues.append("invalid_boolean:legacy_blocked")

            # 6. IPv4 validation
            if dataset_name == "login_events":
                value = row["ip_address"]

                if not self._is_missing(value):
                    if not self._is_valid_ipv4(value):
                        issues.append("invalid_ip_address")

            # 7. Transaction amount validation
            if dataset_name == "transactions":
                amount = pd.to_numeric(
                    pd.Series([row["amount"]]),
                    errors="coerce",
                ).iloc[0]

                if pd.isna(amount):
                    if not self._is_missing(row["amount"]):
                        issues.append("invalid_transaction_amount")

                elif amount <= 0:
                    issues.append("non_positive_transaction_amount")

            # 8. Activity and review period validation
            if dataset_name in timestamp_periods:
                (
                    timestamp_column,
                    period_start,
                    period_end,
                ) = timestamp_periods[dataset_name]

                timestamp = row[timestamp_column]

                if pd.notna(timestamp):
                    if not (
                        period_start <= timestamp < period_end
                    ):
                        issues.append("timestamp_outside_allowed_period")

            issues_per_row.append(issues)

        result["validation_issues"] = issues_per_row

        result["validation_valid"] = [
            len(issues) == 0
            for issues in issues_per_row
        ]

        return result

    def validate_references(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
        customer_profiles: pd.DataFrame,
        devices: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Validates customer and device references.

        The input dataframe must already contain normalized identifier
        and timestamp columns.

        Adds:
            reference_valid: Boolean validation result.
            reference_issues: List of detected reference issues.

        Does not remove or quarantine records.
        """

        supported_datasets = {
            "login_events",
            "transactions",
            "reviewed_outcomes",
        }

        if dataset_name not in supported_datasets:
            raise ValueError(
                f"Reference validation is not applicable to "
                f"'{dataset_name}'"
            )

        result = dataframe.copy()

        required_normalized_columns = ["customer_id_normalized"]

        if dataset_name in {"login_events", "transactions"}:
            required_normalized_columns.append("device_id_normalized")

        missing_columns = [
            column
            for column in required_normalized_columns
            if column not in result.columns
        ]

        if missing_columns:
            raise ValueError(
                "Input dataframe is missing normalized columns: "
                + ", ".join(missing_columns)
            )

        if "customer_id_normalized" not in customer_profiles.columns:
            raise ValueError(
                "Customer profiles must be normalized first."
            )

        customer_ids = set(
            customer_profiles["customer_id_normalized"].dropna()
        )

        device_ids = set()
        device_first_seen = {}

        if dataset_name in {"login_events", "transactions"}:
            if "device_id_normalized" not in devices.columns:
                raise ValueError(
                    "Devices must be normalized first."
                )

            if "first_seen_at_utc" not in devices.columns:
                raise ValueError(
                    "Devices must contain first_seen_at_utc."
                )

            device_ids = set(
                devices["device_id_normalized"].dropna()
            )

            device_first_seen = (
                devices
                .dropna(subset=["device_id_normalized"])
                .drop_duplicates(
                    subset=["device_id_normalized"],
                    keep="first",
                )
                .set_index("device_id_normalized")[
                    "first_seen_at_utc"
                ]
                .to_dict()
            )

        issues_per_row = []

        for _, row in result.iterrows():
            issues = []

            customer_id = row["customer_id_normalized"]

            if pd.isna(customer_id):
                issues.append("missing_customer_reference")

            elif customer_id not in customer_ids:
                issues.append("unknown_customer_reference")

            if dataset_name in {"login_events", "transactions"}:
                device_id = row["device_id_normalized"]

                if pd.isna(device_id):
                    issues.append("missing_device_reference")

                elif device_id not in device_ids:
                    issues.append("unknown_device_reference")

                else:
                    timestamp_column = (
                        "event_timestamp_utc"
                        if dataset_name == "login_events"
                        else "transaction_timestamp_utc"
                    )

                    event_timestamp = row[timestamp_column]
                    first_seen_timestamp = device_first_seen.get(
                        device_id
                    )

                    if (
                        pd.notna(event_timestamp)
                        and pd.notna(first_seen_timestamp)
                        and event_timestamp < first_seen_timestamp
                    ):
                        issues.append(
                            "activity_before_device_first_seen"
                        )

            issues_per_row.append(issues)

        result["reference_issues"] = issues_per_row

        result["reference_valid"] = [
            len(issues) == 0
            for issues in issues_per_row
        ]

        return result

    
    def validate_duplicates(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
        source_id_column: str,
    ) -> pd.DataFrame:
        """
        Detects missing source IDs, identical duplicates,
        and conflicting duplicates.

        Duplicate comparison uses normalized identifiers and
        timestamps where available.

        Adds:
            duplicate_status:
                unique
                missing_source_id
                identical_duplicate
                conflicting_duplicate

            duplicate_issues:
                List of duplicate-related issues.

            duplicate_valid:
                True only for unique records.

            duplicate_action:
                accept
                skip
                quarantine

        Does not remove or modify original records.
        """

        if dataset_name not in self.REQUIRED_COLUMNS:
            raise ValueError(
                f"Unsupported dataset: '{dataset_name}'"
            )

        if source_id_column not in self.REQUIRED_COLUMNS[dataset_name]:
            raise ValueError(
                f"'{source_id_column}' is not a valid source ID "
                f"for dataset '{dataset_name}'"
            )

        normalized_id_column = f"{source_id_column}_normalized"

        if normalized_id_column not in dataframe.columns:
            raise ValueError(
                f"Missing normalized source ID column: "
                f"{normalized_id_column}. "
                f"Call normalize_dataset() first."
            )

        result = dataframe.copy()

        identifier_columns = self.IDENTIFIER_COLUMNS[dataset_name]
        timestamp_columns = self.TIMESTAMP_COLUMNS[dataset_name]

        # Build comparison columns using normalized values
        # wherever normalization is available.
        comparison_columns = []

        for column in self.REQUIRED_COLUMNS[dataset_name]:
            if column in identifier_columns:
                comparison_columns.append(
                    f"{column}_normalized"
                )

            elif column in timestamp_columns:
                comparison_columns.append(
                    f"{column}_utc"
                )

            else:
                comparison_columns.append(column)

        missing_comparison_columns = [
            column
            for column in comparison_columns
            if column not in result.columns
        ]

        if missing_comparison_columns:
            raise ValueError(
                "Missing columns required for duplicate comparison: "
                + ", ".join(missing_comparison_columns)
            )

        def create_record_signature(row):
            """Creates a comparable representation of a record."""

            values = []

            for column in comparison_columns:
                value = row[column]

                if pd.isna(value):
                    values.append(None)

                elif hasattr(value, "isoformat"):
                    values.append(value.isoformat())

                else:
                    values.append(str(value))

            return tuple(values)

        # Maps each source ID to the first encountered record signature.
        first_records = {}

        statuses = []
        issues_per_row = []
        actions = []

        for _, row in result.iterrows():
            source_id = row[normalized_id_column]

            if pd.isna(source_id):
                statuses.append("missing_source_id")
                issues_per_row.append(["missing_source_id"])
                actions.append("quarantine")
                continue

            signature = create_record_signature(row)

            if source_id not in first_records:
                first_records[source_id] = signature

                statuses.append("unique")
                issues_per_row.append([])
                actions.append("accept")
                continue

            first_signature = first_records[source_id]

            if signature == first_signature:
                statuses.append("identical_duplicate")
                issues_per_row.append(["identical_duplicate"])
                actions.append("skip")

            else:
                statuses.append("conflicting_duplicate")
                issues_per_row.append(["conflicting_duplicate"])
                actions.append("quarantine")

        result["duplicate_status"] = statuses
        result["duplicate_issues"] = issues_per_row
        result["duplicate_valid"] = [
            status == "unique"
            for status in statuses
        ]
        result["duplicate_action"] = actions

        return result

