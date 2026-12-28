"""Forgiving parser for phone-typed GBL notes, CSV tables and JSON battle lists.

This layer reads what a player actually pastes. It does not invent missing
leads, dates, teams or unseen backlines. Natural lag notes such as ``lag``,
``lagged`` and ``game lagged`` are recorded as lag. Ambiguous shorts such as
``gl`` are not treated as lag, because they also mean Great League. Existing
strict owner-CSV and ``battle_log.parse_log`` paths stay unchanged.
"""
from __future__ import annotations

from collections import defaultdict
import csv
from dataclasses import dataclass, field
from io import StringIO
import json
import re

from .battle_log import UNKNOWN, SpeciesNames, parse_log, slots
from .catalog import Catalog
from .cup_config import species_name_index
from .season_overlay import DAYDREAM_DESTINATIONS


LAG_CLAUSE = re.compile(
    r"(?ix)"
    r"(?:^|[\s,;/|\#(\[]+)"
    r"(?:(?:lost\s+to|due\s+to|because\s+of|from)\s+)?"
    r"(?:(?:game\s+)?lag(?:ged|ging)?(?:\s+out)?|lag\s+loss)"
    r"(?:$|[\s,;/#)\]]+)"
)
FORMAT_PREFIX = re.compile(
    r"(?i)^(?:great\s+league|ultra\s+league|master\s+league|little\s+cup|"
    r"gl|ul|ml)(?:\s*[:\-]\s*|\s+)"
)
FORMAT_ONLY = re.compile(
    r"(?i)^(?:great\s+league|ultra\s+league|master\s+league|little\s+cup|gl|ul|ml)$"
)
TRAILING_FORMAT = re.compile(
    r"(?i)(?:[\s,;]+(?:great\s+league|ultra\s+league|master\s+league|little\s+cup|gl|ul|ml))+$"
)
TRAILING_CAUSE = re.compile(
    r"(?ix)(?:[\s,;/#(\[]+)"
    r"(?P<note>"
    r"misclick|misplay|mistake|fat[\s-]?finger(?:ed)?|wrong\s+move|"
    r"execution(?:\s+error)?|small\s+mistake|"
    r"missed\s+catch|failed\s+catch|"
    r"missed\s+swap|late\s+swap|missed\s+switch|didn'?t\s+swap|"
    r"bad\s+shield|missed\s+shield|over[\s-]?shield(?:ed)?|shielded\s+wrong|"
    r"baited|took\s+the\s+bait|"
    r"bad\s+lead|lost\s+lead"
    r")\s*[)\]]?\s*$"
)
FILLER_TOKENS = {
    "because", "of", "due", "to", "from", "out", "vs", "versus", "against",
    "the", "a", "an", "game", "and",
}
CSV_HEADER_KEYS = {
    "result", "outcome", "wl", "w/l", "opp_lead", "opponent_lead",
    "opp_second", "opponent_second", "opp_third", "opponent_third", "opponents",
}
PAGE_HEADER = re.compile(
    r"(?i)^(?:page|battles?|games?)\s*\d+(?:\s*[-–to]+\s*\d+)?(?:\s+of\s+\d+)?$"
)
NUMBER_PREFIX = re.compile(
    r"(?i)^(?:battle\s*)?#?\d{1,3}(?:[\.\)\:\-]|[\.\)\:\-]\s+)\s*"
)
RESULT_WORDS = {
    "w": "W", "win": "W", "won": "W", "wins": "W", "victory": "W",
    "l": "L", "loss": "L", "lost": "L", "lose": "L", "defeat": "L", "losses": "L",
    "t": "T", "tie": "T", "tied": "T", "draw": "T",
}
COMPACT_RESULTS = re.compile(r"^[WLTwlt]{2,}$")
SET_RECORD = re.compile(r"(?i)^(?:set\s*)?(\d+)\s*[-–:]\s*(\d+)(?:\s*[-–:]\s*(\d+))?$")
CSV_HINTS = {
    "result", "outcome", "wl", "w/l", "opp_lead", "opponent_lead", "lead",
    "opp_second", "opp_third", "opponents", "lag", "my_lead",
}
# Unambiguous community shorts only. Ambiguous tokens stay unresolved.
NICKNAMES = {
    "azu": "azumarill", "azumarill": "azumarill",
    "jelli": "jellicent", "jellicent": "jellicent",
    "skarm": "skarmory", "skarmory": "skarmory",
    "gfisk": "stunfisk_galarian", "g stunfisk": "stunfisk_galarian",
    "galarian stunfisk": "stunfisk_galarian",
    "medi": "medicham", "medicham": "medicham",
    "sable": "sableye", "sableye": "sableye",
    "clod": "clodsire", "clodsire": "clodsire",
    "dunsparce": "dunsparce", "dun": "dunsparce",
    "talon": "talonflame", "talonflame": "talonflame",
    "noctowl": "noctowl", "owl": "noctowl",
    "lanturn": "lanturn",
    "altaria": "altaria", "alta": "altaria",
    "regi": "registeel", "registeel": "registeel",
    "bastie": "bastiodon", "bastiodon": "bastiodon",
    "umbreon": "umbreon", "umbre": "umbreon",
    "wiggly": "wigglytuff", "wigglytuff": "wigglytuff",
    "gunfisk": "stunfisk_galarian",
    "dd": "dragonair", "dragonair": "dragonair",
    "acha": "charizard",  # never used unless unique; kept out of resolve if ambiguous
    "fisk": "stunfisk",
    "trev": "trevenant", "trevenant": "trevenant",
    "froslass": "froslass",
    "nidoqueen": "nidoqueen", "nq": "nidoqueen",
    "nidoking": "nidoking",
    "swampert": "swampert", "swamp": "swampert",
    "whiscash": "whiscash",
    "quag": "quagsire", "quagsire": "quagsire",
    "cress": "cresselia", "cresselia": "cresselia",
    "gira": "giratina_altered",
    "origin": "giratina_origin",
    "melmetal": "melmetal", "mel": "melmetal",
    "dialga": "dialga",
    "palkia": "palkia",
    "mewtwo": "mewtwo",
    "groudon": "groudon",
    "kyogre": "kyogre",
    "lugia": "lugia",
    "hooh": "ho_oh", "ho-oh": "ho_oh", "ho oh": "ho_oh",
    "toge": "togekiss", "togekiss": "togekiss",
    "excadrill": "excadrill", "drill": "excadrill",
    "metagross": "metagross", "meta": "metagross",
    "dragonite": "dragonite", "dnite": "dragonite",
    "garchomp": "garchomp", "chomp": "garchomp",
    "zacian": "zacian",
    "zamazenta": "zamazenta",
    "landorus": "landorus_therian", "lando": "landorus_therian",
    "therian": "landorus_therian",
}
# Drop nicknames that are too short/ambiguous for automatic expansion.
NICKNAMES.pop("acha", None)
NICKNAMES.pop("meta", None)
NICKNAMES.pop("owl", None)
NICKNAMES.pop("drill", None)
NICKNAMES.pop("origin", None)
NICKNAMES.pop("therian", None)
NICKNAMES.pop("gira", None)


