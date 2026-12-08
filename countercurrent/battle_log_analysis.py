"""Descriptive owner-log analysis, never a causal diagnosis or ladder forecast."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path
import re

from .battle_log_details import BattleDetails, PROBLEMS
from .catalog import Catalog
from .meta_opponent_log import canonical_token, known_name
from .observations import Observation, _wilson
from .owner_log_adapter import EXPECTED, LEAGUE_IDS, _bool, parse_owner_log


def _name_key(token):
    return " ".join(re.sub(r"[\W_]+", " ", token.casefold()).split())


def _move_key(token):
    # A '+' can designate a different attack; never strip it into the base move.
    return canonical_token(token.replace("_", " "))


class _Names:
    """Exact source names/IDs and mechanical modifier spellings, no fuzzy match."""
    def __init__(self, catalog):
        self.catalog = catalog
        self.aliases = defaultdict(set)
        self.families = defaultdict(set)
        self.cache = {}
        for sid, pokemon in catalog.species.items():
            name = pokemon["speciesName"]
            base = name.split(" (")[0]
            modifiers = re.findall(r"\(([^)]+)\)", name)
            tokens = [sid, name, " ".join([*reversed(modifiers), base])]
            if modifiers and modifiers[0] in {"Mega X", "Mega Y"}:
                tokens.append(" ".join(["Mega", base, modifiers[0][-1], *modifiers[1:]]))
            for token in tokens:
                self.aliases[_name_key(token)].add(sid)
            self.families[_name_key(base)].add(sid)
            for status in ("Shadow", "Purified"):
                if status in modifiers:
                    self.families[_name_key(status + " " + base)].add(sid)

    def get(self, token):
        key = canonical_token(token)
        if key not in self.cache:
            matches = sorted(self.aliases.get(_name_key(token), ()))
            if len(matches) == 1:
                pokemon = self.catalog.species[matches[0]]
                value = (matches[0], pokemon["speciesName"],
                         frozenset(t for t in pokemon["types"] if t != "none"))
            else:
                # Do not choose a Gourgeist size or a Morpeko/Giratina form.
                # A type shared by ALL matching source forms is still known.
                candidates = matches or sorted(self.families.get(_name_key(token), ()))
                signatures = {frozenset(t for t in self.catalog.species[sid]["types"]
                                        if t != "none") for sid in candidates}
                types = next(iter(signatures)) if len(signatures) == 1 else frozenset()
                value = ("unresolved:" + key, key, types)
            self.cache[key] = value
        return self.cache[key]


def _rates(rows, minimum):
    counts = Counter(row.result for row in rows)
    wins, losses = counts["win"], counts["loss"]
    n = wins + losses
    rate = wins / n if n else None
    return {
        "battle_count": len(rows), "wins": wins, "losses": losses,
        "ties": counts["tie"], "unknown_results": counts[None],
        "decisive_battles": n, "win_rate": rate,
        "sample_interval_95": list(_wilson(rate, n)) if n else None,
        "sample_status": ("no_decisive_results" if not n else
                          "too_small" if n < minimum else "descriptive_only"),
    }


def _rate_table(groups, fields, minimum):
    return [{**dict(zip(fields, key)), **_rates(rows, minimum)}
            for key, rows in sorted(groups.items())]


def _common_notes(rows):
    groups = defaultdict(list)
    for row in rows:
        note = row.battle_details.turning_point if row.battle_details else None
        if note:
            groups[canonical_token(note)].append(row)
    return [{"turning_point": note, "losses": len(group),
             "battle_ids": sorted(row.battle_id for row in group)}
            for note, group in sorted(groups.items(), key=lambda p: (-len(p[1]), p[0]))]


def _shields(rows, minimum):
    result = {}
    for side, field in (("self", "my_shields_used"), ("opponent", "opp_shields_used")):
        totals, phases, whens = Counter(), Counter(), Counter()
        known_totals, first_turns = [], []
        events_count = battles_with_events = event_lists_recorded = 0
        for row in rows:
            details = row.battle_details or BattleDetails()
            total = getattr(details, field)
            totals["unknown" if total is None else str(total)] += 1
            if total is not None:
                known_totals.append(total)
            if details.shield_events is not None:
                event_lists_recorded += 1
            events = [e for e in details.shield_events or () if e.side == side]
            events_count += len(events)
            battles_with_events += bool(events)
            turns = [e.turn for e in events if e.turn is not None]
            if turns:
                first_turns.append(min(turns))
            phases.update(e.phase or "unknown" for e in events)
            whens.update(canonical_token(e.when) for e in events)
        result[side] = {
            "battles": len(rows), "known_total_battles": len(known_totals),
            "total_sample_status": "too_small" if len(known_totals) < minimum else "descriptive_only",
            "shields_used_distribution": {key: totals[key] for key in ("0", "1", "2", "unknown")},
            "mean_shields_used_when_known": (sum(known_totals) / len(known_totals)
                                              if known_totals else None),
            "event_lists_recorded": event_lists_recorded,
            "battles_with_recorded_events": battles_with_events,
            "timing_sample_status": "too_small" if battles_with_events < minimum else "descriptive_only",
            "recorded_events": events_count,
            "phase_event_counts": dict(sorted(phases.items())),
            "recorded_when_counts": dict(sorted(whens.items())),
            "first_recorded_turn_battles": len(first_turns),
            "mean_first_recorded_shield_turn": (sum(first_turns) / len(first_turns)
                                                if first_turns else None),
        }
    return result


def _summarize(rows, names, minimum):
    pairs, pokemon_groups, type_groups = defaultdict(list), defaultdict(list), defaultdict(list)
    flags = {key: [] for key in ("marowak", "ground", "water_grass", "bite_dunsparce")}
    unresolved = Counter()
    shared_type_names = Counter()
    missing_my_lead = missing_opp_lead = incomplete = 0
    dunsparce_without_known_fast_move = 0
    for row in rows:
        mine = row.battle_details.my_lead if row.battle_details else None
        missing_my_lead += not known_name(mine)
        missing_opp_lead += not known_name(row.opponent_lead)
        if known_name(mine) and known_name(row.opponent_lead):
            pairs[(names.get(mine)[1], names.get(row.opponent_lead)[1])].append(row)
        seen = [p for p in (row.opponent_lead, *row.opponent_backline) if known_name(p)]
        incomplete += len(seen) < 3
        members = {names.get(p) for p in seen}
        all_types = set()
        for sid, label, types in members:
            pokemon_groups[(label,)].append(row)
            all_types.update(types)
            if sid.startswith("unresolved:"):
                unresolved[label] += 1
                if types:
                    shared_type_names[label] += 1
        for kind in all_types:
            type_groups[(kind,)].append(row)
        ids = {sid for sid, _, _ in members}
        if any(sid == "marowak" or sid.startswith("marowak_") for sid in ids):
            flags["marowak"].append(row)
        if "ground" in all_types:
            flags["ground"].append(row)
        if {"water", "grass"}.issubset(all_types):
            flags["water_grass"].append(row)
        dunsparce_moves = { _move_key(move) for pokemon, move in row.opponent_moves_seen
                          if names.get(pokemon)[0] == "dunsparce" }
        if "dunsparce" in ids:
            if "bite" in dunsparce_moves:
                flags["bite_dunsparce"].append(row)
            if not dunsparce_moves.intersection(
                    _move_key(move) for move in names.catalog.species["dunsparce"]["fastMoves"]):
                # The catalog can lag observed attacks; an observed Bite is still positive evidence.
                dunsparce_without_known_fast_move += "bite" not in dunsparce_moves
    losses = [row for row in rows if row.result == "loss"]
    categories = {key: [] for key in sorted(PROBLEMS)}
    for row in losses:
        category = row.battle_details.problem_category if row.battle_details else None
        categories[category or "unknown"].append(row)
    notes = _common_notes(losses)
    return {
        "overall": _rates(rows, minimum),
        "coverage": {
            "missing_my_lead": missing_my_lead, "missing_opponent_lead": missing_opp_lead,
            "incomplete_opponent_teams": incomplete,
            "unknown_battle_date": sum(row.observed_date is None for row in rows),
            "unresolved_opponent_names": dict(sorted(unresolved.items())),
            "unresolved_forms_with_shared_source_types": dict(sorted(shared_type_names.items())),
            "dunsparce_without_observed_fast_move": dunsparce_without_known_fast_move,
            "missing_loss_turning_point": len(losses) - sum(n["losses"] for n in notes),
            "battles_with_switch_notes": sum(bool(row.battle_details and
                row.battle_details.switches) for row in rows),
        },
        "by_my_lead_vs_opponent_lead": _rate_table(pairs, ("my_lead", "opponent_lead"), minimum),
        "vs_opponent_pokemon": _rate_table(pokemon_groups, ("pokemon",), minimum),
        "vs_opponent_type": _rate_table(type_groups, ("type",), minimum),
        "watch_flags": {key: _rates(group, minimum) for key, group in flags.items()},
        "shield_usage": {
            outcome: _shields([row for row in rows if row.result == outcome], minimum)
            for outcome in ("win", "loss")
        },
        "common_loss_turning_points": notes,
        "loss_problem_attribution": {
            key: {"losses": len(group), "turning_points": _common_notes(group),
                  "sample_status": "too_small" if len(group) < minimum else "descriptive_only"}
            for key, group in categories.items()
        },
    }


def analyze_battles(rows, *, catalog=None, min_sample=10):
    if type(min_sample) is not int or min_sample < 1:
        raise ValueError("min_sample must be a positive integer")
    unique, duplicates = {}, 0
    for row in rows:
        if not isinstance(row, Observation):
            raise ValueError("Analysis requires validated battle observations")
        key = row.source, row.battle_id
        if key in unique:
            if unique[key] != row:
                raise ValueError(f"Conflicting duplicate battle id: {row.battle_id}")
            duplicates += 1
        unique[key] = row
    groups = defaultdict(list)
    for row in unique.values():
        # Loader supplies normalized cup as format_id; never pool unlike formats.
        groups[(row.league, row.format_id)].append(row)
    catalog = catalog or Catalog.pinned()
    names = _Names(catalog)
    return {
        "schema_version": 1,
        "battles": len(unique), "duplicate_rows_ignored": duplicates,
        "small_sample_threshold": min_sample,
        "type_source_timestamp": catalog.raw.get("timestamp"),
        "groups": [{"league": league, "format": cup, **_summarize(group, names, min_sample)}
                   for (league, cup), group in sorted(groups.items())],
        "limitations": [
            "Descriptive self-reported sample; no causal diagnosis, ladder forecast or team recommendation.",
            "Win rate is W/(W+L); ties and unknown results are reported separately, never as losses.",
            "Every rate reports its denominator and Wilson 95% sample interval; too_small means fewer "
            f"than {min_sample} decided battles. Larger samples still do not establish a reliable effect.",
            "Intervals assume independent games and do not correct repeated opponents, reporting bias or multiple comparisons.",
            "Formats are separated; dates, ratings, own teams and balance changes can still confound comparisons within a format.",
            "Lead tables use only per-battle my_lead and reported opp_lead; session leads are never backfilled. "
            "Older opp_lead values may only be the first name written, not a separately verified opening lead.",
            "Pokemon/types count each battle once per observed member/type. Type rows overlap. Unseen members are not inferred.",
            "Names resolve only to exact pinned source IDs/names and modifier spellings. Unresolved forms retain their token. "
            "Types are used for an ambiguous species only when ALL matching source forms share the same typing; otherwise unknown.",
            "Marowak includes its forms; Ground requires a resolved Ground type. Alolan Marowak alone does not flag Ground.",
            "Water+Grass means both types were observed on the team, including a dual-type member. Bite Dunsparce requires an observed Bite.",
            "Zero flag matches do not prove absence when teammates, forms or moves are unknown.",
            "Shield totals are explicit only. Events may be partial; [] never establishes zero shields used. "
            "Timing summaries use supplied phases and the first recorded turn, not an inferred first actual shield.",
            "Matchup/play/mixed labels are the logger's explicit attribution supported by a turning-point note, not independently proved causes. "
            "Unlabelled losses stay unknown; win rates and shield counts cannot assign blame.",
            "Common turning points group exact notes after case/whitespace normalization; different wording stays separate.",
        ],
    }


def analyze_directory(directory, *, league=None, cup=None, my_lead=None, min_sample=10):
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f"Battle-log directory does not exist: {directory}")
    if league is not None and league not in set(LEAGUE_IDS.values()):
        raise ValueError("League filter must be great, ultra or master")
    rows, read, skipped = [], [], []
    within_file_duplicates = 0
    for path in sorted(directory.rglob("*.csv")):
        text = path.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(StringIO(text))
        columns = [(name or "").strip() for name in reader.fieldnames or ()]
        headers = set(columns)
        if not EXPECTED.issubset(headers):
            if "result" in headers or {"opp_lead", "reviewed"}.issubset(headers):
                raise ValueError(f"{path}: missing required battle-log columns")
            skipped.append(str(path.relative_to(directory)))
            continue
        read.append(str(path.relative_to(directory)))
        reader.fieldnames = columns
        scopes = {}
        reviewed_count = 0
        for n, record in enumerate(reader, 2):
            try:
                reviewed = _bool(record.get("reviewed"))
            except ValueError as exc:
                raise ValueError(f"{path}: invalid reviewed flag at row {n}") from exc
            if reviewed:
                reviewed_count += 1
                scope = (record.get("cup") or "").strip()
                if not scope:
                    raise ValueError(f"{path}: reviewed row {n} needs a cup label (use Unspecified if unknown)")
                scopes[canonical_token(scope)] = scope
        before = len(rows)
        for _, scope in sorted(scopes.items()):
            try:
                parsed = parse_owner_log(text, format_id=canonical_token(scope), expected_cup=scope)
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            rows.extend(parsed)
        within_file_duplicates += reviewed_count - (len(rows) - before)
    # Validate duplicates across ALL files before filters can hide conflicting rows.
    all_rows = {}
    duplicates = within_file_duplicates
    for row in rows:
        key = row.source, row.battle_id
        if key in all_rows:
            if all_rows[key] != row:
                raise ValueError(f"Conflicting duplicate battle id: {row.battle_id}")
            duplicates += 1
        all_rows[key] = row
    catalog = Catalog.pinned()
    names = _Names(catalog)
    selected = [row for row in all_rows.values()
                if (league is None or row.league == league)
                and (cup is None or row.format_id == canonical_token(cup))
                and (my_lead is None or (row.battle_details and
                     known_name(row.battle_details.my_lead) and
                     names.get(row.battle_details.my_lead)[0] == names.get(my_lead)[0]))]
    report = analyze_battles(selected, catalog=catalog, min_sample=min_sample)
    report.update({"log_directory": str(directory), "battle_csv_files": read,
                   "skipped_non_battle_csv_files": skipped, "all_unique_battles": len(all_rows),
                   "duplicate_rows_ignored": duplicates,
                   "filters": {"league": league, "cup": cup, "my_lead": my_lead}})
    if not selected:
        report["status"] = "no_matching_battles"
    return report
