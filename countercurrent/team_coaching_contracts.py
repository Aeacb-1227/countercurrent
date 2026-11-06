"""Roster-blind, source-only team building and review contracts.

Generates possible changes, never alleged improvements or legal live builds.
Unknown supplied moves are not silently filled in from source defaults.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import permutations

MODES = frozenset({"open_discovery", "locked_core", "team_review"})
EDIT_KINDS = frozenset({"fast_move", "charged_move", "charged_slot_add", "species", "team_order"})


@dataclass(frozen=True)
class TeamMember:
    species_id: str
    fast_move: str | None = None
    charged_moves: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.species_id, str) or not self.species_id.strip():
            raise ValueError("Exact species/form identifier is required")
        if self.fast_move is not None and (
                not isinstance(self.fast_move, str) or not self.fast_move.strip()):
            raise ValueError("Invalid specified fast move")
        if (type(self.charged_moves) is not tuple or
                len(self.charged_moves) > 2 or
                any(not isinstance(x, str) or not x.strip()
                    for x in self.charged_moves) or
                len(set(self.charged_moves)) != len(self.charged_moves)):
            raise ValueError("At most two distinct known ordinary charged moves")


@dataclass(frozen=True)
class TeamAnchor:
    member: TeamMember
    slot: int | None = None
    lock_moves: bool = False

    def __post_init__(self):
        if self.slot is not None and (type(self.slot) is not int or
                                     self.slot not in (0, 1, 2)):
            raise ValueError("A fixed team position must be 0, 1, or 2")
        if type(self.lock_moves) is not bool:
            raise ValueError("lock_moves requires an explicit boolean")
        if self.lock_moves and (self.member.fast_move is None or
                                not self.member.charged_moves):
            raise ValueError("Exact moveset locks need known fast and charged moves")


@dataclass(frozen=True)
class TeamIntent:
    mode: str
    format_id: str
    anchors: tuple[TeamAnchor, ...] = ()
    current_team: tuple[TeamMember, ...] = ()

    def __post_init__(self):
        if self.mode not in MODES or not isinstance(self.format_id, str) or not self.format_id.strip():
            raise ValueError("A recognized mode and format are required")
        if type(self.anchors) is not tuple or type(self.current_team) is not tuple:
            raise ValueError("Team and anchors must be tuples")
        if len(self.anchors) > 3 or any(not isinstance(a, TeamAnchor) for a in self.anchors):
            raise ValueError("At most three valid anchors")
        if len({a.member.species_id for a in self.anchors}) != len(self.anchors):
            raise ValueError("Repeated anchored species")
        assigned = [a.slot for a in self.anchors if a.slot is not None]
        if len(set(assigned)) != len(assigned):
            raise ValueError("Two anchored members in one fixed slot")
        if self.mode == "open_discovery" and (self.anchors or self.current_team):
            raise ValueError("Open discovery must not start from a selected team")
        if self.mode == "locked_core" and (not self.anchors or self.current_team):
            raise ValueError("Locked core requires anchors but no current team")
        if self.mode == "team_review":
            if len(self.current_team) != 3 or any(
                    not isinstance(x, TeamMember) for x in self.current_team):
                raise ValueError("An inserted team must have three members")
            if len({x.species_id for x in self.current_team}) != 3:
                raise ValueError("Team cannot have duplicate exact species/forms")
            for anchor in self.anchors:
                indices = [i for i, member in enumerate(self.current_team)
                           if member.species_id == anchor.member.species_id]
                if len(indices) != 1 or (anchor.slot is not None and indices[0] != anchor.slot):
                    raise ValueError("Anchors must match the submitted team and fixed slots")
                member = self.current_team[indices[0]]
                if anchor.member.fast_move is not None and (
                        anchor.member.fast_move != member.fast_move):
                    raise ValueError("Specified anchored fast move differs from submitted team")
                if not set(anchor.member.charged_moves).issubset(member.charged_moves):
                    raise ValueError("Specified anchored charged move differs from submitted team")
                if anchor.lock_moves and member != anchor.member:
                    raise ValueError("Locked exact moveset differs from submitted team")


@dataclass(frozen=True)
class TeamEdit:
    kind: str
    before: tuple[TeamMember, TeamMember, TeamMember]
    after: tuple[TeamMember, TeamMember, TeamMember]
    changed_slot: int | None
    status: str = "source_hypothesis_unranked"


def validate_source_team_member(catalog, member: TeamMember) -> None:
    """Check pinned pools only; does not assert live legality or move access."""
    p = catalog.species.get(member.species_id)
    if p is None:
        raise ValueError("Unknown pinned species/form: " + member.species_id)
    if member.fast_move is not None and member.fast_move not in p["fastMoves"]:
        raise ValueError("Unknown source fast attack: " + member.fast_move)
    if any(x not in p["chargedMoves"] for x in member.charged_moves):
        raise ValueError("Unknown source charged attack for " + member.species_id)
    if len(member.charged_moves) > p.get('maximumChargedSlots', 2):
        raise ValueError(member.species_id + ' cannot equip a second Charged Attack')


def source_species_key(catalog, species_id):
    """The species clause includes regional, shadow and alternate forms."""
    return catalog.species[species_id].get("dex", species_id)


def validate_distinct_source_species(catalog, members):
    for member in members:
        validate_source_team_member(catalog, member)
    if len({source_species_key(catalog, m.species_id) for m in members}) != len(members):
        raise ValueError("Duplicate Pokedex species, including alternate/shadow forms")


def _anchor_locks_slot(intent: TeamIntent, index: int, *, changing_moves: bool) -> bool:
    member = intent.current_team[index]
    return any(a.member.species_id == member.species_id and
               (not changing_moves or a.lock_moves)
               for a in intent.anchors)


def review_source_edits(catalog, intent: TeamIntent, *, include_species=True):
    """Stream EVERY individual source-declared edit; no ranking/pruning.

    Replacements start with unknown moves: otherwise a move might falsely
    become "equipped" just because it occurs in the source pool. A caller can
    enumerate its complete source possibilities separately.
    """
    if intent.mode != "team_review":
        raise ValueError("Source edit enumeration requires team_review")
    if type(include_species) is not bool:
        raise ValueError("include_species must be boolean")
    team = intent.current_team
    validate_distinct_source_species(catalog, team)
    emitted = set()
    def emit(kind, index, variant):
        after = list(team)
        after[index] = variant
        candidate = tuple(after)
        if len({source_species_key(catalog, m.species_id) for m in candidate}) != 3 or candidate == team:
            return None
        key = (kind, candidate)
        if key in emitted:
            return None
        emitted.add(key)
        return TeamEdit(kind, team, candidate, index)
    for i, member in enumerate(team):
        anchor = next((a for a in intent.anchors
                       if a.member.species_id == member.species_id), None)
        if not _anchor_locks_slot(intent, i, changing_moves=True):
            p = catalog.species[member.species_id]
            # Unknown input is unknown, not a source-default fast move.
            if member.fast_move is not None and (
                    anchor is None or anchor.member.fast_move is None):
                for fast in sorted(set(p["fastMoves"])):
                    if fast != member.fast_move:
                        edit = emit("fast_move", i, TeamMember(
                            member.species_id, fast, member.charged_moves))
                        if edit:
                            yield edit
            for slot in range(len(member.charged_moves)):
                if (anchor is not None and
                        member.charged_moves[slot] in anchor.member.charged_moves):
                    continue
                for move in sorted(set(p["chargedMoves"])):
                    if move in member.charged_moves:
                        continue
                    charges = list(member.charged_moves)
                    charges[slot] = move
                    edit = emit("charged_move", i, TeamMember(
                        member.species_id, member.fast_move, tuple(charges)))
                    if edit:
                        yield edit
            # A one-Charged-Attack build can unlock a second move. Omitting
            # these candidates makes the full ordinary moveset search
            # incomplete, especially when the current team has only one
            # declared attack. We add a *source hypothesis*; no ownership,
            # stardust/TM cost or live availability is implied.
            if len(member.charged_moves) == 1:
                for move in sorted(set(p["chargedMoves"])):
                    if move == member.charged_moves[0]:
                        continue
                    edit = emit("charged_slot_add", i, TeamMember(
                        member.species_id, member.fast_move,
                        (*member.charged_moves, move)))
                    if edit:
                        yield edit
        if include_species and not _anchor_locks_slot(intent, i, changing_moves=False):
            for species in sorted(catalog.species):
                if species not in {m.species_id for m in team}:
                    edit = emit("species", i, TeamMember(species))
                    if edit:
                        yield edit
    # Team orders (including lead changes) are not species/move edits.
    for order in permutations(range(3)):
        if order == (0, 1, 2):
            continue
        after = tuple(team[i] for i in order)
        if any(a.slot is not None and after[a.slot].species_id != a.member.species_id
               for a in intent.anchors):
            continue
        if after != team:
            yield TeamEdit("team_order", team, after, None)


def anchored_source_move_sets(catalog, intent: TeamIntent):
    """Enumerate source move possibilities for each fixed-core member.

    A locked moveset yields exactly the specified one; an unlocked anchor
    explores all ordinary one/two-charge combinations. No roster checks.
    """
    if intent.mode != "locked_core":
        raise ValueError("Source move sets require a locked_core intent")
    validate_distinct_source_species(catalog, tuple(a.member for a in intent.anchors))
    for anchor in intent.anchors:
        validate_source_team_member(catalog, anchor.member)
        if anchor.lock_moves:
            yield anchor.member.species_id, (anchor.member,)
        else:
            options = catalog.move_sets(
                anchor.member.species_id, include_one_charge_variants=True)
            members = tuple(TeamMember(anchor.member.species_id,
                        x.fast_move, x.charged_moves) for x in options)
            # Partially specified input constrains the source enumeration:
            # moves are minimum requirements, not fabricated equipped slots.
            members = tuple(x for x in members if
                (anchor.member.fast_move is None or
                 x.fast_move == anchor.member.fast_move) and
                set(anchor.member.charged_moves).issubset(x.charged_moves))
            yield anchor.member.species_id, members