@dataclass(frozen=True)
class PastedBattle:
    result: str | None
    opponents: tuple[str | None, str | None, str | None]
    team: tuple[str, ...] | None = None
    lead: str | None = None
    lag: bool = False
    note: str | None = None
    line: int | None = None
    raw: str | None = None


@dataclass
class PastedLog:
    battles: list[PastedBattle] = field(default_factory=list)
    team: tuple[str, ...] | None = None
    lead: str | None = None
    notes: list[str] = field(default_factory=list)
    source_kind: str = "plain_text"
    skipped: list[dict] = field(default_factory=list)
    ratings_after_set: list[int] = field(default_factory=list)


class ForgivingNames(SpeciesNames):
    """Exact source names plus a small unambiguous nickname table."""

    def __init__(self, catalog):
        super().__init__(catalog)
        self.catalog = catalog
        self.phrases = sorted(
            {self.key(name) for name in species_name_index(catalog)}
            | {self.key(sid.replace("_", " ")) for sid in catalog.species}
            | {self.key(alias) for alias in NICKNAMES},
            key=lambda item: (-len(item.split()), -len(item), item),
        )

    def resolve(self, name):
        if name is None:
            return None
        found = super().resolve(name)
        if found:
            return found
        alias = NICKNAMES.get(self.key(name))
        if alias:
            if alias in self.ids:
                return alias
            return super().resolve(alias)
        return None

    def greedy_slots(self, text):
        remaining = self.key(text)
        found = []
        while remaining and len(found) < 3:
            match = next((phrase for phrase in self.phrases
                          if remaining == phrase or remaining.startswith(phrase + " ")), None)
            if match is None:
                token, _, rest = remaining.partition(" ")
                found.append(token)
                remaining = rest
                continue
            found.append(match)
            remaining = remaining[len(match):].strip()
        if remaining:
            found.append(remaining)
        return tuple(found)


