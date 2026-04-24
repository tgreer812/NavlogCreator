import pytest

from navlog.heading_pipeline import (
    HeadingComputationInput,
    default_heading_pipeline,
    input_backed_heading_pipeline,
)


def test_default_pipeline_returns_true_course_as_corrected_heading() -> None:
    pipeline = default_heading_pipeline()
    result = pipeline.compute(
        HeadingComputationInput(
            true_course_deg=241.0,
            wind_correction_angle_deg=7.0,
            variation_deg=-10.0,
            deviation_deg=2.0,
        )
    )

    # Prototype pipeline stages are no-op placeholders.
    assert result.true_course_deg == pytest.approx(241.0, abs=0.1)
    assert result.true_heading_deg == pytest.approx(241.0, abs=0.1)
    assert result.corrected_heading_deg == pytest.approx(241.0, abs=0.1)


def test_input_backed_pipeline_applies_wind_and_variation() -> None:
    pipeline = input_backed_heading_pipeline()
    result = pipeline.compute(
        HeadingComputationInput(
            true_course_deg=250.0,
            wind_correction_angle_deg=3.0,
            variation_deg=-10.0,
            deviation_deg=0.0,
        )
    )

    # TH = TC + WCA, CH = TH - variation - deviation.
    assert result.true_heading_deg == pytest.approx(253.0, abs=0.1)
    assert result.corrected_heading_deg == pytest.approx(263.0, abs=0.1)


def test_pipeline_normalizes_wraparound_headings() -> None:
    pipeline = input_backed_heading_pipeline()
    result = pipeline.compute(
        HeadingComputationInput(
            true_course_deg=359.0,
            wind_correction_angle_deg=5.0,
            variation_deg=10.0,
            deviation_deg=0.0,
        )
    )

    assert result.true_heading_deg == pytest.approx(4.0, abs=0.1)
    assert result.corrected_heading_deg == pytest.approx(354.0, abs=0.1)
