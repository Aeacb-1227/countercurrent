# Reviewed Zoroark source update — October 12, 2026

The live pin moved on October 31, 2026. This page remains the record of the
Zoroark promotion. The later review's previous hash is the promoted hash
below. See [SOURCE_REVIEW_2026-10-31.md](SOURCE_REVIEW_2026-10-31.md).

GitHub [issue #41](https://github.com/Aeacb-1227/countercurrent/issues/41)
reported one upstream species record change. This review promotes that exact
snapshot for the existing experimental research engine. It does not certify
all source facts, live rules or simulator parity.

## Provenance and exact scope

[PvPoke commit c15fb6f](https://github.com/pvpoke/pvpoke/commit/c15fb6f7e8613169740d904d6f96baa1824de480)
on October 9, 2026 adds `SUCKER_PUNCH` to Zoroark's `fastMoves`, marks it in
`eliteMoves`, and assigns upstream `searchPriority: 4`. The compiled Game Master
timestamp advances from October 4 to October 10. The upstream repository also
changed rankings/overrides/site code; none of those files are imported here.
Countercurrent never uses the new priority to filter candidate species.

[The Pokémon GO event announcement](https://pokemongo.com/news/communityday-october-2026-zorua?hl=enreadingamenews)
independently names Zoroark's Sucker Punch access through evolution during the
October 10 Zorua Community Day and its four-hour extension. The applicable
local evolution window was 14:00–21:00. This supports event-specific access;
it does not verify regular/Elite TM availability on October 12 or whether a
particular player owns that move. The event has passed as of this review.
The upstream elite marker is preserved as source metadata, not upgraded to
independently verified current acquisition evidence.

| Snapshot | Raw UTF-8 file SHA-256 |
| --- | --- |
| Previous pin | `127a90fe24549c8632164a798cf3bc523061c3ea7ca19b378c9737209a95f6e7` |
| Promoted exact snapshot | `b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55` |

The promoted byte hash exactly matches #41's monitored snapshot. Reversing only
the documented three Zoroark fields and timestamp reproduces the previous
byte hash. Whole-snapshot comparison finds exactly one modified Pokémon,
no added/removed forms, no move-record changes and no cup/settings/other
mechanical section changes. Both complete snapshots pass integrity validation.
Old content remains recoverable from Git history; no unrelated upstream update
is included.

The machine-readable review is
[data/pvpoke/review-2026-10-12.json](../data/pvpoke/review-2026-10-12.json).
It records byte and canonical catalog dependency hashes, exact changed fields,
source commit, independent announcement, decision, unresolved gates and rollback.
Byte provenance hashes differ from the canonical sorted-JSON hashes used for
cache dependencies. New searches have a different catalog dependency; old cells
cannot be silently reused. Saved old reports remain historical, and interrupted
jobs with the earlier dependency cannot resume under the new pin.

## Simulation effect and verification

Zoroark now exposes three fast attacks rather than two. With four ordinary
charged attacks, the experimental pool has 30 one-/two-charge source loadouts
rather than 20. Existing stats, types, IV references and all move parameters
are identical. Sucker Punch was already an ordinary modeled attack with pinned
8 power, 7 energy per two turns; this update adds species access to it and does
not independently validate those numeric mechanics.

Regressions check the exact reconstructable prior snapshot, complete diff,
source validation/access metadata, all 30 modelable loadouts without priority
filtering, the ordinary adapter and new dependency hash. All 586 core, 187 research and 13 frontend tests pass (786 total);
JavaScript syntax, whitespace and all six offline workflows pass. A saved
full-team Sucker Punch review retains the submitted original and two measured
edits, with all 24 battery cells resolved under explicitly fictional opponents. No ladder performance, move superiority, general availability,
current cup eligibility or independently observed game outcome is asserted.

## Rollback

Restore `data/pvpoke/gamemaster.json` from the preceding Git revision and verify
the previous raw SHA-256 above; run the source integrity and relevant tests.
Retain this review as history and record the rollback decision explicitly.
Do not rewrite old cache cells, reports, jobs or user equipment to match a new
pin. Broader source-change review and independent game acceptance remain open
under #29/#67/#81/#82.
