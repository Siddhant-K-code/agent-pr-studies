# Agent PR rework study

**Status:** Complete. The protocol was frozen on November 26, 2026, before
the full collection, in a private repository (commit `10df590` there).
Collection finished on December 17, 2026, with 200 repositories included of
291 visited, and the results are in [`results/RESULTS.md`](results/RESULTS.md).
Later changes are in the protocol's deviations log, which has ten entries: a
second, human rater for the audit; a plain statement that the first rater
is an AI agent; a fix to the audit sheet, which showed which rows the
detector had flagged; a rule for CI results GitHub may have deleted during
the pause; anonymized vignettes in place of named cases; rater 1's new
harness; the visits that failed every pass; a check of the CI analyses on
repositories fetched in November; a second AI rater in place of the human
rater; and an exploratory size-band check of the review signals. Read the
[protocol](PROTOCOL.md).

Do merged agent pull requests cost teams more later? This study finds merged
pull requests in popular, active public repositories and traces every line
they added through the default branch for 28 days. It records which later pull
requests or commits reverted those lines or fixed them forward, and what that
follow-up cost. Agent pull requests are compared with human-authored pull
requests merged into the same repositories in the same weeks.

It follows the October and November studies in
[`../agent-pr-evidence/`](../agent-pr-evidence/), which asked whether agent
pull requests carry evidence for reviewers and get reviewed. This one asks
what happened after merge.

## How the dataset is built

1. **Nominate repositories.** Read the cached search pools from the earlier
   studies: about 155,000 pull requests created in September and October 2026
   by people using coding agents, found by tool markers (for example,
   "Generated with Claude Code", Codex task links, Cursor agent links, and the
   Copilot coding agent and Devin bot accounts). Every repository with at
   least two confirmed items is a candidate. That is about 22,000
   repositories.
2. **Filter.** Look up each candidate with the GitHub GraphQL API. Keep
   public, non-fork, non-archived, non-vendor repositories with at least 1,000
   stars, a push since November 1, 2026, and less than 4 GB on disk.
3. **Order.** Sort the survivors by a seeded hash of their names, so the visit
   order is random and reproducible.
4. **Enumerate.** For each repository in order, fetch every pull request
   merged since August 1, with reviews, commits, CI state, and releases. Keep
   the repository if, among pull requests merged September 1 to October 26,
   it has at least 30 merged, 5 human authors, 5 agent pull requests, and 5
   human-authored ones.
5. **Clone and trace.** Shallow-clone the default branch (history since
   August 1, deepened when needed). Map each merge, squash, or rebase commit
   back to its pull request. Replay the first-parent history forward and
   record, for every line a window pull request added, which later commit
   modified or deleted it, up to November 24.
6. **Classify.** Each later change is a revising unit (a pull request or a
   direct commit), classed as revert, fix, trivial fix, mechanical, or other
   from its title, branch, and labels. A *bad merge* is a pull request that
   was reverted within 28 days, or whose lines a *confirmed* fix changed. A
   fix is confirmed if it references the pull request, or if it changes at
   least 2 of its lines, those lines are at least half of what the fix
   revised in tracked pull requests, and it lands within 14 days.
7. **Stop** after 200 included repositories. Failed visits are retried.

