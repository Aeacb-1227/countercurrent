"""Source-wide public move options, independent of an opponent's equipment."""
from research_engine.public_energy import PublicMoveOptions
from research_engine.public_combat import PublicCombatOptions
from research_engine.battle_state_core import Move
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from functools import lru_cache
from math import floor, sqrt

from .legality import modeled_acquisition_minima


@lru_cache(maxsize=4096)
def _stat_bounds(base, level_floor, cp_cap, maximum_level, cpms, min_ivs=(0, 0, 0)):
    """Enclose every IV and half-level, including underpowered specimens.

    CP increases with each IV. The largest value of one stat at each level
    therefore occurs with the other two IVs at their floors. Enumerating the
    allowed IVs for that stat is sufficient without a reference opponent.
    """
    low = int((level_floor - 1) * 2)
    high = int((maximum_level - 1) * 2)
    if (level_floor * 2 != int(level_floor * 2) or low < 0 or high >= len(cpms) or low > high):
        return None
    def stats(ivs, cpm):
        a, d, h = (v + iv for v, iv in zip(base, ivs))
        return (max(10, floor(a * sqrt(d) * sqrt(h) * cpm * cpm / 10)),
                a * cpm, d * cpm, max(10, floor(h * cpm)))
    minimum = stats(min_ivs, cpms[low])
    if cp_cap is not None and minimum[0] > cp_cap:
        return None
    maxima = list(minimum[1:])
    for cpm in cpms[low:high + 1]:
        for slot in range(3):
            for iv in range(min_ivs[slot], 16):
                ivs = list(min_ivs)
                ivs[slot] = iv
                result = stats(ivs, cpm)
                if cp_cap is None or result[0] <= cp_cap:
                    maxima[slot] = max(maxima[slot], result[slot + 1])
    return tuple((minimum[i + 1], maxima[i]) for i in range(3))


def public_move_options(catalog, species_id):
    """Overinclude source-declared dynamic/Mega alternatives; never infer gear.

    Source coverage is not live availability certification. Missing/malformed
    options return unknown to the policy instead of creating a safe window.
    """
    species = catalog.species.get(species_id)
    if species is None:
        return None
    forms = [species]
    change = species.get('formChange', {})
    if type(change) is not dict:
        return None
    for key in ('alternativeFormId', 'defaultFormId'):
        other = catalog.species.get(change.get(key))
        if other is not None and other not in forms:
            forms.append(other)
    fast_ids = sorted({mid for form in forms for mid in form.get('fastMoves', ())})
    charge_ids = sorted({mid for form in forms for key in ('chargedMoves', 'extraChargedMoves')
                         for mid in form.get(key, ())})
    try:
        fast = tuple((mid, catalog.moves[mid]['energyGain'], catalog.moves[mid]['turns'])
                     for mid in fast_ids)
        # Zero-energy instant special effects are not charged-action choices.
        charged = tuple((mid, catalog.moves[mid]['energy']) for mid in charge_ids
                        if catalog.moves[mid].get('energy', 0) > 0)
        return PublicMoveOptions(species_id, fast, charged)
    except (KeyError, TypeError, ValueError):
        return None


def public_combat_options(catalog, species_id, cpms, ruleset):
    """Public source bounds, independent of an opposing Build/SideState.

    Source attacks remain hypotheses. Unknown dynamic routes return unknown.
    Mega envelopes include the ruleset's effective-level bonus and all source
    Mega multipliers, without using the hidden opponent's selected Mega level.
    """
    species = catalog.species.get(species_id)
    if species is None:
        return None
    if species.get('formChange') and species_id not in {'mimikyu', 'cramorant', 'morpeko_full_belly'}:
        return None
    options = public_move_options(catalog, species_id)
    if options is None:
        return None
    try:
        base = tuple(species['baseStats'][key] for key in ('atk', 'def', 'hp'))
        supermega = 'supermega' in species.get('tags', ()) and ruleset['mega_allowed']
        bonus = ruleset['mega_supermax_battle_level_bonus'] if supermega else 0
        level_floor, min_ivs = modeled_acquisition_minima(
            species, ruleset.get("eligibility_mode", "source_released"))
        bounds = _stat_bounds(base, level_floor, ruleset['cp_cap'],
                              ruleset['maximum_level'] + bonus, tuple(cpms), min_ivs)
        if bounds is None:
            return None
        fast = tuple(Move.from_gm(catalog.moves[mid]) for mid, *_ in options.fast)
        charged = tuple(Move.from_gm(catalog.moves[mid]) for mid, *_ in options.charged)
        return PublicCombatOptions(species_id, *bounds, fast, charged,
            shadow='shadow' in species.get('tags', ()),
            mega_multiplier_range=(MEGA_BONUS[0], MEGA_BONUS[-1]) if supermega else (1., 1.),
            regular_charged_slots=(None if species.get('formChange') or species_id == 'morpeko_full_belly'
                                   else species.get('maximumChargedSlots', 2)))
    except (KeyError, TypeError, ValueError):
        return None
