# Study Protocol: Rework After Merged Agent Pull Requests

**Protocol date:** November 26, 2026
**Status:** Frozen on November 26, 2026, before the full collection. The
freeze commit is the one that sets this status; [`README.md`](README.md)
records its hash. A pilot on 5 repositories checked the mechanics and
calibrated the bad-merge detector with a blinded audit coded by an AI agent,
not a person (rater 1; see [Raters](#raters) and
[Pilot and calibration](#pilot-and-calibration-before-the-freeze)). The pilot
reported no outcome by group. Changes after the freeze go under
[Deviations](#deviations), with a reason.
**Builds on:** the October and November studies in
[`../agent-pr-evidence/`](../agent-pr-evidence/). Their protocols, scripts,
and results are unchanged. This study imports their code.

## Purpose

The earlier studies asked whether agent pull requests carry evidence for
reviewers and whether they get reviewed. They did not ask what happened after
merge. Engineering leaders asked a more direct question. When an agent pull
request is merged, how often does the team pay for it later? How much does it
cost? How was the problem missed? Which kinds of pull requests go bad?

This study measures that from public history. The unit is a merged pull
request. The outcome is later work on the lines it added: a revert of the
pull request, or a fix that changes or deletes its lines. Agent pull requests
are compared with human-authored pull requests merged into the same
repositories in the same weeks. The baseline matters: rework happens in every
repository, so only the difference from that baseline says anything about
agents.

Only committed history counts. Rework inside a pull request before merge, and
uncommitted local changes, are out of scope.

## Research questions

1. **Rate.** What share of merged agent pull requests are *bad merges*
   (reverted, or fixed forward on their own lines; see
   [Outcomes](#outcomes))? How does that compare with human-authored pull
   requests in the same repositories?
2. **Cost.** For bad merges, how much later work followed? Measured as
   revised lines, revising pull requests and commits, churn, people involved,
   time to the first fix, and whether a release shipped in between. Also as
   team-level rates: revised lines per 1,000 lines added, and fixing units per
   100 merged pull requests.
3. **How it was missed.** What did review and verification look like at merge
   for bad merges, compared with merges that did not need fixing? Within
   repositories, is the bad-merge rate lower for pull requests that got human
   review, review comments, tests, or passing CI?
4. **Patterns.** Which agent pull requests go bad more often: by tool, size,
   tests in the diff, CI state, merge method, file kinds fixed, and repository
   popularity? In an audited sample, which defect types and miss modes recur?
5. **Cases.** Which specific bad merges, documented in public by a revert or a
   referencing fix, had the highest cost, and how was each missed? Cases are
   published only as anonymized vignettes; none is named
   ([deviation 5](#deviations)).

## Design summary

```mermaid
flowchart LR
  P[Cached agent PR pools<br/>Sep and Oct 2026] --> N[Nominate repos<br/>2+ agent PRs]
  N --> L[GitHub lookup<br/>stars, activity, size]
  L --> F[Seeded visit order]
  F --> E[Enumerate merged PRs<br/>GraphQL]
  E --> R{Frame rule}
  R -- pass --> C[Shallow clone<br/>default branch]
  C --> M[Map commits to PRs]
  M --> T[Trace added lines forward<br/>to Nov 24]
  T --> O[Outcomes, cost,<br/>review signals]
  O --> A[Aggregates, audit, cases]
```

## Data sources and window

- **Merge window:** pull requests merged into the default branch from
  **September 1 to October 26, 2026**, inclusive (UTC).
- **Follow-up:** 28 days after merge, through **November 24, 2026**, for
  every pull request. The 14-day horizon is a secondary outcome. Collection
  starts after November 24, so every pull request has full follow-up.
- **GitHub GraphQL API** for repository metadata, merged pull requests,
  reviews, releases, and, for flagged merges only (`bad_merge_loose`), review
  threads, changed files, and closing issues.
- **Git clones** of each repository's default branch for commit history and
  line tracing.
- Tools: Python 3.9+, `git`, and an authenticated `gh` CLI. No other
  dependencies, models, or paid services. The optional
  [public-model follow-up](#follow-up-would-a-public-model-have-caught-it)
  runs after the audit and is not part of collection.

## Repository frame

The earlier studies sampled pull requests from search and saw few per
repository. This study is repository-first. It takes popular, active
repositories where agents are in use, and analyzes every merged pull request
in them.

1. **Nomination.** Read the cached search pools of the October study
   (pull requests created in September 2026) and the November study (created
   October 1 to 25, 2026). Keep items whose stratum marker is confirmed by
   `collect.stratum_confirms` and whose owner is not a vendor organization
   (`collect.VENDOR_ORGS`). Nominate every repository with at least **2**
   such items. Pool membership only nominates a repository. Group labels come
   from each pull request's own markers (see [Groups](#groups)).
2. **Lookup and eligibility.** Look up each nominee on GitHub. Exclude, in
   this order: not found, private, vendor organization, fork, mirror,
   archived, fewer than **1,000 stars**, no push since **November 1, 2026**,
   no default branch, more than **4 GB** on disk. Renamed repositories are
   deduplicated.
3. **Visit order.** Sort eligible repositories by
   `sha256("20261125:" + lowercase name)`. This is a seeded random order. It
   does not favor stars.
4. **Frame rule.** Visit in order. Enumerate the repository's merged pull
   requests. Include the repository if, among pull requests merged in the
   window, it has at least **30** merged, **5** distinct human authors, **5**
   agent pull requests, and **5** baseline pull requests, and the enumeration
   was not truncated (at most 400 pages).
5. **Mapping rule.** After cloning, at least **80%** of the window's merged
   pull requests must map to commits on the default branch. Otherwise the
   repository is excluded as `low_mapping`.
6. **Target.** Stop after **200** included repositories, or when the frame
   runs out. Excluded repositories are counted by reason. Visits run 4 at a
   time. The included set is the first 200 included repositories in visit
   order, so it does not depend on which visit finishes first. A repository
   whose enumeration, clone, or trace fails is retried: `run_full.sh` repeats
   the run, up to 4 passes, until no failed visit remains. A history too
   shallow to deepen counts as a final exclusion, not a failure. A
   repository that still fails after 4 passes is reported as an error, and
   the next included repository in visit order takes its place.
7. **Published list.** `analyze_rework.py repos` writes `results/repos.csv`:
   every eligible repository in visit order, with stars, owner type,
   language, pool items, the frame decision and its reason, and window counts
   of merged, agent, and baseline pull requests and authors. It carries no
   outcome per repository.

## Groups

Every merged pull request in an included repository gets one group, from the
pull request itself:

| Group | Rule |
|---|---|
| `agent` | A tool marker from the October classifier (`collect.classify`: Claude Code, Codex, Cursor, Copilot coding agent, Devin, and the other strata), or the Entire flag. Copilot coding agent and Devin pull requests are opened by a bot account and count here. |
| `baseline` | Opened by a human account with no tool marker. |
| `strict_baseline` | Baseline, with no broad AI marker in the description or commit messages (co-author trailers and "generated with" lines for about 20 tools), and an author who opened no marked pull request in the repository during the enumeration. **The primary comparison group.** |
| `bot` | Opened by another bot (dependency updates, release automation), including a User account whose login the [reviewer classifier](#review-signals) marks as automation. Excluded from comparisons. Bot commits still count as revising units, classed `mechanical`. |
| `unknown` | Deleted author account. Excluded. |

Unmarked agent use in the baseline cannot be detected. It pulls any
difference toward zero.

## Collection

**Pull requests.** For each visited repository, page through merged pull
requests by `updatedAt`, newest first, until `updatedAt` falls before
September 1. Keep those merged since August 1. A second pass re-reads pull
requests updated while the first pass ran. Fields: number, title, body,
dates, base and head branches, size, author, merger, merge commit, labels,
closing issues (5), up to 20 reviews with state, time, and a body excerpt, up
to 20 commits with messages, the last commit's CI rollup state, and counts of
comments and review threads. Also the latest 100 releases.

**Clone.** A bare, single-branch clone of the default branch with
`--shallow-since=2026-08-01`. If the shallow boundary falls inside the merge
window, deepen by 500, 2,000, then 8,000 commits. Clones are deleted after
tracing unless `--keep-clones` is set.

**Mapping commits to pull requests.** The default branch is read as its
first-parent chain. A pull request is *landed* when its `mergeCommit` is on
that chain:

- `merge`: a merge commit. Its first-parent diff is the pull request's change.
- `squash`: a single non-merge commit.
- `rebase`: the run of first-parent commits ending at the merge commit whose
  subjects match the pull request's commits, or whose committer time is
  within 2 minutes when the pull request has more than 20 commits.
- `subject`: when the merge commit is not on the chain, a unique commit whose
  subject ends in `(#N)` or starts `Merge pull request #N from`.

Pull requests to a non-default base are not landed (`other_base`).

**Line tracing** (`linetrace.py`). The tracer applies each first-parent
commit's diff in order, from the commit before the first landed window pull
request up to the last commit at or before November 24. It runs the `git
blame` model forward in time:

- Every non-blank line a window pull request adds is tracked, with its owner.
- A later commit that removes a tracked line *modifies* it if the same hunk
  adds lines, or *deletes* it if the hunk only removes lines.
- A pure insertion between two lines from the same pull request is a weaker
  `inserted_within` event. Only one robustness outcome counts it.
- Whitespace-only changes (`-w`) and renames (`-M`) are not revisions.
- A pull request's own later commits (rebase merges) revise its lines without
  an event.
- Not tracked: lock files, vendored, generated, minified, snapshot, notebook,
  and SVG paths, and more than 3,000 lines added to one file by one pull
  request.
- A move across files counts as a delete.

## Revising units

A *revising unit* is a later change on the default branch: a landed pull
request (all its commits together), or a direct commit not mapped to any pull
request. Each unit gets one class, checked in this order on its title (or
commit subject), head branch, and labels:

| Class | Rule |
|---|---|
| `revert` | Title starts with `revert`, `reverts`, `reverted`, or `reverting`, after an optional `[tag]`. |
| `mechanical` | Opened by a bot that is not an agent, touches more than 100 files, or (when no fix rule below matches) mentions a version bump, dependency update, regeneration, codemod, or release preparation. |
| `fix` | A strong defect word in the title (bug, bugfix, hotfix, regression, broken, broke, breaks, crash, segfault, panic, null pointer, NPE, incorrect, wrong, faulty, unbreak), a `hotfix/`, `bugfix/`, or `bug/` branch, or a label containing bug, regression, hotfix, or defect. Or the word fix (fixes, fixed, fixing, fixup, a `fix:` prefix, or a `fix/` branch) without a trivial-change word. |
| `fix_trivial` | The word fix together with a trivial-change word: typo, spelling, lint, format, whitespace, indentation, docs, readme, changelog, comment, wording, grammar, style, or link. |
| `other` | Everything else: features, refactors, follow-up work. |

A revert unit *targets* an earlier pull request when its title has `#N`,
its text says `Reverts owner/repo#N` or `This reverts commit <sha>` for a
commit the pull request landed as, or its quoted title matches the latest
earlier pull request with that title.

A fix or revert unit *references* an earlier pull request when its title,
body, or commit message mentions `#N`, the pull request URL, or a commit
the pull request landed as.

## Outcomes

All outcomes are per merged pull request, within 28 days of its merge, unless
the name ends in `_14`.

A `fix` unit that modifies or deletes the pull request's lines is a
*candidate*. It is a *confirmed* fix when either:

- it **references** the pull request (see [Revising units](#revising-units)),
  at any time within the horizon; or
- it modifies or deletes at least **2** of the pull request's tracked lines,
  those lines are at least **half** of all tracked lines the unit revises
  (across every window pull request), and it lands within **14 days**
  (336 hours) of the merge.

The thresholds came from the blinded pilot audit in
[Pilot and calibration](#pilot-and-calibration-before-the-freeze), coded by
rater 1, an AI agent. By rater 1's labels, candidates alone had 14%
precision.

| Outcome | Definition |
|---|---|
| `reverted` | A revert unit targets the pull request. |
| `fixed_forward` | A confirmed fix exists. |
| **`bad_merge`** | **Primary.** `reverted` or `fixed_forward`. |
| `bad_merge_14` | The same within 14 days. |
| `referenced_fix` | A fix or revert unit that landed after the pull request references it, with or without line overlap. |
| `bad_merge_any` | `bad_merge` or `referenced_fix`. |
| `bad_merge_72h` | Sensitivity, higher precision: the line-overlap branch of a confirmed fix must land within 72 hours. |
| `bad_merge_uncapped` | Sensitivity: the line-overlap branch has no 14-day cap (28 days). |
| `bad_merge_loose` | Sensitivity, the pre-calibration rule: `reverted`, or any candidate fix. Also selects the `details` stage and the audit's recall sample. |
| `bad_merge_ins` | Robustness: also counts `inserted_within` events from fix units. |
| `bad_merge_triv` | Robustness: also counts `fix_trivial` units. |
| `bad_merge_code` | Robustness: the confirmed fix changed code lines, not only test or documentation lines. |
| `reworked` | Any non-mechanical unit modified or deleted the pull request's lines, or it was reverted. The general churn base rate. |
| `survival_share` | Share of tracked lines not modified or deleted by any other unit in 28 days. |

Pull requests with no tracked lines (only excluded paths or blank lines) are
counted and then left out of the analysis.

A fix that touches a line does not prove that the line was the defect. A fix
may also rewrite nearby lines it did not need to. The post-collection
[audit](#audit) measures precision by group and recall within the loose
flags.

## Cost measures

Measured for each bad merge over the units that made it bad (its reverts and
confirmed fixes; for `bad_merge_any` without those, its referencing units).

| Measure | Definition | Limits |
|---|---|---|
| `revised_lines` | The pull request's lines modified or deleted by those units. | Lines are not effort. A one-line fix can take a day to find. |
| `fix_line_share` | `revised_lines` divided by tracked lines. | Small pull requests swing between 0 and 1. |
| `fix_units`, `fix_prs`, `fix_commits` | Count of revising units, of those that are pull requests, and of their commits. | A unit may also carry unrelated work. |
| `fix_churn` | Lines added plus deleted by those units, all files, excluding generated paths. | An upper bound on fix size for the same reason. |
| `fix_people` | Distinct human accounts that authored, merged, or reviewed those units. | Misses reporters, on-call responders, and anyone who only commented. Direct commits count only their author, when the email resolves to a login. |
| `hours_to_first_fix` | Merge of the pull request to merge of the first revising unit. | Measures time to fix, not time to detection. A slow fix may mean low severity, not a hidden defect. |
| `fast_fix` | First revising unit within 72 hours. | |
| `released_before_fix` | A tag points at a first-parent commit between the pull request and the first fix. | Tags on release branches and cherry-picks are missed. Some projects tag without shipping. |
| `release_published_between` | A GitHub release was published between merge and first fix. | Only the latest 100 releases. Not every project uses GitHub releases. |
| `fix_by_agent`, `fix_same_author`, `fix_touched_tests`, `fix_closing_issues` | The fix was agent-marked, by the same author, touched test files, or the number of issues the fixing pull requests close. | Markers only. |

Team-level rates, per group: revised lines per 1,000 tracked lines, fixing
units per 100 merged pull requests, and people per 100 merged pull requests.
These are the numbers a team can compare with its own history.

Not measured: incidents, user impact, downtime, on-call pages, reviewer hours,
or CI minutes. Public history does not show them. The cost here is the visible
engineering work that followed.

## Review signals

Read from the pull request as merged. Reviews count only if submitted before
merge.

| Signal | Definition |
|---|---|
| `human_review` | At least one review by a human other than the author, after the reviewer classifier below. |
| `human_review_loose` | The same with the October `actor()` rule, which counts every User account as human. Reported for comparison with the earlier studies. |
| `human_approval` | At least one human approval. |
| `approved_silent` | Approved, no review threads, and no human review body. |
| `changes_requested` | A human requested changes. |
| `automated_review` | A review by an automated account. |
| `self_merged` | The author merged it. |
| `has_threads` | At least one review thread. |
| `tests_in_diff` | The pull request added lines to a test path, or one of its landed commits touched a test file. |
| `ci_success` | The last commit's CI rollup is `SUCCESS`. Read at collection time, not merge time. Missing for pull requests merged more than 90 days before their repository was fetched ([deviation 4](#deviations)). |
| `open_under_1h` | Merged within an hour of opening. |
| `issue_linked` | The pull request closes at least one issue (`closingIssuesReferences`). Used by the [secondary analysis](#secondary-analysis-issue-linked-pull-requests). |

**Reviewer classifier** (`rework.review_actor`). The October rule counts
every User account as a human. Some review bots post from User accounts, so
that rule overcounts human review. A review is *automated* when any of these
holds:

- the account is a GitHub App (`Bot`), or its login is in the October bot or
  AI-review lists (`collect.AI_REVIEW_LOGINS`);
- its login is in `rework.USER_BOTS`, User-account bots found in the pilot
  and the earlier studies (for example `kody-bot`, `sre-ci-robot`,
  `codecov-commenter`);
- its login matches `rework.RE_AUTOMATION_LOGIN`: it ends in `bot` or
  `robot` (optionally with a number, as in `matticbot` or `grokbot-1`), or in
  `-ci`, `-agent`, `-review`, or `-reviewer`; or it contains `claude` as a
  separate word, `codex`, `chatgpt`, `gpt-N`, or `copilot`; or
- its body carries an AI-review marker (`rework.RE_AI_REVIEW_BODY`):
  "generated by" (or written, created, produced; by, with, using) a named
  model or tool or "an AI", "AI-generated review", a robot emoji followed by
  "generated" or "automated", or an `<!-- auto-generated` comment.

The classifier cannot see an agent posting through a person's token without
a marker. The pilot had one such repository, where one User account left
over 3,000 reviews. `human_review` is therefore an upper bound.

For flagged merges, the `details` stage also fetches review threads with file
paths, so a case can show whether review comments touched the files that
were later fixed.

## Audit

After collection, and before any group comparison is computed,
`analyze_rework.py audit` draws a seeded sample (seed `20261125:audit`) per
group (agent, strict baseline):

- up to **60** `bad_merge` pull requests, for precision;
- up to **20** `bad_merge_loose` pull requests that `bad_merge` did not flag,
  for recall within the loose flags; and
- up to **20** controls: reworked, but not flagged even by the loose rule.

Each rater gets their own sheet with the same rows in a different seeded
order. The sheets hide the group, the tool, the author, and the sample; these
sit in a separate key file. Every row shows the same fields whatever its
sample: the pull request, its revising units, the hours to the first listed
unit, and how many of the pull request's lines the listed units changed
([deviation](#deviations) 3). `dossier` writes a reading file next to each
sheet, in its order, with each unit's text and its diff on the pull
request's files, fetched from GitHub. It shows no group, tool, author, or
branch. For each row the rater reads the pull request and its revising units
(the confirmed units, else the loose ones, else up to 5 reworking units) and
records:

- `is_defect`: does the revising unit fix a defect (yes / no / unclear)?
- `introduced_by_pr`: was the defect in this pull request's change?
- `defect_type`: logic, edge case, crash or exception, regression of existing
  behavior, API or contract misuse, build or CI break, configuration or
  dependency, security, performance, test only, documentation, other.
- `how_missed`: no human review; approved without comments; review engaged
  but not on the defect; no tests for the changed behavior; tests present but
  insufficient; CI failing at merge; defect from interaction outside the diff;
  visible only in a specific environment; unclear.
- `severity`: user-facing break, build or CI break, degraded behavior, minor.
- `notes`: one line naming the defect, or why the row is not one.

The exact codes and rater instructions are in `analyze_rework.py`
(`CODES`, `INSTRUCTIONS`); `audit` writes them next to each sheet.

`score` reports, for each rater, per group and sample, the confirmed share
(`is_defect` and `introduced_by_pr` both yes) with Wilson intervals, and the
codes among confirmed defects. Precision is the confirmed share in the
`bad_merge` sample. If precision differs between groups, raw rate differences
are biased, so precision-weighted rates are reported as a sensitivity. The
pilot calibration estimated precision overall; this audit is the only
estimate by group.

### Raters

Changed after the freeze; see [deviations](#deviations) 1, 2, 6, and 9.

- **Rater 1 is an AI agent**, not a person: Claude Opus 5.5. GitHub Copilot
  running Claude Opus 5.5 wrote this protocol and the scripts, chose the
  detector thresholds, and coded both pilot calibration audits. Where this
  protocol says "study author", it means that agent. The post-collection
  audit is coded by Claude Opus 5.5 at the xhigh reasoning setting, run in
  OpenCode: the same model in a different harness, with the same coding
  instructions and blinding ([deviation](#deviations) 6). Its labels are
  model judgments.
- **Rater 2 was to be Siddhant Khare**, the study owner, a person, coding
  the whole sample. Under [deviation](#deviations) 9 no person codes the
  audit.
- **A second AI rater**, Claude Fable 5.2 at the xhigh reasoning setting,
  codes the whole sample on its own sheet in `data/rater2_ai/`
  ([deviation](#deviations) 9). Its labels are model judgments too.
- Both raters code the same rows on separate sheets, blind to the group, the
  tool, the author, and the other rater's labels until both sheets are
  complete. Blinding covers the sheet only: the linked GitHub pages show the
  author and sometimes a tool marker. Each rater is told not to use them.
- Rater 2's sheet and instructions sit alone in `data/rater2/`. Rater 1's
  sheet and the key sit in `data/audit/`. Nothing in rater 2's folder shows
  or links to rater 1's labels or the key, and rater 1's labels are not
  shown to rater 2 until his labels are final. Rater 1 codes first, after
  the sample is drawn.
- Both raters code before seeing any group comparison where possible. The
  report states whether each had seen one.
- `score` reports Cohen's kappa between each pair of raters, on the rows
  both coded, with a 95% bootstrap interval over rows (2,000 draws), and raw
  agreement. Kappa is computed for
  the confirmed label, `is_defect`, and `introduced_by_pr` on all rows, and
  for `defect_type`, `how_missed`, and `severity` on rows both raters
  confirmed.
- Disagreements are not reconciled. Estimates are reported for each rater.
  The headline estimates use rater 2, the human rater, with rater 1 alongside.
  If rater 2 does not finish the sheet, the headline uses rater 1 and is
  labeled as AI-coded. Under [deviation](#deviations) 9 that is the plan.

### Follow-up: would a public model have caught it?

After the audit is scored, and only then, the audited `bad_merge` rows that
rater 2 coded as confirmed defects, plus an equal number of audited rows that
rater 2 coded as not defects, are shown to one or more publicly available
LLMs. Rater 1 is itself a model, so the reference labels come from the human
rater. Each prompt holds
only what a reviewer had at merge: the pull request's title, description, and
diff, with no later history and no hint that a defect exists. The question
is whether the change has a defect that should block merge, and where. A
model answer counts as a catch when it names the defect the audit recorded.
Report catches among confirmed defects and flags among non-defects, per
model, with model names, versions, dates, and the prompt.

This step is a follow-up. It does not block collection, analysis, or
publication of the main results, and its prompts and outputs stay in
`data/` until reviewed. Diffs sent to a hosted model are public code. With
no human rater ([deviation](#deviations) 9), it is deferred until its
reference labels are decided and logged.

## Analysis

- **Rates** per group: share of pull requests with each outcome, with 95%
  intervals from resampling repositories (2,000 draws, seed `20261125`).
- **Primary comparison:** agent minus strict baseline on `bad_merge`, within
  repository. The November study's `adjusted_diff` (its bootstrap seed,
  `20261109`, plus a per-comparison label): the size-weighted mean of
  within-repository differences, over repositories with at least 5 pull
  requests in each group, with a repository-resampling interval.
- **Sensitivity:** cells of repository by size band (S up to 50 changed
  lines, M up to 500, L above); agent versus the full baseline; the 14-day
  horizon; `bad_merge_72h`, `bad_merge_uncapped`, and `bad_merge_loose`; the
  robustness outcomes; precision-weighted rates from the audit; and the CI
  analyses on repositories fetched in November ([deviation](#deviations) 8).
- **By tool and by star band:** the same within-repository comparison per
  agent tool and per band (1k to 5k, 5k to 20k, 20k+ stars).
- **Heterogeneity:** count of repositories where the agent rate is above,
  equal to, or below the strict-baseline rate.
- **Cost (RQ2):** median, 75th, and 90th percentiles among bad merges per
  group; shares for the cost flags; team-level rates with intervals.
- **How missed (RQ3):** within each group, the prevalence of each review
  signal among bad merges versus the rest, and the within-repository
  difference in bad-merge rate with versus without the signal.
  `human_review_loose` is reported beside `human_review`.
- **Patterns (RQ4):** among bad merges, the distribution of size band, merge
  method, star band, CI state, file kinds fixed, and the class of the first
  revising unit; audited defect types and miss codes.
- **Cases (RQ5):** anonymized vignettes only; see
  [Naming cases](#naming-cases).

### Secondary analysis: issue-linked pull requests

The November study found that pull requests linked to an issue got more
review, and that the gap came mostly from which repositories link issues at
all. This study tests that within repository. Separately for agent and
strict-baseline pull requests, compare issue-linked (`issue_linked`) with
unlinked pull requests in the same repository, using the same
`adjusted_diff` and the 5-per-cell minimum, on `bad_merge`, `reverted`,
`bad_merge_72h`, `human_review`, and `human_approval`. Report the linked
share and the number of repositories with at least 5 of each.

The expected reading, stated before the data: a within-repository difference
near zero says an issue link describes how the team works, not what the
change contains. A clear difference within repositories would contradict
that. The comparison is secondary and reported whatever it shows.

No hypothesis test decides success. Results are published whatever they
show.

## What each number can and cannot claim

| Number | Can claim | Cannot claim |
|---|---|---|
| Bad-merge rate | How often merged pull requests were reverted or had their lines fixed within 28 days, in these repositories | That every flagged pull request had a defect (see audit precision) |
| Agent minus strict baseline | Whether agent pull requests were fixed or reverted more often than human ones in the same repositories | That agents cause the difference. Task mix, authors, and review practice differ. |
| Cost measures | The visible follow-up work on public branches | Incident cost, user impact, or hours spent |
| Review signals vs bad merges | Whether bad merges had less review at merge, within repositories | That more review would have caught them. Reviewers choose what to review. |
| Cases | That a specific pull request was publicly reverted or fixed, at a given visible cost | Blame on a person, or that the project's process is worse than others' |

## Known limitations

- **Frame bias.** Repositories are nominated from agent pull request pools,
  so the frame is popular, active projects where agents already open pull
  requests. It is not a sample of all repositories.
- **Baseline contamination.** Unmarked agent use counts as human. The strict
  baseline removes marked authors but not silent ones.
- **Fix vocabulary.** A fix title does not prove a defect, and many defect
  fixes have neutral titles. Repositories that use conventional commits
  title most changes `fix(...)`. The confirmed rule and the audit address
  precision. Recall is measured only within the loose flags; defect fixes
  with neutral titles are not seen at all.
- **The detector trades recall for precision.** The 14-day cap on the
  line-overlap branch drops late fixes, which the pilot audit found were
  mostly not fixes of the pull request. A real defect found after 14 days
  counts only if its fix references the pull request. `bad_merge_uncapped`
  shows the effect.
- **Precision is moderate.** About 57% of pull requests flagged by
  `bad_merge` were confirmed in the out-of-sample pilot audit, by rater 1's
  labels. Rates are
  upper bounds on defect rates, and only the comparison within repository,
  with the per-group audit, supports a claim about agents.
- **Planned reverts.** A revert of a change meant to be temporary (a feature
  flag flip, an experiment) counts as `reverted`. The audit codes these as
  not defects.
- **Agent reviews from a person's token** count as human review when they
  carry no marker. `human_review` is an upper bound.
- **Rater 1 is an AI agent.** Both pilot calibration audits were coded only
  by rater 1, an AI agent (GitHub Copilot running Claude Opus 5.5) that also
  chose the thresholds it was checking. No person has checked those labels,
  so the pilot precision figures (14%, 62%, 57%) are model judgments. The
  post-collection audit is coded by the same model in a different harness,
  OpenCode at the xhigh reasoning setting ([deviation](#deviations) 6). Its
  labels may differ from the pilot's because of the harness, and that
  difference is not measured. The post-collection audit adds a second AI
  rater on a different model and reports the agreement between the two
  ([deviation](#deviations) 9). No person checked any audit label, so the
  audit's precision estimates are AI judgments, and the two raters, both
  Claude models, may share blind spots.
- **Partial blinding.** The audit sheets hide the group, tool, and author,
  but the GitHub pages a rater reads show the author and sometimes a tool
  marker.
- **Ownership.** As in `git blame`, the latest change to a line owns it. A
  refactor between the agent's change and the fix moves the fix onto the
  refactor.
- **Moves** across files count as deletes. Cherry-picks to release branches
  and fixes in other repositories are not seen.
- **Shallow clones** with deepening. A repository whose history cannot be
  deepened enough is excluded as `shallow`.
- **Collection-time state.** CI rollup and thread counts are read after
  merge. Reviews are filtered to before merge. GitHub deletes checks after 90
  days in public repositories; see [deviation 4](#deviations).
- **Enumeration drift.** Paging by `updatedAt` can skip pull requests updated
  mid-run. A second pass re-reads them.
- **Truncated** repositories (more than 400 pages of pull requests) are
  excluded, which drops the very largest projects.
- **28 days** misses slow-burning defects. The 14-day horizon shows the
  trend.

## Privacy and publication

- Raw data, clones, calibration and audit sheets, model prompts and outputs,
  and case dossiers stay in `data/`, which Git ignores.
- Published results contain aggregates, the frame list
  (`results/repos.csv`, frame metadata only, no outcome per repository), and
  anonymized vignettes. No case is named ([deviation 5](#deviations)). The
  scripts strip cell labels that would name repositories.
- Published output never names authors, reviewers, mergers, or any other
  individual, by name or login.
- The study does not contact maintainers about cases, by issue or by any
  other route.
- No individual productivity scoring. Cases are about merges and process,
  never about a person.

### Naming cases

Naming a specific bad merge conflicts with the earlier studies' rule of
naming no repository outside vendor organizations. The options considered:

| Option | What is published | Trade-off |
|---|---|---|
| A | Aggregates plus anonymized vignettes ("a 30k-star web framework reverted a Copilot pull request after 9 hours"). | Keeps the earlier rule. Less concrete. |
| B | Also name cases that are already publicly documented: an explicit revert, or a fix pull request or issue that names the merged pull request, or a public postmortem. Only in organization-owned repositories with at least 1,000 stars. Never name individuals. | Concrete and verifiable. Selects the most visible failures, so cases illustrate, not estimate. |
| C | B, plus notice to maintainers before publication, with an opt-out. | Slower. Safest for relationships. |
| D | Also name cases found only by line overlap. | These are inferences that the audit shows are sometimes wrong. |

**Decision (study owner, before the freeze): A and B.** C and D are out.

**Narrowed after the freeze to A only ([deviation 5](#deviations)).** The
bullets below record the frozen B procedure. Under A, its candidates feed
anonymized vignettes and none is named.

- `analyze_rework.py cases` lists *candidates*: agent `bad_merge` pull
  requests in organization-owned repositories with 1,000+ stars that were
  explicitly reverted, have a fix that references them, or have a fix that
  closes an issue. Dossiers go to `data/cases/` only.
- A candidate is named only after a person checks the dossier and records
  the rule B document: the explicit revert, the fix pull request or issue
  that names the merged pull request, or a public postmortem. A fix that
  closes an issue qualifies only if the issue names the merged pull request.
- Every other case appears only as an anonymized vignette: star band,
  domain, tool, and visible cost, with no repository name and no quote that
  finds the repository by search.
- Named cases illustrate. They are the most visible failures, not a sample.
  Rates come only from the aggregates.

## Parameters

Frozen in `rework.py` and `analyze_rework.py`.

| Parameter | Value |
|---|---|
| Seed | `20261125` |
| Merge window | 2026-09-01 to 2026-10-26 UTC, inclusive |
| Horizons | 28 days (primary), 14 days |
| Confirmed fix, line-overlap branch | 2+ of the pull request's lines, at least 0.5 of the unit's tracked revisions, within 336 hours |
| Fast fix, `bad_merge_72h` | 72 hours |
| Clone | `--shallow-since=2026-08-01`, deepen by 500, 2,000, 8,000 |
| Nomination | 2+ confirmed pool items |
| Eligibility | 1,000+ stars, pushed since 2026-11-01, at most 4 GB, not a fork, mirror, or archive, not a vendor organization |
| Frame rule | 30+ merged, 5+ human authors, 5+ agent, 5+ baseline in the window; at most 400 pages; 80%+ mapped |
| Target | 200 included repositories |
| Mechanical unit | more than 100 files changed |
| Bootstrap | 2,000 draws; 5+ pull requests per group per cell |
| Audit | 60 `bad_merge`, 20 loose-only, 20 controls per group; seed `20261125:audit` |
| Case candidates | organization owner, 1,000+ stars; vignettes only ([deviation 5](#deviations)) |

The parameters set before the pilot (the 28-day horizon, the fix
vocabulary, the frame thresholds, the 200 target, and random visit order)
were kept. The pilot included 4 of 5 visited repositories at these
thresholds, and the frame has 435 eligible repositories, enough for 200. The
visit order stays random so the frame does not favor the largest projects.
The confirmed-fix thresholds came from the pilot calibration below.

## Decisions made before the freeze

1. **Naming cases:** A and B, with no notice to maintainers. See
   [Naming cases](#naming-cases). Decided by the study owner. Narrowed to A
   after the freeze ([deviation 5](#deviations)).
2. **Frame list:** published as `results/repos.csv`. Decided by the study
   owner.
3. **"Public models":** both readings. Public data and repositories stay the
   main study. A publicly available LLM is asked about the audited sample in
   a [follow-up](#follow-up-would-a-public-model-have-caught-it) that does
   not block collection. Decided by the study owner.
4. **Parameters:** see [Parameters](#parameters). Set by the study author
   from the pilot.
5. **Issue-linked comparison:** pre-registered as a
   [secondary analysis](#secondary-analysis-issue-linked-pull-requests), from
   the response to reviewer feedback on the November study.
6. **Reviewer classifier:** bots posting from User accounts no longer count
   as human reviewers. See [Review signals](#review-signals).

Still open at the freeze: a second rater for the post-collection audit.
Decided after the freeze (deviation 1).

## Pilot and calibration (before the freeze)

### Pilot mechanics

The pilot visited 5 repositories from an earlier build of the frame. Four
passed the frame rule; one had too few human authors. The frame was rebuilt
after the pilot (`data/frame.json`, 435 eligible repositories). All 5 pilot
repositories are among the first 19 in the current visit order, and the full
collection reuses their cached data.

- 4,542 landed window pull requests in the 4 included repositories. At
  least 99.8% of each repository's window pull requests mapped to the
  default branch.
- Enumeration took 3 to 12 minutes per repository, with retried HTTP 502 and
  504 errors. Clone and trace took 0.5 to 2.5 minutes.
- Flag rates, all groups pooled (no group split was computed):

  | Outcome | Pull requests | Share |
  |---|---|---|
  | `bad_merge_loose` (the draft primary) | 1,681 | 37.0% |
  | `bad_merge_uncapped` | 813 | 17.9% |
  | `referenced_fix` | 711 | 15.7% |
  | **`bad_merge`** (frozen primary) | **687** | **15.1%** |
  | `bad_merge_72h` | 492 | 10.8% |
  | `reverted` | 6 | 0.1% |

- Of the 5,464 revising units behind the loose flags, 43% touched 0 or 1
  tracked lines, 12% referenced the pull request, and the median arrived 190
  hours after merge. One repository that uses conventional commits had 1,673
  `fix` units.

### Calibration audit (c1)

`calibrate.py sheet` drew 80 (pull request, revising unit) pairs behind the
loose rule, seed `20261125:calibrate:c1`. The sheet showed the two pull
requests, their titles, and the revised lines, with no group, tool, or author.
Rater 1, the AI agent (see [Raters](#raters)), labeled each pair: **yes**
(the unit reverts the pull request, or
fixes a defect or omission in what it added), **no** (it changes those lines
for another reason), or **unclear** (counted as not confirmed).

Result: 11 yes, 64 no, 5 unclear. **Loose-rule precision 11/80 = 0.14
[0.08, 0.23]** (Wilson). The false positives were mostly sweeping edits that
touched the lines in passing (imports, signatures, comments, tests), code
moves, later feature work titled `fix(...)`, and planned reverts of
temporary changes. Precision by feature: 0/37 for units touching 1 line;
4/60 when the pull request's lines were under half of the unit's tracked
revisions, 7/20 when half or more; 3/4 for referencing units.

Candidate rules, in sample (a referencing unit or explicit revert always
counts):

| Line-overlap branch | Precision | Confirmed pairs kept |
|---|---|---|
| any candidate (loose) | 11/80 = 0.14 [0.08, 0.23] | 11 of 11 |
| none (reference or revert only) | 3/4 = 0.75 [0.30, 0.95] | 3 of 11 |
| 2+ lines, any share, 28 days | 11/43 = 0.26 [0.15, 0.40] | 11 of 11 |
| 2+ lines, share 0.5+, 28 days | 9/18 = 0.50 [0.29, 0.71] | 9 of 11 |
| **2+ lines, share 0.5+, 14 days** | **8/13 = 0.62 [0.36, 0.82]** | **8 of 11** |
| 2+ lines, share 0.5+, 7 days | 6/9 = 0.67 [0.35, 0.88] | 6 of 11 |
| 2+ lines, share 0.5+, 72 hours | 5/7 = 0.71 [0.36, 0.92] | 5 of 11 |
| 1+ lines, share 0.5+, 14 days | 8/15 = 0.53 [0.30, 0.75] | 8 of 11 |
| 5+ lines, share 0.5+, 14 days | 7/11 = 0.64 [0.35, 0.85] | 7 of 11 |

The 14-day rule was chosen: it keeps most confirmed pairs, and shorter caps
gain little precision for the recall they lose.

### Confirmation audit (c2)

`calibrate.py sheet --name c2 --by-pr --n 40 --exclude c1` drew 40 pull
requests flagged by the chosen rule, none from c1, with all 53 of their
confirmed units. Same blinding, same labels, and the same rater (rater 1,
the AI agent): 29 yes, 14 no,
10 unclear.

| Measure | Precision |
|---|---|
| **Pull request level (any unit yes)** | **23/40 = 0.57 [0.42, 0.71]** |
| Pair level | 29/53 = 0.55 [0.41, 0.67] |
| Referencing units | 16/22 = 0.73 |
| Non-referencing units | 13/31 = 0.42 |
| Units within 72 hours | 20/26 = 0.77 |
| Units at 72 to 168 hours | 7/17 = 0.41 |
| Units after 168 hours | 2/10 = 0.20 |
| Units revising 1 or 2 pull requests | 12/16 = 0.75 |
| Units revising 4 or more | 5/13 = 0.38 |

The rule was kept as chosen, not refit to c2, so c2 stays out of sample.
`bad_merge_72h` was added as the high-precision sensitivity. The remaining
false positives were mostly new features built on the pull request's lines
and later changes from upstream.

The raw labels stay in `data/calibrate/` (gitignored). `calibrate.py score
c1` and `score c2` recompute the tables above.

### Reviewer classifier check

In the pilot repositories, the [reviewer classifier](#review-signals) moved
two User-account bots that open pull requests (`matticbot`, 133 pull
requests; `lyonbot`, 2) to the `bot` group. It reclassified 16 reviews as
automated, all by the body-marker rule: 14 ended "_Generated by Claude._",
one said it was an AI-generated review that no human had checked, and one
was mixed (the reviewer tested the change by hand and pasted comments
generated by Claude). The mixed kind counts as automated, which undercounts
human review slightly; `human_review_loose` gives the other reading. Review
rates by group were not computed.

## Deviations

1. **Second rater (November 26, after the freeze, during collection, before
   the audit sample was drawn).** The frozen plan had a second rater code a
   random fifth of the audit sheet, if one was available. The study owner
   decided that he, Siddhant Khare, codes the whole post-collection sample as
   rater 2, blind to the group, tool, author, and rater 1's labels, and that
   Cohen's kappa between the raters is reported. `audit` now writes one sheet
   per rater, in independent orders, and refuses to overwrite labeled
   sheets. Rater 2's sheet goes in its own folder, apart from rater 1's
   labels and the key, and rater 1's labels are withheld from him until his
   are final. `score` reports each rater and their agreement. The study author
   chose to make rater 2's estimates the headline (see [Raters](#raters)).
   The sample, its seed, and its sizes are unchanged. No outcome by group had
   been computed.
2. **Rater identity stated (November 26, after the freeze).** The frozen
   text called the pilot calibration a "blinded hand audit" coded by "one
   rater". That rater was an AI agent, GitHub Copilot running Claude Opus
   5.5, which also wrote the scripts and chose the thresholds. The text now
   says so. Labels, thresholds, and results are unchanged.
3. **Audit sheet made sample-neutral; reading file added (November 26,
   after the freeze, before the audit sample was drawn).** The frozen sheet
   showed `revised_lines` and `first_fix_hours`, the detector's own counts
   for confirmed fixes and reverts. They are empty or zero for rows the
   detector did not flag, so they revealed each row's sample, against the
   blinding above. The sheet now shows `unit_lines` and `first_unit_hours`,
   computed from the listed units the same way for every row, and its `fix_`
   columns are renamed `unit_`. The new `dossier` command gives each rater a
   reading file in the calibration sheets' format: unit text with AI markers
   stripped, timing, and diff excerpts. Diffs come from the GitHub API
   because the full run does not keep clones, so `*` marks a removed line
   whose text matches a line the pull request added, where the calibration
   used blame. The sample, its seed and sizes, and the codes are unchanged.
4. **Collection pause and CI retention (December 16, after the freeze,
   during collection, before any outcome by group was computed).** The full
   run stopped on November 27 at 02:14 UTC, after 203 visits and 133
   included repositories. The log ends without an error, so the process most
   likely died when the collecting laptop slept. Collection resumed on
   December 16 from the cache in `data/`. Since October 1, 2026, GitHub
   deletes checks, workflow runs, and statuses once they pass the
   repository's Actions retention period, which is at most 90 days for
   public repositories
   ([changelog](https://blog.github.com/changelog/2026-10-01-actions-retention-now-covers-checks-runs-and-statuses/)).
   `ci_state` is read at collection time, and a missing rollup reads as
   `NONE`, the same as a pull request with no CI. On December 16, 15 pull
   requests merged September 1 to 6 in 4 frame repositories (1 collected, 3
   not yet collected) still returned their rollups and check suites, so
   deletion lagged the policy, but it can start at any time. So that deleted
   checks never read as "no CI", `ci_success` is missing, not false, for any
   pull request merged more than 90 days before its repository's
   `fetched_at`, whatever its state. Which rows drop therefore does not
   depend on the CI result. RQ3 and the RQ4 CI-state pattern use the
   remaining rows (the pattern shows dropped rows as `not_read`), and
   `records.ci_not_read` reports how many dropped per group. Repositories
   fetched in November keep all their rows, since the window starts
   September 1. Residual risk: a pull request merged within 90 days whose
   last commit is older than 90 days can still read `NONE` after deletion,
   because the merge date is the only date collected. No other outcome or
   signal uses checks.
5. **No named cases (December 16, after the freeze, before any case was
   listed).** The study owner replaced A and B with A alone: published output
   never ties a bad merge to a named repository or person. Cases appear only
   as anonymized vignettes: star band, domain, tool, and visible cost, with
   no repository name and no quote that finds the repository by search.
   `cases` still lists documented agent bad merges, because a revert or a
   referencing fix makes the defect more certain, but each dossier now asks
   for a vignette instead of a naming decision. The frame list
   (`results/repos.csv`) is still published, with no outcome per repository.
   This narrows publication only. The data, sample, and analysis are
   unchanged.
6. **Rater 1's harness (December 16, after the freeze, during collection,
   before the audit sample was drawn and before any outcome by group was
   computed).** The protocol named rater 1 as GitHub Copilot running Claude
   Opus 5.5. The study continues in OpenCode, so the post-collection audit is
   coded by Claude Opus 5.5 at the xhigh reasoning setting, run in OpenCode:
   the same model in a different harness. The protocol does not record the
   reasoning setting of the Copilot sessions. The new session has no memory
   of the Copilot sessions. It has read this protocol, the handoff, and notes
   from the earlier sessions, and has seen no outcome by group. Rater 1 still
   codes first, uses the same coding instructions (`CODES` and
   `INSTRUCTIONS` in `analyze_rework.py`) and the same blinded sheet, and
   never opens the key or rater 2's folder. The pilot labels (c1, c2) and the
   post-collection labels now come from different harnesses, so a
   difference between them may reflect the harness as well as the rows. The
   sample, its seed and sizes, the codes, and rater 2's role are unchanged.
7. **Visits that failed every pass, and the audit drawn before `details`
   finished (December 17, after the freeze, after the collection passes,
   before any outcome by group was computed).** The fourth and last
   collection pass ended on December 17 at 06:12 UTC with 200 repositories
   included out of 291 visited. Eight visits failed in all four passes and
   stay out of the frame. As for any excluded visit, the next repositories
   in the seeded visit order were included in their place.
   - `verl-project/verl` (visit 192): GitHub timed out on its pull-request
     enumeration in all 8 attempts logged since November 26, under both
     accounts. The query was not changed to force it through.
   - `microsoft/vscode`, `tursodatabase/turso`,
     `openfootmanager/openfootmanager`, `ZoneMinder/zoneminder`,
     `dotnet/sdk`, `unoplatform/uno`, and `camunda/camunda` (visits 145 to
     271): deepening the shallow clone failed in every pass, with
     `git fetch` stopping at "fatal: error in object: unshallow" and a
     commit ID. The protocol already excludes a repository whose history
     cannot be deepened enough (`shallow`, under Known limitations). These
     could not be deepened at all, but the collector recorded a generic trace
     error instead of `shallow`. They are excluded on the same ground.
   - Five of the seven are large, busy projects. The frame may therefore
     under-represent the largest repositories, in addition to the exclusion
     of truncated ones. The write-up states this.
   - `analyze_rework.py audit` drew the audit sample on December 17 at
     07:14 UTC, while `collect_rework.py details` was still running.
     `audit` and `dossier` do not read `data/details/` (only `cases`
     does), and the 200 selected repositories were final, so this is the
     sample the frozen procedure draws. The data, the sample, its seed and
     sizes, and the analysis are unchanged.
8. **November-only check of the CI analyses (December 17, after the freeze,
   after rater 1 finished coding, while `details` was still running, before
   any outcome by group was computed).** Deviation 4 drops `ci_success` for
   pull requests merged more than 90 days before their repository was
   fetched. It cannot catch one case: a pull request merged within 90 days
   whose last commit is older than 90 days, whose deleted checks read
   `NONE`. Of the 200 included repositories, 135 were fetched on November 26
   and 65 on December 16 and 17. The November ones are the least exposed to
   deletion: the rule drops none of their rows, and a check could be gone
   only if the pull request's last commit was more than 90 days old on
   November 26. `analyze` now repeats the CI analyses on repositories
   fetched before December 1, 2026, for the agent and strict-baseline
   groups: the `ci_success` prevalence, the bad-merge rate with and without
   it, the within-repository difference (RQ3), its share among bad merges
   and the rest, and the CI state among bad merges (RQ4). It writes them to
   `ci_november_only` in `summary.json` and a table in `tables.md`. This is a
   sensitivity analysis. The primary CI results stay as planned, on all 200
   repositories under deviation 4. If the two point in different directions,
   the write-up reports both and does not pick one. The subset is not a
   random draw. Fetch date follows the seeded visit order, but visits retried
   in December were more often large repositories (deviation 7). The code
   change also splits `review_block` into a helper per signal with the same
   bootstrap labels, so the planned outputs are unchanged. The data, the
   sample, and every other analysis are unchanged.
9. **A second AI rater in place of the human rater (December 17, after the
   freeze, after rater 1 finished coding, before any outcome by group was
   computed and before any two raters' labels were compared).** Coding all
   200 rows would take a person 17 to 33 hours, and the study owner decided
   not to. **No person codes any audit row.** The audit labels are AI
   judgments only. In place of the human rater:
   - **A second AI rater**, Claude Fable 5.2 at the xhigh reasoning setting,
     codes all 200 rows in a separate OpenCode session with no memory of the
     study's other sessions. Its folder, `data/rater2_ai/`, holds the same
     rows in a new seeded order (`20261125:audit:rater2_ai`), the reading
     file's sections in that order, the same instructions and codes, and a
     copy of rater 1's helper that prints a pull request's facts at merge
     with authors and tool markers stripped. It was told to read only that
     folder, and not this protocol, so it saw neither rater 1's labels,
     notes, or coding rules, nor the key. It writes its own coding rules
     before its first row. It is a different model from rater 1, so that
     their errors are less likely to coincide, but both are Claude models
     from one vendor. Their agreement measures how consistently two AI
     raters apply the codes, not whether a person would agree.
   - **No human check.** A person coding a random 40-row subset of
     `data/rater2/rater2.csv` (that sheet's first 40 rows, since its order
     is a seeded shuffle) was planned the same day and dropped before any
     row was coded. `rater2.csv` stays blank. `score` and `audit_ui.py
     --first` still support that subset, but it is not run. Nothing in the
     audit measures whether a person would agree with the AI labels.
   - **Headline.** The existing rule in [Raters](#raters) applies: rater 2's
     sheet is not complete, so the headline audit estimates use rater 1 and
     are labeled AI-coded. The second AI rater's estimates are shown beside
     them, with the kappa between the two AI raters.
   - **Code.** `score` now reads three sheets (rater 1, the second AI
     rater, and rater 2's) and reports each rater's estimates and Cohen's
     kappa for every pair of raters on the rows both coded. The rater 1 and
     rater 2 pair keeps its planned bootstrap labels.
   - **Public-model follow-up.** Its reference labels were to come from the
     human rater. It is deferred, and where its reference labels come from
     will be decided and logged before it runs.
   The sample, its seed and sizes, the codes, and the instructions are
   unchanged.
10. **Review signals within size band, exploratory (December 17, after the
    freeze, after the planned RQ3 results had been seen).** The planned RQ3
    comparison is within repository only. In it, signals that come with
    larger changes (review threads, requested changes, automated review,
    tests in the diff) went with more bad merges, and signals that come with
    small changes (silent approval, merged within an hour) with fewer, while
    agent pull requests were large twice as often as strict-baseline ones.
    To see how much of that is size, `analyze` also reports each signal's
    difference within repository and size band (S up to 50 changed lines, M
    up to 500, L above), with the same `adjusted_diff`, the same 5-per-cell
    minimum, and its own bootstrap labels, for the agent and strict-baseline
    groups and for the November-only CI check. This was added after the
    within-repository results were seen, so it is exploratory: the write-up
    reports it beside the planned numbers, says when it was added, and does
    not replace them. Size bands are coarse, so some of the size effect can
    remain inside a band. No other analysis changes.
