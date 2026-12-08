# Classification checks

Generated with the files. A failing line means do not trust that folder.

## great

Cup `open-great-league` from `data/cups/open-great-league.json`, cap 1500. Species rows: 2042. Moveset rows: 85861. Dominated rows: 10127.

1. pass: species rows exist — 2042 species
2. pass: every classified form has a kept moveset — 85861 movesets for 2042 forms
3. pass: full cup has a wide species pool — 2042 species
4. pass: every rank-1 CP is at or under the cap — cap 1500
5. pass: levels are half-levels — level 50 cap spreads
6. pass: percentiles stay inside 0 to 100 — species class scores
7. pass: battle stat product is attack times defense times HP — shadow-adjusted product
8. pass: XL flag matches level above 40 — needs_xl
9. pass: commonly known moves are unverified — no popularity column was filled in
10. pass: dominated sets are not also scored — 10127 dropped sets
11. pass: Venusaur is in this 1500 cup when its types are legal — venusaur
12. pass: Charizard is legal in open Great League — charizard
13. pass: Mega Charizard is not in open Great League — charizard_mega_x
14. pass: Shadow Attack is the pinned 1.2 multiplier — abomasnow_shadow / abomasnow ratio 1.20000
15. pass: class formula matches the stored glass-cannon score — abomasnow

## laic

Cup `2026-go-laic` from `data/cups/2026-go-laic.json`, cap 1500. Species rows: 1397. Moveset rows: 55839. Dominated rows: 8359.

1. pass: species rows exist — 1397 species
2. pass: every classified form has a kept moveset — 55839 movesets for 1397 forms
3. pass: full cup has a wide species pool — 1397 species
4. pass: every rank-1 CP is at or under the cap — cap 1500
5. pass: levels are half-levels — level 50 cap spreads
6. pass: percentiles stay inside 0 to 100 — species class scores
7. pass: battle stat product is attack times defense times HP — shadow-adjusted product
8. pass: XL flag matches level above 40 — needs_xl
9. pass: commonly known moves are unverified — no popularity column was filled in
10. pass: dominated sets are not also scored — 8359 dropped sets
11. pass: Venusaur is in this 1500 cup when its types are legal — venusaur
12. pass: Charizard is banned by its Fire type — charizard
13. pass: Galarian Corsola is name-banned — corsola_galarian
14. pass: Ordinary Corsola stays legal — corsola
15. pass: Shadow Attack is the pinned 1.2 multiplier — abomasnow_shadow / abomasnow ratio 1.20000
16. pass: class formula matches the stored glass-cannon score — abomasnow

