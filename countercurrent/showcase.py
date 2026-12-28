"""PokéStop Showcase scoring for WinCon.

The coefficients come from CONTEST_SETTINGS. The per-form height, weight and
size-class baselines come from the bundled Game Master snapshot. Community
calculators use the same reverse-engineered formula. CP is not an input.

Each regional or alternate form is scored against its own Pokédex height and
weight. Displayed height and weight are rounded, so a specimen score is a
range rather than a single exact integer.
"""
from __future__ import annotations

from functools import lru_cache
from math import isfinite
from pathlib import Path
import json

_ROOT = Path(__file__).resolve().parent.parent
_CATALOG_PATH = _ROOT / "data/reference/showcase_forms.json"

HEIGHT_POINTS = 800.0
WEIGHT_POINTS = 150.0
IV_POINTS = 50.0
IV_MAX = 45
XXL_BONUS = 7300 / 41
DISPLAY_HALF_STEP = 0.005


class ShowcaseError(ValueError):
    """Invalid Showcase input."""


def _finite_number(value, label):
    if type(value) is bool or type(value) not in (int, float) or not isfinite(value):
        raise ShowcaseError(f"{label} must be a finite number")
    return float(value)


def _optional_iv(value, label):
    if value is None or value == "":
        return None
    if type(value) is bool or type(value) not in (int, float) or int(value) != value:
        raise ShowcaseError(f"{label} must be a whole number")
    number = int(value)
    return number


@lru_cache(maxsize=1)
def load_catalog(path: str | None = None) -> dict:
    catalog_path = Path(path) if path else _CATALOG_PATH
    payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1 or not isinstance(payload.get("forms"), list):
        raise ShowcaseError("Showcase catalog is missing or unsupported")
    forms = {}
    for row in payload["forms"]:
        form_id = row.get("id")
        if not isinstance(form_id, str) or not form_id or form_id in forms:
            raise ShowcaseError("Showcase catalog has a missing or duplicate form id")
        for key in ("mean_height_m", "mean_weight_kg", "max_height_class", "max_weight_class"):
            _finite_number(row.get(key), key)
            if row[key] <= 0:
                raise ShowcaseError(f"{form_id} has a non-positive {key}")
        forms[form_id] = row
    payload = dict(payload)
    payload["forms_by_id"] = forms
    return payload


def catalog_payload() -> dict:
    catalog = load_catalog()
    return {
        "schema_version": catalog["schema_version"],
        "retrieved": catalog["retrieved"],
        "source": catalog["source"],
        "formula": catalog["formula"],
        "forms": catalog["forms"],
    }


def get_form(form_id: str) -> dict:
    if not isinstance(form_id, str) or not form_id.strip():
        raise ShowcaseError("Choose a species or form")
    form = load_catalog()["forms_by_id"].get(form_id.strip())
    if form is None:
        raise ShowcaseError("Unknown Showcase form")
    return form


def search_forms(query: str, *, limit: int = 12) -> list[dict]:
    text = (query or "").strip().lower()
    if not text:
        return []
    hits = []
    for row in load_catalog()["forms"]:
        haystack = " ".join(
            str(part) for part in (row["id"], row["name"], row.get("dex") or "", row.get("pokemon_id") or "", row.get("form") or "")
        ).lower()
        if text in haystack or text.replace(" ", "_") in row["id"]:
            hits.append(row)
            if len(hits) >= limit:
                break
    return hits


def _iv_sum(attack=None, defense=None, stamina=None, iv_total=None):
    attack = _optional_iv(attack, "Attack IV")
    defense = _optional_iv(defense, "Defense IV")
    stamina = _optional_iv(stamina, "Stamina IV")
    iv_total = _optional_iv(iv_total, "IV total")
    parts = (attack, defense, stamina)
    if iv_total is not None and any(part is not None for part in parts):
        raise ShowcaseError("Enter either Attack/Defense/Stamina IVs or one IV total")
    if iv_total is not None:
        if not 0 <= iv_total <= IV_MAX:
            raise ShowcaseError("IV total must be from 0 to 45")
        return iv_total, iv_total, False
    if all(part is None for part in parts):
        return 0, IV_MAX, True
    if any(part is None for part in parts):
        raise ShowcaseError("Enter all three IVs, one IV total, or leave IVs blank")
    if any(part < 0 or part > 15 for part in parts):
        raise ShowcaseError("Each IV must be from 0 to 15")
    total = attack + defense + stamina
    return total, total, False


