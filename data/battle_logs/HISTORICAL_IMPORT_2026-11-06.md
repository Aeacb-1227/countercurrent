# Historical 1500 CP battle notes

Imported on 6 November 2026 at the owner's request. This adds **132 individually
reported battles** to the ten already saved: **142 individual battle rows**.
Only Great League and its 1500 CP cups are included. There are **131 complete
opposing teams** and **11 incomplete or entirely unreported opposing teams**.
Repeated lineups in different battles remain separate observations; existing
battle IDs are retained so importing the same historical file again does not
create another battle.

All calendar dates below use **America/New_York**. In particular, a message sent
shortly after midnight UTC can still be on the previous local calendar day.
A filename ending in `reported` names the report day, not necessarily the day
of the battles. A date without a time records a day only; midnight is not a
claimed battle time. Dates and their supporting evidence are also kept in each
`-source.json` file beside the converted log.

| Reported locally | Battle day | Format retained from source | Battles | Complete teams | Saved battle table |
| --- | --- | --- | ---: | ---: | --- |
| October 10 | Unknown | Mega Great League | 25 | 23 | [October 10 report](2026-10-10-reported.csv) |
| October 11 | October 11 | Mega Great League | 30 | 30 | [October 11 report](2026-10-11-reported.csv) |
| October 12 | October 12 | Mega Great League | 10 | 9 | [October 12 report](2026-10-12-reported.csv) |
| October 13 | October 13, as recorded in the historical source | Great League; cup unspecified | 7 | 6 | [October 13 report](2026-10-13-reported.csv) |
| October 28 | October 28 | Mega Halloween Cup | 15 | 14 | [October 28 report](2026-10-28-reported-halloween.csv) |
| October 29 | Unknown | Mega Halloween Cup | 35 | 33 | [October 29 report](2026-10-29-reported-halloween.csv) |
| November 4 | November 3–4; individual days unknown | Mega Great League | 10 | 6 | [November 4 report](2026-11-04-reported.csv) |
| November 6 receipt already saved | Unknown | Mega Great League | 10 | 10 | [Existing November 6 note](2026-11-06-received.csv) |

## Date evidence and limits

- October 10: the saved source explicitly says the battle date was not supplied.
  The original report was sent October 11 at 03:48 UTC, October 10 locally.
- October 11: the owner said, "those are all today's battles, first set was
  yesterday's team tho". All six sets were played October 11; "yesterday"
  describes the team used in the first set. The message was sent at 23:03 UTC
  on October 11, still October 11 locally.
- October 12: the owner called the first report "this is today so far" at
  October 13 03:41 UTC, October 12 locally. The saved continuation records the
  same date. No time of day for an individual battle is assigned.
- October 13: the historical structured source explicitly stores this observed
  date and a report time of October 13 at 21:29 local time. The recovered raw
  message does not independently repeat "today" or an explicit battle date.
  The source date is retained with that qualification, rather than presented
  as a newly verified timestamp.
- October 28: the owner said "my battles for today" at October 29 03:48 UTC,
  October 28 locally. The contemporary October 28 evening review agrees.
- The 35-battle Halloween report arrived October 29 at 23:32 local time. The
  original message did not say "today", "yesterday", or an explicit battle
  day, so its battle dates remain blank. The Halloween rotation is recorded
  separately and does not establish a battle date.
- November 4: the saved source preserves "last night and today", giving
  November 3–4. It does not identify which individual battle belonged to which
  day. Both bounds are retained in its source JSON and exact dates stay blank.
- The existing November 6 receipt still has no battle dates. This import does
  not turn that receipt into a played-on date.

## Original notes, transcriptions and uncertainty

Each new converted CSV has a source JSON and a session CSV beside it. Available
original battle-note text is saved as `.txt`; text recovered in separate
conversation excerpts is identified as assembled excerpts in its source JSON.
The October 12 `raw_user_report` is preserved exactly, without a spelling
rewrite. Full original messages for October 10 and 11 were not recovered;
their adjacent `-transcribed.txt` files are explicitly transcriptions of the
saved structured records, **not verbatim original notes**.

The original October 10 and 11 saved records and consolidated historical
opponent log are the authority when a later conversation recollection differs.
No private collection files, IVs, videos, video filenames, trainer names or
consent records are copied into this import. Older file labels about keeping
these notes private predate the owner's explicit request to record these battle
notes in this repository.

Unknown thirds and entirely forgotten opponents remain blank in battle CSVs;
their W/L results are retained. `Iforgotthelastone`, `iforget`, `incomplete`
and the forgotten Gourgeist teammate are not species. The opponent-only files
in `data/meta/` exclude the **entire** incomplete battle. A complete trio can
still have an unresolved form: Qwilfish, Giratina, Marowak, Ninetales, Stunfisk,
and Gourgeist variants are not silently assigned. Obvious species spelling
corrections are documented separately from the unchanged raw wording.

Post-set ratings are copied only to `rating_after_set`; `elo_before` stays
blank. Own team information and uncertain lead changes stay in session notes,
not battle rows. No own lead is inferred from the order a team was named.
Opponent triples retain the owner's written order; this is self-reporting,
not video-verified switch order, equipment or mechanics evidence.

## Reports without individual opponent logs

After the existing ten-battle note, the owner reported three more five-battle
sets: **2 wins / 3 losses, 2 / 3, and 5 / 0**. These are saved in
[`2026-11-06-recovered-set-summaries.csv`](2026-11-06-recovered-set-summaries.csv)
as **15 additional battles known only in aggregate (9 wins / 6 losses)**.
Their exact days, individual W/L order and opponents were not supplied, so
no individual battle or opponent-meta rows are fabricated. The statement that
the final rating returned to around the latest checkpoint does not establish
an exact post-set rating. The report text is retained beside that summary.

An earlier Fantasy Cup Great League anecdote named an opposing Shadow Altaria
lead, followed by Forretress after the owner's switch to Melmetal. The original
full log, third opposing Pokémon, result and battle day were not recovered.
This contextual note is retained here and is not counted as a fully recovered
individual battle log or a complete opposing team.

## Reading the saved files

Use the existing `countercurrent.owner_log_adapter.parse_owner_log` on each
battle CSV, selecting its exact cup and format separately. The associated
opponent CSVs load with `countercurrent.meta_opponent_log.parse_csv`. The new
Halloween observations use `great-mega-halloween`; a battle experiment must
also explicitly select `mega_halloween_1500_v1`. The historical October 13
`great` label is retained; it is not silently merged into Mega Great League.

The import does not open these folders automatically during team search and
does not infer opponent moves or population usage probabilities from the notes.
The existing owner-log, committed-note and opponent-meta adapter tests pass.
