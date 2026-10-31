"""Choose which committed charged moves are visible in the current public phase.

This is an action constraint, not a damage, shield-intent, or survival forecast.
The shielded subset is used while public shields remain, Disguise is intact, or
no living target is present. Otherwise the open subset is used. The named
policy still chooses among only those moves.
"""


def uses_shielded_moves(shields, disguise_intact, opponent_alive):
    if type(shields) is not int or shields < 0:
        raise ValueError('shields must be a nonnegative integer')
    if type(disguise_intact) is not bool or type(opponent_alive) is not bool:
        raise ValueError('disguise and living-target flags must be booleans')
    # Match the public rule already used by typed-pressure charge selection:
    # shields, intact Disguise, or no living target. This is a declared
    # hypothesis, not a claim that Disguise and a shield are the same decision.
    return shields > 0 or disguise_intact or not opponent_alive


def active_allowlists(commitment, *, shields, disguise_intact, opponent_alive):
    if (type(commitment) is not tuple or len(commitment) != 3 or
            any(type(row) is not tuple or len(row) != 2 or
                any(type(part) is not tuple or not part for part in row) for row in commitment)):
        raise ValueError('charge phases must be three shielded/open move pairs')
    index = 0 if uses_shielded_moves(shields, disguise_intact, opponent_alive) else 1
    return tuple(row[index] for row in commitment)
