"""
Capture read-only evidence for RiskLens dataset generation and data validation.

Run from the RiskLens project root:
    python scripts/capture_dataset_validation_evidence.py

The script reads data/raw, data/processed, data/quarantine, and
reports/dataset_quality_report.json. It does not modify those source files
or the SQLite database. It writes evidence artifacts under
reports/execution_evidence/01_dataset_generation and
reports/execution_evidence/02_data_validation.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
QUARANTINE_DIR = ROOT / "data" / "quarantine"
QUALITY_REPORT = ROOT / "reports" / "dataset_quality_report.json"
EVIDENCE_ROOT = ROOT / "reports" / "execution_evidence"
GENERATION_DIR = EVIDENCE_ROOT / "01_dataset_generation"
VALIDATION_DIR = EVIDENCE_ROOT / "02_data_validation"


def read_csv_info(path: Path) -> tuple[list[str], int]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, [])
        count = sum(1 for _ in reader)
    return header, count


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_quarantine(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main() -> None:
    required = [
        RAW_DIR,
        PROCESSED_DIR,
        QUARANTINE_DIR,
        QUALITY_REPORT,
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Required project artifacts are missing: " + ", ".join(missing)
        )

    GENERATION_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)

    generated_at = datetime.now(timezone.utc).isoformat()
    raw_files = sorted(RAW_DIR.glob("*.csv"))
    processed_files = sorted(PROCESSED_DIR.glob("*_cleaned.csv"))

    generation_lines = [
        "RISKLENS DATASET GENERATION — ARTIFACT INVENTORY",
        f"Evidence captured at (UTC): {generated_at}",
        "Source: existing project files; generator was NOT rerun.",
        "",
        "Raw dataset files:",
    ]

    for path in raw_files:
        header, count = read_csv_info(path)
        generation_lines.extend(
            [
                f"- File: {path.relative_to(ROOT)}",
                f"  Records: {count}",
                f"  Columns ({len(header)}): {', '.join(header)}",
                f"  SHA-256: {sha256_file(path)}",
            ]
        )

    generation_lines.extend(["", "Processed dataset files:"])
    for path in processed_files:
        header, count = read_csv_info(path)
        generation_lines.extend(
            [
                f"- File: {path.relative_to(ROOT)}",
                f"  Records: {count}",
                f"  Columns ({len(header)}): {', '.join(header)}",
                f"  SHA-256: {sha256_file(path)}",
            ]
        )

    (GENERATION_DIR / "dataset_inventory.txt").write_text(
        "\n".join(generation_lines) + "\n",
        encoding="utf-8",
    )

    quality = json.loads(QUALITY_REPORT.read_text(encoding="utf-8"))
    validation_lines = [
        "RISKLENS DATA VALIDATION — EXISTING ARTIFACT SUMMARY",
        f"Evidence captured at (UTC): {generated_at}",
        "Source: reports/dataset_quality_report.json and current quarantine CSV files.",
        "",
        "Dataset record counts (raw):",
    ]

    structure = quality.get("dataset_structure", {})
    for dataset_name, details in structure.items():
        validation_lines.append(
            f"- {dataset_name}: {details.get('record_count')} records, "
            f"{details.get('column_count')} columns"
        )

    validation_lines.extend(
        [
            "",
            "Data quality findings from the existing quality report:",
            json.dumps(quality.get("data_quality", {}), indent=2),
            "",
            "Timestamp findings:",
            json.dumps(quality.get("timestamps", {}), indent=2),
            "",
            "Cleaning counts from current raw/processed CSV files:",
        ]
    )

    processed_by_stem = {
        path.name.replace("_cleaned.csv", ".csv"): path
        for path in processed_files
    }
    for raw_path in raw_files:
        processed_path = processed_by_stem.get(raw_path.name)
        if processed_path:
            _, raw_count = read_csv_info(raw_path)
            _, processed_count = read_csv_info(processed_path)
            validation_lines.append(
                f"- {raw_path.name}: raw={raw_count}, "
                f"processed={processed_count}, difference={raw_count - processed_count}"
            )

    quarantine_summary_rows = []
    validation_lines.extend(["", "Quarantine file inspection:"])
    for path in sorted(QUARANTINE_DIR.glob("*_quarantine.csv")):
        rows = load_quarantine(path)
        identity_counts = Counter(
            (
                row.get("source_file", ""),
                row.get("source_row_number", ""),
            )
            for row in rows
        )
        duplicate_identity_rows = sum(
            count - 1 for count in identity_counts.values() if count > 1
        )
        unique_source_rows = len(identity_counts)
        reason_counts = Counter()
        for row in rows:
            try:
                reasons = json.loads(row.get("rejection_reasons", "[]"))
            except (TypeError, json.JSONDecodeError):
                reasons = ["unparseable_rejection_reasons"]
            for reason in reasons:
                reason_counts[str(reason)] += 1

        validation_lines.extend(
            [
                f"- File: {path.relative_to(ROOT)}",
                f"  Physical rows: {len(rows)}",
                f"  Unique source rows: {unique_source_rows}",
                f"  Repeated source-row entries: {duplicate_identity_rows}",
                f"  Rejection reason occurrences: {dict(reason_counts)}",
            ]
        )

        for (source_file, source_row_number), count in sorted(identity_counts.items()):
            matching = next(
                (
                    row for row in rows
                    if row.get("source_file", "") == source_file
                    and row.get("source_row_number", "") == source_row_number
                ),
                {},
            )
            quarantine_summary_rows.append(
                {
                    "quarantine_file": path.name,
                    "source_file": source_file,
                    "source_row_number": source_row_number,
                    "occurrences_in_file": count,
                    "duplicate_entry": str(count > 1).lower(),
                    "source_record_id": matching.get("source_record_id", ""),
                    "rejection_reasons": matching.get("rejection_reasons", ""),
                }
            )

    validation_lines.extend(
        [
            "",
            "Interpretation note:",
            "Physical quarantine CSV row counts may exceed unique rejected source rows",
            "if the same source row was persisted more than once. Do not report physical",
            "rows as unique rejected records without checking source-row identity.",
            "This script is read-only with respect to raw, processed, quarantine, and DB data.",
        ]
    )

    (VALIDATION_DIR / "validation_summary.txt").write_text(
        "\n".join(validation_lines) + "\n",
        encoding="utf-8",
    )

    quarantine_output = VALIDATION_DIR / "quarantine_source_row_summary.csv"
    fieldnames = [
        "quarantine_file",
        "source_file",
        "source_row_number",
        "occurrences_in_file",
        "duplicate_entry",
        "source_record_id",
        "rejection_reasons",
    ]
    with quarantine_output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(quarantine_summary_rows)

    print("Dataset and validation evidence captured.")
    print(f"- {GENERATION_DIR / 'dataset_inventory.txt'}")
    print(f"- {VALIDATION_DIR / 'validation_summary.txt'}")
    print(f"- {quarantine_output}")
    print("Source CSV files, quality report, and database were not modified.")


if __name__ == "__main__":
    main()
