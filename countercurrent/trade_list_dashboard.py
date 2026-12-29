"""Dashboard view of the trade-list planner for saved Poké Genie scans."""
from __future__ import annotations

from hashlib import sha256
from io import StringIO
import json

from .box_query import EXAMPLES
from .catalog import Catalog
from .experiment_cache import digest
from .pokegenie_storage import read_scans
from .shared_store import open_shared_store
from .trade_list import ACTIONS, FORMATS_SHORT, SEASON, generate

SCANS_KEY = "trade_list_scans"
CACHE_KEY = "trade_list_plan"
META = EXAMPLES / "meta"
KEEP_QUALITIES = {"covered", "max", "maxed"}
MAX_CSV_BYTES = 8 * 1024 * 1024


def load_reports():
    reports = {}
    for fmt in FORMATS_SHORT:
        path = META / (fmt + ".json")
        reports[fmt] = json.loads(path.read_text(encoding="utf-8"))
    return reports


def _csv_digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def save_scans(data_dir, csv_text):
    if type(csv_text) is not str or not csv_text.strip():
        raise ValueError("Paste or upload a Poké Genie CSV")
    encoded = csv_text.encode("utf-8")
    if len(encoded) > MAX_CSV_BYTES:
        raise ValueError("Poké Genie CSV exceeds 8 MiB")
    scans = list(read_scans(StringIO(csv_text)))
    if not scans:
        raise ValueError("No Poké Genie scans")
    store = open_shared_store(data_dir)
    try:
        store.put(SCANS_KEY, {"csv": csv_text, "sha256": _csv_digest(csv_text),
                              "scan_count": len(scans)})
    finally:
        store.close()
    return len(scans)


def load_scans(data_dir):
    store = open_shared_store(data_dir)
    try:
        saved = store.get(SCANS_KEY)
    finally:
        store.close()
    if not saved:
        return None
    csv_text = saved.get("csv")
    if type(csv_text) is not str or saved.get("sha256") != _csv_digest(csv_text):
        raise ValueError("Saved Poké Genie CSV is damaged; upload it again")
    return csv_text


def _reports_digest(reports):
    return digest({fmt: reports[fmt] for fmt in FORMATS_SHORT})


def _cache_key(csv_text, reports, catalog):
    return digest({
        "kind": "trade-list-dashboard-v1",
        "scans": _csv_digest(csv_text),
        "reports": _reports_digest(reports),
        "season": SEASON,
        "catalog": digest(catalog.raw) if hasattr(catalog, "raw") else SEASON,
    })


def _load_cached(data_dir, key):
    store = open_shared_store(data_dir)
    try:
        saved = store.get(CACHE_KEY)
    finally:
        store.close()
    if not saved or saved.get("key") != key or type(saved.get("plan")) is not dict:
        return None
    return saved["plan"]


def _save_cached(data_dir, key, plan):
    store = open_shared_store(data_dir)
    try:
        store.put(CACHE_KEY, {"key": key, "plan": plan})
    finally:
        store.close()


def _copy_label(copy):
    flags = []
    if copy.get("hundo"):
        flags.append("4*")
    if copy.get("shiny"):
        flags.append("shiny")
    if copy.get("shadow"):
        flags.append("shadow")
    if "stat_product_pct" in copy:
        flags.append(f'{copy["stat_product_pct"]:.2f}% SP at {copy["projected_cp"]} CP')
    if copy.get("matches_hundo_at"):
        flags.append("4* stats at L" + "/".join(map(str, copy["matches_hundo_at"])))
    ivs = "/".join(map(str, copy["ivs"]))
    return f'scan {copy["index"]} · {copy["source"]} · {copy["cp"]} CP · {ivs}' + (
        " · " + ", ".join(flags) if flags else "")


def _role_reason(row, copy, preferred):
    formats = ", ".join(FORMATS_SHORT[fmt] for fmt in row["formats"])
    bits = [formats, f'rank {row["rank"]}', ACTIONS.get(row["action"], row["action"])]
    if "stat_product_pct" in copy:
        bits.append(f'{copy["stat_product_pct"]:.2f}% SP')
    if copy.get("matches_hundo_at"):
        bits.append("4* stats at L" + "/".join(map(str, copy["matches_hundo_at"])))
    if preferred and preferred["index"] != copy["index"]:
        bits.append("outclassed by " + _copy_label(preferred))
    return " · ".join(bits)