def _blank_opponents():
    return (None, None, None)


def _pad_opponents(values):
    cleaned = []
    for item in values:
        if item is None:
            cleaned.append(None)
            continue
        text = str(item).strip()
        cleaned.append(None if text.casefold() in UNKNOWN else text)
    while len(cleaned) < 3:
        cleaned.append(None)
    if len(cleaned) > 3:
        raise ValueError("expected at most three opponent slots")
    return tuple(cleaned[:3])


def _result_token(value):
    if value is None:
        return None
    text = str(value).strip().casefold()
    if text in UNKNOWN:
        return None
    return RESULT_WORDS.get(text)


def _truthy_lag(value):
    if value is None or value == "":
        return False
    if type(value) is bool:
        return value
    text = str(value).strip().casefold()
    return text in {"1", "true", "yes", "y", "lag", "lagged", "lagging",
                    "game lag", "game lagged", "lagged out", "lag loss"}


def detect_lag(text):
    return bool(text and LAG_CLAUSE.search(" " + text + " "))


def strip_lag(text):
    if not text:
        return text
    cleaned = LAG_CLAUSE.sub(" ", " " + text + " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,;/#|-")
    cleaned = re.sub(r"(?i)^(?:vs|versus|against)\s+", "", cleaned)
    cleaned = re.sub(r"(?i)\s+(?:vs|versus|against)$", "", cleaned)
    return cleaned.strip(" ,;/#|-")


def strip_format_prefix(text):
    if not text:
        return text
    return FORMAT_PREFIX.sub("", text).strip()


def strip_trailing_format(text):
    if not text:
        return text
    return TRAILING_FORMAT.sub("", text).strip(" ,;/#|-")


def peel_cause_note(text):
    if not text:
        return text, None
    match = TRAILING_CAUSE.search(text)
    if not match:
        return text, None
    return text[:match.start()].strip(" ,;/#|-"), match.group("note").strip()


def _normalize_slot(item):
    if item is None:
        return None
    text = str(item).strip()
    if not text or text.casefold() in UNKNOWN:
        return None
    if text.casefold() in FILLER_TOKENS:
        return None
    return text


def _positional_slots(values):
    return tuple(_normalize_slot(item) for item in values)


def _compact_guessed_slots(values):
    return tuple(token for token in (_normalize_slot(item) for item in values) if token)


def _normalize_result_words(line):
    def replace(match):
        word = match.group(0)
        mapped = RESULT_WORDS.get(word.casefold())
        return mapped if mapped and len(word) > 1 else word

    return re.sub(r"(?i)\b(?:win|won|wins|victory|loss|lost|lose|defeat|losses|tie|tied|draw)\b",
                  replace, line)