def classify_xxl(form: dict, height_m: float, *, displayed: bool = True) -> dict:
    rule = form.get("xxl_rule") or "height"
    if rule == "always":
        return {"xxl": True, "suggested": True, "uncertain": False, "reason": "This size form is classified XXL."}
    if rule == "never":
        return {"xxl": False, "suggested": False, "uncertain": False, "reason": "This size form is not classified XXL."}
    threshold = float(form["xl_max_height_m"])
    if displayed:
        low = height_m - DISPLAY_HALF_STEP
        high = height_m + DISPLAY_HALF_STEP
        definitely = low > threshold
        impossible = high <= threshold
        uncertain = not definitely and not impossible
        suggested = height_m > threshold or (uncertain and height_m >= threshold)
        return {
            "xxl": suggested,
            "suggested": suggested,
            "uncertain": uncertain,
            "reason": (
                "Displayed height is close to the XXL boundary; confirm the in-game size tag."
                if uncertain else
                "Suggested from height compared with this form's XXL threshold."
            ),
        }
    xxl = height_m > threshold
    return {"xxl": xxl, "suggested": xxl, "uncertain": False, "reason": "Classified from exact height."}


def _component_scores(form: dict, height_m: float, weight_kg: float, iv_sum: int, xxl: bool) -> dict:
    scaled_height = (height_m / form["mean_height_m"]) / form["max_height_class"]
    scaled_weight = (weight_kg / form["mean_weight_kg"]) / form["max_weight_class"]
    scaled_ivs = iv_sum / IV_MAX
    height_points = scaled_height * HEIGHT_POINTS
    weight_points = scaled_weight * WEIGHT_POINTS
    iv_points = scaled_ivs * IV_POINTS
    xxl_points = XXL_BONUS if xxl else 0.0
    total = height_points + weight_points + iv_points + xxl_points
    return {
        "scaled_height": scaled_height,
        "scaled_weight": scaled_weight,
        "scaled_ivs": scaled_ivs,
        "height_points": height_points,
        "weight_points": weight_points,
        "iv_points": iv_points,
        "xxl_points": xxl_points,
        "total": total,
        "displayed_total": int(round(total)),
    }


