
from datetime import datetime, timedelta, timezone

from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_START_UTC,
    ACTIVITY_END_UTC,
    FEATURE_PIPELINE_VERSION,
    FeatureEngineeringService,
)


def test_feature_engineering_service():
    print("\nSTARTING FEATURE ENGINEERING SERVICE TEST")
    print("=" * 55)

    # --------------------------------------------------
    # TEST 1: UTC NORMALIZATION
    # --------------------------------------------------
    print("\nTEST 1: UTC NORMALIZATION")

    wib = timezone(timedelta(hours=7))

    as_of_wib = datetime(
        2026, 10, 31, 0, 0, 0,
        tzinfo=wib,
    )

    normalized_as_of = (
        FeatureEngineeringService.normalize_as_of(as_of_wib)
    )

    assert normalized_as_of == datetime(
        2026, 10, 30, 17, 0, 0,
        tzinfo=timezone.utc,
    )

    print("WIB timestamp successfully converted to UTC.")

    # --------------------------------------------------
    # TEST 2: NAIVE DATETIME REJECTION
    # --------------------------------------------------
    print("\nTEST 2: NAIVE DATETIME REJECTION")

    naive_as_of = datetime(2026, 10, 31, 0, 0, 0)

    try:
        FeatureEngineeringService.normalize_as_of(naive_as_of)
        raise AssertionError(
            "Naive datetime should have been rejected."
        )
    except ValueError:
        print("Naive datetime correctly rejected.")

    # --------------------------------------------------
    # TEST 3: TIME WINDOW CREATION
    # --------------------------------------------------
    print("\nTEST 3: TIME WINDOW CREATION")

    test_as_of = datetime(
        2026, 10, 31, 17, 0, 0,
        tzinfo=timezone.utc,
    )

    window = FeatureEngineeringService.create_time_window(
        test_as_of,
        7,
    )

    expected_start = datetime(
        2026, 10, 24, 17, 0, 0,
        tzinfo=timezone.utc,
    )

    assert window["window_start"] == expected_start
    assert window["window_end"] == test_as_of
    assert window["window_days"] == 7
    assert window["interval"] == "[start, end)"

    print("7-day window created correctly.")

    # --------------------------------------------------
    # TEST 4: INVALID WINDOW REJECTION
    # --------------------------------------------------
    print("\nTEST 4: INVALID WINDOW REJECTION")

    try:
        FeatureEngineeringService.create_time_window(
            test_as_of,
            0,
        )
        raise AssertionError(
            "Zero-day window should have been rejected."
        )
    except ValueError:
        print("Zero-day window correctly rejected.")

    try:
        FeatureEngineeringService.create_time_window(
            test_as_of,
            7.5,
        )
        raise AssertionError(
            "Non-integer window should have been rejected."
        )
    except TypeError:
        print("Non-integer window correctly rejected.")

    # --------------------------------------------------
    # TEST 5: COMPLETE HISTORY COVERAGE
    # --------------------------------------------------
    print("\nTEST 5: COMPLETE HISTORY COVERAGE")

    complete_window = (
        FeatureEngineeringService.create_time_window(
            ACTIVITY_END_UTC,
            30,
        )
    )

    complete_coverage = (
        FeatureEngineeringService.check_history_coverage(
            complete_window
        )
    )

    assert complete_coverage["status"] == "complete"
    assert complete_coverage["is_fully_covered"] is True

    print("Complete 30-day history correctly identified.")

    # --------------------------------------------------
    # TEST 6: INSUFFICIENT HISTORY
    # --------------------------------------------------
    print("\nTEST 6: INSUFFICIENT HISTORY")

    early_as_of = datetime(
        2026, 9, 10, 0, 0, 0,
        tzinfo=timezone.utc,
    )

    incomplete_window = (
        FeatureEngineeringService.create_time_window(
            early_as_of,
            30,
        )
    )

    incomplete_coverage = (
        FeatureEngineeringService.check_history_coverage(
            incomplete_window
        )
    )

    assert (
        incomplete_coverage["status"]
        == "insufficient_history"
    )

    assert incomplete_coverage["is_fully_covered"] is False

    print("Insufficient history correctly identified.")

    # --------------------------------------------------
    # TEST 7: FUTURE DATA WINDOW REJECTION
    # --------------------------------------------------
    print("\nTEST 7: FUTURE DATA WINDOW REJECTION")

    future_window = (
        FeatureEngineeringService.create_time_window(
            datetime(
                2026, 11, 1, 0, 0, 0,
                tzinfo=timezone.utc,
            ),
            7,
        )
    )

    future_coverage = (
        FeatureEngineeringService.check_history_coverage(
            future_window
        )
    )

    assert future_coverage["status"] == "insufficient_history"

    print("Window beyond available data correctly identified.")

    # --------------------------------------------------
    # TEST 8: FEATURE CONTEXT
    # --------------------------------------------------
    print("\nTEST 8: FEATURE CONTEXT")

    context = FeatureEngineeringService.create_feature_context(
        ACTIVITY_END_UTC
    )

    assert context["as_of"] == ACTIVITY_END_UTC

    assert (
        context["feature_pipeline_version"]
        == FEATURE_PIPELINE_VERSION
    )

    assert context["windows"]["7d"]["status"] == "complete"
    assert context["windows"]["30d"]["status"] == "complete"

    print("Feature context created successfully.")
    print("Pipeline version:", context["feature_pipeline_version"])
    print("7-day status:", context["feature_status"]["7d"])
    print("30-day status:", context["feature_status"]["30d"])

    print("\nALL FEATURE ENGINEERING SERVICE TESTS PASSED")


if __name__ == "__main__":
    test_feature_engineering_service()
