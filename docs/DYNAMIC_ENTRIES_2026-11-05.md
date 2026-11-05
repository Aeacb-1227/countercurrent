# Dynamic battle-entry completion

Aegislash Shield and Minior Core now enter complete-team experiments, source
discovery, equipment masks, observable policies and frozen execution. The earlier
Cramorant, Mimikyu and Morpeko routes remain in place. Battle-only Blade, Meteor,
Busted, Gulping/Gorging and Hangry forms remain excluded as starting builds.

## Reviewed source contract

The mechanics reference is PvPoke commit
`6477226670913974993c1f7c936331d55cd7d893`:

- [Pokemon.js: changeForm / getFormStats](https://github.com/pvpoke/pvpoke/blob/6477226670913974993c1f7c936331d55cd7d893/src/js/pokemon/Pokemon.js#L2471)
- [Battle.js: activation and damage transitions](https://github.com/pvpoke/pvpoke/blob/6477226670913974993c1f7c936331d55cd7d893/src/js/battle/Battle.js#L1031)
- The checked-in reviewed Game Master from the same source commit.

Source declarations are checked before attaching an adapter. A changed trigger,
reset contract, paired move pool, typing, stamina or shield-fast energy route
fails explicitly and requires review.

Aegislash enters Shield form. Its selected Shield fast attack generates 6
energy and deals the ordinary zero-base-power minimum 1 damage. Own charged
activation changes to Blade before damage, with the corresponding 9-energy fast
attack. CMP is selected from the form before charged activation. An actual
shield or switch-out restores Shield stats and preserves energy. Stat stages
retain the existing switch-reset contract.

Minior's legal entry identity is Core, but battle starts in Meteor. After damage
it changes to Core only while alive and strictly below 50% HP. It remains Core
through switches. Both fast and charged resolution, including shield damage and
instant Cramorant retaliation, invoke this transition.

Attack/Defense conversions reproduce the source's capped form-level formulas
and downward fitting, including its Aegislash whole-level and Minior half-level
steps. Entry HP/energy and supplied owner level remain intact. Minior's 5-second
source animation is presentation time; no ten extra combat turns are invented.
These conversions remain source-model hypotheses, not independently measured
Niantic scaling. Unsupported CP caps fail rather than invent a conversion.

## Explicit forecast boundary

The bounded survival planner does not yet simulate future Aegislash/Minior
stat transitions. Its own dynamic-form forecasts therefore return unknown and
use the existing ready-throw baseline. Opposing dynamic damage envelopes also
remain unknown. Complete battle simulation does apply the form transitions;
unknown lookahead must not fabricate safe banking or a damage guarantee.

Tests cover activation, shield/switch reset, energy and HP retention, exact
Minior threshold/KO controls, fast/charged triggers, entry-vs-battle-only pools,
Great/Ultra/Master source routes, full three-member battles, charged masks and
frozen zero-error execution. Independent game replay/human acceptance stays open.
