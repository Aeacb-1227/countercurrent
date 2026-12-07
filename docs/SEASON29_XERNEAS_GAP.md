# Season 29 Xerneas matchup investigation

Base revision: `d93622165fad9bcbfe96d9d0ef1ea6e5c1b67571` (PR #171).

The published simulated 56.08% is strict win mass across three player
policies and 63 Xerneas-containing draws of the frozen November panel, with
`public_threat_pressure` on the opponent side. The reported live comparison
is approximately one win and five losses. The calibration record has no
battle-level Season 29 rows for the target lineup, so the opponent lineups,
moves and decisions in those six battles cannot be paired directly.

The simulation probes will keep scenario, draw weights, builds, policy and
seed paired except for the named intervention. The comparison will report
strict wins and ties separately, along with the revision and result hashes.
[Original calibration](SEASON29_MEGA_MASTER_CALIBRATION.md)

## Shield chip correction

The native resolver deals one HP through Protect Shields. The public
lethal-threat rule previously spent a shield on a one-HP active, which
still fainted. The public counterplay and reserve variants already
recognized this condition for a known lethal hit. Moving the guard into
the shared public-threat assessment covers unknown source and preserves
the earlier checks for zero shields and intact Disguise. Fixed protect
and preserve policies retain their existing rules.

The isolated change moves strict simulated wins from 106/189 to 102/189
(56.08% to 53.97%), with two ties each. The matched cohort
`protect_cheap` control retains its full result hash
`c288e97fb69c8f748297fb9f48823daf89271946cdcb48357a7264e6bd814449`.
This shows a simulation policy defect accounts for part of the gap.

## Fully revealed Charged Attack slots

The public-threat assessment kept considering unrevealed regular Charged
Attacks after all regular slots had been revealed. It now constrains static
source pools once the public reveal fills those slots. A separate Mega
attack can still be credible. Dynamic forms retain the source-wide rule,
and contradictory reveals take the conservative fallback. The public
reserve policy uses the same candidate pool for its follow-up check.

The matched Xerneas cohort produces the same full result hash as the
one-HP correction alone
(`eaf8f4567e94a9d75847810e2a7d546d60b491509efd4a773f3f3a4423a0b258`).
The regression fixture verifies the incorrect shield directly.

## Super Max public stat bounds

The public combat envelope always added two effective levels for Super Mega
forms. The Mega Master ruleset grants zero extra battle levels at Super Max.
The forecast now uses the ruleset bonus for its stat envelope and separately
retains the extra attack's Mega multiplier. This affects source-based public
forecasts involving eligible Super Mega forms, including Mega Mewtwo Y in
the Xerneas cohort.

The matched cohort result hash changes to
`1d2b992ab5454acf3f2478c60448ea3763fd06168be24e1ac61b5afec5528326`.
Win, loss and tie counts remain 102, 85 and 2.
