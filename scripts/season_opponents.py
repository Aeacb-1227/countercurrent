"""Offline, opt-in seasonal evidence. See docs/SEASON_OPPONENTS.md."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import UTC, date, datetime, time
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.meta_opponent_log import known_name
from countercurrent.meta_weights import _form_resolver

START = datetime(2026, 12, 1, 21, tzinfo=UTC)
KINDS = {"battle", "community", "party", "usage"}


def instant(value, end=False):
    if not value:
        raise ValueError("missing observation time")
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value), time.max if end else time.min, UTC)
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("timestamp needs UTC offset")
    return stamp.astimezone(UTC)


def required(row, key):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing " + key)
    return value.strip()


def observation(row, src, cutoff, resolve):
    kind = src["kind"]
    for field in ("season", "format_id", "league", "cup", "source", "rating_floor"):
        expected = src.get(field)
        if field == "league":
            expected = src.get("league_label", expected)
        if row.get(field) and row[field] != str(expected):
            raise ValueError("different " + field)
    if src["season"] != 29:
        raise ValueError("different season")
    if row.get("reported_date") and instant(row["reported_date"]) > cutoff:
        raise ValueError("future report")
    if kind in {"battle", "community"}:
        when = row.get("observed_date", row.get("date_time_local"))
        start, end = instant(when), instant(when, True)
    else:
        start = instant(row.get("window_start", src.get("window_start")))
        end = instant(row.get("window_end", src.get("window_end")), True)
    if not START <= start <= end <= cutoff:
        raise ValueError("outside season or cutoff")
    result = dict(start=start.isoformat(), end=end.isoformat())
    if kind == "usage":
        if row.get("section", "pick_rate") not in {"meta", "most_used", "pick_rate"}:
            raise ValueError("different usage section")
        names = [required(row, "pokemon")]
        unit = required(row, "value_kind")
        value = float(required(row, "value"))
        sample = int(row["battles"]) if row.get("battles") else None
        if sample is not None and sample <= 0:
            raise ValueError("invalid sample")
        if unit == "pct" and 0 <= value <= 100:
            rate = value / 100
        elif unit == "count" and value.is_integer() and sample and 0 <= value <= sample:
            rate = value / sample
        else:
            raise ValueError("invalid usage")
        result.update(rate=rate, value=value, unit=unit, battles=sample)
    elif kind == "party":
        names = required(row, "species_ids").split("/")
        count = int(required(row, "count"))
        if len(names) != 3 or count <= 0:
            raise ValueError("invalid party")
        result.update(count=count)
    else:
        names = [row[key] for key in ("opp_lead", "opp_second", "opp_third")]
        result.update(battle_id=required(row, "battle_id"), count=1)
    ids = [resolve(name) if known_name(name) else None for name in names]
    if any(known_name(name) and not sid for name, sid in zip(names, ids)):
        raise ValueError("unresolved form")
    seen = [sid for sid in ids if sid]
    if not seen or len(set(seen)) != len(seen) or (kind == "party" and None in ids):
        raise ValueError("missing or repeated species")
    return dict(result, species_ids=ids)


def collect(config, base_dir):
    cutoff = instant(config["as_of"])
    if not START <= cutoff <= datetime.now(UTC):
        raise ValueError("as_of must be within the elapsed season")
    resolve = _form_resolver(Catalog.pinned(season="daydream-destinations"),
                             config.get("form_aliases", {}))
    sources, records, windows = {}, {}, {}
    team_kinds = {}
    for src in config["sources"]:
        key = required(src, "id")
        origin = required(src, "origin")
        confidence = src["confidence"]
        if (key in sources or src["kind"] not in KINDS or src["authorized"] is not True
                or type(confidence) not in (float, int) or not 0 < confidence <= 1):
            raise ValueError("invalid source, authorization or confidence")
        for field in ("league", "format_id"):
            if required(src, field) != required(config, field):
                raise ValueError("mixed scope")
        captured = instant(required(src, "retrieved_at"))
        if captured > cutoff:
            raise ValueError("future retrieval")
        raw = (base_dir / required(src, "path")).read_bytes()
        audit = dict(id=key, origin=origin, kind=src["kind"], reference=required(src, "reference"),
                     retrieved_at=captured.isoformat(), sha256=hashlib.sha256(raw).hexdigest(),
                     confidence=confidence, season=src["season"], rating_floor=src.get("rating_floor"),
                     provider=src.get("source"), cup=src.get("cup"),
                     authorized=True, accepted=0, duplicates=0, excluded=Counter())
        sources[key] = audit
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("missing or duplicate CSV header")
        for number, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f"{key} row {number}: malformed CSV")
            try:
                item = observation(row, src, captured, resolve)
            except (ValueError, KeyError, OverflowError) as exc:
                reason = str(exc)
                if reason.startswith(("different ", "missing ", "outside ", "future ",
                                      "unresolved ", "timestamp needs", "invalid usage")):
                    audit["excluded"][reason] += 1
                else:
                    audit["excluded"]["invalid row"] += 1
                continue
            if "battle_id" in item:
                identity = (origin, "battle", item["battle_id"])
            else:
                # Allow successive rotations but never add a nested total.
                group = (origin, src["kind"])
                window = (item["start"], item["end"], src.get("rating_floor"))
                intervals = windows.setdefault(group, set())
                if window not in intervals:
                    for start, end, _ in intervals:
                        if start <= item["end"] and item["start"] <= end:
                            raise ValueError(f"{origin}: overlapping aggregate windows")
                    intervals.add(window)
                identity = (*group, window, tuple(item["species_ids"]))
            if src["kind"] != "usage":
                kind = identity[1]
                if team_kinds.setdefault(origin, kind) != kind:
                    raise ValueError(f"{origin}: choose party totals or underlying battles")
            ref = dict(source=key, row=number)
            if identity in records:
                old = records[identity]
                if old["observation"] != item:
                    raise ValueError(f"{key} row {number}: conflicting duplicate")
                old["provenance"].append(ref)
                audit["duplicates"] += 1
            else:
                records[identity] = dict(observation=item, provenance=[ref])
                audit["accepted"] += 1
    rows = list(records.values())
    # A mirror never adds confidence. Break equal confidence ties by stable ID.
    totals = Counter()
    strengths = {}
    for row in rows:
        refs = row["provenance"]
        refs.sort(key=lambda r: (-sources[r["source"]]["confidence"], r["source"]))
        source = refs[0]["source"]
        item = row["observation"]
        row["source"] = source
        row["confidence"] = sources[source]["confidence"]
        origin = sources[source]["origin"]
        if "rate" in item:
            group = ("usage", origin, *item["species_ids"])
            totals[group] += row["confidence"] * (item["battles"] or 1)
        elif None not in item["species_ids"]:
            group = ("team", origin)
            totals[group] += row["confidence"] * item["count"]
        else:
            continue
        strengths[group] = max(strengths.get(group, 0), row["confidence"])
    teams, usage = Counter(), Counter()
    mass = Counter()
    for (kind, origin, *species), strength in strengths.items():
        mass[(kind, *species)] += strength
    for row in rows:
        item = row["observation"]
        ids = item["species_ids"]
        origin = sources[row["source"]]["origin"]
        if "rate" in item:
            group = ("usage", origin, *ids)
            share = row["confidence"] * (item["battles"] or 1) / totals[group]
            weight = strengths[group] / mass[("usage", *ids)] * share
            usage[ids[0]] += weight * item["rate"]
        elif None in ids:
            weight = 0
        else:
            group = ("team", origin)
            share = row["confidence"] * item["count"] / totals[group]
            weight = strengths[group] / mass[("team",)] * share
            teams["/".join(ids)] += weight
        row["weight"] = weight
    return dict(season=29, start=START.isoformat(), as_of=cutoff.isoformat(),
                league=config["league"], format_id=config["format_id"],
                sources=sources, records=rows, team_weights=teams, pick_rates=usage)


def reweight(request, report, team_share, usage_share):
    """Project signals onto caller-supplied scenarios, preserving unmatched mass."""
    from copy import deepcopy
    from countercurrent.engine_contract import normalize_request
    from countercurrent.experiments import parse_scenarios
    from countercurrent.rulesets import ruleset_preflight

    if not (team_share >= 0 and usage_share >= 0 and 0 < team_share + usage_share < 1):
        raise ValueError("reserve a positive prior and choose nonnegative evidence shares")
    effective = deepcopy(request)
    kind, native, _ = normalize_request(effective)
    experiment = native.get("experiment", native)
    if kind == "guided" or "scenarios" not in experiment:
        raise ValueError("supply explicit scenarios")
    catalog = Catalog.pinned(season="daydream-destinations")
    rules = ruleset_preflight(experiment, catalog=catalog)
    if experiment["format_id"] != report["format_id"] or rules["league"] != report["league"]:
        raise ValueError("scenario scope mismatch")
    parsed = parse_scenarios(catalog, experiment["scenarios"])
    prior = {key: weight for key, _, weight, _ in parsed}
    lines = {key: "/".join(member.species_id for member in team) for key, team, _, _ in parsed}
    totals = Counter()
    for key, line in lines.items():
        totals[line] += prior[key]
    appearances = {line: sum(report["pick_rates"].get(sid, 0) for sid in line.split("/"))
                   for line in totals}
    coverage = sum(report["team_weights"].get(line, 0) for line in totals)
    appearance_total = sum(appearances.values())
    if (team_share and not coverage) or (usage_share and not appearance_total):
        raise ValueError("no matching evidence for requested share")
    prior_mass = 1 - usage_share - team_share * coverage
    total = sum(prior.values())
    for scenario in experiment["scenarios"]:
        key = scenario["id"]
        line = lines[key]
        evidence = team_share * report["team_weights"].get(line, 0)
        if usage_share:
            evidence += usage_share * appearances[line] / appearance_total
        scenario["weight"] = prior_mass * prior[key] / total + evidence * prior[key] / totals[line]
    return dict(request=effective, matched_team_mass=coverage, retained_prior=prior_mass,
                team_share=team_share, usage_share=usage_share)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--team-share", type=float, default=0)
    parser.add_argument("--usage-share", type=float, default=0)
    args = parser.parse_args()
    config = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = collect(config, args.manifest.parent)
    if args.request:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        report["projection"] = reweight(request, report, args.team_share, args.usage_share)
    elif args.team_share or args.usage_share:
        parser.error("shares require --request")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
