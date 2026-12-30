
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL_DIR = PROJECT_ROOT / "models" / "anomaly_detector"
MODEL_FILE = MODEL_DIR / "isolation_forest.joblib"
CONFIG_FILE = MODEL_DIR / "model_config.json"

EVIDENCE_DIR = (
    PROJECT_ROOT
    / "reports"
    / "execution_evidence"
    / "05_anomaly_detection"
)


def get_utc_timestamp():
    """Return the evidence capture time in UTC."""
    return datetime.now(timezone.utc).isoformat()


def calculate_sha256(file_path):
    """Calculate SHA-256 without modifying the source file."""
    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def capture_model_artifacts():
    """Record model metadata and artifact integrity information."""
    if not MODEL_FILE.is_file():
        raise FileNotFoundError(
            f"Model artifact not found: {MODEL_FILE}"
        )

    if not CONFIG_FILE.is_file():
        raise FileNotFoundError(
            f"Model configuration not found: {CONFIG_FILE}"
        )

    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        config = json.load(file)

    training = config["training_metadata"]
    model_config = config["model_configuration"]

    lines = [
        "RISK LENS - ANOMALY DETECTION MODEL ARTIFACT EVIDENCE",
        f"Captured at (UTC): {get_utc_timestamp()}",
        "",
        "MODEL ARTIFACT",
        f"Filename: {MODEL_FILE.name}",
        f"Size (bytes): {MODEL_FILE.stat().st_size}",
        f"SHA-256: {calculate_sha256(MODEL_FILE)}",
        "",
        "MODEL CONFIGURATION",
        f"Algorithm: {model_config['algorithm']}",
        f"Model version: {model_config['model_version']}",
        (
            "Feature pipeline version: "
            f"{model_config['feature_pipeline_version']}"
        ),
        f"Source feature count: {model_config['source_feature_count']}",
        f"Model feature count: {model_config['model_feature_count']}",
        f"Feature columns: {model_config['feature_columns']}",
        f"Excluded features: {model_config['excluded_features']}",
        f"Preprocessing: {model_config['preprocessing']}",
        f"Model parameters: {model_config['model_parameters']}",
        "",
        "TRAINING METADATA",
        f"Training status: {training['training_status']}",
        f"Training as_of: {training['training_as_of']}",
        f"Training records: {training['training_records']}",
        f"Excluded records: {training['excluded_records']}",
        f"Training model version: {training['model_version']}",
        (
            "Training feature pipeline version: "
            f"{training['feature_pipeline_version']}"
        ),
        "",
        "NOTE",
        (
            "This evidence records the existing saved artifact and its "
            "configuration. It does not retrain or modify the model."
        ),
    ]

    output_path = EVIDENCE_DIR / "model_artifacts.txt"
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return output_path


def run_test_evidence(title, test_arguments, output_filename):
    """Run a selected pytest command and save its complete output."""
    command = [
        sys.executable,
        "-m",
        "pytest",
        *test_arguments,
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

    lines = [
        f"RISK LENS - {title}",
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

    output_path = EVIDENCE_DIR / output_filename
    output_path.write_text("\n".join(lines), encoding="utf-8")

    return output_path, result.returncode


def main():
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    print("Capturing model artifact metadata...")
    artifact_path = capture_model_artifacts()
    print(f"Saved: {artifact_path}")

    print("\nRunning batch and persistence tests...")
    batch_path, batch_exit_code = run_test_evidence(
        title="ANOMALY BATCH AND MODEL PERSISTENCE TEST",
        test_arguments=[
            "tests/test_anomaly_based_batch_service.py",
            "tests/test_model_persistence_service.py",
        ],
        output_filename="anomaly_batch_persistence_test.txt",
    )
    print(f"Saved: {batch_path}")
    print(f"Exit code: {batch_exit_code}")

    print("\nRunning ranking validation tests...")
    ranking_path, ranking_exit_code = run_test_evidence(
        title="ANOMALY RANKING VALIDATION TEST",
        test_arguments=[
            "tests/test_anomaly_ranking_service.py",
            "-k",
            (
                "tie_breaker or duplicate_customer_ids or "
                "non_finite_anomaly_scores or missing_required_columns"
            ),
        ],
        output_filename="anomaly_ranking_validation_test.txt",
    )
    print(f"Saved: {ranking_path}")
    print(f"Exit code: {ranking_exit_code}")

    if batch_exit_code != 0 or ranking_exit_code != 0:
        print("\nEvidence capture completed with test failures.")
        raise SystemExit(1)

    print("\nAnomaly Detection evidence captured successfully.")
    print("The saved model artifact was not modified.")


if __name__ == "__main__":
    main()
