# Applied battle rules and source-release preflight

Every scored experiment now reports `ruleset`, independently of its free-text
`format_id`. The only supported adapter is `ordinary_great_1500_v1`: three
Pokédex-distinct members, 1500 CP, levels through 50, one or two ordinary
charged slots, and no verified Mega or exceptional-form state adapter.

Known contradictory Ultra/Master/Little, Mega and limited-cup labels are rejected
before battle execution. Ordinary hypothetical scenario labels remain usable;
they do not choose a rules implementation or establish that a cup is active.
The runner rejects unsupported `ruleset_id` and `cp_cap` values. Source-only
journals and evidence records retain their original format identities.

## Release scope

Scored requests default to `eligibility_mode: source_released`. Candidate
pools exclude forms whose pinned `released` flag is not exactly true, retaining
those forms and exclusion reasons in the source census. Submitted teams,
explicit alternatives, anchors and opponent scenarios containing such forms
fail with a diagnostic before any scored cell. Exact specimen pools and reused
source pools receive the same boundary.

For intentional source-wide research, set:

```json
{
  "format_id": "great-hypothesis",
  "ruleset_id": "ordinary_great_1500_v1",
  "eligibility_mode": "source_all"
}
```

These fields belong inside the native experiment request, including within an
optimize/guided envelope. Agent source-wide examples choose `source_all`
explicitly to preserve research coverage. Default dashboard requests use the
source-release boundary. `source_pool()` remains an unrestricted source
inventory helper unless its `eligibility` argument selects `source_released`;
it does not itself claim to recommend a usable team.

Guided opponent generation shares the selected release scope without depending
on the user's anchor or candidate species. Frozen holdout preserves the
parent's ruleset and release mode and rejects a conflicting override. Search
benchmarks require matched rules and release assumptions.

## Remaining legality work

A PvPoke release flag is not an authenticated current release/obtainability
manifest. Source-declared Elite, legacy and event move slots are still
hypotheses about access; they do not establish current TM availability. The
preflight does not implement special cups or Mega rules, verify active rotation,
or complete dated expiration/promotion/rollback manifests. Exceptional
source-valid trajectories remain explicit unsupported cells, rather than
fabricated results. All strategic and live-legality flags remain false.

Issue #82's format/rules mismatch is repaired for the supported adapter.
Issue #81's release-filter requirement is implemented, while dated live form,
move-access and special-cup evidence remain acceptance work.
