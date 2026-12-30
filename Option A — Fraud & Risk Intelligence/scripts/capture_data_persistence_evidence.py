
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "03_data_persistence"
)

TESTS = [
    {
        "name": "Database Ingestion Pipeline",
        "command": [
            sys.executable,
            "-m",
            "pytest",
            "tests/test_database_ingestion_pipeline.py",
            "-v",
            "-s",
        ],
        "output_file": "ingestion_pipeline_test.txt",
    },
    {
        "name": "Feature Persistence Service",
        "command": [
            sys.executable,
            "-m",
            "tests.test_feature_persistence_service",
        ],
        "output_file": "feature_persistence_test.txt",
    },
]


def run_test(test_config):
    """Run one isolated persistence test and capture its output."""

    print(f"\nRunning: {test_config['name']}")

    result = subprocess.run(
        test_config["command"],
        cwd=PROJECT_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    timestamp = datetime.now(timezone.utc).isoformat()

    evidence_content = (
        f"RISKLENS DATA PERSISTENCE EVIDENCE\n"
        f"Test: {test_config['name']}\n"
        f"Captured at (UTC): {timestamp}\n"
        f"Command: {' '.join(test_config['command'])}\n"
        f"Exit code: {result.returncode}\n"
        f"\n"
        f"{'=' * 70}\n"
        f"TEST EXECUTION OUTPUT\n"
        f"{'=' * 70}\n\n"
        f"{result.stdout}\n"
    )

    output_path = EVIDENCE_DIR / test_config["output_file"]

    output_path.write_text(
        evidence_content,
        encoding="utf-8",
    )

    print(f"Evidence saved: {output_path}")
    print(f"Exit code: {result.returncode}")

    return result.returncode


def main():
    """Capture repeatable evidence for database and feature persistence."""

    EVIDENCE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 65)
    print("RISKLENS DATA PERSISTENCE EVIDENCE CAPTURE")
    print("=" * 65)

    failed_tests = []

    for test_config in TESTS:
        exit_code = run_test(test_config)

        if exit_code != 0:
            failed_tests.append(test_config["name"])

    print("\n" + "=" * 65)

    if failed_tests:
        print("EVIDENCE CAPTURE COMPLETED WITH TEST FAILURES")

        for test_name in failed_tests:
            print(f"- FAILED: {test_name}")

        raise SystemExit(1)

    print("ALL PERSISTENCE TESTS PASSED")
    print("Both evidence files were successfully generated.")
    print("=" * 65)


if __name__ == "__main__":
    main()
