"""The 6 November public usage reading stays verbatim and matches the tidy CSV."""
import csv
import hashlib
import re
import unittest
from datetime import date
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_PATH = ROOT / "data" / "meta" / "2026-11-06-public-usage-snapshot.txt"
CSV_PATH = ROOT / "data" / "meta" / "2026-11-06-public-usage-snapshot.csv"
TEXT_SHA256 = "4b5b058981a534f32e2262943fc8ab4caec98015111d162691b23d7464a36568"
COLUMNS = (
    "source", "league", "cup", "rating_floor", "battles", "window_start",
    "window_end", "section", "pokemon", "value", "value_kind", "trend_pct",
)
BLOCK = re.compile(
    r"^### (GREAT|ULTRA|MASTER) Mega, (floor \d+|all ratings) - "
    r"(\d+) battles, (\d{4}-\d{2}-\d{2})\.\.(\d{2}-\d{2})(?: \(in progress\))?$"
)
COUNT = re.compile(r"^(.+?):(\d+):([+-]\d+)?$")
PCT = re.compile(r"^(.+?):(\d+(?:\.\d+)?)$")
WINS_LOSSES = re.compile(r"^(.+?) (\d+)W/(\d+)L$")
DASH_RECORD = re.compile(r"^(.+?) (\d+)-(\d+)$")


def _window_end(start: date, month_day: str) -> date:
    month, day = (int(part) for part in month_day.split("-"))
    end = date(start.year, month, day)
    if end < start:
        end = date(start.year + 1, month, day)
    return end


def _entry(token: str) -> tuple[str, str, str, str]:
    count = COUNT.fullmatch(token)
    if count:
        return count.group(1), count.group(2), "count", count.group(3) or ""
    pct = PCT.fullmatch(token)
    if pct:
        return pct.group(1), pct.group(2), "pct", ""
    record = WINS_LOSSES.fullmatch(token) or DASH_RECORD.fullmatch(token)
    if record:
        return record.group(1), f"{record.group(2)}-{record.group(3)}", "wl", ""
    raise ValueError(f"Unrecognized usage figure: {token}")


def usage_rows(text: str) -> tuple[dict[str, str], ...]:
    source = ""
    block = None
    rows = []
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## SOURCE: "):
            source = line.removeprefix("## SOURCE: ").split(" http", 1)[0].strip()
            if source not in {"GO Battle Log", "BattleFlow"}:
                raise ValueError(f"Unknown usage source on line {line_number}")
            block = None
            continue
        if line.startswith("### "):
            if not source:
                raise ValueError(f"Usage block before its source on line {line_number}")
            found = BLOCK.fullmatch(line)
            if not found:
                raise ValueError(f"Unrecognized usage block on line {line_number}")
            league, floor, battles, start_text, end_text = found.groups()
            start = date.fromisoformat(start_text)
            block = {
                "source": source,
                "league": league.lower(),
                "cup": "Mega",
                "rating_floor": "all" if floor == "all ratings" else floor.removeprefix("floor "),
                "battles": battles,
                "window_start": start.isoformat(),
                "window_end": _window_end(start, end_text).isoformat(),
            }
            continue
        if line.startswith("#") or line.startswith("("):
            continue
        if block is None or ": " not in line:
            raise ValueError(f"Usage figure outside a block on line {line_number}")
        section, _, body = line.partition(": ")
        if not section.isidentifier() or not body:
            raise ValueError(f"Unrecognized usage section on line {line_number}")
        for token in body.split("; "):
            pokemon, value, kind, trend = _entry(token)
            rows.append({
                **block,
                "section": section,
                "pokemon": pokemon,
                "value": value,
                "value_kind": kind,
                "trend_pct": trend,
            })
    return tuple(rows)


def usage_csv(text: str) -> str:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for row in usage_rows(text):
        writer.writerow(row)
    return stream.getvalue()


class PublicUsageSnapshotTests(unittest.TestCase):
    def test_verbatim_reading_and_tidy_rows(self):
        raw = TEXT_PATH.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), TEXT_SHA256)
        text = raw.decode("utf-8")
        self.assertEqual(CSV_PATH.read_text(encoding="utf-8"), usage_csv(text))
        rows = usage_rows(text)
        with CSV_PATH.open(encoding="utf-8") as stream:
            self.assertEqual(list(csv.DictReader(stream).fieldnames), list(COLUMNS))
        great = [row for row in rows if row["source"] == "GO Battle Log" and row["league"] == "great"
                 and row["rating_floor"] == "0"]
        mimikyu = next(row for row in great if row["section"] == "meta" and row["pokemon"] == "mimikyu")
        self.assertEqual((mimikyu["value"], mimikyu["value_kind"], mimikyu["trend_pct"]), ("64", "count", "+51"))
        melmetal = next(row for row in great if row["section"] == "meta" and row["pokemon"] == "melmetal")
        self.assertEqual(melmetal["trend_pct"], "")
        team = next(row for row in great if row["section"] == "top_teams")
        self.assertEqual((team["pokemon"], team["value"], team["value_kind"]),
                         ("melmetal/mimikyu/altaria", "3-4", "wl"))
        unknown = next(row for row in great if row["section"] == "third" and row["pokemon"] == "?")
        self.assertEqual((unknown["value"], unknown["trend_pct"]), ("39", "+23"))
        higher = next(row for row in rows if row["rating_floor"] == "2000" and row["section"] == "meta"
                      and row["pokemon"] == "mimikyu")
        self.assertEqual((higher["battles"], higher["window_start"], higher["window_end"]),
                         ("311", "2026-10-12", "2026-11-06"))
        ultra_sections = {row["section"] for row in rows if row["league"] == "ultra"}
        master_sections = {row["section"] for row in rows if row["league"] == "master"}
        self.assertEqual(ultra_sections, {"meta", "lead", "top_cores"})
        self.assertEqual(master_sections, {"meta", "lead", "top_cores"})
        flow = [row for row in rows if row["source"] == "BattleFlow"]
        self.assertTrue(flow)
        self.assertTrue(all(row["value_kind"] == "pct" and row["rating_floor"] == "all" for row in flow))
        self.assertEqual(flow[0]["window_end"], "2026-11-10")
        duplicate = next(row for row in flow if row["pokemon"] == "Quagsire(2nd entry as shown)")
        self.assertEqual(duplicate["value"], "4.2")


if __name__ == "__main__":
    unittest.main()
