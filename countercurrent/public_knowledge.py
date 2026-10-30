"""Source-wide public move options, independent of an opponent's equipment."""
from research_engine.public_energy import PublicMoveOptions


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
