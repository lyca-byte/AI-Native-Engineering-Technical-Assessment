
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "08_security"
)

TEST_GROUPS = {
    "password_security.txt": [
        "tests/test_security.py",
    ],
    "authentication_session_csrf.txt": [
        "tests/test_auth_service.py",
    ],
    "session_middleware_integrity.txt": [
        "tests/test_session_middleware.py",
    ],
}


def capture_test_evidence(filename, test_files):
    """Run selected security tests and save their complete output."""

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-v",
        "-s",
        *test_files,
    ]

    started_at = datetime.now(timezone.utc)

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    finished_at = datetime.now(timezone.utc)

    output = [
        "RISKLENS SECURITY TEST EVIDENCE",
        "=" * 60,
        f"Evidence file: {filename}",
        f"Started at (UTC): {started_at.isoformat()}",
        f"Finished at (UTC): {finished_at.isoformat()}",
        f"Command: {' '.join(command)}",
        f"Exit code: {result.returncode}",
        "",
        "STANDARD OUTPUT",
        "=" * 60,
        result.stdout,
        "",
        "STANDARD ERROR",
        "=" * 60,
        result.stderr,
    ]

    output_path = EVIDENCE_DIR / filename
    output_path.write_text(
        "\n".join(output),
        encoding="utf-8",
    )

    print(f"\nEvidence saved: {output_path}")
    print(f"Exit code: {result.returncode}")

    return result.returncode


def main():
    EVIDENCE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    failed_groups = []

    for filename, test_files in TEST_GROUPS.items():
        print(f"\nRunning security group: {filename}")

        exit_code = capture_test_evidence(
            filename,
            test_files,
        )

        if exit_code != 0:
            failed_groups.append(filename)

    print("\n" + "=" * 60)
    print("SECURITY EVIDENCE SUMMARY")
    print("=" * 60)

    if failed_groups:
        print("Some test groups failed:")
        for filename in failed_groups:
            print(f"- {filename}")

        return 1

    print("All security test groups passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
