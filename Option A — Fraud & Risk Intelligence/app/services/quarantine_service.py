
# import json
# from datetime import datetime, timezone
# from pathlib import Path

# import pandas as pd


# class QuarantineService:
#     """
#     Stores rejected records with original source information
#     and validation rejection reasons.
#     """

#     def __init__(self, quarantine_dir: str | Path):
#         self.quarantine_dir = Path(quarantine_dir)
#         self.quarantine_dir.mkdir(
#             parents=True,
#             exist_ok=True,
#         )

#     @staticmethod
#     def _serialize_value(value):
#         """Converts Pandas and Python values into JSON-compatible values."""

#         if value is None or pd.isna(value):
#             return None

#         if hasattr(value, "isoformat"):
#             return value.isoformat()

#         return value

#     def create_quarantine_records(
#         self,
#         dataframe: pd.DataFrame,
#         raw_dataframe: pd.DataFrame,
#         source_file: str,
#         source_record_id_column: str | None,
#         rejection_reasons_column: str = "reference_issues",
#     ) -> pd.DataFrame:
#         """
#         Builds quarantine records.

#         Validation reasons are taken from dataframe.
#         Original record contents are taken from raw_dataframe.

#         Both dataframes must have matching indexes.
#         """

#         if rejection_reasons_column not in dataframe.columns:
#             raise ValueError(
#                 f"Missing rejection reason column: "
#                 f"{rejection_reasons_column}"
#             )

#         if not dataframe.index.equals(raw_dataframe.index):
#             raise ValueError(
#                 "Validation and raw dataframes must have matching indexes."
#             )

#         if source_record_id_column:
#             if source_record_id_column not in raw_dataframe.columns:
#                 raise ValueError(
#                     f"Missing source ID column: {source_record_id_column}"
#                 )

#         quarantined_at = datetime.now(
#             timezone.utc
#         ).isoformat()

#         quarantine_records = []

#         for index, row in dataframe.iterrows():
#             reasons = row[rejection_reasons_column]

#             if not isinstance(reasons, (list, tuple)) or not reasons:
#                 continue

#             raw_row = raw_dataframe.loc[index]

#             if source_record_id_column:
#                 source_record_id = raw_row[source_record_id_column]
#             else:
#                 source_record_id = None

#             raw_record = {
#                 column: self._serialize_value(raw_row[column])
#                 for column in raw_dataframe.columns
#             }

#             quarantine_records.append({
#                 "source_file": source_file,
#                 "source_row_number": int(index) + 2,
#                 "source_record_id": self._serialize_value(
#                     source_record_id
#                 ),
#                 "rejection_reasons": json.dumps(
#                     list(reasons),
#                     ensure_ascii=False,
#                 ),
#                 "quarantined_at": quarantined_at,
#                 "raw_record": json.dumps(
#                     raw_record,
#                     ensure_ascii=False,
#                     default=str,
#                 ),
#             })

#         return pd.DataFrame(
#             quarantine_records,
#             columns=[
#                 "source_file",
#                 "source_row_number",
#                 "source_record_id",
#                 "rejection_reasons",
#                 "quarantined_at",
#                 "raw_record",
#             ],
#         )

#     def save_quarantine(
#         self,
#         dataset_name: str,
#         quarantine_records: pd.DataFrame,
#     ) -> Path:
#         """
#         Saves quarantine records into a dataset-specific CSV file.

#         Existing records are retained. Records with the same source
#         file and row number are replaced to avoid duplicate entries.
#         """

#         output_path = (
#             self.quarantine_dir
#             / f"{dataset_name}_quarantine.csv"
#         )

#         if quarantine_records.empty:
#             return output_path

#         if output_path.exists():
#             existing_records = pd.read_csv(
#                 output_path,
#                 dtype="string",
#             )

#             combined_records = pd.concat(
#                 [existing_records, quarantine_records],
#                 ignore_index=True,
#             )
#         else:
#             combined_records = quarantine_records.copy()

