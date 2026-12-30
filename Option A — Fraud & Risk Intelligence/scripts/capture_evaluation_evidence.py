
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "06_evaluation"
)


TESTS = [
    {
        "title": "EVALUATION METRICS",
        "file": "tests/test_evaluation_metrics_service.py",
        "output": "evaluation_metrics.txt",
    },
    {
        "title": "METHOD COMPARISON REAL DATA",
        "file": "tests/test_method_comparison_real_data.py",
        "output": "method_comparison.txt",
    },
    {
        "title": "FALSE POSITIVE ANALYSIS REAL DATA",
        "file": "tests/test_false_positive_analysis_real_data.py",
        "output": "false_positive_analysis.txt",
    },
    {
        "title": "FALSE NEGATIVE ANALYSIS REAL DATA",
        "file": "tests/test_false_negative_analysis_real_data.py",
        "output": "false_negative_analysis.txt",
    },
]


def get_utc_timestamp():
    """Return the current evidence capture timestamp in UTC."""
    return datetime.now(timezone.utc).isoformat()


def run_test(test):
    """Run one pytest file and save its complete execution output."""
    command = [
        sys.executable,
        "-m",
        "pytest",
        test["file"],
        "-v",
        "-s",
    ]

    started_at = get_utc_timestamp()

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    completed_at = get_utc_timestamp()

    content = [
        f"RISK LENS - {test['title']}",
        f"Started at (UTC): {started_at}",
        f"Completed at (UTC): {completed_at}",
        f"Exit code: {result.returncode}",
        "",
        "COMMAND",
        " ".join(command),
        "",
        "STANDARD OUTPUT",
        result.stdout,
        "",
        "STANDARD ERROR",
        result.stderr,
    ]

    output_path = EVIDENCE_DIR / test["output"]
    output_path.write_text(
        "\n".join(content) + "\n",
        encoding="utf-8",
    )

    print(f"\n{test['title']}")
    print(f"Evidence: {output_path}")
    print(f"Exit code: {result.returncode}")

    return result.returncode


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    failed_tests = []

    for test in TESTS:
        exit_code = run_test(test)

        if exit_code != 0:
            failed_tests.append(test["file"])

    print("\nEvaluation evidence capture summary")
    print(f"Test files executed: {len(TESTS)}")
    print(f"Failed test files: {len(failed_tests)}")

    if failed_tests:
        print("Failed files:")

        for filename in failed_tests:
            print(f"- {filename}")

        raise SystemExit(1)

    print("\nAll evaluation evidence captured successfully.")


if __name__ == "__main__":
    main()
