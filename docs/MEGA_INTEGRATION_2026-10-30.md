# Mega integration checkpoint — October 30, 2026

> Historical checkpoint. The November 25 correction removes the level bonus in
> Master League. The Mega+ attack multiplier still follows Mega Level.
> [Official Twilight Trails rules](https://pokemongo.com/news/go-battle-league-twilight-trails)

**November 5 correction:** default generated extra-attack profiles now include
all four Mega Levels, repairing the earlier omission of Levels 1 and 2. See
[generated profile coverage](MEGA_PROFILE_COVERAGE_2026-11-05.md). The checkpoint
below describes the earlier reference/Super Max subset.

PR #96 is reconciled with main `f63b6ee7b29623056e12924938a48d5edce35c2e`.
The integration retains all four explicit Mega rulesets, Halloween-only type
restrictions, one Mega and one boosted buddy per team, source-release gates,
and main's disclosed capped-Mega effective-level hypothesis.

Source-declared automatic additional attacks and Mega Levels 1–4 now share
those routes. Exact Super Max specimen profiles apply the modeled two-level
bonus before capped effective-level selection. Master discovery retains both
ordinary and Super Max profiles at reference level 50 and supplied level 51;
the effective Super Max levels are respectively 52 and 53 in the pinned CPM
table. Source loadout accounting covers that full product. Input specimen
levels are unchanged; this is source conformance, not an obtainability claim.

The prior automatic-attack move-commitment and replay repair remains intact.
Full-team search, standalone comparisons, frozen policies and execution cache
keys use the same battle-available moves. Ordinary two-charge teams retain 27
move-use masks; one three-attack Mega can produce 63. Generic and Halloween
Mega tests coexist with their cap, release and ordinary-format negative controls.

The exact integrated code passed 706 core tests locally, including all earlier
Mega regressions and a new Master profile-product check. Research/frontend,
syntax and bundled offline workflows are also checked before publishing.

The pinned Game Master is unchanged. Source review #99, independent in-game
scaling/timing parity, human calibration and supported-device acceptance remain
open. A source-backed experimental route is not an empirical win-rate model.

The next code increment resumes public battle history and information-limited
endgame policy inputs. See `RESUME_AUDIT_2026-10-30.md` for the concrete catch
example, negative controls and no-hidden-information requirements.
