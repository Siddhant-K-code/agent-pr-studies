# Agent PR evidence study

**Status:** Two studies.

- **October 2026: session evidence and review.** Complete, October 4, 2026.
  Protocol frozen in commit `4a896be`; deviations 1–8 are logged in the
  protocol. Read the [results](results/RESULTS.md).
- **November 2026: reviewability debt, measured.** Complete, November 10, 2026.
  Protocol frozen in commit `512bb69` before outcome collection; deviations
  1–4 are logged in the protocol. Read the
  [results](results/RESULTS-2026-11.md).

A descriptive, public-data baseline for a field note on what a pull request
cannot tell its reviewer. It asks
how often AI-assisted pull requests on public GitHub carry a link to the agent
session that produced them, and how often those pull requests get human review.

The November study reruns the same discovery strata on pull requests created
October 1–25, 2026, and adds public proxies for items in the reviewability
debt survey (arXiv 2610.11179): an attached request, a test mention, a session
link, and an author response. The proxies are markers, not reviewability
scores.

Neither study is a controlled reviewer experiment. Neither can show that
session evidence or any proxy changes review behavior. Every comparison is an
association.

A follow-up study in [`../agent-pr-rework/`](../agent-pr-rework/) asks what
happens after merge: how often merged agent pull requests are reverted or
fixed forward, and at what cost. It reuses these scripts and their search
caches without modifying them.

## Files

- [`PROTOCOL.md`](PROTOCOL.md): research questions, sampling, classification,
  outcomes, analysis plan, and deviations. Frozen before outcome collection.
- [`collect.py`](collect.py): discovery, sampling, eligibility, and
  classification. Caches raw responses under `data/`.
- [`analyze.py`](analyze.py): outcomes, intervals, and tables. Writes
  aggregate-only files to `results/`.
- [`results/`](results/): `summary.json`, `tables.md`, and the write-up in
  `RESULTS.md`.

November 2026 study:

- [`PROTOCOL-2026-11.md`](PROTOCOL-2026-11.md): research questions, window,
  proxy definitions, classifiers, analysis plan, claim limits, and deviations.
- [`collect_2026_11.py`](collect_2026_11.py): reuses `collect.py` discovery with
  the new window and seed, then screens and fetches the analysis set. Caches
  under `data/2026-11/`.
- [`analyze_2026_11.py`](analyze_2026_11.py): proxies, author response,
  adjusted differences, and the classifier audit sheet.
- [`results/`](results/): `summary-2026-11.json`, `tables-2026-11.md`, and the
  write-up in `RESULTS-2026-11.md`.

The November scripts import the October ones and do not modify them, so the
October results stay reproducible from their own cache.

## Reproduce

Requirements: Python 3.9 or later and an authenticated `gh` CLI. No other
dependencies.

```sh
cd agent-pr-evidence
python3 collect.py strata          # a few hours; resumes from the cache
python3 collect.py case-study      # Entire before-and-after repositories
python3 analyze.py                 # writes results/summary.json and tables.md
```

November study:

```sh
python3 collect_2026_11.py         # several hours; resumes from data/2026-11/
python3 analyze_2026_11.py audit   # optional: writes the local audit sheet
python3 analyze_2026_11.py         # writes results/*-2026-11.*
```

`collect.py strata --target 20` runs the October pilot. Results depend on what GitHub
search returns at collection time, so a rerun on a later date will not match
exactly. Cached responses in `data/` make reruns of `analyze.py` exact.

## Privacy

Raw data stays in `data/`, which Git ignores. Published files contain
aggregates only and do not name authors, reviewers, or repositories outside
the vendor organizations listed in the protocol.
