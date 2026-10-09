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
