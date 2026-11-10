"""Pinned PvPoke damage scalars.

Transcribed from ``DamageCalculator.js`` at PvPoke commit
``c15fb6f7e8613169740d904d6f96baa1824de480``, the commit named by
``data/pvpoke/review-2026-10-12.json``. The checked-in Game Master is the
later promotion in ``data/pvpoke/review-2026-10-31.json``. That promotion
did not replace these damage constants:

https://github.com/pvpoke/pvpoke/blob/c15fb6f7e8613169740d904d6f96baa1824de480/src/js/battle/DamageCalculator.js

``Pokemon.js`` in that commit applies ``DamageMultiplier.STAB`` from
``getStab`` and multiplies raw Attack/Defense by ``SHADOW_ATK`` /
``SHADOW_DEF`` at damage time. Mega Levels 1–4 index
``MEGA_BONUS[megaLevel - 1]``.

These are PvPoke's published single-precision constants. They are not a
Niantic server capture and do not certify live 2026 battle parity.
"""

PVP_BONUS = 1.2999999523162841796875
SUPER_EFFECTIVE = 1.60000002384185791015625
RESISTED = 0.625
DEEP_RESISTED = 0.390625
STAB = 1.2000000476837158203125
SHADOW_ATTACK = 1.2
SHADOW_DEFENSE = 0.83333331
# DamageCalculator multiplies by this constant before the PvP bonus. It is not
# a Game Master field. 0.5 is the value in that file, not a rounded guess.
DAMAGE_WINDOW = 0.5
# Index 0 is Mega Level 1.
MEGA_BONUS = (
    1.0,
    1.10000002384185791015625,
    1.2000000476837158203125,
    1.2999999523162841796875,
)
