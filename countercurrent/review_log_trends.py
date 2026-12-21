"""Aggregate observed GBL results over consecutive 100-battle pages."""
from collections import Counter, defaultdict
import csv

from .battle_log import rate


PAGE_SIZE = 100
TOP_LEADS = 5
GROUPS = (
    ("own_leads", "Own leads"),
    ("own_swaps", "Own first voluntary swaps"),
    ("opponent_leads", "Opponent leads"),
)
METHOD = ("Win rates divide wins by all recorded outcomes in the row, including ties. "
          "Role rows use only resolved, logged Pokémon and omit unknown roles.")


def page_trends(entries, names, *, battle_offset=0):
    """Use logged outcomes and roles, including battles skipped by simulation."""
    pages = []
    for offset in range(0, len(entries), PAGE_SIZE):
        rows = entries[offset:offset + PAGE_SIZE]
        totals = Counter()
        groups = {field: defaultdict(Counter) for field, _ in GROUPS}
        for row in rows:
            battle = row.battle
            totals[battle.result] += 1
            team = {names.resolve(member) for member in battle.team or ()}
            lead = names.resolve(battle.lead) if battle.lead else None
            swap = names.resolve(row.swap) if row.swap else None
            opponent = names.resolve(battle.opponents[0]) if battle.opponents[0] else None
            for field, species in (("own_leads", lead if not team or lead in team else None),
                                   ("own_swaps", swap if (not team or swap in team) and swap != lead else None),
                                   ("opponent_leads", opponent)):
                if species:
                    groups[field][species][battle.result] += 1

        start = battle_offset + offset
        page = dict(page=start // PAGE_SIZE + 1, first_battle=start + 1,
                    last_battle=start + len(rows), **rate(totals))
        for field, _ in GROUPS:
            ranked = sorted(groups[field].items(), key=lambda item: (-item[1].total(), item[0]))
            page[field] = [dict(species=species, **rate(counts)) for species, counts in ranked]
            page["unknown_" + field] = len(rows) - sum(r["battles"] for r in page[field])
        pages.append(page)
    return pages


def record(row):
    return f"{row['wins']}W / {row['losses']}L / {row['ties']}T ({row['win_rate']:.1%})"


def render_pages(pages, *, markdown=False):
    lines = ["## 100-battle page trends" if markdown else "100-battle page trends", "", METHOD]
    for page in pages:
        heading = f"Page {page['page']} · battles {page['first_battle']}–{page['last_battle']}"
        lines.extend(["", ("### " if markdown else "") + heading, record(page)])
        for field, label in GROUPS:
            rows = page[field]
            if field == "opponent_leads":
                label = f"Top {TOP_LEADS} opponent leads"
                rows = rows[:TOP_LEADS]
            lines.append(f"- {label} ({page['unknown_' + field]} unknown)")
            lines.extend(f"  - {row['species']} · {record(row)}" for row in rows)
    return "\n".join(lines)


def write_csv(pages, stream):
    writer = csv.writer(stream)
    writer.writerow(("page", "first_battle", "last_battle", "group", "species",
                     "battles", "wins", "losses", "ties", "win_rate", "unknown_roles"))
    for page in pages:
        prefix = (page["page"], page["first_battle"], page["last_battle"])
        writer.writerow((*prefix, "overall", "", page["battles"], page["wins"], page["losses"],
                         page["ties"], page["win_rate"], ""))
        for field, _ in GROUPS:
            # Retain coverage even when no species in this group was recorded.
            for row in page[field] or [{}]:
                writer.writerow((*prefix, field, row.get("species", ""), row.get("battles", 0),
                                 row.get("wins", 0), row.get("losses", 0), row.get("ties", 0),
                                 row.get("win_rate", ""), page["unknown_" + field]))
