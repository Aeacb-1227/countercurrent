"""Single Pokémon GO type chart used by damage and coverage.

The pinned Game Master stores each move's type and each species' types. It does
not store this matchup table. The table below is the chart already used by the
battle core, kept in one place so the two copies cannot drift. Every attacking
type and every species type in the Game Master is checked against these keys.

Relationships are the main-series chart. Immunities are the GO deep resistance
(0.390625), not a true miss. Numeric multipliers live in
``pinned_pvpoke_scalars`` because they are PvPoke damage constants, not this
table of which types hit which.
"""
from __future__ import annotations

from types import MappingProxyType

TYPES = (
    "normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison",
    "ground", "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark",
    "steel", "fairy",
)


def _freeze(chart):
    # Cached damage relies on the same type relationships for every lookup.
    return MappingProxyType({attack: frozenset(defenders) for attack, defenders in chart.items()})


# attack type -> defender types that take super-effective damage
SUPER = _freeze({
    "normal": set(),
    "fire": {"grass", "ice", "bug", "steel"},
    "water": {"fire", "ground", "rock"},
    "electric": {"water", "flying"},
    "grass": {"water", "ground", "rock"},
    "ice": {"grass", "ground", "flying", "dragon"},
    "fighting": {"normal", "ice", "rock", "dark", "steel"},
    "poison": {"grass", "fairy"},
    "ground": {"fire", "electric", "poison", "rock", "steel"},
    "flying": {"grass", "fighting", "bug"},
    "psychic": {"fighting", "poison"},
    "bug": {"grass", "psychic", "dark"},
    "rock": {"fire", "ice", "flying", "bug"},
    "ghost": {"psychic", "ghost"},
    "dragon": {"dragon"},
    "dark": {"psychic", "ghost"},
    "steel": {"ice", "rock", "fairy"},
    "fairy": {"fighting", "dragon", "dark"},
})

# attack type -> defender types that resist
RESIST = _freeze({
    "normal": {"rock", "steel"},
    "fire": {"fire", "water", "rock", "dragon"},
    "water": {"water", "grass", "dragon"},
    "electric": {"electric", "grass", "dragon"},
    "grass": {"fire", "grass", "poison", "flying", "bug", "dragon", "steel"},
    "ice": {"fire", "water", "ice", "steel"},
    "fighting": {"poison", "flying", "psychic", "bug", "fairy"},
    "poison": {"poison", "ground", "rock", "ghost"},
    "ground": {"grass", "bug"},
    "flying": {"electric", "rock", "steel"},
    "psychic": {"psychic", "steel"},
    "bug": {"fire", "fighting", "poison", "flying", "ghost", "steel", "fairy"},
    "rock": {"fighting", "ground", "steel"},
    "ghost": {"dark"},
    "dragon": {"steel"},
    "dark": {"fighting", "dark", "fairy"},
    "steel": {"fire", "water", "electric", "steel"},
    "fairy": {"fire", "poison", "steel"},
})

# attack type -> defender types that take the immunity-style deep resistance
DEEP = _freeze({
    "normal": {"ghost"},
    "electric": {"ground"},
    "fighting": {"ghost"},
    "poison": {"steel"},
    "ground": {"flying"},
    "psychic": {"dark"},
    "ghost": {"normal"},
    "dragon": {"fairy"},
})
