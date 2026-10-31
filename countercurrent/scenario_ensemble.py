"""Project dated opponent-only observations into explicit loadout hypotheses.

Caller declarations are not authenticated observations or population priors.
Preparation is independent of candidate teams and performs no battles.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from datetime import date
from random import Random

from .catalog import Catalog, check_ivs, load_reference_cpm
from .experiment_cache import dependencies, digest
from .experiments import (Build, count, modeled_member, obj, parse_scenarios,
                          source_pool, team_json, text_id)
from research_engine.battle_state_core import SpecialMechanicRequired


SOURCE_KINDS = {"firsthand", "self_report", "crowdsourced", "published_footage", "tournament"}


def _day(value, name, *, nullable=False):
    if value is None and nullable:
        return None
    if type(value) is not str:
        raise ValueError(name + " must be an ISO calendar date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(name + " must be an ISO calendar date") from exc


def _strings(value, name):
    if type(value) is not list or any(type(x) is not str or not x.strip() for x in value):
        raise ValueError(name + " must be an array of nonempty exact IDs")
    if len(value) != len(set(value)):
        raise ValueError("Duplicate " + name)
    return value


def _member(catalog, raw):
    obj(raw, {"species_id", "fast_move", "charged_moves_seen", "charged_moves_complete",
              "ivs", "iv_hypotheses"}, {"species_id"})
    sid = text_id(raw["species_id"])
    if sid not in catalog.species:
        raise ValueError("Unknown exact source form: " + sid + "; resolve names/forms explicitly")
    p = catalog.species[sid]
    fast = raw.get("fast_move")
    if fast is not None and (type(fast) is not str or fast not in p["fastMoves"]):
        raise ValueError("Observed Fast Attack is not declared for " + sid)
    charged = _strings(raw.get("charged_moves_seen", []), "charged_moves_seen")
    if len(charged) > 2 or any(x not in p["chargedMoves"] for x in charged):
        raise ValueError("Observed Charged Attacks are not declared ordinary slots for " + sid)
    complete = raw.get("charged_moves_complete", False)
    if type(complete) is not bool or (complete and not charged):
        raise ValueError("charged_moves_complete needs an explicit boolean and nonempty confirmed slots")
    ivs = raw.get("ivs")
    hypotheses = raw.get("iv_hypotheses")
    if ivs is not None:
        if type(ivs) is not list:
            raise ValueError("Observed IVs must be an explicit array")
        check_ivs(ivs)
    if hypotheses is not None:
        if ivs is not None or type(hypotheses) is not list or not 1 <= len(hypotheses) <= 20:
            raise ValueError("iv_hypotheses needs 1..20 explicit spreads and unknown observed IVs")
        for spread in hypotheses:
            if type(spread) is not list:
                raise ValueError("Each IV hypothesis must be an array")
            check_ivs(spread)
        if len({tuple(x) for x in hypotheses}) != len(hypotheses):
            raise ValueError("Duplicate IV hypothesis")
    return {"species_id": sid, "fast_move": fast, "charged_moves_seen": sorted(charged),
            "charged_moves_complete": complete, "ivs": ivs, "iv_hypotheses": hypotheses}


def canonical_observations(catalog, records):
    """Strict opponent-only records; repeated identities must agree exactly."""
    if type(records) is not list or not 1 <= len(records) <= 10000:
        raise ValueError("observations must contain 1..10000 opponent-only records")
    found = {}
    allowed = {"source", "battle_id", "source_family", "recording_id", "creator_id",
               "duplicate_group_ids", "reported_date", "observed_date", "format_id", "league",
               "source_kind", "team", "backline_order_known"}
    required = allowed - {"duplicate_group_ids", "backline_order_known"}
    for raw in records:
        obj(raw, allowed, required)
        row = deepcopy(raw)
        for field in ("source", "battle_id", "source_family", "recording_id", "creator_id",
                      "format_id", "league"):
            text_id(row[field])
        if type(row["source_kind"]) is not str or row["source_kind"] not in SOURCE_KINDS:
            raise ValueError("Unknown observation source_kind")
        reported = _day(row["reported_date"], "reported_date")
        observed = _day(row["observed_date"], "observed_date", nullable=True)
        if observed is not None and observed > reported:
            raise ValueError("Observed date cannot be after reported date")
        row["duplicate_group_ids"] = sorted(_strings(row.get("duplicate_group_ids", []), "duplicate_group_ids"))
        order_known = row.get("backline_order_known", False)
        if type(order_known) is not bool:
            raise ValueError("backline_order_known must be boolean")
        row["backline_order_known"] = order_known
        if type(row["team"]) is not list or len(row["team"]) != 3:
            raise ValueError("Only complete lead-first opposing triples can enter the scenario ensemble")
        row["team"] = [_member(catalog, m) for m in row["team"]]
        if len({catalog.species[m["species_id"]]["dex"] for m in row["team"]}) != 3:
            raise ValueError("Observed team repeats a Pokédex species, including alternate forms")
        identity = (row["source"], row["battle_id"])
        if identity in found and found[identity] != row:
            raise ValueError("Conflicting repeated source/battle observation")
        found[identity] = row
    return [found[k] for k in sorted(found)]


class _Groups:
    def __init__(self, n):
        self.parent = list(range(n))

    def root(self, n):
        while self.parent[n] != n:
            self.parent[n] = self.parent[self.parent[n]]
            n = self.parent[n]
        return n

    def join(self, a, b):
        self.parent[self.root(b)] = self.root(a)


def _linked_groups(rows, *, families):
    groups = _Groups(len(rows))
    seen = {}
    for i, row in enumerate(rows):
        keys = [("duplicate", x) for x in row["duplicate_group_ids"]]
        if families:
            keys += [(field, row[field]) for field in ("source_family", "recording_id", "creator_id")]
        for key in keys:
            if key in seen:
                groups.join(i, seen[key])
            seen[key] = i
    merged = defaultdict(list)
    for i, row in enumerate(rows):
        merged[groups.root(i)].append(row)
    return list(merged.values())


def _deduplicate(rows):
    result, aliases = [], []
    for group in _linked_groups(rows, families=False):
        fingerprints = {digest({k: row[k] for k in ("observed_date", "format_id", "league", "team",
                                                    "backline_order_known")}) for row in group}
        if len(fingerprints) != 1:
            raise ValueError("Conflicting observations in a declared duplicate-battle group")
        first = group[0]
        # Retain every declared family/recording identity for split leakage checks.
        result.append(first)
        aliases.append({"representative": [first["source"], first["battle_id"]],
                        "aliases": [[r["source"], r["battle_id"]] for r in group]})
    return result, aliases


def _loadouts(catalog, member, pool_cache, cpms, ruleset):
    sid = member["species_id"]
    if sid not in pool_cache:
        # Declared observations stay expandable when the source flag is false.
        # Scoring still applies the team-search eligibility mode.
        groups, census = source_pool(catalog, [sid], ruleset=ruleset, eligibility="source_all")
        pool_cache[sid] = {"builds": [b for group in groups.values() for b in group], "census": census[0]}
        if not pool_cache[sid]["builds"]:
            raise ValueError("Observed form has no supported battle adapter: " + sid)
    known = set(member["charged_moves_seen"])
    spreads = ([member["ivs"]] if member["ivs"] is not None else
               member["iv_hypotheses"] or [None])
    builds = []
    for base in pool_cache[sid]["builds"]:
        if member["fast_move"] is not None and base.fast_move != member["fast_move"]:
            continue
        if not known <= set(base.charged_moves):
            continue
        if member["charged_moves_complete"] and set(base.charged_moves) != known:
            continue
        for spread in spreads:
            build = Build(sid, base.fast_move, base.charged_moves,
                          tuple(spread) if spread is not None else None)
            try:
                modeled_member(catalog, build, cpms, ruleset=ruleset)
            except (ValueError, SpecialMechanicRequired) as exc:
                raise ValueError("Invalid explicit/reference IV build for " + sid + ": " + str(exc)) from exc
            builds.append(build)
    if not builds:
        raise ValueError("Observed moves have no supported ordinary loadout for " + sid)
    return builds


def _scenarios(catalog, rows, *, hypotheses, seed, pool_cache, cpms, evidence_kind, ruleset):
    scenarios, ledger = [], []
    for row in rows:
        options = [_loadouts(catalog, member, pool_cache, cpms, ruleset) for member in row["team"]]
        orders = [(0, 1, 2)] if row["backline_order_known"] else [(0, 1, 2), (0, 2, 1)]
        size = len(orders)
        for pool in options:
            size *= len(pool)
        selected = min(hypotheses, size)
        if len(scenarios) + selected > 30:
            raise ValueError("Complete partition exceeds 30 scenarios; use an explicit smaller evidence window or hypothesis count")
        identity = {"source": row["source"], "battle_id": row["battle_id"]}
        rng = Random(int(digest({"seed": seed, "identity": identity})[:16], 16))
        ranks = list(range(size)) if selected == size else sorted(rng.sample(range(size), selected))
        scenario_ids = []
        for rank in ranks:
            offset = rank
            chosen = []
            for pool in reversed(options):
                chosen.append(pool[offset % len(pool)])
                offset //= len(pool)
            chosen.reverse()
            team = tuple(chosen[i] for i in orders[offset])
            sid = "evidence-" + digest({"identity": identity, "rank": rank, "seed": seed})[:24]
            scenario_ids.append(sid)
            scenarios.append({"id": sid, "basis": ("hypothesis" if evidence_kind == "hypothetical_fixture" else "observed_complete_team"), "team": team_json(team),
                "weight": 1 / selected, "source_ref": row["source"],
                "evidence": {"date": row["observed_date"],
                    "battle_id": digest(identity), "recording_id": row["recording_id"],
                    "creator_id": row["creator_id"], "duplicate_group_ids": row["duplicate_group_ids"]}})
        ledger.append({"observation": identity, "source_family": row["source_family"],
            "source_kind": row["source_kind"], "observed_date": row["observed_date"],
            "scenario_ids": scenario_ids, "possible_modelable_loadout_order_combinations": size,
            "hypotheses_generated": selected, "hypothesis_space_exhausted": selected == size,
            "per_member_supported_options": [len(x) for x in options],
            "moves_and_ivs_observed_or_assumed": deepcopy(row["team"]),
            "unknown_ivs_use_source_reference": [m["ivs"] is None and m["iv_hypotheses"] is None for m in row["team"]],
            "backline_order_observed": row["backline_order_known"],
            "weight_mass": 1, "hypothesis_weights_are_population_probabilities": False})
    if scenarios:
        parse_scenarios(catalog, scenarios)
    return scenarios, ledger


def prepare_ensemble(catalog: Catalog, request: dict) -> dict:
    """Freeze scoped records before candidate selection; sample independent hypotheses."""
    obj(request, {"schema_version", "format_id", "league", "as_of", "max_age_days",
                  "hypotheses_per_team", "sampling_seed", "holdout_from", "observations", "evidence_kind",
                  "discovery_probes", "adversarial_scenarios", "ruleset_id"},
        {"schema_version", "format_id", "league", "as_of", "observations", "evidence_kind"})
    if type(request["schema_version"]) is not int or request["schema_version"] != 1:
        raise ValueError("Supported opponent evidence schema_version is 1")
    text_id(request["format_id"])
    if request["evidence_kind"] not in ("hypothetical_fixture", "caller_declared_observations"):
        raise ValueError("evidence_kind must distinguish hypothetical_fixture from caller_declared_observations")
    from .rulesets import RULESETS, ruleset_preflight
    if request['league'] not in {'little', 'great', 'ultra', 'master'}:
        raise ValueError('Unsupported evidence league')
    selected_rule = request.get('ruleset_id')
    if selected_rule is None:
        # Legacy ordinary evidence files retain their original scope.
        selected_rule = next(identity for identity, (league, _) in RULESETS.items() if league == request['league'])
    if selected_rule not in RULESETS or RULESETS[selected_rule][0] != request['league']:
        raise ValueError('Evidence ruleset_id must match its declared league')
    ruleset = ruleset_preflight({'format_id': request['format_id'], 'ruleset_id': selected_rule}, catalog=catalog)
    as_of = _day(request["as_of"], "as_of")
    age_limit = count(request.get("max_age_days", 30), 0, 3650, "max_age_days")
    hypotheses = count(request.get("hypotheses_per_team", 2), 1, 30, "hypotheses_per_team")
    seed = count(request.get("sampling_seed", 0), 0, 2**31 - 1, "sampling_seed")
    cut = _day(request["holdout_from"], "holdout_from") if "holdout_from" in request else None
    if cut is not None and cut > as_of:
        raise ValueError("holdout_from cannot be after as_of")
    records = canonical_observations(catalog, request["observations"])
    accepted, excluded = [], []
    for row in records:
        day = _day(row["observed_date"], "observed_date", nullable=True)
        reported = _day(row["reported_date"], "reported_date")
        reason = ("different_format_or_league" if row["format_id"] != request["format_id"] or row["league"] != request["league"]
                  else "unknown_actual_battle_date" if day is None
                  else "future_or_not_yet_reported" if day > as_of or reported > as_of
                  else "outside_recency_window" if (as_of - day).days > age_limit else None)
        if reason:
            excluded.append({"source": row["source"], "battle_id": row["battle_id"], "reason": reason})
        else:
            accepted.append(row)
    discovery, holdout = [], []
    for group in _linked_groups(accepted, families=True):
        before = [r for r in group if cut is None or _day(r["observed_date"], "observed_date") < cut]
        after = [r for r in group if cut is not None and _day(r["observed_date"], "observed_date") >= cut]
        if before:
            discovery.extend(before)
            excluded.extend({"source": r["source"], "battle_id": r["battle_id"],
                             "reason": "family_spans_discovery_and_holdout_dates"} for r in after)
        else:
            holdout.extend(after)
    discovery, discovery_aliases = _deduplicate(discovery)
    holdout, holdout_aliases = _deduplicate(holdout)
    if not discovery:
        raise ValueError("No dated, scoped complete discovery teams remain")
    # Bound the complete battery before expensive loadout preparation. No hidden truncation.
    if len(discovery) > 30 or len(holdout) > 30:
        raise ValueError("More than 30 deduplicated observations per partition; use an explicit smaller evidence window")
    pool_cache, cpms = {}, load_reference_cpm()
    train, train_ledger = _scenarios(catalog, discovery, hypotheses=hypotheses, seed=seed,
                                     pool_cache=pool_cache, cpms=cpms, evidence_kind=request["evidence_kind"], ruleset=ruleset)
    test, test_ledger = _scenarios(catalog, holdout, hypotheses=hypotheses, seed=seed,
                                 pool_cache=pool_cache, cpms=cpms, evidence_kind=request["evidence_kind"], ruleset=ruleset)
    structural = deepcopy(train)
    probes = deepcopy(request.get("discovery_probes", []))
    adversarial = deepcopy(request.get("adversarial_scenarios", []))
    for label, rows, basis in (("discovery_probes", probes, "hypothesis"),
                              ("adversarial_scenarios", adversarial, "adversarial")):
        if type(rows) is not list:
            raise ValueError(label + " must be an explicit scenario array")
        if rows:
            parse_scenarios(catalog, rows)
            if any(row["basis"] != basis for row in rows):
                raise ValueError(label + " requires basis=" + basis)
    train.extend(probes)
    train.extend(adversarial)
    parse_scenarios(catalog, train)  # The complete combined battery must fit and have distinct IDs.
    # The existing frozen evaluator requires new exact scenario teams, not renamed repeats.
    train_teams = {digest(s["team"]) for s in train}
    overlaps = [s for s in test if digest(s["team"]) in train_teams]
    if overlaps:
        raise ValueError("Holdout hypotheses repeat exact discovery loadouts; use independent new-team evidence or a separate explicit sensitivity study")
    return {"schema_version": 1, "status": "declared_opponent_observations_with_explicit_hypotheses",
            "format_id": request["format_id"], "league": request["league"], "as_of": request["as_of"],
            "evidence_kind": request["evidence_kind"], 'ruleset': ruleset,
            "request_sha256": digest(request), "dependencies": dependencies(catalog),
            "discovery_scenarios": train, "holdout_scenarios": test,
            "battery_sections": {
                "observed_structure_hypotheses": [s["id"] for s in structural],
                "broad_discovery_probes": [s["id"] for s in probes],
                "adversarial_stress": [s["id"] for s in adversarial]},
            "discovery_observations": len(discovery), "holdout_observations": len(holdout),
            "discovery_ledger": train_ledger, "holdout_ledger": test_ledger,
            "form_model_coverage": [pool_cache[sid]["census"] for sid in sorted(pool_cache)],
            "duplicate_aliases": {"discovery": discovery_aliases, "holdout": holdout_aliases},
            "excluded_observations": excluded,
            "sampling": {"seed": seed, "hypotheses_per_team": hypotheses,
                         "method": "uniform_without_replacement_over_declared_modelable_loadouts_and_unknown_backline_order",
                         "conditioned_on_own_team": False},
            "split": {"holdout_from": request.get("holdout_from"), "family_and_recording_groups_kept_together": True,
                      "later_crossing_family_rows_quarantined": True,
                      "independent_holdout_available": bool(test), "frozen_before_candidate_selection": True},
            "population_representative": False, "source_authentication_verified": False,
            "live_legality_verified": False, "human_model_calibrated": False,
            "weight_basis": "equal_mass_per_deduplicated_observed_team_split_equally_across_explicit_hypotheses_not_population_priors",
            "limits": ["Observed species structures are caller declarations; sampled attacks/order/IV hypotheses remain assumptions.",
                       "Unknown IVs use pinned source references unless explicit IV hypotheses are supplied.",
                       "Complete-team/reveal, source, reporting, recency and selection biases remain; no representative meta probability is inferred.",
                       "Source family/recording/creator/duplicate declarations prevent known split overlap, not undeclared copies or falsified evidence.",
                       "Source slots and supported adapters do not establish live availability, format legality or game parity.",
                       "Declared observed forms are expanded even when the source released flag is false. Team-search scoring still applies its eligibility mode."]}


def attach_ensemble(catalog, team_request, evidence_request):
    """Project evidence into an existing shared request without changing candidate scope."""
    from .engine_contract import normalize_request
    effective = deepcopy(team_request)
    kind, native, version = normalize_request(effective)
    ensemble = prepare_ensemble(catalog, evidence_request)
    experiment = native.get("experiment", native)
    if experiment.get("format_id") != ensemble["format_id"]:
        raise ValueError("Opponent evidence format must match the team-search format_id")
    from .rulesets import ruleset_preflight
    if ruleset_preflight(experiment, catalog=catalog)['ruleset_id'] != ensemble['ruleset']['ruleset_id']:
        raise ValueError('Opponent evidence ruleset must match the team-search ruleset')
    experiment["scenarios"] = ensemble["discovery_scenarios"]
    if kind == "guided":
        native.pop("scenario_count", None)
        native.pop("scenario_seed", None)
        if version is not None:
            effective["kind"] = "optimize"
    holdout = ({"format_id": ensemble["format_id"], "scenarios": ensemble["holdout_scenarios"]}
               if ensemble["holdout_scenarios"] else None)
    if holdout is not None:
        for field in ("opponent_policies", "seeds", "max_turns", "max_battles"):
            if field in experiment:
                holdout[field] = deepcopy(experiment[field])
    return effective, ensemble, holdout


def project_meta_teams(catalog, rows, *, form_mapping, provenance_by_battle):
    """Explicitly resolve existing opponent-only meta records; never read outcomes.

    Unknown actual dates remain null for scoped preparation to exclude. Creator,
    family and recording identities must be supplied, not inferred from tokens.
    """
    from .meta_opponent_log import MetaOpponentTeam, canonical_token, unique
    if type(form_mapping) is not dict or type(provenance_by_battle) is not dict:
        raise ValueError("Explicit form and battle provenance mappings required")
    aliases = {}
    for token, sid in form_mapping.items():
        text_id(token)
        if type(sid) is not str or sid not in catalog.species:
            raise ValueError("Form mappings must reference exact source forms")
        key = canonical_token(token)
        if key in aliases and aliases[key] != sid:
            raise ValueError("Conflicting cosmetic form aliases")
        aliases[key] = sid
    output = []
    for row in unique(rows):
        if not isinstance(row, MetaOpponentTeam):
            raise ValueError("Only opponent-only MetaOpponentTeam records can be projected")
        declared = provenance_by_battle.get(row.identity)
        obj(declared, {"source_family", "creator_id", "recording_id", "duplicate_group_ids"},
            {"source_family", "creator_id", "recording_id"})
        members = []
        for token in row.opponent_team:
            sid = token if token in catalog.species else aliases.get(canonical_token(token))
            if sid is None:
                raise ValueError("Unresolved opponent name/form: " + token)
            members.append({"species_id": sid})
        output.append({**deepcopy(declared), "source": row.source, "battle_id": row.battle_id,
            "reported_date": row.reported_date.isoformat(),
            "observed_date": row.observed_date.isoformat() if row.observed_date is not None else None,
            "format_id": row.format_id, "league": row.league, "source_kind": row.source_kind,
            "team": members, "backline_order_known": False})
    return canonical_observations(catalog, output)


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Prepare frozen opponent loadout hypotheses without battles")
    parser.add_argument("--request", required=True, help="Version-1 opponent evidence JSON")
    args = parser.parse_args(argv)
    try:
        request = json.loads(Path(args.request).read_text(encoding="utf-8"),
                             parse_constant=lambda x: (_ for _ in ()).throw(ValueError("Nonfinite JSON value")))
        report = prepare_ensemble(Catalog.pinned(), request)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
