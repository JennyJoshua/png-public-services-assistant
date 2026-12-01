"""Project-scoped jurisdiction matching without inferring unknown source metadata."""
from __future__ import annotations

import re


def normalise_jurisdiction(value: str | None) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    normalised = re.sub(r"\s+", " ", value.strip().lower())
    normalised = re.sub(r"\bpng\b", "papua new guinea", normalised)
    normalised = re.sub(r"\s*,\s*", ", ", normalised)
    normalised = re.sub(r"\s*\(national\)\s*", "", normalised)
    return normalised.strip(" ,")


def jurisdiction_matches(expected: str, actual: str | None) -> bool | None:
    """Return None for unknown source jurisdiction; otherwise compare scope.

    A national PNG source may support a provincial PNG question. A
    province-limited source must not be treated as evidence for a national query.
    """
    expected_value = normalise_jurisdiction(expected)
    actual_value = normalise_jurisdiction(actual)
    if actual_value is None:
        return None
    if expected_value == actual_value:
        return True
    if expected_value == "papua new guinea":
        return False
    if actual_value == "papua new guinea" and expected_value and "papua new guinea" in expected_value:
        return True
    if expected_value and actual_value and expected_value.endswith(", " + actual_value):
        return True
    return False
