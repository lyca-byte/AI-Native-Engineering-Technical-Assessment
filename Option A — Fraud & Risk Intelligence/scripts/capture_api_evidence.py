
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "07_api"
)

TEST_GROUPS = [
    {
        "title": "API SUCCESS AND VALIDATION TEST",
        "files": [
            "tests/test_customer_routes.py",
            "tests/test_risk_routes.py",
            "tests/test_review_routes.py",
        ],
        "output": "api_success_validation_test.txt",
    },
    {
        "title": "AUTHENTICATION AND AUTHORIZATION TEST",
        "files": [
            "tests/test_auth_routes.py",
            "tests/test_customer_api_auth.py",
            "tests/test_review_api_auth.py",
        ],
        "output": "authentication_authorization_test.txt",
    },
    {
        "title": "SAFE ERROR HANDLING TEST",
        "files": [
            "tests/test_error_handling.py",
            "tests/test_review_schema.py",
        ],
        "output": "safe_error_handling_test.txt",
    },
]


def get_utc_timestamp():
    """Return the current evidence capture timestamp in UTC."""
    return datetime.now(timezone.utc).isoformat()


def run_test_group(group):
    """Run one group of pytest files and save its execution output."""
    command = [
        sys.executable,
        "-m",
        "pytest",
        *group["files"],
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
        f"RISK LENS - {group['title']}",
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

    output_path = EVIDENCE_DIR / group["output"]

    output_path.write_text(
        "\n".join(content) + "\n",
        encoding="utf-8",
    )

    print(f"\n{group['title']}")
    print(f"Evidence: {output_path}")
    print(f"Exit code: {result.returncode}")

    return result.returncode


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    failed_groups = []

    for group in TEST_GROUPS:
        exit_code = run_test_group(group)

        if exit_code != 0:
            failed_groups.append(group["title"])

    print("\nAPI evidence capture summary")
    print(f"Test groups executed: {len(TEST_GROUPS)}")
    print(f"Failed groups: {len(failed_groups)}")

    if failed_groups:
        for group_name in failed_groups:
            print(f"- {group_name}")

        raise SystemExit(1)

    print("\nAll API evidence captured successfully.")


if __name__ == "__main__":
    main()
