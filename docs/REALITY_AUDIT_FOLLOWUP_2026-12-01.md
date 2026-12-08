# Reality audit follow-up

Starting point `b3c5f56`. This review tests the assumptions added by the
[December 1 audit](REALITY_AUDIT_2026-12-01.md).

## 1. Eight proc trajectories can change the apparent margin

A pinned 1,500 CP, level-50-max probe used each kit's best-stat-product IVs,
one shield per side and the default exhaustive planner and reply. Pangoro
with Karate Chop and Night Slash scored **547.34** against Gastrodon with
Mud Slap and Body Slam over the eight old seeds, winning 3/8. Extending those
eight with 56 `Random(101).getrandbits(64)` seeds changes the score to
**501.21**, with 9/64 wins. Obstagoon with Counter and Night Slash scored
550.00 in both runs. The larger sample moved the apparent gap from 2.66
to 48.79 points. Both are finite simulation samples.

The default is now 32 trajectories for stochastic cells. The first rolls
span 32 equal-width strata and later rolls follow each trajectory's stream.
Each matchup still contributes its mean with the same panel weight.
`--chance-samples` and `--chance-seed` make precision and independent
seed checks explicit, with both settings recorded in the report and the
resulting trajectory seeds in the cache fingerprint. Compare the same
cup and panel with higher sample counts and independent seeds in fresh
output directories before trusting close ranks. No count is a general
convergence guarantee.

## 2. Sparse logs contain signal about the observed sample

Zero default rank weight keeps undocumented cohort and format effects out of
the broad baseline. The earlier diagnostic collapsed repeated sightings to one
vote, discarding a real distinction within the observed sample. Preserve
encounter and lead counts with source/date coverage. The diagnostic now
weights by sightings, deduplicates source/battle IDs, and retains known
slots when a name is unresolved. An explicit cup override can give the sample
a rank weight. Unknown moves, player motives, and population usage remain
separate uncertainties. [Opponent observation schema](../data/meta/README.md)

## 3. Alternative policies are stress tests, and seed 0 can mask sensitivity

Protect-all, cheapest-ready, one extra Fast Attack, and public-threat
shielding are simple tactical hypotheses. They isolate reactions people can
take. One scripted policy can omit realistic choices, and a single effect
seed can make a policy difference look more or less robust than it is.
Stress the same frozen candidate/lead under paired policy and seed inputs.
Published coaching supports some tactics, with no rate for their adoption
by rating. [Original policy comparison](REALITY_AUDIT_2026-12-01.md)

Pass repeatable `--stress-opponent-policy` and `--stress-seed` arguments to
the two-stage command. For example, compare `public_threat_pressure`,
`public_rollout_switch`, and `pvpoke_style_reply` with seeds 0 and 1. The
report exposes per-seed results and aggregate unresolved bounds for each
policy. The supplied builds, finalist order, and default rank stay fixed.

## 4. Form-aware exhaustive scoring

Cramorant and Core Minior now produce ordinary matrix rows through the native
single-active route. The route also covers Aegislash, Mimikyu and Morpeko
where the cup admits them. Both live and forecast transitions use native
form states. Independent game parity, unsupported special attacks, and the
dedicated full run remain open. [Form crossover test](LAIC_FORM_CHANGE.md)
