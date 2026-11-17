"""Measured animation durations and an independent real-time switch clock.

The owner confirmed charge/fast ordering and supplied GBL footage measurements.
These durations are MEASURED, not official Niantic totals or Game Master turns.
The full trajectory still needs independent replay validation. The historical
ElapsedClockModel below remains an explicitly synthetic sensitivity comparator.
"""
from __future__ import annotations

from dataclasses import dataclass

PVP_TURN_MS = 500
SWITCH_COOLDOWN_MS = 45_000

# Seconds. MEASURED, not official: owner's GBL footage, six clean charged
# sequences (button fade-out -> return), 9.60–10.60 s, mean 10.17 s, +/-0.2 s
# measurement error. The owner selected 10.0 s as the shared model default.
CHARGED_ANIMATION_DURATION = 10.0
# Seconds. MEASURED, not official: two Morpeko sequences added 3.1–3.9 s.
# Owner-confirmed rule applies this separate increment to each actual form change.
FORM_CHANGE_ANIMATION_DURATION = 3.5
ANIMATION_MEASUREMENT_SOURCES = (
    "https://youtube.com/watch?v=HwKoCakHPrk",
    "https://youtube.com/watch?v=IN9bGLpgph4",
)
# Owner decision 2026-11-16 ("look it up ... find the average of the timing
# and lock it in"): every in-battle form change, INCLUDING Minior Meteor->Core,
# uses FORM_CHANGE_ANIMATION_DURATION. No Minior-specific footage measurement
# was found. Locked estimate = mean of the four available estimates
# (5.0 + 3.5 + 3.0 + 3.0) / 4 = 3.625 s, rounded to the 0.5 s PvP turn grid
# -> 3.5 s, which also equals the only footage-measured mean (Morpeko).
FORM_CHANGE_ESTIMATE_INPUTS = (
    {"seconds": 5.0, "kind": "source_model_value",
     "source": "PvPoke gamemaster minior_meteor formChange.animationTime=5000 (data/pvpoke/gamemaster.json)"},
    {"seconds": 3.5, "kind": "owner_footage_measurement_mean_morpeko_3.1_to_3.9",
     "source": "https://youtube.com/watch?v=HwKoCakHPrk ; https://youtube.com/watch?v=IN9bGLpgph4"},
    {"seconds": 3.0, "kind": "community_anecdote_morpeko",
     "source": "https://www.reddit.com/r/PokemonGOBattleLeague/comments/1ny73eh/"},
    {"seconds": 3.0, "kind": "owner_estimate_minior",
     "source": "David, 2026-11-16 chat: 'likely done by three seconds'"},
)
FORM_CHANGE_ESTIMATE_METHOD = "mean_of_inputs_rounded_to_0.5s_turn_grid"
CHARGED_ANIMATION_RANGE_MS = (9600, 10600)
FORM_CHANGE_ANIMATION_RANGE_MS = (3100, 3900)


@dataclass(frozen=True)
class AnimationTimingModel:
    """Configurable sensitivity within the owner-provided measured ranges."""
    charged_duration_ms: int = int(CHARGED_ANIMATION_DURATION * 1000)
    form_change_duration_ms: int = int(FORM_CHANGE_ANIMATION_DURATION * 1000)

    def __post_init__(self):
        for name, bounds in (("charged_duration_ms", CHARGED_ANIMATION_RANGE_MS),
                             ("form_change_duration_ms", FORM_CHANGE_ANIMATION_RANGE_MS)):
            value = getattr(self, name)
            if type(value) is not int or not bounds[0] <= value <= bounds[1]:
                raise ValueError(f"{name} must be integer milliseconds within measured range {bounds}")

    def as_dict(self) -> dict:
        return {"charged_duration_ms": self.charged_duration_ms,
                "form_change_duration_ms": self.form_change_duration_ms}