def score_specimen(form_id: str, height_m, weight_kg, *, attack=None, defense=None,
                   stamina=None, iv_total=None, xxl=None, label: str | None = None) -> dict:
    form = get_form(form_id)
    height = _finite_number(height_m, "Height")
    weight = _finite_number(weight_kg, "Weight")
    if height <= 0 or weight <= 0:
        raise ShowcaseError("Height and weight must be greater than zero")
    iv_low, iv_high, ivs_unknown = _iv_sum(attack, defense, stamina, iv_total)
    suggestion = classify_xxl(form, height, displayed=True)
    if xxl is None:
        xxl_flag = suggestion["xxl"]
        xxl_source = "suggested"
    else:
        if type(xxl) is not bool:
            raise ShowcaseError("XXL must be true, false, or omitted")
        xxl_flag = xxl
        xxl_source = "manual"

    midpoint = _component_scores(form, height, weight, iv_low if not ivs_unknown else 0, xxl_flag)
    if ivs_unknown:
        midpoint_iv = _component_scores(form, height, weight, 0, xxl_flag)
        midpoint_high_iv = _component_scores(form, height, weight, IV_MAX, xxl_flag)
        midpoint = dict(midpoint_iv)
        midpoint["iv_points"] = None
        midpoint["total"] = None
        midpoint["displayed_total"] = None
        midpoint["iv_points_range"] = [0.0, IV_POINTS]
        midpoint["total_range_without_rounding"] = [midpoint_iv["total"], midpoint_high_iv["total"]]

    heights = [max(height - DISPLAY_HALF_STEP, 1e-9), height + DISPLAY_HALF_STEP]
    weights = [max(weight - DISPLAY_HALF_STEP, 1e-9), weight + DISPLAY_HALF_STEP]
    iv_values = [iv_low, iv_high]
    xxl_values = [xxl_flag]
    if xxl is None and suggestion["uncertain"]:
        xxl_values = [False, True]

    totals = []
    for sample_height in heights:
        for sample_weight in weights:
            for sample_iv in iv_values:
                for sample_xxl in xxl_values:
                    totals.append(_component_scores(form, sample_height, sample_weight, sample_iv, sample_xxl)["total"])
    low, high = min(totals), max(totals)
    return {
        "label": label or form["name"],
        "form": {
            "id": form["id"],
            "name": form["name"],
            "dex": form.get("dex"),
            "mean_height_m": form["mean_height_m"],
            "mean_weight_kg": form["mean_weight_kg"],
            "max_height_class": form["max_height_class"],
            "max_weight_class": form["max_weight_class"],
            "xl_max_height_m": form["xl_max_height_m"],
            "xxl_rule": form.get("xxl_rule") or "height",
        },
        "inputs": {
            "height_m": height,
            "weight_kg": weight,
            "attack": attack,
            "defense": defense,
            "stamina": stamina,
            "iv_total": None if ivs_unknown else iv_low,
            "ivs_unknown": ivs_unknown,
            "xxl": xxl_flag,
            "xxl_source": xxl_source,
        },
        "xxl_suggestion": suggestion,
        "breakdown": midpoint,
        "score_range": {
            "low": low,
            "high": high,
            "displayed_low": int(round(low)),
            "displayed_high": int(round(high)),
            "height_half_step_m": DISPLAY_HALF_STEP,
            "weight_half_step_kg": DISPLAY_HALF_STEP,
        },
        "notes": [
            "Score uses this form's own mean height and weight.",
            "CP is not part of the Showcase score.",
            "The game displays height and weight rounded to two decimals, so the exact score sits inside the reported range.",
        ],
    }


def compare_specimens(form_id: str, copies: list) -> dict:
    if not isinstance(copies, list) or len(copies) < 1:
        raise ShowcaseError("Add at least one copy to score")
    if len(copies) > 12:
        raise ShowcaseError("Compare at most 12 copies at a time")
    scored = []
    for index, copy in enumerate(copies, start=1):
        if type(copy) is not dict:
            raise ShowcaseError("Each copy must be an object")
        scored.append(score_specimen(
            form_id,
            copy.get("height_m"),
            copy.get("weight_kg"),
            attack=copy.get("attack"),
            defense=copy.get("defense"),
            stamina=copy.get("stamina"),
            iv_total=copy.get("iv_total"),
            xxl=copy.get("xxl"),
            label=copy.get("label") or f"Copy {index}",
        ))
    ranked = sorted(
        scored,
        key=lambda row: (
            -(row["breakdown"]["total"] if row["breakdown"]["total"] is not None else row["score_range"]["high"]),
            -row["score_range"]["high"],
        ),
    )
    winner = ranked[0]
    ties = [
        row["label"] for row in ranked[1:]
        if row["score_range"]["low"] <= winner["score_range"]["high"]
        and winner["score_range"]["low"] <= row["score_range"]["high"]
    ]
    definite = not ties
    return {
        "form_id": form_id,
        "copies": scored,
        "ranked_labels": [row["label"] for row in ranked],
        "winner_label": winner["label"] if definite or len(scored) == 1 else None,
        "possible_flip": bool(ties),
        "flip_against": ties,
        "summary": (
            f"{winner['label']} has the higher estimated score."
            if definite or len(scored) == 1 else
            f"{winner['label']} leads on the entered values, but rounding or unknown IVs could still change the order against {', '.join(ties)}."
        ),
    }


def score_request(payload: dict) -> dict:
    if type(payload) is not dict:
        raise ShowcaseError("Showcase score request must be an object")
    form_id = payload.get("form_id")
    copies = payload.get("copies")
    if copies is None:
        copies = [payload]
    return compare_specimens(form_id, copies)
