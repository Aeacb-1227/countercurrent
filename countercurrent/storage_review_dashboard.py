"""Dashboard view of the Poké Genie storage review."""
from __future__ import annotations

from hashlib import sha256
from io import StringIO

from .experiment_cache import digest
from .pokegenie_storage import read_scans
from .shared_store import open_shared_store
from .storage_review import load_rankings, load_rules, review_csv, review_public_copy

SCANS_KEY = "storage_review_scans"
BASELINE_KEY = "storage_review_baseline"
CACHE_KEY = "storage_review_report"
MAX_CSV_BYTES = 8 * 1024 * 1024


def _csv_digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _save_csv(data_dir, key, csv_text):
    if type(csv_text) is not str or not csv_text.strip():
        raise ValueError("Paste or upload a Poké Genie CSV")
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise ValueError("Poké Genie CSV exceeds 8 MiB")
    scans = list(read_scans(StringIO(csv_text)))
    if not scans:
        raise ValueError("No Poké Genie scans")
    store = open_shared_store(data_dir)
    try:
        store.put(key, {"csv": csv_text, "sha256": _csv_digest(csv_text), "scan_count": len(scans)})
    finally:
        store.close()
    return len(scans)


def _load_csv(data_dir, key):
    store = open_shared_store(data_dir)
    try:
        saved = store.get(key)
    finally:
        store.close()
    if not saved:
        return None
    csv_text = saved.get("csv")
    if type(csv_text) is not str or saved.get("sha256") != _csv_digest(csv_text):
        raise ValueError("Saved Poké Genie CSV is damaged; upload it again")
    return csv_text


def _cache_key(csv_text, baseline, rules, rankings):
    return digest({
        "kind": "storage-review-dashboard-v1",
        "scans": _csv_digest(csv_text),
        "baseline": _csv_digest(baseline or ""),
        "rules": rules,
        "rankings": rankings.get("retrieved"),
    })


def _load_cached(data_dir, key):
    store = open_shared_store(data_dir)
    try:
        saved = store.get(CACHE_KEY)
    finally:
        store.close()
    if not saved or saved.get("key") != key:
        return None
    return saved.get("report")


def _save_cached(data_dir, key, report):
    store = open_shared_store(data_dir)
    try:
        store.put(CACHE_KEY, {"key": key, "report": report})
    finally:
        store.close()


def public_report(report):
    view = dict(report)
    view["copies"] = [review_public_copy(copy) for copy in report["copies"]]
    view.pop("csv", None)
    return view


def build_dashboard(data_dir, *, csv_text=None, baseline_csv=None, save=False, catalog=None):
    if csv_text is not None and save:
        _save_csv(data_dir, SCANS_KEY, csv_text)
    if baseline_csv is not None and save:
        _save_csv(data_dir, BASELINE_KEY, baseline_csv)
    text = csv_text if csv_text is not None else _load_csv(data_dir, SCANS_KEY)
    baseline = baseline_csv if baseline_csv is not None else _load_csv(data_dir, BASELINE_KEY)
    if text is None:
        return {
            "schema_version": 1, "status": "missing_scans", "scan_count": 0,
            "copies": [], "search_blocks": [],
            "message": "Upload a Poké Genie CSV to review every copy.",
        }
    rules = load_rules()
    rankings = load_rankings()
    key = _cache_key(text, baseline, rules, rankings)
    cached = _load_cached(data_dir, key)
    if cached is None:
        report = public_report(review_csv(text, catalog=catalog, rankings=rankings,
                                          rules=rules, baseline_csv=baseline))
        _save_cached(data_dir, key, report)
        cached_flag = False
    else:
        report = cached
        cached_flag = True
    report = dict(report)
    report.update(status="ready", cached=cached_flag,
                  source="saved_csv" if csv_text is None or save else "upload")
    return report


def request_dashboard(data_dir, payload, *, catalog=None):
    if payload is None:
        return build_dashboard(data_dir, catalog=catalog)
    if type(payload) is not dict:
        raise ValueError("Storage review request must be an object")
    extra = set(payload) - {"csv", "baseline_csv", "save"}
    if extra:
        raise ValueError("Unexpected storage review fields: " + ", ".join(sorted(extra)))
    csv_text = payload.get("csv")
    baseline = payload.get("baseline_csv")
    save = payload.get("save", True)
    if csv_text is not None and type(csv_text) is not str:
        raise ValueError("Poké Genie CSV must be text")
    if baseline is not None and type(baseline) is not str:
        raise ValueError("Baseline CSV must be text")
    if type(save) is not bool:
        raise ValueError("save must be true or false")
    return build_dashboard(data_dir, csv_text=csv_text, baseline_csv=baseline,
                           catalog=catalog, save=bool(csv_text) and save)
