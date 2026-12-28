"""Find teammates that a standalone-rank cutoff and one default moveset miss.

A 2-Pokémon core often loses to a specific threat. The Pokémon that answers
that threat can sit far down a 1v1 ranking, and only on a fast move or charged
move the default kit does not use. These helpers stay on the shield-duel
rating scale: 500 is even, higher favors the candidate. Unknown ratings are
neither wins nor losses. Nothing here is a ladder win rate.
"""
from __future__ import annotations

from research_engine.battle_state_core import type_effectiveness

WIN_RATING = 500.0
# Closer, safe-swap, and two-shield pressure. The same pairs the cup files use.
ROLE_SCENARIOS = {(0, 0): "closer", (1, 1): "safe_swap", (2, 2): "shield_pressure"}


def _fast(kit) -> str:
    value = getattr(kit, "fast", None)
    if value is None:
        value = kit.fast_move
    return value


def _charged(kit) -> tuple:
    value = getattr(kit, "charged", None)
    if value is None:
        value = kit.charged_moves
    return tuple(value)


def _identity(kit) -> tuple:
    return (_fast(kit), _charged(kit))


def _species(kit) -> str:
    return kit.species_id


def select_role_kits(kits, *, score_of, move_type, cap=4, default_key=None) -> tuple:
    """Keep a default kit plus fast-move and charged-type alternates.

    ``kits`` should already have strictly dominated movesets removed. A fast
    move of a different type is kept ahead of a same-type alternate, even when
    its standalone score is much lower. ``default_key`` is ``(fast, charged)``
    for a roster or reference kit that must stay eligible. Elite and legacy
    flags stay on the original objects.
    """
    kits = list(kits)
    if not kits:
        return ()
    if type(cap) is not int or cap < 1:
        raise ValueError("cap must be an integer of at least 1")

    def score(kit):
        return score_of(kit)

    chosen: list = []
    seen: set = set()

    def take(kit) -> None:
        ident = _identity(kit)
        if ident not in seen:
            seen.add(ident)
            chosen.append(kit)

    if default_key is not None:
        wanted = (default_key[0], tuple(default_key[1]))
        for kit in kits:
            if _identity(kit) == wanted:
                take(kit)
                break
    if not chosen:
        take(max(kits, key=lambda kit: (score(kit), _fast(kit), _charged(kit))))
    default = chosen[0]
    default_fast_type = move_type(_fast(default))
    alternates = []
    by_fast: dict = {}
    for kit in kits:
        by_fast.setdefault(_fast(kit), []).append(kit)
    for fast, group in by_fast.items():
        if fast == _fast(default):
            continue
        best = max(group, key=lambda kit: (score(kit), _charged(kit)))
        fast_type = move_type(fast)
        role_flip = (
            fast_type is not None and default_fast_type is not None and fast_type != default_fast_type
        )
        alternates.append((0 if role_flip else 1, -score(best), fast, best))
    alternates.sort()
    for *_, kit in alternates:
        if len(chosen) >= cap:
            break
        take(kit)
    if len(chosen) < cap:
        default_types = {move_type(move) for move in _charged(default)}
        default_types.discard(None)
        expansions = []
        for kit in kits:
            types = {move_type(move) for move in _charged(kit)}
            types.discard(None)
            extra = types - default_types
            if extra:
                expansions.append((len(extra), score(kit), _fast(kit), _charged(kit), kit))
        expansions.sort(key=lambda row: (-row[0], -row[1], row[2], row[3]))
        for *_, kit in expansions:
            if len(chosen) >= cap:
                break
            take(kit)
    return tuple(chosen)


def locked_kits(kits, locked) -> tuple:
    """A roster specimen with explicit moves is the only kit for that form."""
    if locked is None:
        return tuple(kits)
    return (locked,)


