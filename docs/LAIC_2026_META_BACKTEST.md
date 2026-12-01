# 2026 GO LAIC Cup usage baseline

The first rotation's most common forms were a useful baseline for the second
rotation in BattleFlow's logs. Carrying the first rotation's top ten forward
predicted seven of the second rotation's top ten. This is a retrospective
comparison of the two published aggregates, with both periods available when
the report was written. [BattleFlow usage](https://battleflow.app/usage/laic-cup/)

BattleFlow labels the format **2027 GO LAIC Cup** in its Twilight Trails
calendar. Its two November 2026 GBL calendar entries have the same 1,500 CP
cap and four banned types as Niantic's **2026 GO LAIC Cup**. All forms in
both published top-ten lists passed Countercurrent's bundled LAIC cup filter.
The provider's date labels are November 10–17 (468 logged battles) and
November 18–24 (860). Its later window label starts one day after the
November 17 rotation boundary used by Countercurrent's reviewed schedule.
[BattleFlow calendar](https://battleflow.app/gbl-calendar/) ·
[Niantic season announcement](https://pokemongo.com/news/go-battle-league-twilight-trails) ·
[Schedule reconciliation](OFFICIAL_FORMAT_GATE.md)

## Persistence forecast

Copy the first window's **Most used** ordering and percentages as the
second-window forecast. Retain the provider's normal and Shadow distinctions.
Count how many forecast top-ten forms appear in the later top ten. For the
five highest forms in the first window, average the absolute difference in
percentage points. Read both tables on the provider's source page to repeat
the calculation. [BattleFlow usage](https://battleflow.app/usage/laic-cup/)

| Early-window top-five forecast, in order | Observed change in the later window (percentage points) |
| --- | ---: |
| Dunsparce | −2.6 |
| Shadow Dusknoir | −3.1 |
| Charjabug | +1.2 |
| Cramorant | +1.3 |
| Toxapex | −3.4 |

The five-form mean absolute error was **2.32 percentage points**. Four of
the first five forms stayed in the top five. Swalot, ordinary Dusknoir and
Lapras dropped out of the top ten. Crustle, Jumpluff and Shelgon entered.
Cramorant reached the later top three. The form-aware LAIC duel matrix now
scores it. [BattleFlow usage](https://battleflow.app/usage/laic-cup/) ·
[Form-change details](LAIC_FORM_CHANGE.md)

## Leads and switches differ across the same samples

In BattleFlow's **Leads** tables, six forms recur across the two top tens
when the Shadow badge identifies a distinct form.
Cramorant and Shadow Dusknoir occupy the top two spots in both windows,
with their order reversed. Dunsparce is third both times despite being the
most-used Pokémon overall. The published **Switches** table places Dunsparce
first in both windows, at 11.9% and 9.3%. In the later window Cramorant is the
top lead at 5.0% and fourth in switches at 3.8%.
[BattleFlow usage](https://battleflow.app/usage/laic-cup/)

This supports keeping a distinct lead prior and testing Dunsparce as a pivot
scenario for this cup. The switch table provides no decision state, timing or
definition of how forced replacements are handled. It cannot validate a policy
for when to switch or what to switch into against a specific threat.

Both windows come from the same provider's opt-out application analytics for
user-logged battles, covering Pokémon on both sides. The aggregates expose
neither contributor overlap nor individual battle dates, ratings, exact
movesets or actions. Countercurrent's checked-in opponent tables contain zero
LAIC rows, so the backtest supports sample-level usage by form and role. A
team-level or forward forecast still needs dated, format-matched observations
with a genuinely reserved later sample. [BattleFlow data collection](https://battleflow.app/privacy/) ·
[Repository observation scope](../data/meta/README.md)
