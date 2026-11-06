# Battle logs

This folder is the copy of your own battle notes that is saved with the project.

The first note was received on 6 November 2026. The day of each battle was not written down, so those dates are left blank. It was Great League, Mega Edition, the rotation for 3–10 November 2026. That window is not a claim that every battle was on a particular day inside it.

## The 6 November note

Three files belong together:

- `2026-11-06-received.txt` is the note exactly as it was written.
- `2026-11-06-received.csv` is the same battles in the columns the program already reads.
- `2026-11-06-received-session.csv` is the one place that records your team and your leads for the whole sitting.

Each line of the raw note is the other player's three Pokémon, in the order you wrote them, then W or L. The program stores that written order in the opposing lead, second, and third columns. You did not add a separate label for the other player's lead.

A line like `-2183` means your rating was 2183 after that set. The minus sign is only the mark you use. It is not a loss of 2183 points, and it is not the rating before each battle. The first five battles were followed by 2183. The next five were followed by 2227.

Your team was Cramorant, Nidoqueen, and Tinkaton, in the order you named them. That order is not who led each battle. You started the sitting leading Nidoqueen and later led Cramorant. You said the change was after a few battles. Which battle that was is unknown, so no battle row has your lead filled in. Tinkaton's job in the team was not stated.

Your original sentence is kept unchanged, including the word "Nido":

> at the start I led with Nidoqueen, and eventually switched to Nido because of the opponents I was seeing.

A later clarification says the later lead was Cramorant. The original sentence was not rewritten to match it.

## How to add another log

You do not need to use Git yourself. Write the note and hand it over. Whoever is saving it for you puts it in this folder.

1. One line per battle: the three Pokémon the other person used, with commas between them, then W if you won or L if you lost. Example: `Azumarill, Altaria, Skarmory W`
2. After a set, a line like `-2100` if you know the rating shown after that set.
3. Say the league and the cup if you know them. If you do not know the day of a battle, leave that day blank and say the day you wrote the note.
4. If your lead changed and you do not remember which battle, say so once for the whole sitting. Do not guess a lead for each battle.
5. If you did not name your own three Pokémon, leave them unknown.
6. Do not write the other person's trainer name. If a name is already there, delete it, or replace it with a short code that does not contain the name.
7. Do not attach a video, and do not put a video filename in the note. The video stays on your computer.

The raw note stays in the folder unchanged. The converted table is what the program reads. Wins, your rating, and your team are not copied into `data/meta/`.

## Columns on each battle

| Column | Meaning |
| --- | --- |
| battle_id | A label for the row. `received-2026-11-06` means the note arrived that day, not that the battle was that day. |
| date_time_local | The day and time of the battle, or blank when you did not record it. |
| reported_date | The day the note was received. |
| league | `Great League`, `Ultra League`, or `Master League`. |
| cup | The cup name, such as `Mega Edition`. |
| cup_rotation | The rotation window you identified, such as `2026-11-03 to 2026-11-10`. Not a battle date. |
| elo_before | Your rating before that battle, or blank. The rating after a set does not go here. |
| rating_after_set | The rating after the whole set, the same number on each battle in that set. |
| opp_lead, opp_second, opp_third | The other player's three Pokémon in the order you wrote them. Blank or `?` means you did not see that one. |
| result | `W`, `L`, or `T`. |
| video_file_ref | Leave this blank in files saved here. |
| reviewed | `True` once you have handed the row in. This does not mean a video was checked. |

Your team and your leads are not columns on these rows. They go in the session file:

| Column | Meaning |
| --- | --- |
| owner_team_named_order | Your three Pokémon separated by `\|`, in the order you named them, or blank. Not a lead order. |
| session_opening_lead | Who you led at the start of the sitting, or blank. |
| session_later_lead | Who you led later in the sitting, or blank. |
| lead_switch_battle | The battle where the lead changed, or blank when that battle is unknown. |
| lead_switch_phrase | Your words for the timing, such as `a few battles`. Not a guessed battle number. |
| lead_note_verbatim | What you wrote, unchanged. |
| lead_clarification | A later explanation, kept separate from the original sentence. |

## How the program reads it

From the project folder:

```bash
python -m countercurrent.cli import-owner-log \
  --input data/battle_logs/2026-11-06-received.csv \
  --cup "Mega Edition" \
  --format-id great-mega \
  --output /tmp/owner-great-mega.jsonl
```

Write that converted file outside the project. The CSV in this folder is the saved copy. A team search does not open this folder on its own.

The same table can be read in Python with `countercurrent.owner_log_adapter.parse_owner_log`. The shorthand converter is `shorthand_to_csv`. It does not fill in your lead. The session file is read with `parse_owner_session`. Names are kept as you wrote them, including `Shadow` and `Mega`.

The private day-to-day journal (`python -m countercurrent.today_log`) is a different file and still stays off GitHub. It treats the first teammate as the lead, which would be wrong for this sitting: Cramorant was named first, but Nidoqueen led at the start.

## What stays out

- Other players' trainer names. Delete them, or replace them with a code that is not the name.
- Videos, and the names of video files.
- Consent paperwork and the private evidence vault.
- Your whole collection, levels, and IVs. Naming the three Pokémon for one sitting is not an inventory.
- Raw battle lists copied from other websites, unless that website's terms say they may be republished. See `data/meta/README.md`.

## Earlier 1500 CP notes recovered on 6 November

[The historical import register](HISTORICAL_IMPORT_2026-11-06.md) lists the saved
October and November battle notes, their battle days, date evidence and source
limits. It adds 132 individual battles to the ten above. Three later sets are
saved separately as aggregate summaries because no individual opponents or
W/L order were supplied. Unknown battle dates remain unknown; a report day is
not substituted for a battle day. Read the register before combining files.
