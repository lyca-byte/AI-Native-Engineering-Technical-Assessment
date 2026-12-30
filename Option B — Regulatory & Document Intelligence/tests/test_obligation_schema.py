
import pytest
from pydantic import ValidationError

from app.schemas.obligation import ObligationSchema


def test_valid_obligation():
    obligation = ObligationSchema(
        document_id="POL-001",
        section_ref="1.1",
        obligation_type="requirement",
        wording=(
            "All employees must submit their monthly "
            "compliance activity report."
        ),
        deadline="No later than the fifth business day "
                 "of the following month",
        confidence=0.95,
        uncertainty=None,
        source_start_offset=100,
        source_end_offset=250,
    )

    assert obligation.document_id == "POL-001"
    assert obligation.section_ref == "1.1"
    assert obligation.confidence == 0.95


def test_obligation_without_deadline():
    obligation = ObligationSchema(
        document_id="POL-002",
        section_ref="2.1",
        obligation_type="prohibition",
        wording=(
            "Employees must not disclose restricted "
            "compliance documents to unauthorized individuals."
        ),
        confidence=0.90,
        source_start_offset=200,
        source_end_offset=350,
    )

    assert obligation.deadline is None
    assert obligation.uncertainty is None


def test_confidence_must_be_between_zero_and_one():
    with pytest.raises(ValidationError):
        ObligationSchema(
            document_id="POL-001",
            section_ref="1.1",
            obligation_type="requirement",
            wording="Employees must submit reports.",
            confidence=1.5,
            source_start_offset=100,
            source_end_offset=200,
        )


def test_invalid_obligation_type_is_rejected():
    with pytest.raises(ValidationError):
        ObligationSchema(
            document_id="POL-001",
            section_ref="1.1",
            obligation_type="recommendation",
            wording="Employees should review their reports.",
            confidence=0.8,
            source_start_offset=100,
            source_end_offset=200,
        )


def test_invalid_source_offsets_are_rejected():
    with pytest.raises(ValidationError):
        ObligationSchema(
            document_id="POL-001",
            section_ref="1.1",
            obligation_type="requirement",
            wording="Employees must submit reports.",
            confidence=0.9,
            source_start_offset=200,
            source_end_offset=100,
        )


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        ObligationSchema(
            document_id="POL-001",
            section_ref="1.1",
            obligation_type="requirement",
            wording="Employees must submit reports.",
            confidence=0.9,
            source_start_offset=100,
            source_end_offset=200,
            unknown_field="unexpected value",
        )


def test_empty_wording_is_rejected():
    with pytest.raises(ValidationError):
        ObligationSchema(
            document_id="POL-001",
            section_ref="1.1",
            obligation_type="requirement",
            wording="",
            confidence=0.9,
            source_start_offset=100,
            source_end_offset=200,
        )