#         combined_records = combined_records.drop_duplicates(
#             subset=["source_file", "source_row_number"],
#             keep="last",
#         )

#         combined_records.to_csv(
#             output_path,
#             index=False,
#         )

#         return output_path



import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


class QuarantineService:
    """
    Stores rejected records with original source information
    and validation rejection reasons.
    """

    def __init__(self, quarantine_dir: str | Path):
        self.quarantine_dir = Path(quarantine_dir)
        self.quarantine_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def _serialize_value(value):
        """Converts Pandas and Python values into JSON-compatible values."""

        if value is None or pd.isna(value):
            return None

        if hasattr(value, "isoformat"):
            return value.isoformat()

        return value

    def create_quarantine_records(
        self,
        dataframe: pd.DataFrame,
        raw_dataframe: pd.DataFrame,
        source_file: str,
        source_record_id_column: str | None,
        rejection_reasons_column: str = "reference_issues",
    ) -> pd.DataFrame:
        """
        Builds quarantine records.

        Validation reasons are taken from dataframe.
        Original record contents are taken from raw_dataframe.

        Both dataframes must have matching indexes.
        """

        if rejection_reasons_column not in dataframe.columns:
            raise ValueError(
                f"Missing rejection reason column: "
                f"{rejection_reasons_column}"
            )

        if not dataframe.index.equals(raw_dataframe.index):
            raise ValueError(
                "Validation and raw dataframes must have matching indexes."
            )

        if source_record_id_column:
            if source_record_id_column not in raw_dataframe.columns:
                raise ValueError(
                    f"Missing source ID column: {source_record_id_column}"
                )

        quarantined_at = datetime.now(
            timezone.utc
        ).isoformat()

        quarantine_records = []

        for index, row in dataframe.iterrows():
            reasons = row[rejection_reasons_column]

            if not isinstance(reasons, (list, tuple)) or not reasons:
                continue

            raw_row = raw_dataframe.loc[index]

            if source_record_id_column:
                source_record_id = raw_row[source_record_id_column]
            else:
                source_record_id = None

            raw_record = {
                column: self._serialize_value(raw_row[column])
                for column in raw_dataframe.columns
            }

            quarantine_records.append({
                "source_file": source_file,
                "source_row_number": int(index) + 2,
                "source_record_id": self._serialize_value(
                    source_record_id
                ),
                "rejection_reasons": json.dumps(
                    list(reasons),
                    ensure_ascii=False,
                ),
                "quarantined_at": quarantined_at,
                "raw_record": json.dumps(
                    raw_record,
                    ensure_ascii=False,
                    default=str,
                ),
            })

        return pd.DataFrame(
            quarantine_records,
            columns=[
                "source_file",
                "source_row_number",
                "source_record_id",
                "rejection_reasons",
                "quarantined_at",
                "raw_record",
            ],
        )

    def save_quarantine(
        self,
        dataset_name: str,
        quarantine_records: pd.DataFrame,
    ) -> Path:
        """
        Saves quarantine records into a dataset-specific CSV file.

        Existing records are retained. Records with the same source
        file and row number are replaced to avoid duplicate entries.
        """

        output_path = (
            self.quarantine_dir
            / f"{dataset_name}_quarantine.csv"
        )

        if quarantine_records.empty:
            return output_path

        if output_path.exists():
            existing_records = pd.read_csv(
                output_path,
                dtype="string",
            )

            combined_records = pd.concat(
                [existing_records, quarantine_records],
                ignore_index=True,
            )
        else:
            combined_records = quarantine_records.copy()

        # Normalize deduplication keys because existing CSV values
        # are strings while newly generated row numbers may be integers.
        combined_records["source_file"] = (
            combined_records["source_file"].astype("string")
        )

        combined_records["source_row_number"] = (
            combined_records["source_row_number"].astype("string")
        )

        combined_records = combined_records.drop_duplicates(
            subset=["source_file", "source_row_number"],
            keep="last",
        )

        combined_records.to_csv(
            output_path,
            index=False,
        )

        return output_path