def loss_profile(core, opponents, scenarios, rating, *, win=WIN_RATING, priority_ids=(), limit=8):
    """Opponents that beat every core member in at least one shield scenario.

    A loss is a known rating strictly below ``win``. A missing rating does not
    count as a loss, so an unscored cell cannot invent a hole.
    """
    priority = set(priority_ids)
    rows = []
    for foe in opponents:
        broken = []
        for scenario in scenarios:
            ratings = [rating(member, foe, scenario) for member in core]
            if any(value is None for value in ratings):
                continue
            if all(value < win for value in ratings):
                broken.append(scenario)
        if not broken:
            continue
        species = _species(foe)
        rows.append({
            "opponent": foe,
            "species_id": species,
            "scenarios": tuple(broken),
            "priority": species in priority,
            "roles": tuple(ROLE_SCENARIOS.get(tuple(scenario), "shield") for scenario in broken),
        })
    rows.sort(key=lambda row: (
        not row["priority"], -len(row["scenarios"]), row["species_id"],
        getattr(row["opponent"], "loadout_id", ""),
    ))
    return rows[:limit]


def _cell_wins(kit, threat_rows, rating, *, win):
    won = priority_won = 0
    total = 0
    rating_sum = 0.0
    roles = set()
    for row in threat_rows:
        for scenario in row["scenarios"]:
            value = rating(kit, row["opponent"], scenario)
            if value is None:
                continue
            total += 1
            rating_sum += value
            if value >= win:
                won += 1
                if row["priority"]:
                    priority_won += 1
                roles.add(ROLE_SCENARIOS.get(tuple(scenario), "shield"))
    return won, priority_won, rating_sum, total, tuple(sorted(roles))


def rank_hole_fillers(kits, threat_rows, rating, *, win=WIN_RATING, limit=6, blocked=()):
    """Best kit per species by how many core-breaking cells it wins.

    A kit that wins nothing is omitted. Standalone score is not the sort key,
    so a lower-ranked fast move can outrank the default kit.
    """
    blocked = set(blocked)
    best = {}
    for kit in kits:
        species = _species(kit)
        if species in blocked:
            continue
        won, priority_won, rating_sum, total, roles = _cell_wins(kit, threat_rows, rating, win=win)
        if won <= 0:
            continue
        key = (won, priority_won, rating_sum, _fast(kit), _charged(kit))
        current = best.get(species)
        if current is None or key > current[0]:
            best[species] = (key, {
                "kit": kit,
                "species_id": species,
                "fast_move": _fast(kit),
                "charged_moves": list(_charged(kit)),
                "cells_won": won,
                "priority_cells_won": priority_won,
                "cells_scored": total,
                "rating_sum": rating_sum,
                "roles": list(roles),
            })
    ranked = [row for _, row in best.values()]
    ranked.sort(key=lambda row: (
        -row["cells_won"], -row["priority_cells_won"], -row["rating_sum"], row["species_id"], row["fast_move"],
    ))
    return ranked[:limit]


def type_cover_count(kit, opponents, move_type, defender_types) -> int | None:
    """How many opponents a kit can hit super-effectively. None if types are unknown."""
    attacks = [move_type(_fast(kit)), *(move_type(move) for move in _charged(kit))]
    attacks = [attack for attack in attacks if attack]
    if not attacks:
        return None
    covered = 0
    for foe in opponents:
        defending = defender_types(foe)
        if defending and any(type_effectiveness(attack, defending) > 1 for attack in attacks):
            covered += 1
    return covered


def variant_swaps(selected, siblings, threat_rows, rating, *, allow_mega=True, win=WIN_RATING, limit=2):
    """Same-dex Shadow or Mega kits that win a hole the selected kit loses.

    ``siblings`` are other forms of the same Pokédex entry. A Mega is skipped
    when the format does not allow it.
    """
    if not threat_rows:
        return []
    found = []
    for kit in siblings:
        if _species(kit) == _species(selected):
            continue
        if getattr(kit, "mega", False) and not allow_mega:
            continue
        flips = []
        for row in threat_rows:
            for scenario in row["scenarios"]:
                current = rating(selected, row["opponent"], scenario)
                other = rating(kit, row["opponent"], scenario)
                if current is None or other is None:
                    continue
                if current < win <= other:
                    flips.append(row["species_id"])
                    break
        if flips:
            found.append({
                "kit": kit,
                "species_id": _species(kit),
                "replaces": _species(selected),
                "flips": flips,
                "shadow": bool(getattr(kit, "shadow", False)),
                "mega": bool(getattr(kit, "mega", False)),
            })
    found.sort(key=lambda row: (-len(row["flips"]), row["species_id"]))
    return found[:limit]


