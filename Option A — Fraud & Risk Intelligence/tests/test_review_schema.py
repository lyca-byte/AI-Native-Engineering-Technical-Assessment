
import pytest
from pydantic import ValidationError

from app.schemas.review import ReviewCreateRequest


def test_valid_review_request():
    """A valid review request should be accepted."""

    request = ReviewCreateRequest(
        outcome="confirmed_fraud",
        analyst_note="Suspicious transaction pattern identified.",
    )

    assert request.outcome == "confirmed_fraud"
    assert request.analyst_note == (
        "Suspicious transaction pattern identified."
    )


def test_analyst_note_whitespace_is_trimmed():
    """Leading and trailing whitespace should be removed."""

    request = ReviewCreateRequest(
        outcome="confirmed_legitimate",
        analyst_note="  No suspicious activity found.  ",
    )

    assert request.analyst_note == "No suspicious activity found."


def test_empty_analyst_note_becomes_none():
    """An empty analyst note should become None."""

    request = ReviewCreateRequest(
        outcome="inconclusive",
        analyst_note="",
    )

    assert request.analyst_note is None


def test_whitespace_only_analyst_note_becomes_none():
    """A whitespace-only analyst note should become None."""

    request = ReviewCreateRequest(
        outcome="inconclusive",
        analyst_note="     ",
    )

    assert request.analyst_note is None


def test_none_analyst_note_is_accepted():
    """An omitted or null analyst note should be accepted."""

    request = ReviewCreateRequest(
        outcome="confirmed_fraud",
        analyst_note=None,
    )

    assert request.analyst_note is None


def test_analyst_note_maximum_length_is_accepted():
    """An analyst note containing exactly 1000 characters is valid."""

    request = ReviewCreateRequest(
        outcome="confirmed_fraud",
        analyst_note="A" * 1000,
    )

    assert len(request.analyst_note) == 1000


def test_analyst_note_exceeding_maximum_length_is_rejected():
    """An analyst note exceeding 1000 characters must be rejected."""

    with pytest.raises(ValidationError):
        ReviewCreateRequest(
            outcome="confirmed_fraud",
            analyst_note="A" * 1001,
        )


def test_invalid_review_outcome_is_rejected():
    """An outcome outside the allowed values must be rejected."""

    with pytest.raises(ValidationError):
        ReviewCreateRequest(
            outcome="maybe_fraud",
            analyst_note="Requires further investigation.",
        )
