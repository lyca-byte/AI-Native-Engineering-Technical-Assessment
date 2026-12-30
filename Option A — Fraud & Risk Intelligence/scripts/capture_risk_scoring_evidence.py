
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "04_risk_scoring"
)

TEST_MODULES = [
    (
        "tests.test_risk_scoring_pipeline",
        "risk_scoring_pipeline_test.txt",
    ),
    (
        "tests.test_risk_scoring_real_data",
        "real_data_risk_scoring_test.txt",
    ),
]


def capture_test(module_name: str, output_filename: str) -> bool:
    """Run one test module and save its execution output."""

    command = [
        sys.executable,
        "-m",
        module_name,
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    captured_at = datetime.now(timezone.utc).isoformat()

    output = [
        "RISKLENS EXECUTION EVIDENCE",
        "=" * 70,
        f"Test module: {module_name}",
        f"Command: {' '.join(command)}",
        f"Captured at (UTC): {captured_at}",
        f"Exit code: {result.returncode}",
        f"Status: {'PASSED' if result.returncode == 0 else 'FAILED'}",
        "",
        "TEST OUTPUT",
        "=" * 70,
        result.stdout,
    ]

    if result.stderr:
        output.extend([
            "",
            "STANDARD ERROR",
            "=" * 70,
            result.stderr,
        ])

    output_path = EVIDENCE_DIR / output_filename
    output_path.write_text(
        "\n".join(output),
        encoding="utf-8",
    )

    print(f"Test: {module_name}")
    print(f"Status: {'PASSED' if result.returncode == 0 else 'FAILED'}")
    print(f"Evidence: {output_path}")

    return result.returncode == 0


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    results = []

    for module_name, output_filename in TEST_MODULES:
        results.append(
            capture_test(module_name, output_filename)
        )

    print("\nRISK SCORING EVIDENCE CAPTURE SUMMARY")
    print("=" * 70)
    print(f"Tests executed: {len(results)}")
    print(f"Tests passed: {sum(results)}")
    print(f"Tests failed: {len(results) - sum(results)}")

    if not all(results):
        raise SystemExit(1)

    print("\nAll Risk Scoring evidence captured successfully.")


if __name__ == "__main__":
    main()
