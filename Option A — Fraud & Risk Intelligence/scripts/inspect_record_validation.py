
from pathlib import Path

from app.services.data_validation_service import DataValidationService


def main():
    """Inspect field validation results for all raw datasets."""

    service = DataValidationService()
    data_dir = Path("data/raw")

    datasets = [
        "customer_profiles",
        "devices",
        "login_events",
        "transactions",
        "reviewed_outcomes",
    ]

    for dataset_name in datasets:
        source_file = f"{dataset_name}.csv"

        raw_df = service.load_csv(
            data_dir / source_file,
            dataset_name,
        )

        normalized_df = service.normalize_dataset(
            dataset_name,
            raw_df,
        )

        validated_df = service.validate_record_fields(
            dataset_name=dataset_name,
            dataframe=normalized_df,
        )

        invalid_records = validated_df[
            ~validated_df["validation_valid"]
        ]

        print(f"\n[{dataset_name}]")
        print(f"Total records: {len(validated_df)}")
        print(
            f"Valid records: "
            f"{validated_df['validation_valid'].sum()}"
        )
        print(f"Invalid records: {len(invalid_records)}")

        if not invalid_records.empty:
            issue_counts = {}

            for issues in invalid_records["validation_issues"]:
                for issue in issues:
                    issue_counts[issue] = (
                        issue_counts.get(issue, 0) + 1
                    )

            print("Issue breakdown:")

            for issue, count in issue_counts.items():
                print(f"- {issue}: {count}")


if __name__ == "__main__":
    main()