@dataclass(frozen=True)
class AnimationTime:
    known_ms: int = 0
    charged_animations: int = 0
    form_changes: int = 0

    def __post_init__(self):
        for name in ("known_ms", "charged_animations", "form_changes"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 0:
                raise ValueError("Animation time requires nonnegative integer terms")

    def plus(self, other: "AnimationTime") -> "AnimationTime":
        return AnimationTime(self.known_ms + other.known_ms,
                             self.charged_animations + other.charged_animations,
                             self.form_changes + other.form_changes)

    def total_ms(self, model: AnimationTimingModel = AnimationTimingModel()) -> int:
        return (self.known_ms + self.charged_animations * model.charged_duration_ms
                + self.form_changes * model.form_change_duration_ms)

    @property
    def sensitivity_range_ms(self) -> tuple[int, int]:
        return tuple(self.known_ms + self.charged_animations * charged + self.form_changes * form
                     for charged, form in zip(CHARGED_ANIMATION_RANGE_MS, FORM_CHANGE_ANIMATION_RANGE_MS))

    def as_dict(self, model: AnimationTimingModel = AnimationTimingModel()) -> dict:
        return {"known_ms": self.known_ms, "charged_animations": self.charged_animations,
                "form_changes": self.form_changes, "total_ms": self.total_ms(model),
                "sensitivity_range_ms": list(self.sensitivity_range_ms)}


@dataclass(frozen=True)
class AnimationSwitchClock:
    initial_ms: int = 0
    elapsed: AnimationTime = AnimationTime()
    timing_model: AnimationTimingModel = AnimationTimingModel()

    def __post_init__(self):
        if type(self.initial_ms) is not int or self.initial_ms < 0:
            raise ValueError("Switch cooldown requires nonnegative integer milliseconds")
        if not isinstance(self.elapsed, AnimationTime) or not isinstance(self.timing_model, AnimationTimingModel):
            raise ValueError("Switch clock requires animation counts and a measured timing model")

    def advance(self, elapsed: AnimationTime) -> "AnimationSwitchClock":
        return AnimationSwitchClock(self.initial_ms, self.elapsed.plus(elapsed), self.timing_model)

    @property
    def remaining_ms(self) -> int:
        return max(0, self.initial_ms - self.elapsed.total_ms(self.timing_model))

    @property
    def ready(self) -> bool:
        return self.remaining_ms == 0

    @property
    def remaining_range_ms(self) -> tuple[int, int]:
        low, high = self.elapsed.sensitivity_range_ms
        return max(0, self.initial_ms - high), max(0, self.initial_ms - low)

    def as_dict(self) -> dict:
        low, high = self.remaining_range_ms
        return {"initial_ms": self.initial_ms, "elapsed": self.elapsed.as_dict(self.timing_model),
                "remaining_ms": self.remaining_ms, "ready": self.ready,
                "remaining_range_ms": [low, high], "switch_readiness_sensitive": low == 0 < high}


def animation_timing_report(elapsed: AnimationTime | None = None,
                            model: AnimationTimingModel = AnimationTimingModel()) -> dict:
    counts_known = elapsed is not None
    elapsed = AnimationTime() if elapsed is None else elapsed
    return {
        "model": "owner_measured_shared_animation_clock",
        "mechanics_basis": "owner_confirmed_R5_addendum",
        "duration_evidence_label": "MEASURED",
        "measurement_sources": list(ANIMATION_MEASUREMENT_SOURCES),
        "duration_evidence": {name: {"label": "MEASURED", "official": False,
                                    "sources": list(ANIMATION_MEASUREMENT_SOURCES)}
                              for name in ("CHARGED_ANIMATION_DURATION", "FORM_CHANGE_ANIMATION_DURATION")},
        "selected_setting": "owner_default" if model == AnimationTimingModel() else "measured_range_sensitivity",
        "official_total_published": False,
        "charged_animation_duration_ms": model.charged_duration_ms,
        "charged_animation_range_ms": list(CHARGED_ANIMATION_RANGE_MS),
        "charged_measurement_sequences": 6,
        "charged_measurement_mean_ms": 10170,
        "measurement_error_ms": 200,
        "form_change_animation_duration_ms": model.form_change_duration_ms,
        "form_change_animation_range_ms": list(FORM_CHANGE_ANIMATION_RANGE_MS),
        "form_measurement_sequences": 2,
        "form_change_applies_to": "every_actual_in_battle_form_change_including_minior",
        "form_change_estimate": {"locked_ms": int(FORM_CHANGE_ANIMATION_DURATION * 1000),
                                 "method": FORM_CHANGE_ESTIMATE_METHOD,
                                 "inputs": [dict(x) for x in FORM_CHANGE_ESTIMATE_INPUTS],
                                 "minior_specific_measurement_found": False},
        "measurement_provenance": "owner_provided_footage_measurements_not_independently_remeasured",
        "live_timing_verified": False,
        "depends_on_measured_durations": not counts_known or bool(elapsed.charged_animations or elapsed.form_changes),
        "event_counts_known": counts_known,
        "elapsed": elapsed.as_dict(model),
        "blocking_issue": "https://github.com/Aeacb-1227/countercurrent/issues/119",
        "limitation": "Timing-dependent results use measured defaults; rerun the measured ranges for sensitivity. Full independent replay parity remains unverified.",
    }


def _nonnegative_milliseconds(value: int, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer number of milliseconds")
    return value


def projected_switch_turns(remaining_ms: int) -> int:
    """A UI/backwards-compatible projection, not the authoritative clock."""
    _nonnegative_milliseconds(remaining_ms, "remaining_ms")
    return (remaining_ms + PVP_TURN_MS - 1) // PVP_TURN_MS


def advance_switch_clock(remaining_ms: int, elapsed_ms: int) -> int:
    _nonnegative_milliseconds(remaining_ms, "remaining_ms")
    _nonnegative_milliseconds(elapsed_ms, "elapsed_ms")
    return max(0, remaining_ms - elapsed_ms)


@dataclass(frozen=True)
class ElapsedClockModel:
    """Explicit extra elapsed time per *resolved* Charged Attack.

    Every action turn already contributes 500 ms. `extra_ms_per_charge` is
    additional real time spent on its full sequence (including any shield UI)
    *beyond* that action turn, not the total wall duration. Two actually
    resolved CMP Charged Attacks receive two increments; a cancelled second
    attack does not. This is a modeled assumption until replay-validated.

    `evidence_basis` is descriptive and cannot promote any battle to a
    validated real-world prediction.
    """
    extra_ms_per_charge: int
    evidence_basis: str = "synthetic_sensitivity"
    source_id: str | None = None

    def __post_init__(self):
        _nonnegative_milliseconds(self.extra_ms_per_charge, "extra_ms_per_charge")
        if self.extra_ms_per_charge > 120_000:
            raise ValueError("extra_ms_per_charge exceeds supported bounded research range")
        if self.evidence_basis not in ("synthetic_sensitivity", "timestamped_trace_pending_review"):
            raise ValueError("Unsupported real-time evidence basis")
        if (self.source_id is not None and
                (type(self.source_id) is not str or not self.source_id.strip())):
            raise ValueError("source_id must be nonempty if provided")
        if self.evidence_basis == "timestamped_trace_pending_review" and self.source_id is None:
            raise ValueError("Trace-based duration requires a source_id")

    def elapsed_ms(self, resolved_charges: int = 0) -> int:
        if type(resolved_charges) is not int or resolved_charges < 0 or resolved_charges > 2:
            raise ValueError("Expected 0..2 resolved Charged Attacks in one PvP turn")
        return PVP_TURN_MS + resolved_charges * self.extra_ms_per_charge