def copy_decisions(plan, scans=()):
    """Keep or trade each usable scan from the planner's preferred copies."""
    roles = {}
    for row in plan["priorities"]:
        preferred = row["copies"][0] if row["copies"] else None
        for copy in row["copies"]:
            index = copy["index"]
            roles.setdefault(index, []).append({
                "league": row["league"],
                "species_id": row["species_id"],
                "name": row["name"],
                "formats": list(row["formats"]),
                "rank": row["rank"],
                "action": row["action"],
                "quality": copy["quality"],
                "preferred": preferred["index"] == copy["index"] if preferred else False,
                "stat_product_pct": copy.get("stat_product_pct"),
                "projected_cp": copy.get("projected_cp"),
                "reason": _role_reason(row, copy, preferred),
            })
    decisions = []
    seen = set()
    for row in plan["priorities"]:
        for copy in row["copies"]:
            if copy["index"] in seen:
                continue
            seen.add(copy["index"])
            assigned = roles[copy["index"]]
            preferred_roles = [role for role in assigned if role["preferred"]]
            keep_roles = [role for role in preferred_roles if role["quality"] in KEEP_QUALITIES
                          or role["action"] in KEEP_QUALITIES | {"review"}]
            special = copy["hundo"] or copy["good_shiny"] or copy["good_shadow"]
            if keep_roles or special:
                decision = "keep"
            elif preferred_roles:
                decision = "keep"
            elif assigned:
                decision = "trade"
            else:
                decision = "review"
            why = []
            if keep_roles:
                why.extend("Preferred copy for " + role["reason"] for role in keep_roles)
            elif preferred_roles:
                why.extend("Best available copy for " + role["reason"] for role in preferred_roles)
            if special and decision == "keep":
                flags = [label for flag, label in (("hundo", "4*"), ("good_shiny", "shiny with strong IVs"),
                                                   ("good_shadow", "Shadow with strong IVs")) if copy[flag]]
                why.append("Special copy: " + ", ".join(flags))
            outclassed = [role for role in assigned if not role["preferred"]]
            if decision == "trade":
                why.extend("Outclassed: " + role["reason"] for role in outclassed)
            elif outclassed and decision == "keep":
                why.extend("Also outclassed in another role: " + role["reason"] for role in outclassed)
            decisions.append({
                "index": copy["index"],
                "source": copy["source"],
                "cp": copy["cp"],
                "ivs": list(copy["ivs"]),
                "shiny": copy["shiny"],
                "shadow": copy["shadow"],
                "hundo": copy["hundo"],
                "decision": decision,
                "why": why,
                "roles": assigned,
                "label": _copy_label(copy),
            })
    for copy in plan.get("outside_master", ()):
        if copy["index"] in seen:
            continue
        seen.add(copy["index"])
        special = copy["hundo"] or copy["good_shiny"] or copy["good_shadow"] or copy["shadow"]
        decisions.append({
            "index": copy["index"],
            "source": copy["source"],
            "cp": copy["cp"],
            "ivs": list(copy["ivs"]),
            "shiny": copy["shiny"],
            "shadow": copy["shadow"],
            "hundo": copy["hundo"],
            "decision": "keep" if special else "review",
            "why": ["Outside the saved Master pools. Keep for review before any trade."],
            "roles": [],
            "label": _copy_label(copy),
        })
    review_ids = {row["index"] for row in plan.get("review_scans", ())}
    for scan in scans:
        if scan.index in seen:
            continue
        seen.add(scan.index)
        reasons = next((row["reasons"] for row in plan.get("review_scans", ())
                        if row["index"] == scan.index), None)
        decisions.append({
            "index": scan.index,
            "source": scan.raw.get("Name") or "unknown",
            "cp": scan.cp,
            "ivs": list(scan.ivs),
            "shiny": None,
            "shadow": "shadow" in (scan.raw.get("Shadow/Purified") or "").casefold()
                      or "shadow" in (scan.raw.get("Name") or "").casefold(),
            "hundo": scan.ivs == (15, 15, 15),
            "decision": "review",
            "why": reasons or ["No saved GL, UL or ML role uses this copy."],
            "roles": [],
            "label": f'scan {scan.index} · {scan.raw.get("Name") or "unknown"} · {scan.cp} CP · '
                     + "/".join(map(str, scan.ivs)),
        })
    for row in plan.get("review_scans", ()):
        if row["index"] in seen:
            continue
        seen.add(row["index"])
        decisions.append({
            "index": row["index"], "source": "unresolved", "cp": None, "ivs": [],
            "shiny": None, "shadow": False, "hundo": False, "decision": "review",
            "why": list(row["reasons"]), "roles": [],
            "label": "scan " + row["index"],
        })
    decisions.sort(key=lambda row: ({"keep": 0, "review": 1, "trade": 2}[row["decision"]],
                                    row["index"]))
    return decisions