def structure_name(order, answer_species: str) -> str | None:
    """ABB when the answer leads. ABA when the answer is the safe swap."""
    species = [_species(member) for member in order]
    if species[0] == answer_species and species[1] != answer_species and species[2] != answer_species:
        return "abb"
    if species[1] == answer_species and species[0] != answer_species and species[2] != answer_species:
        return "aba"
    return None


def lead_permutations(members):
    """One order per lead. The back line keeps its relative order."""
    members = tuple(members)
    for index, lead in enumerate(members):
        yield (lead, *(member for other, member in enumerate(members) if other != index))


def promote_past_cutoff(ordered_ids, coverage, *, limit, extra=2):
    """Keep the rank head, then add tail ids that actually cover a hole.

    ``ordered_ids`` is best-standalone-rank first. Ids the coverage map does
    not score above zero stay behind the cutoff.
    """
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    if type(extra) is not int or extra < 0:
        raise ValueError("extra must be a nonnegative integer")
    head = list(ordered_ids[:limit])
    if extra == 0 or len(ordered_ids) <= limit:
        return head, []
    in_head = set(head)
    tail = [sid for sid in ordered_ids[limit:] if coverage.get(sid, 0) > 0 and sid not in in_head]
    tail.sort(key=lambda sid: (-coverage[sid], ordered_ids.index(sid)))
    added = tail[:extra]
    return head + added, added


def _order_identity(row):
    members = row.get("order") or ()
    ident = []
    for member in members:
        loadout_id = getattr(member, "loadout_id", None)
        ident.append(loadout_id if loadout_id is not None else _identity(member))
    return tuple(ident)


def _species_key(species):
    return species if isinstance(species, frozenset) else frozenset(species)


def reserve_results(primary, discovered, limit, *, species_of):
    """Keep the top scored team, then reserve room for distinct discoveries.

    Later slots prefer a species set that is not already listed. When the
    caller asked for one team, that team stays the highest scored primary.
    """
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")

    result = []
    seen_species = set()
    seen_orders = set()

    def consider(row, *, allow_repeat_species):
        if len(result) >= limit:
            return
        ident = _order_identity(row)
        if ident in seen_orders:
            return
        key = _species_key(species_of(row))
        if key in seen_species and not allow_repeat_species:
            return
        seen_orders.add(ident)
        seen_species.add(key)
        result.append(row)

    if primary:
        consider(primary[0], allow_repeat_species=False)
    for row in discovered:
        consider(row, allow_repeat_species=False)
    for row in primary[1:]:
        consider(row, allow_repeat_species=False)
    for row in (*discovered, *primary):
        consider(row, allow_repeat_species=True)
    return result