A blinded audit of pilot flags measured the confirmed rule's precision at
57% (23 of 40 pull requests, 95% interval 42% to 71%). The first draft,
which counted any fix that touched a line, scored 14% (11 of 80). An AI
agent coded that audit, not a person: GitHub Copilot running Claude Opus 5.5,
the same agent that wrote the scripts and chose the thresholds. No person
has checked those labels. After collection, the agent (rater 1) and a
second AI rater on a different model each code the whole blinded audit
sample on their own, and the study reports Cohen's kappa between them. No
person codes the audit, so its figures are AI-coded (rater 1's labels, with
the second rater's alongside), as the protocol's deviation 9 explains.

The looser and faster variants of the detector are kept as sensitivity
analyses. The protocol has the exact rules, the calibration, the cost
measures and their limits, the audit, the decisions made before the freeze,
and the deviations since.

The frame is published as [`results/repos.csv`](results/repos.csv): every
eligible repository in visit order, with its frame decision and window
counts, and no outcome per repository.

## Files

- [`PROTOCOL.md`](PROTOCOL.md): research questions, frame, definitions,
  outcomes, cost measures, analysis plan, claim limits, privacy and naming
  rules, pilot calibration, and deviations.
- [`rework.py`](rework.py): frozen parameters, GitHub access, groups,
  commit-to-PR mapping, revising-unit classes, and per-PR outcomes and cost.
- [`linetrace.py`](linetrace.py): forward line tracing over first-parent
  history. Needs only `git`. Tested by [`test_linetrace.py`](test_linetrace.py).
- [`collect_rework.py`](collect_rework.py): the `frame`, `collect`, and
  `details` stages. Caches everything under `data/`, which Git ignores.
- [`analyze_rework.py`](analyze_rework.py): `pilot`, `analyze`, `audit`,
  `score`, `cases`, and `repos`. Writes aggregate-only files and the frame
  list to `results/`. Tested by
  [`test_analyze_rework.py`](test_analyze_rework.py).
- [`audit_ui.py`](audit_ui.py): an optional local page for coding an audit
  sheet one row at a time, with its reading-file section beside the codes.
  It reads only that rater's folder and writes only their sheet. Tested by
  [`test_audit_ui.py`](test_audit_ui.py).
- [`calibrate.py`](calibrate.py): the blinded calibration sheets used to
  tune the bad-merge rule on the pilot, and their scoring. Rater 1, the AI
  agent, coded them.
- [`run_full.sh`](run_full.sh): the full collection, with retries, then
  `details` and `repos`. Safe to re-run after an interruption.
- [`results/RESULTS.md`](results/RESULTS.md): the write-up: methods, findings,
  case vignettes, and limits.

The scripts import `collect.py`, `analyze.py`, and `analyze_2026_11.py` from
`../agent-pr-evidence/` and do not modify them.

## Reproduce

Requirements: Python 3.9 or later, `git`, and an authenticated `gh` CLI. No
other dependencies.

The frame is nominated from the earlier studies' search caches. By default
`collect_rework.py frame` reads `../agent-pr-evidence/data/search` and
`../agent-pr-evidence/data/2026-11/search`. If they are missing, rebuild them
with `collect.py strata` and `collect_2026_11.py` in that directory, or point
`--pool` at existing copies.

```sh
cd agent-pr-rework
python3 -m unittest test_linetrace test_analyze_rework test_audit_ui   # tests
python3 collect_rework.py frame             # about 220 lookup queries; writes data/frame.json
python3 collect_rework.py collect --limit 5 # pilot: visit the first 5 repositories
python3 analyze_rework.py pilot             # mapping, tracing, and fixes to check
python3 calibrate.py score c1               # pilot calibration (sheets in data/calibrate/)
./run_full.sh                               # full run: collect, details, repos; resumes from data/
python3 analyze_rework.py audit             # blinded sheets: data/audit/rater1.csv, data/rater2/rater2.csv
python3 analyze_rework.py dossier           # reading file next to each sheet (fetches diffs from GitHub)
python3 audit_ui.py rater1                  # optional: code a sheet in the browser at http://127.0.0.1:8765/
python3 analyze_rework.py score             # after the raters code their sheets; kappa for each pair
python3 analyze_rework.py analyze           # results/summary.json and tables.md
python3 analyze_rework.py cases             # local case dossiers in data/cases/
```

`run_full.sh` runs `collect_rework.py collect` up to 4 times (`PASSES`), then
`collect_rework.py details` and `analyze_rework.py repos`, and logs to
`data/logs/full.log`. Expect several hours; on macOS, `caffeinate -i
./run_full.sh` keeps the machine awake. `collect` uses 4 workers by default
(`--workers`). It deletes each clone after
tracing unless `--keep-clones` is set, and `--repos-file` visits a fixed list
instead of the frame. Every stage resumes from its cache. GitHub state
(stars, reviews, CI) is read at collection time, so a rerun on a later date
will differ slightly. Cached data makes `analyze_rework.py` exact.

After the audit, a follow-up asks a publicly available model whether it
would have caught each audited bad merge from what the reviewers saw. It does
not block collection. See the protocol.

## Privacy

Raw data, clones, calibration and audit sheets, and case dossiers stay in
`data/`. Published files contain aggregates, anonymized vignettes, and the
list of repositories in the frame, with no outcome per repository. They never
name authors, reviewers, or any other individual.

No bad merge is named. Cases appear only as anonymized vignettes (star band,
domain, tool, visible cost), with no repository name and no quote that finds
the repository by search. The study does not contact maintainers. Vignettes
illustrate the aggregates; they are not a sample.