def _csv_rows(source):
    sample = source.lstrip("\ufeff")
    reader = csv.DictReader(StringIO(sample))
    if not reader.fieldnames:
        return None
    headers = {re.sub(r"[\s\-]+", "_", (name or "").strip().casefold()) for name in reader.fieldnames}
    if not headers & CSV_HINTS and "result" not in headers:
        # A comma-separated battle line is not a table.
        first = sample.splitlines()[0]
        if not any(hint in first.casefold() for hint in ("result", "opp_", "opponent", "w/l")):
            return None
    rows = []
    for index, raw in enumerate(reader, 2):
        row = {re.sub(r"[\s\-]+", "_", (key or "").strip().casefold()): (value or "").strip()
               for key, value in raw.items()}
        rows.append((index, row))
    return rows


def _from_mapping(row, *, line=None, team=None, lead=None):
    result = _result_token(row.get("result") or row.get("outcome") or row.get("wl") or row.get("w/l"))
    opponents = row.get("opponents")
    if isinstance(opponents, str):
        opp = _pad_opponents(slots(opponents) if re.search(r"[,/]", opponents) else opponents.split())
    elif isinstance(opponents, (list, tuple)):
        opp = _pad_opponents(opponents)
    else:
        opp = _pad_opponents((
            row.get("opp_lead") or row.get("opponent_lead") or row.get("lead") or row.get("opp1"),
            row.get("opp_second") or row.get("opponent_second") or row.get("opp2"),
            row.get("opp_third") or row.get("opponent_third") or row.get("opp3"),
        ))
    own_team = row.get("team") or row.get("my_team") or row.get("own_team")
    if isinstance(own_team, str) and own_team.strip():
        parsed_team = slots(own_team) if re.search(r"[,/|]", own_team) else tuple(own_team.split())
        team = parsed_team if len(parsed_team) == 3 else team
    elif isinstance(own_team, (list, tuple)) and len(own_team) == 3:
        team = tuple(own_team)
    own_lead = row.get("my_lead") or row.get("own_lead") or row.get("player_lead") or lead
    if isinstance(own_lead, str) and own_lead.strip().casefold() in UNKNOWN:
        own_lead = None
    note = row.get("note") or row.get("notes") or row.get("comment")
    lag = _truthy_lag(row.get("lag") or row.get("lagged")) or detect_lag(note or "")
    return PastedBattle(result, opp, team, own_lead or None, lag, note or None, line, None)


def _parse_json(source, *, team=None, lead=None):
    payload = json.loads(source)
    if isinstance(payload, dict):
        team = tuple(payload["team"]) if isinstance(payload.get("team"), list) and len(payload["team"]) == 3 else team
        lead = payload.get("lead") or lead
        rows = payload.get("battles") or payload.get("records") or payload.get("log")
        if rows is None:
            raise ValueError("JSON battle log needs a battles array")
    elif isinstance(payload, list):
        rows = payload
    else:
        raise ValueError("JSON battle log must be an object or array")
    if type(rows) is not list:
        raise ValueError("JSON battles must be an array")
    log = PastedLog(team=team, lead=lead, source_kind="json")
    for index, row in enumerate(rows, 1):
        if isinstance(row, str):
            nested = parse_pasted_log(row, team=team, lead=lead)
            log.battles.extend(nested.battles)
            continue
        if not isinstance(row, dict):
            raise ValueError(f"JSON battle {index} must be an object or shorthand line")
        battle = _from_mapping(row, line=index, team=team, lead=lead)
        if battle.team:
            team = battle.team
        if battle.lead:
            lead = battle.lead
        log.battles.append(battle)
    log.team, log.lead = team, lead
    return log


def _parse_csv(source, *, team=None, lead=None):
    rows = _csv_rows(source)
    if rows is None:
        return None
    log = PastedLog(team=team, lead=lead, source_kind="csv")
    for line, row in rows:
        battle = _from_mapping(row, line=line, team=team, lead=lead)
        if battle.result is None and all(slot is None for slot in battle.opponents):
            log.skipped.append({"line": line, "reason": "empty csv row"})
            continue
        log.battles.append(battle)
        if battle.team:
            team = battle.team
        if battle.lead:
            lead = battle.lead
    log.team, log.lead = team, lead
    return log


