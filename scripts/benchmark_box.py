"""Compare cold and warm Box runs in two checkouts using the bundled public panels."""

import argparse
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


RUN_BOX = """
import json
from resource import RUSAGE_SELF, getrusage
import sys
from time import perf_counter
from countercurrent.box import main

start = perf_counter()
result = main(sys.argv[1:])
print(json.dumps([perf_counter() - start, getrusage(RUSAGE_SELF).ru_maxrss]))
raise SystemExit(result)
"""


def run_box(checkout, format_id, database, report):
    run = subprocess.run(
        [sys.executable, "-c", RUN_BOX, format_id,
         "--cache", str(database), "--output", str(report)],
        cwd=checkout, capture_output=True, text=True, check=True,
    )
    seconds, peak_rss = json.loads(run.stdout.splitlines()[-1])
    report_data = json.loads(report.read_bytes())
    # Engine changes intentionally isolate cache keys and panel identities.
    del report_data["dependencies"]["engine_sha256"]
    del report_data["panel_key"]
    return seconds, peak_rss, report_data, run.stderr.strip()


def compare_payloads(left, right):
    # Keys include the engine fingerprint. Compare original payload bytes in
    # insertion order so event traces and panel contents are both checked.
    with closing(sqlite3.connect(left)) as a, closing(sqlite3.connect(right)) as b:
        query = "SELECT payload FROM experiments ORDER BY rowid"
        for first, second in zip(a.execute(query), b.execute(query), strict=True):
            if first != second:
                raise AssertionError("Cache payloads differ between revisions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--format", default="great-mega",
                        choices=("great", "great-mega", "master", "master-mega"))
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    checkouts = {"baseline": args.baseline, "candidate": args.candidate}
    samples = {label: {"cold": [], "warm": []} for label in checkouts}
    with TemporaryDirectory(prefix="countercurrent-box-benchmark-") as temporary:
        root = Path(temporary)
        for trial in range(args.repeats):
            reports = []
            databases = {label: root / f"{trial}-{label}.sqlite3" for label in checkouts}
            # Alternate revision order to reduce systematic timing bias.
            ordered = tuple(checkouts) if trial % 2 == 0 else tuple(reversed(checkouts))
            for label in ordered:
                report = root / f"{trial}-{label}.json"
                for phase in ("cold", "warm"):
                    seconds, rss, data, cache_counts = run_box(
                        checkouts[label], args.format, databases[label], report)
                    samples[label][phase].append((seconds, rss))
                    reports.append(data)
                    print(f"{trial + 1} {label} {phase} {seconds:.3f}s "
                          f"peak RSS {rss} ({cache_counts})", flush=True)
            if any(report != reports[0] for report in reports[1:]):
                raise AssertionError("Box scores or report details differ")
            compare_payloads(databases["baseline"], databases["candidate"])
    for phase in ("cold", "warm"):
        before = median(seconds for seconds, _ in samples["baseline"][phase])
        after = median(seconds for seconds, _ in samples["candidate"][phase])
        print(f"{phase} median {before:.3f}s → {after:.3f}s ({before / after:.2f}x)")
    print("Reports and full cached battle payloads match.")


if __name__ == "__main__":
    main()
