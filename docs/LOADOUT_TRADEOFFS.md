# Loadout Tradeoff Explorer — factual same-Pokémon comparison

This is an optional small interface for a future Countercurrent app. It
answers **which concrete traits and timing metrics change if one Pokémon
changes selected Fast or Charged Attacks**. It is not a ranked moveset
recommendation or a 3v3 simulation.

It compares the exact species/form ID with two complete source-defined
one- or two-charge sets. Both are hypothetical; nothing is assumed equipped
or owned.

Example JSON request:

~~~json
{
  "species_id": "electrode_hisuian",
  "left": {
    "fast_move": "THUNDER_SHOCK",
    "charged_moves": ["ENERGY_BALL", "WILD_CHARGE"]
  },
  "right": {
    "fast_move": "THUNDER_SHOCK",
    "charged_moves": ["ENERGY_BALL", "SWIFT"]
  }
}
~~~

Save to a file and run:

~~~bash
python -m countercurrent.loadout_tradeoffs --request /your/local/electrode-tradeoff.json
~~~

It reports **gained**, **lost** and **unchanged** loadout-only traits;
identical defensive species traits are shown once. It also reports the raw
signed changes in first-Charged Attack turns, energy per turn, Fast Attack
base damage per turn, and hypothetical type-profile coverage.

The above comparison includes removal of Wild Charge's guaranteed
self-Defense drop, but also loses Wild Charge's specific high-power attack
threat. Those are tradeoffs. It does **not** mean Swift is a better move,
or guarantee better results against any current GBL team.

Ordering the two Charged Attack IDs differently is not treated as a new
moveset: the tool canonicalizes them. Invalid/unknown source moves, repeated
charges, external win-rate claims, and unknown species IDs are rejected.

This feature is a useful future phone-facing "**What changes if…?**" panel.
Users can try substitutions without consuming Elite TMs or Stardust and see
both the advantages and liabilities. Any actual performance projection must
later come from independently validated 2026 3v3 team evaluation, followed
by the optional owner's personal roster feasibility overlay.

The output explicitly returns
strategic_ranking_available=false, full_3v3_matchups_ran=false and
live_format_and_move_access_unverified=true. Neither the species' current
release legality nor the selected moves' availability is established by this
source-only comparison.