def _looks_like_csv(source):
    for raw in source.splitlines():
        line = raw.strip()
        if not line:
            continue
        if "," not in line:
            return False
        headers = {re.sub(r"[\s\-]+", "_", part.strip().casefold())
                   for part in line.split(",")}
        if not headers & CSV_HEADER_KEYS:
            return False
        last = line.casefold().split(",")[-1].strip()
        if re.fullmatch(r"[wlt]", last) or last in RESULT_WORDS:
            return False
        return True
    return False


def _extract_result(line):
    lag = detect_lag(line)
    cleaned = strip_lag(line) if lag else line
    cleaned = strip_format_prefix(cleaned)
    cleaned = strip_trailing_format(cleaned)
    cleaned, cause_note = peel_cause_note(cleaned)
    cleaned = _normalize_result_words(cleaned).strip()
    if COMPACT_RESULTS.fullmatch(cleaned.replace(" ", "")):
        return None, cleaned, lag, None
    # Result-first: "L: foo" / "win foo" / "W foo"
    start = re.match(r"(?i)^([wlt]|win|loss|tie)\s*[:.\-)]\s*(.*)$", cleaned)
    if start:
        result = _result_token(start.group(1))
        rest = start.group(2).strip()
        note = cause_note
        if " #" in rest:
            rest, _, extra = rest.partition(" #")
            note = extra or note
        return result, rest, lag, note
    start = re.match(r"(?i)^([wlt])\s+(.+)$", cleaned)
    if start and not re.search(r"[,/]", start.group(2)[:1]):
        return start.group(1).upper(), start.group(2).strip(), lag, cause_note
    end = re.search(r"(?i)(?:^|[\s,;])([wlt]|win|loss|tie)\s*(?:\((.*)\))?\s*$", cleaned)
    if end:
        body = cleaned[:end.start()].strip(" -:")
        note = end.group(2) or cause_note
        return _result_token(end.group(1)), body, lag, note
    # Keep trailing observed-move or free-text notes after the result token.
    trailed = re.search(r"(?i)(?:^|[\s,;])([wlt]|win|loss|tie)\s+(.+)$", cleaned)
    if trailed and not re.search(r"[,/]", trailed.group(2)):
        body = cleaned[:trailed.start()].strip(" -:")
        note = trailed.group(2).strip() or cause_note
        return _result_token(trailed.group(1)), body, lag, note
    if cleaned.upper() in {"W", "L", "T"}:
        return cleaned.upper(), "", lag, cause_note
    return None, cleaned, lag, cause_note


