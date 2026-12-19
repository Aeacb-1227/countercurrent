# Generated Mega profile coverage

The default source pool now includes Mega Levels 1, 2, 3 and 4 for every
source-declared supported automatic extra attack. Previously it included only
the implicit reference Level 3 and Level 4, even though exact builds accepted
all four. This repairs issue #112's missing generated dimension.

The reference Level 3 keeps its existing omitted `mega_level` identity; explicit
Level 3 remains accepted for submitted builds. Generation never adds a duplicate
explicit Level 3. Ordinary Mega forms without a level-dependent automatic
attack retain their existing single profile.

`census[].mega_profile_coverage` exposes generated and modelable levels. Source
counts include four attack-strength profiles, and Master discovery crosses them
with the existing level-50/reference and level-51 buddy profiles. Team limits,
source release checks, exact supplied stats, capped-Mega scaling hypothesis,
frozen commitments and separate extra attack slots retain their contracts.

Regression coverage includes every supported Mega format, a fully resolved
fixed-three-member search with all four profiles, distinct pinned multipliers,
cache reuse and frozen evaluation preserving the selected exact Mega level.
These are software/source checks, not independently recorded game parity.

## Public threat estimates

In Mega Master, the level ceiling for opposing Attack, Defense and HP is 51,
including the Best Buddy boost. Mega Level 4 still boosts the Mega+ attack.
Only capped Mega rulesets grant the modeled two extra battle levels before
the CP cap applies. See the [Master League correction](MEGA_INTEGRATION_2026-10-30.md).

The Daydream regression in [test_public_combat_knowledge.py](../tests/test_public_combat_knowledge.py)
checks the upper bounds for every released Super Mega form. In its 3v3 battle,
four Bubbles leave Groudon at 132 HP. At 44 energy, Mega Greninja could throw
Hydro Cannon for at most 130 damage. The former level-53 estimate gave 132,
so the public threat policy spent a shield on turn 13. Saving that shield
changes the simulated loss to a win.
