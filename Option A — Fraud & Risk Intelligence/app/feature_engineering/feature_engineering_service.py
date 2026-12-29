
from datetime import datetime, timedelta, timezone


FEATURE_PIPELINE_VERSION = "feature_pipeline_v1.0"

# Activity period:
# 2026-09-01 00:00 WIB
# until before 2026-11-01 00:00 WIB.
#
# WIB is UTC+7, so the boundaries below are converted to UTC.

ACTIVITY_START_UTC = datetime(
    2026, 8, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)

ACTIVITY_END_UTC = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


class FeatureEngineeringService:
    """Provide shared time and history validation for feature engineering."""

    @staticmethod
    def normalize_as_of(as_of):
        """
        Validate and normalize an as_of datetime to UTC.

        Naive datetimes are rejected because their timezone
        cannot be determined safely.
        """

        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime object.")

        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError(
                "as_of must be timezone-aware. "
                "Provide a timezone such as UTC or WIB."
            )

        return as_of.astimezone(timezone.utc)

    @classmethod
    def create_time_window(cls, as_of, days):
        """
        Create a half-open time window:
        [as_of - days, as_of)
        """

        normalized_as_of = cls.normalize_as_of(as_of)

        if not isinstance(days, int) or isinstance(days, bool):
            raise TypeError("days must be an integer.")

        if days <= 0:
            raise ValueError("days must be greater than zero.")

        window_start = normalized_as_of - timedelta(days=days)

        return {
            "window_start": window_start,
            "window_end": normalized_as_of,
            "window_days": days,
            "interval": "[start, end)",
        }

    @classmethod
    def check_history_coverage(cls, window):
        """
        Check whether the complete requested window is covered
        by the available synthetic activity dataset.
        """

        window_start = window["window_start"]
        window_end = window["window_end"]

        is_fully_covered = (
            window_start >= ACTIVITY_START_UTC
            and window_end <= ACTIVITY_END_UTC
        )

        if is_fully_covered:
            status = "complete"
            reason = None
        else:
            status = "insufficient_history"
            reason = (
                "The requested feature window extends beyond "
                "the available activity dataset period."
            )

        return {
            "status": status,
            "is_fully_covered": is_fully_covered,
            "reason": reason,
        }

    @classmethod
    def create_feature_context(cls, as_of):
        """
        Build shared calculation context for the required
        7-day and 30-day feature windows.
        """

        normalized_as_of = cls.normalize_as_of(as_of)

        windows = {}
        feature_status = {}

        for days in (7, 30):
            window = cls.create_time_window(
                normalized_as_of,
                days,
            )

            coverage = cls.check_history_coverage(window)

            window_name = f"{days}d"

            windows[window_name] = {
                **window,
                **coverage,
            }

            feature_status[window_name] = coverage["status"]

        return {
            "customer_id": None,
            "as_of": normalized_as_of,
            "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
            "windows": windows,
            "feature_status": feature_status,
        }
