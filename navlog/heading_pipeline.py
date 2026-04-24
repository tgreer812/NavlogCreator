from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .geo import normalize_heading


@dataclass(frozen=True)
class HeadingComputationInput:
    true_course_deg: float
    wind_correction_angle_deg: float
    variation_deg: float
    deviation_deg: float


@dataclass(frozen=True)
class HeadingComputationResult:
    true_course_deg: float
    true_heading_deg: float
    corrected_heading_deg: float


class WindCorrectionProvider(Protocol):
    def wind_correction_angle_deg(self, data: HeadingComputationInput) -> float:
        ...


class MagneticVariationProvider(Protocol):
    def variation_deg(self, data: HeadingComputationInput) -> float:
        ...


class CompassDeviationProvider(Protocol):
    def deviation_deg(self, data: HeadingComputationInput) -> float:
        ...


class ZeroWindCorrectionProvider:
    def wind_correction_angle_deg(self, data: HeadingComputationInput) -> float:
        return 0.0


class ZeroMagneticVariationProvider:
    def variation_deg(self, data: HeadingComputationInput) -> float:
        return 0.0


class ZeroCompassDeviationProvider:
    def deviation_deg(self, data: HeadingComputationInput) -> float:
        return 0.0


class InputWindCorrectionProvider:
    def wind_correction_angle_deg(self, data: HeadingComputationInput) -> float:
        return data.wind_correction_angle_deg


class InputMagneticVariationProvider:
    def variation_deg(self, data: HeadingComputationInput) -> float:
        return data.variation_deg


class InputCompassDeviationProvider:
    def deviation_deg(self, data: HeadingComputationInput) -> float:
        return data.deviation_deg


@dataclass(frozen=True)
class HeadingPipeline:
    wind: WindCorrectionProvider
    variation: MagneticVariationProvider
    deviation: CompassDeviationProvider

    def compute(self, data: HeadingComputationInput) -> HeadingComputationResult:
        tc = normalize_heading(data.true_course_deg)
        wca = self.wind.wind_correction_angle_deg(data)
        var = self.variation.variation_deg(data)
        dev = self.deviation.deviation_deg(data)

        true_heading = normalize_heading(tc + wca)
        corrected_heading = normalize_heading(true_heading - var - dev)
        return HeadingComputationResult(
            true_course_deg=tc,
            true_heading_deg=true_heading,
            corrected_heading_deg=corrected_heading,
        )


def default_heading_pipeline() -> HeadingPipeline:
    """Default prototype pipeline: all correction stages are currently no-op."""
    return HeadingPipeline(
        wind=ZeroWindCorrectionProvider(),
        variation=ZeroMagneticVariationProvider(),
        deviation=ZeroCompassDeviationProvider(),
    )


def input_backed_heading_pipeline() -> HeadingPipeline:
    """Pipeline that applies wind/variation from known inputs; deviation remains no-op."""
    return HeadingPipeline(
        wind=InputWindCorrectionProvider(),
        variation=InputMagneticVariationProvider(),
        deviation=InputCompassDeviationProvider(),
    )
