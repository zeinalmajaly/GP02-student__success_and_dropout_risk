"""Outcome-based reporting policy for original model predictions."""

from collections.abc import Mapping
from math import isfinite
from types import MappingProxyType


RISK_LEVEL_BY_OUTCOME = MappingProxyType({
    "Dropout": "High",
    "Enrolled": "Medium",
    "Graduate": "Low",
})
NOT_ASSESSED = "Not assessed"
PROBABILITY_SUM_TOLERANCE = 0.001


def validate_probabilities(probabilities: Mapping[str, float]) -> None:
    """Require the complete labeled vector without coercing or clipping values."""
    if not isinstance(probabilities, Mapping) or probabilities.keys() != RISK_LEVEL_BY_OUTCOME.keys():
        raise ValueError("Probabilities must be provided for Dropout, Enrolled, and Graduate.")
    for value in probabilities.values():
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not 0 <= value <= 1 or not isfinite(value)):
            raise ValueError("Each outcome probability must be finite and between 0 and 1.")
    total = sum(probabilities[label] for label in RISK_LEVEL_BY_OUTCOME)
    if not 1 - PROBABILITY_SUM_TOLERANCE <= total <= 1 + PROBABILITY_SUM_TOLERANCE:
        raise ValueError("Outcome probabilities must sum to 1.")


def determine_risk_level(
    predicted_outcome: str | None, probabilities: Mapping[str, float] | None
) -> str:
    """Return the stored class's group, or Not assessed only for an absent prediction."""
    if predicted_outcome is None and probabilities is None:
        return NOT_ASSESSED
    if not isinstance(predicted_outcome, str) or predicted_outcome not in RISK_LEVEL_BY_OUTCOME:
        raise ValueError("Unknown predicted outcome.")
    if probabilities is None:
        raise ValueError("Missing prediction probabilities.")
    validate_probabilities(probabilities)
    return RISK_LEVEL_BY_OUTCOME[predicted_outcome]
