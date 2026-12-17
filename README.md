# Agent PR studies

Public-data studies of pull requests made with coding agents on GitHub, by
Siddhant Khare. Each study has a protocol written before its outcome data was
collected, the scripts that collect and analyze the data, and aggregate
results.

| Study | Question | Window | Results |
|---|---|---|---|
| October 2026: session evidence and review | How often do AI-assisted pull requests link the agent session that produced them, and do they get human review? | Pull requests created in September 2026 | [`agent-pr-evidence/results/RESULTS.md`](agent-pr-evidence/results/RESULTS.md) |
| November 2026: reviewability debt, measured with public proxies | Do agent pull requests carry public markers for what reviewers ask for, and do those markers go with review? | Created October 1 to 25, 2026 | [`agent-pr-evidence/results/RESULTS-2026-11.md`](agent-pr-evidence/results/RESULTS-2026-11.md) |
| December 2026: rework after merged agent pull requests | How often were merged agent pull requests reverted or fixed within 28 days, compared with human pull requests in the same repositories? Did review, tests, or CI at merge predict it? | Merged September 1 to October 26, 2026 | [`agent-pr-rework/results/RESULTS.md`](agent-pr-rework/results/RESULTS.md) |

Blog posts: [What agent pull requests carry for their reviewer](https://siddhantkhare.com/writing/what-agent-pull-requests-carry-for-reviewers)
(the November study).

## How these were made

- Each protocol was written and frozen in a commit before its outcome data
  was collected, in a private repository. The commits the protocols name,
  such as `10df590`, are in that repository and cannot be checked here.
- Every change after a freeze is in that protocol's deviations log, with its
  date and whether any outcome had been computed.
- This repository was published on December 17, 2026, after the rework
  study's results were computed. The October and November protocols, scripts,
  and tables were shared earlier in a
  [public gist](https://gist.github.com/Siddhant-K-code/40397e6cb9a05bc1c4c59cd336d8eed9).
- The rework study's protocol and scripts were written by an AI coding agent
  under the author's direction, and its audit was coded by two AI models. No
  person checked the audit labels. Its protocol says so where it matters (see
  "Raters" and the deviations).

## What is and is not here

- **Here:** protocols, collection and analysis scripts with their tests, and
  aggregate results. The rework study also publishes its frame,
  [`agent-pr-rework/results/repos.csv`](agent-pr-rework/results/repos.csv):
  every eligible repository in visit order, with its frame decision and window
  counts, and no outcome.
- **Not here:** raw data. Each study keeps it in a `data/` folder that is not
  published, because it holds GitHub logins.
- No result names a person, and no result ties an outcome to a repository.
  The rework study's case vignettes are anonymized.
- This public copy differs from the private one in a few places. Internal
  issue numbers and a private note's path are replaced with plain
  descriptions. Two sections that drew product conclusions are replaced with
  a disclosure. A few phrases quoted from pull requests are paraphrased. The
  rework study's working handoff note is left out. Nothing else differs.

## Reproduce

Requirements: Python 3.9 or later, `git`, and an authenticated `gh` CLI. No
other dependencies. Each study's README has its steps.

```sh
cd agent-pr-rework
python3 -m unittest test_linetrace test_analyze_rework test_audit_ui
```

GitHub state (stars, reviews, CI) is read at collection time, so a rerun on a
later date will differ. GitHub now deletes checks after the repository's
retention period, so CI results for old pull requests may be gone. The rework
frame is nominated from the earlier studies' search caches, which are not
published; `agent-pr-evidence/collect.py` and `collect_2026_11.py` rebuild
them.

## Disclosure

The author builds [agent-trace](https://github.com/Siddhant-K-code/agent-trace),
an open source tool that records what coding agents do, and a product in the
same area.

## License

- Code (`.py`, `.sh`): MIT, in [`LICENSE`](LICENSE).
- Protocols, write-ups, and aggregate results (`.md`, `.json`, `.csv`):
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), in
  [`LICENSE-CC-BY-4.0`](LICENSE-CC-BY-4.0).
