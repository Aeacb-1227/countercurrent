"""Shape checks for observed-evidence JSONL fields.

Lists are converted to immutable tuples only AFTER verifying that the source
actually supplied a JSON array. A string is not a sequence of revealed moves
or Pokémon; treating individual characters as observations corrupts evidence.
"""
from __future__ import annotations


def require_json_array(value, field: str) -> tuple:
    if type(value) is not list:
        raise ValueError(f"{field} must be a JSON array, not a string or object")
    return tuple(value)


def validate_evidence_bounds(*, max_age_days: int,
                             rating_min: int | None = None,
                             rating_max: int | None = None) -> None:
    """Reject invalid evidence windows instead of silently changing samples.

    Python bool is an int subclass: True must never mean one day / one Elo.
    A model trained on the wrong scope can look plausible while being invalid.
    """
    if type(max_age_days) is not int or max_age_days < 0:
        raise ValueError("Invalid evidence max_age_days")
    for bound in (rating_min, rating_max):
        if bound is not None and (type(bound) is not int or
                                  not 0 <= bound <= 5000):
            raise ValueError("Invalid evidence rating bounds")
    if rating_min is not None and rating_max is not None and rating_min > rating_max:
        raise ValueError("Invalid evidence rating bounds")
