# Countercurrent

**Competitive intelligence for Pokémon GO PvP, with auditable mechanics and evidence-aware team strategy.**

This project is a work in progress. Its purpose is not to recommend a team just because its individual PvPoke matchups appear favorable. It aims to distinguish objective mechanics, observed ladder usage, human decision-making, and individual roster constraints—and to measure model accuracy rather than claim it.

## First milestone

- `research_engine/`: imported existing mechanical analysis and regression tests from the owner's ChatGPT GBL project; preserved as research code, not claimed independently verified in this repo.
- `countercurrent/source_monitor.py`: fail-closed PvPoke Game Master source downloader, field validation, SHA-256 manifest, added/removed/modified identification.
- `tests/`: offline tests for the source monitor.
- `.github/workflows/ci.yml`: CI regression tests on pushes and pull requests.
- `.github/workflows/monitor.yml`: scheduled upstream source monitoring every three hours, with artifacts. Scheduled checks may be delayed. **The workflow does not autonomously merge new data** into the trusted baseline.

### Trust boundaries
1. **PvPoke data is a third-party mechanics source**, not proof of live release status. Any future species/form or move is unverified until corroborated.
2. Mechanics, moveset legality, special mechanics, and PvPoke parity must be tested separately.
3. Public meta samples are observational and potentially biased. Do not invent a global usage distribution.
4. An opponent-policy model is hypothetical until independently validated on held-out real battles.
5. The owner's **positive ownership overlay** is not a list of everything they own. Unknown means unknown, never "not owned".
6. Specimen/IV/CP details do not gate unbiased species discovery; query them after finalists emerge.
7. Do not present model output as a predicted ladder win rate without calibration.

## Quick start

Python 3.12+, standard library:

```bash
python -m unittest discover -s tests -v
cd research_engine && python -m unittest discover -p 'test_*.py' -v
```

For a fresh upstream check (requires internet):
```bash
python -m countercurrent.source_monitor --output build/source-monitor
```

The automatic checks currently record observations; they do **not** guarantee instantaneous updates or a completed adaptive team optimizer. That work remains explicitly pending.

## Upcoming engineering milestones

1. Pin and review baseline sources and license metadata; build reproducible mechanical parity comparisons, including new special mechanics.
2. Import current reference data only after source and format verification and licensing review.
3. Formalize meta observation ingestion with source provenance, coverage, recency, Elo, and uncertainty.
4. Build opponent decision models and evaluate on held-out battle logs.
5. Team-level adversarial search with branching and model-uncertainty penalties.
6. Personal roster overlays, team plans, and rotation triggers.

PvPoke is MIT licensed; retain applicable attribution and license notices when incorporating its code. The historical research code in `research_engine/` is from the owner's existing GBL project.