def dashboard_view(plan, scans=()):
    formats = []
    for fmt, label in FORMATS_SHORT.items():
        source = plan["reports"][fmt]
        best = source["best_available"]
        formats.append({
            "format": fmt,
            "label": label,
            "saved_orders": source["saved_orders"],
            "best_available": best,
            "forms": source["forms"],
        })
    hunts = []
    for row in plan["priorities"]:
        if row["action"] not in ("missing", "over_cap", "replaceable"):
            continue
        hunts.append({
            "rank": row["rank"],
            "species_id": row["species_id"],
            "name": row["name"],
            "league": row["league"],
            "formats": list(row["formats"]),
            "action": row["action"],
            "action_label": ("Keep for " + FORMATS_SHORT[row["league"]]
                             if row["action"] == "covered" else ACTIONS[row["action"]]),
            "trade_for": list(row["trade_for"]),
            "components": list(row["components"]),
        })
    return {
        "schema_version": 1,
        "scan_count": plan["scan_count"],
        "review_scans": plan["review_scans"],
        "formats": formats,
        "copies": copy_decisions(plan, scans),
        "hunts": hunts,
        "trade_requests": plan["trade_requests"],
        "priorities": [{
            "rank": row["rank"],
            "species_id": row["species_id"],
            "name": row["name"],
            "league": row["league"],
            "formats": list(row["formats"]),
            "action": row["action"],
            "trade_for": list(row["trade_for"]),
        } for row in plan["priorities"]],
        "limits": [
            "Saved box screens supply the six format panels. This view does not run new battles.",
            "Keep means the planner prefers this copy for a saved role, or the copy is a special 4*, shiny or Shadow.",
            "Trade marks a copy that another scanned copy outclasses in every saved role. Trades reroll IVs.",
            "Missing hunts are absent from usable scans. Confirm moves, form access and in-game trade tags.",
        ],
    }


def build_dashboard(data_dir, *, csv_text=None, catalog=None, save=False):
    if csv_text is not None:
        if save:
            save_scans(data_dir, csv_text)
        text = csv_text
    else:
        text = load_scans(data_dir)
        if text is None:
            return {
                "schema_version": 1,
                "status": "missing_scans",
                "scan_count": 0,
                "formats": [{"format": fmt, "label": label} for fmt, label in FORMATS_SHORT.items()],
                "copies": [],
                "hunts": [],
                "trade_requests": [],
                "review_scans": [],
                "message": "Upload a Poké Genie CSV to score GL, GL Mega, UL, UL Mega, ML and ML Mega.",
            }
    catalog = catalog or Catalog.pinned(season=SEASON)
    reports = load_reports()
    key = _cache_key(text, reports, catalog)
    plan = _load_cached(data_dir, key)
    cached = plan is not None
    if plan is None:
        scans = list(read_scans(StringIO(text)))
        plan = generate(scans, reports, catalog=catalog)
        _save_cached(data_dir, key, plan)
    else:
        scans = list(read_scans(StringIO(text)))
    view = dashboard_view(plan, scans)
    view.update(status="ready", cached=cached, source="saved_csv" if csv_text is None or save else "upload")
    return view


def request_dashboard(data_dir, payload, *, catalog=None):
    if payload is None:
        return build_dashboard(data_dir, catalog=catalog)
    if type(payload) is not dict:
        raise ValueError("Trade list request must be an object")
    extra = set(payload) - {"csv", "save"}
    if extra:
        raise ValueError("Unexpected trade list fields: " + ", ".join(sorted(extra)))
    csv_text = payload.get("csv")
    save = payload.get("save", True)
    if csv_text is not None and type(csv_text) is not str:
        raise ValueError("Poké Genie CSV must be text")
    if type(save) is not bool:
        raise ValueError("save must be true or false")
    return build_dashboard(data_dir, csv_text=csv_text, catalog=catalog, save=bool(csv_text) and save)
