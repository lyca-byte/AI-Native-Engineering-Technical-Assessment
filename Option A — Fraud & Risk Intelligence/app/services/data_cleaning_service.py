
from pathlib import Path

import pandas as pd

from app.services.data_validation_service import DataValidationService


class DataCleaningService:
    """
    Creates and persists cleaned datasets.

    Only records that:
    - Pass field validation.
    - Pass reference validation.
    - Have a unique source ID.

    are included in the cleaned dataset.
    """

    def __init__(self, processed_dir: str | Path):
        self.processed_dir = Path(processed_dir)
        self.processed_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def _has_issues(value) -> bool:
        """Checks whether a record contains validation issues."""

        if value is None or value is pd.NA:
            return False

        if isinstance(value, (list, tuple, set)):
            return len(value) > 0

        return False

    def create_cleaned_dataset(
        self,
        dataset_name: str,
        dataframe: pd.DataFrame,
    ) -> tuple[pd.DataFrame, dict]:
        """
        Selects valid and unique records and normalizes output values.

        The input dataframe must already contain:
        - validation_issues
        - reference_issues
        - duplicate_action

        Returns:
            cleaned_dataframe
            processing_summary
        """

        if dataset_name not in DataValidationService.REQUIRED_COLUMNS:
            raise ValueError(
                f"Unsupported dataset: '{dataset_name}'"
            )

        required_processing_columns = [
            "validation_issues",
            "reference_issues",
            "duplicate_action",
        ]

        missing_columns = [
            column
            for column in required_processing_columns
            if column not in dataframe.columns
        ]

        if missing_columns:
            raise ValueError(
                "Missing processing columns: "
                + ", ".join(missing_columns)
            )

        # Determine which records are eligible for processing.
        valid_field_mask = ~dataframe["validation_issues"].apply(
            self._has_issues
        )

        valid_reference_mask = ~dataframe["reference_issues"].apply(
            self._has_issues
        )

        unique_record_mask = (
            dataframe["duplicate_action"] == "accept"
        )

        accepted_mask = (
            valid_field_mask
            & valid_reference_mask
            & unique_record_mask
        )

        # Select only the original dataset schema.
        output_columns = DataValidationService.REQUIRED_COLUMNS[
            dataset_name
        ]

        cleaned_df = dataframe.loc[
            accepted_mask,
            output_columns,
        ].copy()

        # Replace identifiers with normalized values.
        for column in DataValidationService.IDENTIFIER_COLUMNS[
            dataset_name
        ]:
            normalized_column = f"{column}_normalized"

            cleaned_df[column] = dataframe.loc[
                accepted_mask,
                normalized_column,
            ]

        # Replace original timestamps with UTC timestamps.
        for column in DataValidationService.TIMESTAMP_COLUMNS[
            dataset_name
        ]:
            normalized_column = f"{column}_utc"

            cleaned_df[column] = dataframe.loc[
                accepted_mask,
                normalized_column,
            ]

        # Convert transaction amounts into numeric values.
        if dataset_name == "transactions":
            cleaned_df["amount"] = pd.to_numeric(
                cleaned_df["amount"],
                errors="coerce",
            )

        # Convert legacy_blocked into a consistent boolean type.
        if dataset_name == "customer_profiles":
            cleaned_df["legacy_blocked"] = (
                cleaned_df["legacy_blocked"]
                .astype("string")
                .str.strip()
                .str.lower()
                .map({
                    "true": True,
                    "1": True,
                    "false": False,
                    "0": False,
                })
                .astype("boolean")
            )

        # Reset the index after removing rejected records.
        cleaned_df = cleaned_df.reset_index(drop=True)

        total_records = len(dataframe)

        skipped_count = int(
            (dataframe["duplicate_action"] == "skip").sum()
        )

        accepted_count = len(cleaned_df)

        rejected_count = (
            total_records
            - accepted_count
            - skipped_count
        )

        summary = {
            "dataset_name": dataset_name,
            "records_read": total_records,
            "records_accepted": accepted_count,
            "records_rejected": rejected_count,
            "duplicates_skipped": skipped_count,
        }

        return cleaned_df, summary

    def save_cleaned_dataset(
        self,
        dataset_name: str,
        cleaned_dataframe: pd.DataFrame,
    ) -> Path:
        """
        Saves cleaned records to a dataset-specific CSV file.

        The raw dataset is never modified.
        """

        output_path = (
            self.processed_dir
            / f"{dataset_name}_cleaned.csv"
        )

        cleaned_dataframe.to_csv(
            output_path,
            index=False,
        )

        return output_path