def plan_completions(
    *, cores, outsiders, opponents, scenarios, rating, move_type, defender_types,
    default_fast, siblings_of=None, allow_mega=True, priority_ids=(), alternates=(),
    max_cores=6, max_threats=8, max_rated=36, max_per_core=2, max_completions=8,
    win=WIN_RATING,
):
    """Choose third Pokémon, alternate kits, and variant swaps for a few cores.

    ``cores`` are pairs already considered promising. ``outsiders`` are kits
    whose species missed the standalone cutoff. ``alternates`` are non-default
    kits of species that did make the cutoff. ``rating`` is only called for
    kits that can hit a threat super-effectively, or whose move types are unknown.
    """
    siblings_of = siblings_of or (lambda kit: ())
    completions = []
    seen = set()
    cores_scanned = 0
    for core in cores[:max_cores]:
        if len(core) != 2 or _species(core[0]) == _species(core[1]):
            continue
        cores_scanned += 1
        threats = loss_profile(
            core, opponents, scenarios, rating, win=win, priority_ids=priority_ids, limit=max_threats,
        )
        if not threats:
            continue
        foes = [row["opponent"] for row in threats]
        blocked = {_species(core[0]), _species(core[1])}
        pool = []
        for kit in (*outsiders, *alternates):
            if _species(kit) in blocked:
                continue
            if getattr(kit, "mega", False) and not allow_mega:
                continue
            # Type cover orders the scan. A kit with no super-effective hit can
            # still win the duel, so it is not dropped before the rating.
            cover = type_cover_count(kit, foes, move_type, defender_types)
            pool.append((-(cover or 0), _species(kit), _fast(kit), kit))
        pool.sort()
        short = []
        seen_species_fast = set()
        for _, species, fast, kit in pool:
            if (species, fast) in seen_species_fast:
                continue
            seen_species_fast.add((species, fast))
            short.append(kit)
            if len(short) >= max_rated:
                break
        fillers = rank_hole_fillers(short, threats, rating, win=win, limit=max_per_core, blocked=blocked)
        for row in fillers:
            kit = row["kit"]
            tags = ["hole_filler"]
            if _fast(kit) != default_fast.get(_species(kit)):
                tags.append("alternate_moveset")
            if row["priority_cells_won"]:
                tags.append("anti_meta")
            if any(role in row["roles"] for role in ("closer", "safe_swap", "shield_pressure")):
                tags.append("role_coverage")
            covered = []
            for threat in threats:
                wins, priority_won, _, _, _ = _cell_wins(kit, [threat], rating, win=win)
                if wins:
                    covered.append(threat["species_id"])
                    if priority_won and "anti_meta" not in tags:
                        tags.append("anti_meta")
            note = (
                f"{getattr(kit, 'name', _species(kit))} {_fast(kit)} covers "
                f"{len(covered)} hole{'s' if len(covered) != 1 else ''} in this pair"
            )
            ident = tuple(sorted((_species(core[0]), _species(core[1]), _species(kit)))) + (_fast(kit), _charged(kit))
            if ident in seen:
                continue
            seen.add(ident)
            completions.append({
                "members": (core[0], core[1], kit),
                "filler": kit,
                "tags": tuple(tags),
                "covered": tuple(dict.fromkeys(covered)),
                "note": note,
                "core": tuple(_species(member) for member in core),
            })
            for swap in variant_swaps(
                kit, siblings_of(kit), threats, rating, allow_mega=allow_mega, win=win, limit=1,
            ):
                swapped = swap["kit"]
                if _species(swapped) in blocked:
                    continue
                swap_ident = tuple(sorted((_species(core[0]), _species(core[1]), _species(swapped)))) + _identity(swapped)
                if swap_ident in seen:
                    continue
                seen.add(swap_ident)
                completions.append({
                    "members": (core[0], core[1], swapped),
                    "filler": swapped,
                    "tags": ("hole_filler", "variant_swap", *(() if not swap["shadow"] else ("shadow",)),
                             *(("mega",) if swap["mega"] else ())),
                    "covered": tuple(swap["flips"]),
                    "note": (
                        f"{_species(swapped)} flips {', '.join(swap['flips'])} "
                        f"that {_species(kit)} loses"
                    ),
                    "core": tuple(_species(member) for member in core),
                })
            if len(completions) >= max_completions:
                return {"cores_scanned": cores_scanned, "completions": completions}
    return {"cores_scanned": cores_scanned, "completions": completions}


def diversify_species(rows, limit, *, species_of):
    """Drop duplicate species before duplicate movesets, up to ``limit``."""
    if type(limit) is not int or limit < 0:
        raise ValueError("limit must be a nonnegative integer")
    chosen = []
    seen = set()
    moves = set()
    held = []
    for row in rows:
        species = species_of(row)
        move = (species, row.get("fast_move"), tuple(row.get("charged_moves") or ()))
        if move in moves:
            continue
        moves.add(move)
        if species in seen:
            held.append(row)
            continue
        seen.add(species)
        chosen.append(row)
        if len(chosen) >= limit:
            return chosen
    for row in held:
        if len(chosen) >= limit:
            break
        chosen.append(row)
    return chosen
