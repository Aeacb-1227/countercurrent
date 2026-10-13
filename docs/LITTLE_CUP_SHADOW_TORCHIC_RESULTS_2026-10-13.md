# Little Cup: 15/15/15 Shadow Torchic checkpoint

Research date: October 13, 2026, before the new Little Cup rotation opened.

## Strongest tested starting team

| Tested position | Pokémon | Tested attacks | IV/stat assumption |
| --- | --- | --- | --- |
| Lead | Shadow Duskull | Astonish / Shadow Sneak | Published pinned-source Little reference |
| Middle | Hoothoot | Peck / Night Shade / Sky Attack | Published reference: 4/13/14, level 30.5, 500 CP |
| Back | Shadow Torchic | Scratch / Flame Charge / Rock Tomb | Fixed 15/15/15, level 16, exactly 500 CP |

This is an experimental starting recommendation, not a proven optimal or validated ladder team. Torchic's current level/CP, equipment and Frustration status were not supplied. Source references do not establish ownership or readiness. Duskull's winning modeled configuration used Shadow Sneak alone; contingent human use of additional charged attacks is not proved worse.

Duskull supplies Ghost pressure against Psychic cores. Hoothoot supplies bulk, Flying pressure and Normal-type resistance to Ghost. Torchic supplies neutral Scratch pressure, Flame Charge's attack boost and Rock Tomb's coverage/debuff. These roles are typing/move inferences; no complete human playbook was validated.

## Measured preparation work

- The broad source survey represented all **528** eligible modelable forms.
- The source inventory contained **8,671** equipped loadouts.
- With Shadow Torchic fixed, the matched continuation represented **527/527** eligible forms cumulatively: the anchor and **526** possible partner forms. Ordinary Torchic cannot coexist with its Shadow form.
- The first anchored pass tested 200 teams, represented 326/527 forms, included all 12 modeled Torchic loadouts and all three positions, and preserved 15/15/15 throughout.
- Its continuation tested a new 144-team batch and retained 200 cumulative finalists.
- A separate search added reactive opposing policies and evaluated 150 finalists. These opposing policies react to publicly revealed fast typing rather than hidden enemy information.
- A final matched comparison evaluated 50 alternatives spanning 36 member triples. It selected the top 12 from each discovery family, then their strongest representatives of new triples until 50. This was a declared refinement of global results, without ownership filtering.
- That comparison used **20** complete hypothetical/adversarial opposing teams, three own policies, three opposing policies, two chance seeds and both CMP tie sides: **36,000/36,000** cells resolved.
- Six additional opponent structures used new seeds and frozen selected team policies: **3,600/3,600** cells resolved. Those results did not rerank the discovery selection.
- Stat-product arithmetic compared all **4,096** IV spreads for each form at level ceilings 50 and 51: **4,325,376** form/IV/ceiling cases. All 1,056 selected profiles were checked with scalar CP/stat arithmetic. These IV spreads were not all battle-tested.

Form representation does not exhaust moves, partners, IVs, order or strategy. The search is bounded, not globally optimal.

## Results and known failures

The selected team achieved modeled utility **63.3%** on the combined 20-case comparison and **45.0%** against its worst tested opposing policy. Its six new counterprobes yielded **72.2%**, with **50.0%** against the worst opposing policy. Utility is win=1, tie=0.5, loss=0 in these simulations; the percentages are neither measured ladder win rates nor confidence intervals.

Known failures include:

- Confusion Bronzor / Shadow Vulpix / Nickit.
- Impidimp / Bronzor / Seel.
- A weaker new-counterprobe result against Togepi / Frillish / Pawniard.

High initial discovery scores dropped sharply on the first separate counterprobes. Those eight cases were explicitly incorporated into the final 20-case discovery comparison, followed by six new probes. They must not be called independent ladder validation or hidden test evidence.

The new six structures, in tested order, were:
Barboach / Deino / Piplup;
Ducklett / Chinchou / Confusion Bronzor;
Togepi / Frillish / Pawniard;
Wynaut / Galarian Meowth / Hoothoot;
Skorupi / Cottonee / Shadow Vulpix;
Binacle / Tackle Bronzor / Nickit.
Equipment used October 3 PvPoke recommendations, with a declared Confusion/Psyshock/Payback Bronzor variant. Opposing policies were protect_cheap, preserve_expensive and revealed_matchup_protect; chance seeds were 4 and 5.

## Sources and limitations

[Official rotation/rules](https://pokemongo.com/news/go-battle-league-twilight-trails): Little Cup is 500 CP, able to evolve, never evolved; October 13–20, beginning October 13 at 4 p.m. Eastern. No current-rotation ladder sample existed at research time.

[PvPoke ranking file](https://github.com/pvpoke/pvpoke/blob/master/src/data/rankings/little/overall/rankings-500.json): actual path update October 3, 2026; blob cf1cdae1d2aa1f0b6ea1d0b9652aebc00f252cb7. Recommended moves were hypotheses, not observed moves or a partner eligibility filter.

[October preparation discussion](https://www.reddit.com/r/TheSilphArena/comments/1wxrsev/little_cup_rankings_are_now_available_on_pvpoke/) supplied qualitative hypotheses about Bronzor moves, Peck/Infestation users, fast damage rounding, alignment and timeouts. [Historical official usage](https://pokemongo.com/news/gobattleleague-season11) names Vulpix/Bronzor/Cottonee/Deino as past Remix exclusions; it does not establish 2026 usage.

No authenticated current Little Cup ladder dataset, representative rating-specific usage sample or calibrated human behavior model was obtained. The actual game timer/timeout winner rule remains incomplete; capped trajectories are unresolved rather than invented wins. Independent real-game trajectory validation remains open.

Torchic runs used dependency hashes:

- Catalog: d2b3fa840a422070892be82085c9649ae21671c4a0ab620a40d9e40e90261fe1
- CPM table: 4182d2ee3e7469712b01355f0ee413800df9f89809b6980fe9d4ee6a051d1ecb
- Engine: c94d064ec80f44bfcf5ed9bc3f91166cf5e08efc8cfe87e9f0a9ae691ed77207

The broad survey used an earlier engine fingerprint and is not combined with the Torchic runs as one matched experiment.

## Implemented project support

[PR #89](https://github.com/Aeacb-1227/countercurrent/pull/89) connects Mimikyu Disguise, Cramorant and Morpeko to full-team search, preserves dates/limitations in public training intake, and adds Little/Great/Ultra/uncapped Master scopes. Master source discovery includes **level 50 and level 51**, with **one active boosted buddy per team**, without convenience or ownership filters.

[PR #90](https://github.com/Aeacb-1227/countercurrent/pull/90) preserves exact IV anchors while allowing free source equipment and order. CI passed **682 core tests, 196 mechanical tests and 19 dashboard tests**, JavaScript syntax and offline workflows.

See [the exact-IV anchor request](../examples/little-cup-shadow-torchic-hundo.json) and [the preparation source documentation](LITTLE_CUP_RESEARCH_2026-10-13.md). The bundled request is the initial 12-case baseline, not the final 20-case comparison; its high discovery scores should not be treated as validated team strength.

## Export status

Completed reports and CSVs were written outside Git during the runs. The execution workspace disconnected before the final archive export command could start. Full trace/CSV archive persistence could not be confirmed. This checkpoint preserves the verified aggregate results, team, assumptions and hashes; it does not claim the full archive is available. The implementation and reproducible baseline requests are saved on GitHub. A new run or restored workspace is needed to deliver the complete trace/CSV export.