def parse_pasted_log(source, *, team=None, lead=None, catalog=None):
    """Parse pasted text, CSV or JSON into battles. Missing facts stay missing."""
    if source is None:
        raise ValueError("Battle log text is required")
    if not isinstance(source, str):
        raise ValueError("Battle log must be text")
    text = source.lstrip("\ufeff")
    if team is not None:
        if isinstance(team, str):
            team = slots(team) if re.search(r"[,/]", team) else tuple(team.split())
        team = tuple(team)
        if len(team) != 3 or any(str(x).casefold() in UNKNOWN for x in team):
            raise ValueError("Team requires three named members")
    stripped = text.strip()
    if stripped[:1] in {"{", "["}:
        return _parse_json(stripped, team=team, lead=lead)
    if _looks_like_csv(stripped):
        parsed = _parse_csv(stripped, team=team, lead=lead)
        if parsed is not None:
            return parsed

    names = ForgivingNames(catalog or Catalog.pinned(season=DAYDREAM_DESTINATIONS))
    log = PastedLog(team=team, lead=lead, source_kind="plain_text")
    current_team, current_lead = team, lead
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("\ufeff").strip()
        if not line:
            continue
        if PAGE_HEADER.fullmatch(line) or SET_RECORD.fullmatch(line) or FORMAT_ONLY.fullmatch(line):
            log.notes.append(line)
            continue
        if re.fullmatch(r"-?\d{3,4}", line) or re.fullmatch(r"(?i)rating\s*:\s*\d+", line):
            digits = re.search(r"\d+", line)
            if digits:
                log.ratings_after_set.append(int(digits.group()))
            continue
        key, separator, value = line.partition(":")
        if key.casefold() in {"team", "my team", "own team"} and separator:
            new_team = slots(value) if re.search(r"[,/]", value) else names.greedy_slots(value)
            if len(new_team) == 1 and new_team[0].casefold() in UNKNOWN:
                current_team = None
            elif len(new_team) != 3:
                raise ValueError(f"Line {number}: Team requires three named members")
            else:
                if new_team != current_team:
                    current_lead = None
                current_team = tuple(new_team)
            continue
        if key.casefold() in {"lead", "my lead", "own lead"} and separator:
            current_lead = None if value.strip().casefold() in UNKNOWN else value.strip()
            continue
        if line.startswith(("#", "(")) and _result_token(line.strip("#() ")) is None:
            log.notes.append(line)
            continue

        compact = NUMBER_PREFIX.sub("", line).strip()
        compact_results = compact.replace(" ", "")
        if COMPACT_RESULTS.fullmatch(compact_results):
            for offset, mark in enumerate(compact_results.upper()):
                log.battles.append(PastedBattle(
                    mark, _blank_opponents(), current_team, current_lead, False, None,
                    number, raw))
            continue

        numbered = strip_format_prefix(NUMBER_PREFIX.sub("", line).strip())
        result, body, lag, note = _extract_result(numbered)
        if result is None:
            # Fall back to the existing strict parser for already-supported lines.
            fallback = strip_lag(numbered) if detect_lag(numbered) else numbered
            fallback = strip_trailing_format(strip_format_prefix(fallback))
            fallback, _ = peel_cause_note(fallback)
            try:
                parsed = parse_log(fallback, team=current_team, lead=current_lead)
            except ValueError:
                parsed = ()
            if parsed and parsed[0].battles:
                battle = parsed[0].battles[0]
                log.battles.append(PastedBattle(
                    battle.result, battle.opponents, battle.team, battle.lead,
                    detect_lag(numbered) or detect_lag(battle.note or ""),
                    battle.note, number, raw))
                continue
            log.notes.append(line)
            continue

        opponents = _blank_opponents()
        if body:
            if re.search(r"[,/]", body):
                opponents = _pad_opponents(_positional_slots(slots(body)))
            else:
                tokens = _compact_guessed_slots(names.greedy_slots(body))
                if 1 <= len(tokens) <= 3:
                    opponents = _pad_opponents(tokens)
                elif tokens:
                    log.skipped.append({"line": number, "reason": "could not split opponent names",
                                        "text": body})
                    opponents = _pad_opponents((body,))
        log.battles.append(PastedBattle(
            result, opponents, current_team, current_lead, lag, note, number, raw))
    log.team, log.lead = current_team, current_lead
    return log


def resolve_battle_names(log, names):
    """Attach resolved IDs without guessing ambiguous forms."""
    resolved = []
    unresolved = set()
    for battle in log.battles:
        opponents = []
        for slot in battle.opponents:
            if slot is None:
                opponents.append(None)
                continue
            sid = names.resolve(slot)
            if sid is None:
                unresolved.add(slot)
            opponents.append(sid or slot)
        team = tuple(names.resolve(member) or member for member in battle.team) if battle.team else None
        lead = (names.resolve(battle.lead) or battle.lead) if battle.lead else None
        resolved.append(PastedBattle(battle.result, tuple(opponents), team, lead,
                                     battle.lag, battle.note, battle.line, battle.raw))
    return resolved, sorted(unresolved)
