# Results: what happens after an agent pull request merges

> The methods were written on December 17, 2026, before any outcome by group
> was computed. The findings and case vignettes
> were added the same day, from `score`, `analyze`, and `cases`.

**Collected:** November 26 to 27 and December 16 to 17, 2026.
**Merge window:** pull requests merged September 1 to October 26, 2026, each
followed for 28 days, through November 24.
**Design:** [`PROTOCOL.md`](../PROTOCOL.md), frozen in commit `10df590` on
November 26, before the full collection, with ten deviations listed at its
end. **Full tables:** [`tables.md`](tables.md),
[`summary.json`](summary.json), and [`audit.json`](audit.json).

The October and November studies asked whether agent pull requests carry
evidence for reviewers and whether they get reviewed. This study asks what
happened after merge. How often was a merged agent pull request reverted, or
fixed forward on its own lines, within 28 days? What did that follow-up cost?
Did the proof at merge (human review, an approval, tests, CI) predict it?
Agent pull requests are compared with human-authored pull requests merged
into the same repositories in the same weeks. Every comparison is an
association, not an effect.

## Summary

- **Agent pull requests were fixed forward more often, mostly because they
  are bigger.** Within 28 days, 13.7% of agent pull requests were bad merges
  (reverted, or fixed on their own lines), against 7.0% of strict-baseline
  pull requests. In the same repositories the gap was +3.5 points (95%
  interval +2.3 to +4.8, 167 repositories). In the same repository and size
  band it was +1.1 points (−0.2 to +2.4). Agent pull requests were large
  (over 500 changed lines) twice as often: 29% against 15%. Caveat: an
  AI-coded audit confirmed only 42% to 50% of flags as real defects, so the
  defect rates are closer to 6% and 3.5%.
- **Reverts were rare and equally rare.** 0.2% of pull requests in both
  groups were reverted. The rework shows up as fixes, not reverts.
- **Each agent bad merge cost about the same, and was fixed sooner, usually
  by an agent.** The fixes revised a median of 8 of the agent pull request's
  lines (7 for the strict baseline), and the first fix came after a median of
  34 hours (53 for the strict baseline). For 79% of agent bad merges the fix
  was itself an agent pull request, and for 64% it came from the same
  author. Across all merged
  pull requests, agent ones drew 19.5 fixing changes per 100, against 9.0;
  that figure is not adjusted for repository or size.
- **Human review did not predict which agent pull requests went bad;
  passing CI did, a little.** In the same repository, agent pull requests
  with a human review had the same bad-merge rate as those without: −0.9
  points (−3.8 to +2.1), and −1.1 at equal size. Passing CI went with fewer
  bad merges in both groups, −2.3 points for agents and −3.2 for the strict
  baseline, about −2 at equal size, and held on the repositories fetched in
  November. Review threads and tests in the diff went with more later
  fixes; holding size equal halves those differences without removing them.
  The size-equal figures are exploratory (deviation 10).
- **One tool dominates the agent group.** 87% of agent pull requests carry
  a Claude Code marker, so the agent figures are mostly Claude Code figures.
  Claude Code (+3.7 points) and Cursor (+3.0) were above the strict
  baseline in the same repositories; Copilot coding agent and Devin
  intervals include zero, in 16 and 10 repositories.
- **An issue link said little about the outcome.** Within repositories,
  issue-linked pull requests had about the same bad-merge rate as unlinked
  ones (agent +1.6 points, −0.8 to +4.1; strict baseline −0.9, −2.3 to
  +0.3), as the protocol expected before the data.

## Sample

### Repositories

| Step | Repositories |
|---|---:|
| In the cached agent pull request pools from September and October 2026 | 73,472 |
| Nominated (2 or more confirmed agent items) | 21,812 |
| Eligible (1,000+ stars, pushed since November 1, at most 4 GB, not a fork, mirror, archive, or vendor organization) | 435 |
| Visited, in a seeded random order | 291 |
| **Included** | **200** |

The 91 visited repositories that were not included, by the first rule each
failed (the frame rule checks merged pull requests, then human authors, then
agent and baseline pull requests):

| Reason | Repositories |
|---|---:|
| Frame rule: fewer than 5 human authors in the window | 33 |
| Frame rule: fewer than 30 merged pull requests | 29 |
| Frame rule: fewer than 5 agent pull requests | 7 |
| Frame rule: fewer than 5 baseline pull requests | 3 |
| Under 80% of the window's pull requests mapped to the default branch | 11 |
| Failed in all four passes (deviation 7) | 8 |

The included repositories span three star bands: 89 have 1,000 to 5,000
stars, 55 have 5,000 to 20,000, and 56 have more than 20,000. Organizations
own 161 of them and individuals own 39. The list, with each repository's
frame decision and window counts and no outcome, is in
[`repos.csv`](repos.csv).

The frame is popular, active projects where agents already open pull
requests. It is not a sample of all repositories. It under-represents the
largest projects: repositories with more than 400 pages of pull requests are
excluded, and five of the seven repositories whose clones could not be
deepened are large, busy projects (deviation 7).

### Pull requests

The 200 repositories landed 160,744 pull requests in the merge window. Of
those, 3,044 added no tracked lines (only excluded paths or blank lines) and
are left out. The rest:

| Group | Pull requests | Share large (over 500 lines) | Share small (up to 50) | CI result not read (deviation 4) |
|---|---:|---:|---:|---:|
| Agent | 66,767 | 29% | 22% | 4,390 |
| Strict baseline | 17,822 | 15% | 43% | 1,842 |
| Baseline (includes the strict baseline) | 80,901 | | | 6,835 |
| Bots, left out of comparisons | 9,993 | | | |
| Deleted accounts, left out | 39 | | | |

Agent pull requests by tool marker: Claude Code 58,138; Cursor 5,319;
Devin 2,236; Copilot coding agent 686; Entire 380; Codex 8. Agent pull
requests are 45% of the agent and human pull requests in these
repositories, because the frame picks repositories where agents are active.
The strict baseline is small because many people who opened unmarked pull
requests also opened marked ones in the same repository, which removes them
from it.

## Groups

| Group | Rule |
|---|---|
| Agent | A tool marker from the October classifier (Claude Code, Codex, Cursor, Copilot coding agent, Devin, and others) or the Entire flag. |
| Strict baseline | **The primary comparison group.** Opened by a person with no tool marker, no broad AI marker in the description or commits, and no marked pull request of their own in the repository. |
| Baseline | Opened by a person with no tool marker. |

Bots that are not agents, such as dependency updates and release
automation, are left out of the comparisons. Agent use that leaves no marker
counts as human, which pulls any difference toward zero.

## How a bad merge is detected

The scripts shallow-clone each repository's default branch, map each merge,
squash, or rebase commit back to its pull request, and replay the history
forward from the merge window to November 24. They record every non-blank
line a window pull request added, and every later change that modified or
deleted it. Lock files, vendored and generated files, and very large
additions are not tracked.

Each later change is a *revising unit*: a pull request, or a commit pushed
without one. Its title, branch, and labels give it a class: revert, fix,
trivial fix, mechanical, or other. A pull request is a **bad merge** when,
within 28 days:

- a revert targets it, or
- a fix unit references it, or
- a fix unit changes at least 2 of its lines, those lines are at least half
  of what the fix revised in tracked pull requests, and the fix lands within
  14 days.

These thresholds were set on a pilot of 5 repositories. A blinded check of
40 pilot pull requests flagged by this rule confirmed 23 as real defects
(57%, 95% interval 42% to 71%). That check was coded by an AI agent, not a
person. The looser and stricter variants of the rule are reported as
sensitivity analyses. A fix that touches a line does not prove the line was
the defect, so the post-collection audit below measures the rule's precision
for each group.

## Audit

The audit sample was drawn on December 17 with a fixed seed: for each of the
agent and strict-baseline groups, 60 bad merges (for precision), 20 pull
requests flagged only by the loose rule (for recall within those flags), and
20 controls that were reworked but not flagged. That is 200 rows in all.

Two raters code every row on separate sheets, in different orders, without
the group, the tool, the author, or the sample. The linked GitHub pages still
show the author and sometimes a tool marker; each rater is told not to use
them. For each row a rater records whether a revising unit fixed a defect,
whether the pull request introduced it, and, for confirmed defects, its
type, how it was missed, and its severity.

- **Rater 1** is an AI agent: Claude Opus 5.5 at the xhigh reasoning
  setting, run in OpenCode (deviation 6). It coded first, finishing on
  December 17, and had seen no outcome by group.
- **A second AI rater**, Claude Fable 5.2 at the xhigh reasoning setting,
  coded the whole sample in a separate session that saw none of rater 1's
  labels, notes, or coding rules (deviation 9).
- **No person** coded any audit row (deviation 9).

The audit figures are AI-coded: rater 1's labels, with the second AI
rater's alongside. Disagreements are not reconciled. A row is *confirmed*
when the rater coded both `is_defect` and `introduced_by_pr` as yes.

| Sample (60 or 20 rows per group) | Rater 1, agent | Rater 1, strict baseline | Rater 2 (AI), agent | Rater 2 (AI), strict baseline |
|---|---|---|---|---|
| `bad_merge` (precision) | 42% (25/60; 30 to 54) | 50% (30/60; 38 to 62) | 43% (26/60; 32 to 56) | 47% (28/60; 35 to 59) |
| Loose flags only | 10% (2/20) | 5% (1/20) | 10% (2/20) | 15% (3/20) |
| Reworked, not flagged | 5% (1/20) | 5% (1/20) | 5% (1/20) | 5% (1/20) |

Wilson 95% intervals in parentheses after the counts.

- **The detector is right a bit under half the time.** Between 42% and 50%
  of flagged bad merges were confirmed defects that the pull request
  introduced, by either rater. That is below the pilot's 57%, which was also
  AI-coded. Bad-merge rates below are therefore about twice the rate of
  confirmed defects, and the precision-weighted rates are the closer
  estimate of the defect rate.
- **Precision is similar for the two groups.** Agent precision was 8
  points lower under rater 1 and 3 points lower under rater 2, and every
  interval overlaps the others widely. The precision-weighted rates show how
  much that gap changes the comparison.
- **Few defects sit outside the flags.** Among pull requests the loose rule
  flagged but `bad_merge` did not, 5% to 15% were confirmed defects; among
  reworked pull requests that no rule flagged, 5%. This is recall within
  the loose flags only. Defect fixes with neutral titles are not seen at
  all.
- **The two raters agree well on the main label and less on the details.**
  On all 200 rows, Cohen's kappa for the confirmed label was 0.85 (95%
  interval 0.76 to 0.92), with 93.5% raw agreement. Kappa was 0.72 for
  `is_defect` and 0.70 for `introduced_by_pr`. On the 54 rows both raters
  confirmed, kappa was 0.76 for the defect type, 0.49 for severity, and
  0.40 for how the defect was missed. Read the miss codes as rough.

## Findings

Intervals are 95%, from resampling repositories (2,000 draws). "Same
repository" is the size-weighted mean of within-repository differences, over
repositories with at least 5 pull requests in each group.

### 1. How often agent pull requests go bad (RQ1)

| Outcome (28 days unless named) | Agent | Strict baseline | Agent minus strict, same repository | Same repository and size band |
|---|---|---|---|---|
| **`bad_merge`** (primary) | 13.7% (12.1 to 15.2) | 7.0% (5.1 to 9.4) | **+3.5** (+2.3 to +4.8) | **+1.1** (−0.2 to +2.4) |
| `reverted` | 0.2% | 0.2% | +0.0 (−0.0 to +0.1) | +0.0 (−0.1 to +0.1) |
| `bad_merge_72h` (fix within 72 hours) | 10.1% | 5.2% | +2.1 (+1.1 to +3.3) | +0.5 (−0.6 to +1.5) |
| `bad_merge_uncapped` (no 14-day cap) | 16.4% | 8.5% | +4.0 (+2.6 to +5.5) | +1.1 (−0.4 to +2.5) |
| `bad_merge_code` (code lines fixed) | 11.9% | 5.9% | +3.1 (+2.0 to +4.4) | +1.0 (−0.1 to +2.3) |
| `referenced_fix` (a fix names the pull request) | 17.2% | 10.3% | +2.7 (+1.1 to +4.5) | +1.7 (+0.3 to +3.1) |
| `bad_merge_any` | 23.2% | 13.5% | +4.3 (+2.5 to +6.2) | +2.0 (+0.4 to +3.5) |
| `bad_merge_loose` (pre-calibration rule) | 34.4% | 17.5% | +8.2 (+5.7 to +10.8) | +4.1 (+1.4 to +6.5) |
| `reworked` (any later change to its lines) | 62.6% | 41.8% | +12.4 (+9.5 to +16.0) | +7.1 (+4.3 to +10.0) |

Differences are in percentage points. The same-repository comparison covers
167 repositories, and the size-band one 140.

- **The raw gap is mostly repository mix and size.** The raw rates differ
  by 6.7 points, the same-repository rates by 3.5, and the same-repository,
  same-size rates by 1.1, with an interval that includes zero. Agent pull
  requests were large twice as often (29% against 15%), and large pull
  requests are fixed more often in both groups.
- **Two variants stay above zero after size.** Fixes that name the pull
  request (`referenced_fix`, +1.7) and the broadest rule (`bad_merge_any`,
  +2.0) stay positive in the same repository and size band. So does general
  rework of the lines (+7.1).
- **The direction holds across repositories and star bands.** In 109 of 167
  repositories the agent rate was higher, in 47 lower, and in 11 equal. The
  same-repository gap was +3.0 points (+0.8 to +5.7) for 1,000 to 5,000
  stars, +2.6 (+0.5 to +4.7) for 5,000 to 20,000, and +4.4 (+2.5 to +6.7)
  above 20,000. Against the full baseline, which includes people who also
  use agents, the gap was +1.5 (+0.6 to +2.5) in 196 repositories.
- **Weighted by the audit, the defect rates are about 6% and 3.5%.** Rater
  1's precision gives 5.7% (3.6 to 8.2) for agents and 3.5% (1.9 to 5.9)
  for the strict baseline; the second AI rater's gives 5.9% and 3.3%. The
  bounds multiply two intervals, so they are wide.

By tool (same repository, against the strict baseline):

| Tool marker | Pull requests | Bad-merge rate | Agent minus strict, same repository |
|---|---:|---|---|
| Claude Code | 58,138 | 14.1% | +3.7 (+2.3 to +5.3), 151 repositories |
| Cursor | 5,319 | 11.3% | +3.0 (+0.7 to +5.5), 52 repositories |
| Devin | 2,236 | 13.9% | −2.2 (−9.2 to +1.0), 10 repositories |
| Copilot coding agent | 686 | 3.4% | −1.4 (−3.4 to +1.4), 16 repositories |
| Entire | 380 | 7.9% | 3 repositories; not informative |
| Codex | 8 | | too few |

### 2. What the follow-up cost (RQ2)

Among bad merges (9,158 agent, 1,257 strict baseline):

| Measure | Agent, median / 75th / 90th | Strict baseline |
|---|---|---|
| The pull request's lines revised by the fixes | 8 / 24 / 66 | 7 / 18 / 57 |
| Share of its tracked lines revised | 0.02 / 0.06 / 0.18 | 0.03 / 0.08 / 0.25 |
| Fixing changes | 1 / 1 / 2 | 1 / 1 / 2 |
| Churn of the fixing changes (lines added plus deleted) | 275 / 700 / 1,599 | 206 / 525 / 1,202 |
| People involved | 1 / 2 / 3 | 2 / 2 / 3 |
| Hours to the first fix | 34 / 138 / 257 | 53 / 172 / 288 |

| Share of bad merges | Agent | Strict baseline |
|---|---:|---:|
| First fix within 72 hours | 62% | 57% |
| Fix was itself an agent pull request | 79% | 26% |
| Fix came from the same author | 64% | 35% |
| Fix touched test files | 80% | 81% |
| Fix closed an issue | 26% | 32% |
| A tag landed between merge and fix | 45% | 34% |
| A GitHub release was published between merge and fix | 32% | 42% |

- **Per bad merge, the cost is about the same.** The fixes revised about as
  many of the pull request's lines and took one change. Agent fixes were
  somewhat larger in churn, came sooner, and involved fewer people, because
  the same author, usually through an agent, fixed most of them.
- **The two release measures point in opposite directions** (tags against
  GitHub releases), so neither supports a claim that agent defects reached
  releases more often.
- **The extra cost is in frequency.** Per 100 merged pull requests, agent
  ones drew 19.5 fixing changes (17.0 to 22.0) against 9.0 (6.4 to 12.2),
  and 22.5 people-involvements against 14.7. Per 1,000 tracked lines, the
  fixes revised 7.8 lines (6.6 to 8.9) against 5.5 (3.8 to 8.2), where the
  intervals overlap. These team-level rates are not adjusted for repository
  or size.

### 3. How it was missed (RQ3)

Bad-merge rate with the signal minus without it. "Same repository" is the
planned comparison. "Same size band" also holds the size band equal (S up to
50 changed lines, M up to 500, L above). It is exploratory: it was added
after the planned results were seen ([deviation 10](../PROTOCOL.md#deviations)).

| Signal at merge | Agent: share with it | Agent: same repository | Agent: same size band | Strict: share | Strict: same repository | Strict: same size band |
|---|---:|---|---|---:|---|---|
| Human review | 34% | −0.9 (−3.8 to +2.1) | −1.1 (−4.0 to +1.5) | 59% | −2.5 (−7.7 to +1.7) | −3.0 (−8.1 to +0.2) |
| Human approval | 31% | −3.9 (−7.1 to −0.7) | −2.8 (−5.7 to +0.1) | 56% | −3.0 (−6.9 to +0.1) | −2.9 (−6.2 to −0.1) |
| Approval with no comments | 10% | −7.5 (−9.2 to −5.9) | −4.7 (−6.2 to −3.0) | 18% | −3.4 (−4.9 to −2.0) | −0.4 (−1.6 to +0.9) |
| Changes requested | 2% | +5.7 (+1.6 to +10.2) | +2.1 (−1.2 to +6.0) | 6% | +5.5 (+1.4 to +10.1) | −0.3 (−2.6 to +3.0) |
| Review threads | 38% | +8.4 (+6.3 to +10.5) | +3.9 (+2.0 to +5.5) | 35% | +4.8 (+3.0 to +7.0) | +1.8 (+0.7 to +3.6) |
| Automated review | 49% | +5.9 (+3.6 to +8.3) | +2.9 (+0.7 to +5.1) | 44% | +2.7 (+0.9 to +5.1) | +1.0 (−0.8 to +3.1) |
| Tests in the diff | 68% | +10.5 (+9.2 to +11.9) | +4.8 (+3.5 to +6.1) | 54% | +7.0 (+5.3 to +9.3) | +2.9 (+1.4 to +4.9) |
| **CI passing** | 76% | **−2.3 (−3.4 to −1.2)** | **−1.8 (−2.8 to −0.7)** | 84% | **−3.2 (−5.6 to −1.1)** | **−2.4 (−4.4 to −0.7)** |
| CI passing, November-fetched repositories (deviation 8) | 75% | −2.2 (−3.5 to −1.0) | −1.5 (−2.8 to −0.3) | 82% | −3.0 (−5.6 to −0.8) | −1.8 (−3.6 to −0.1) |
| Self-merged | 63% | +1.6 (−0.1 to +3.3) | +1.1 (−0.4 to +2.6) | 28% | −1.1 (−3.1 to +1.1) | −0.3 (−1.6 to +0.9) |
| Merged within an hour of opening | 32% | −4.4 (−6.0 to −2.7) | −1.3 (−2.6 to +0.0) | 26% | −1.9 (−3.6 to −0.7) | −0.1 (−1.2 to +0.9) |

The size-band comparison covers fewer repositories, because each cell needs
5 pull requests with and without the signal: for human review, 91 instead of
104 for agents, and 34 instead of 49 for the strict baseline.

- **Human review made no measurable difference for agent pull requests,
  at any size.** Only a third of them got a human review, against 59% of
  strict-baseline pull requests. Within a repository, those reviewed went bad
  about as often as those not reviewed, and holding size equal does not
  change that (−1.1, −4.0 to +1.5). The loose reviewer rule, which counts
  every User account as human, gives the same answer.
- **For human pull requests, review may help a little.** At equal size,
  strict-baseline pull requests with a human review or approval went bad
  about 3 points less often, with intervals at or just past zero, in only 31
  to 34 repositories. Treat this as a lead to test, not a finding.
- **Passing CI went with fewer bad merges in both groups, at any size.** The
  difference is 2 to 3 points in the same repository and about 2 at equal
  size, and the November-only check agrees, so neither deleted checks nor
  size explains it.
- **Size explains about half of the signals that come with bigger
  changes.** Review threads, automated review, and tests in the diff went
  with more later fixes, and holding size equal cuts each difference roughly
  in half without removing it. Requested changes and merges within an hour
  no longer differ at equal size. The bands are coarse, so some size effect
  remains inside them, and a test file in the diff also means more tracked
  lines that later fixes can touch. None of this says review or tests cause
  fixes.
- **Silent approval of agent pull requests still went with fewer bad
  merges** at equal size (−4.7, −6.2 to −3.0), but not for the strict
  baseline. It may mark changes small or routine enough to approve without
  comment, within a size band.
- **Audited miss codes.** Among confirmed agent defects, "no human review"
  was the most common reason under both raters (11 of 25, and 8 of 26),
  followed by "visible only in a specific environment" (6, and 9). That
  mostly reflects how few agent pull requests had a human review. For the
  strict baseline the raters split between "tests present but insufficient"
  and "review engaged but missed it" (10 of 30 under rater 1, 10 of 28 under
  rater 2). Their agreement on this code was low (kappa 0.40).

### 4. Which pull requests go bad (RQ4)

| Among bad merges | Agent | Strict baseline |
|---|---:|---:|
| Large (over 500 changed lines) | 58% | 42% |
| Small (up to 50) | 5% | 9% |
| Squash-merged | 79% | 80% |
| CI failing at collection, of those with a CI result read | 19% | 15% |
| CI passing, of those with a CI result read | 69% | 78% |
| First revising change a revert | 1% | 3% |
| Fixed paths that are code / tests / docs | 68% / 24% / 8% | 65% / 26% / 8% |

Across all agent pull requests with a CI result, 76% were passing, against
69% of agent bad merges.

Audited defect types (confirmed rows in the `bad_merge` sample): logic
errors and missed edge cases were the most common in both groups, under both
raters. Performance defects appeared only in agent rows (3 under each
rater), and security and documentation defects only in strict-baseline rows
(2 each). These counts are small. On severity the raters agreed poorly
(kappa 0.49): rater 1 coded 5 of 25 confirmed agent defects as user-facing,
and the second AI rater 10 of 26.

### 5. Cases (RQ5)

`cases` listed 4,643 documented agent bad merges in organization-owned
repositories with 1,000+ stars: reverted, or fixed by a change that names
the pull request or closes an issue. The vignettes below come from the 13 of
them that are in the audit sample and that both AI raters confirmed as
defects the pull request introduced. They were picked to show different
kinds of failure, not sampled, so they illustrate the aggregates and
estimate nothing. Costs are the detector's counts. CI states were read at
collection, on the pull request's last commit. Following deviation 5, none
names a repository or a person.

1. **A live-updates outage, fixed the same day.** In a 5,000 to
   20,000-star TypeScript collaboration app, a Claude Code pull request
   (about 1,250 changed lines in 17 files) changed how the app signs in to
   its team service. It merged an hour after opening, with passing CI and no
   human review. A background sync it added reset each team's live
   connection on every run, so other people's messages stopped appearing
   while the rest of the app worked. It was reported the next day. The
   same author fixed it 10 hours after merge with a two-line change that
   names the pull request.
2. **A large feature port with ten follow-up fixes.** In a 5,000 to
   20,000-star TypeScript web platform, a Claude Code pull request ported a
   whole feature: about 27,000 added lines in 147 files. It had been open 17
   days, merged with no human review, and its CI read as failing. The
   feature listed entries on only one of the platform's sites, and a judging
   page brought back pairs the user had just skipped. The first fix came 36
   hours after merge, after a release had been tagged. Ten fixing changes by
   two people revised 439 of its lines.
3. **A reviewed change that broke some requests for a week.** In a
   20,000+-star Python developer library, a Devin pull request (about 180
   changed lines) added a content check to the request router. A person
   reviewed and approved it, and an automated reviewer commented; its CI
   read as failing. The check ran on every routing strategy and turned some
   unrelated request types into server errors before they left the library.
   A scheduled integration run found it. The one-line fix landed about 7
   days after merge, after a release had been tagged.
4. **A release pipeline that needed 25 fixes.** In a 20,000+-star Rust
   developer tool, a Claude Code pull request added a desktop app and its
   release jobs, among other changes: about 230,000 added lines in 846
   files, self-merged with passing CI and no human review. The release jobs
   could not build or sign the app on Windows and macOS, and the project's
   background service stopped compiling without an optional feature. The first fix
   came 4 hours after merge, and a release was tagged before it. The
   detector counted 25 fixing changes by three people, revising 538 of its
   lines.
5. **A test that turned every pull request red.** In a 1,000 to 5,000-star
   C# server framework, a Claude Code pull request (about 300 added lines)
   shipped a fix with a new negative-control test. It merged within minutes
   of opening, with no human review and its CI failing. The test passed on
   the author's machine but failed in CI, so other contributors' pull
   requests failed the test job for 8.5 hours, until the same author fixed
   the test with a change that names the pull request.

Across the five, the common thread is the one in the aggregates: little or
no human review, often a red or unread CI, and a fix that came fast and
usually from the same author. The exception (case 3) was reviewed and still
shipped its defect for a week.

### 6. Issue-linked pull requests (secondary)

| Group | Linked share | Bad merge, linked minus unlinked, same repository | Human review, linked minus unlinked |
|---|---:|---|---|
| Agent | 18% | +1.6 (−0.8 to +4.1), 127 repositories | +4.3 (+2.3 to +6.8) |
| Strict baseline | 21% | −0.9 (−2.3 to +0.3), 84 repositories | +1.8 (+0.5 to +3.9) |

As stated before the data, a difference near zero says an issue link
describes how a team works, not what the change contains. Both bad-merge
differences are near zero. Linked pull requests got slightly more human
review in the same repository.

## How to read these numbers

| Number | Can claim | Cannot claim |
|---|---|---|
| Bad-merge rate | How often merged pull requests were reverted or had their lines fixed within 28 days, in these repositories | That every flagged pull request had a defect (see the audit's precision) |
| Agent minus strict baseline | Whether agent pull requests were fixed or reverted more often than human ones in the same repositories | That agents cause the difference. Task mix, authors, and review practice differ. |
| Cost measures | The visible follow-up work on public branches | Incident cost, user impact, or hours spent |
| Review signals and bad merges | Whether bad merges had less review at merge, within repositories | That more review would have caught them. Reviewers choose what to review. |
| Cases | That a specific pull request was publicly reverted or fixed, at a visible cost | Blame on a person, or that a project's process is worse than others' |

## Validation limits

- **Fix vocabulary.** A fix title does not prove a defect, and many defect
  fixes have neutral titles. Recall is measured only within the loose flags;
  fixes with neutral titles are not seen at all.
- **Late defects.** The 14-day cap on the line-overlap rule drops late fixes
  unless they reference the pull request, and 28 days misses slow-burning
  defects.
- **Ownership.** As in `git blame`, the latest change to a line owns it. A
  refactor between the merge and the fix moves the fix onto the refactor.
  Moves across files count as deletes. Cherry-picks to release branches and
  fixes in other repositories are not seen.
- **Review signals.** Reviews are counted before merge. Agent reviews posted
  through a person's account without a marker count as human, so human
  review is an upper bound.
- **CI results.** CI state was read at collection, not at merge. GitHub
  deletes checks after at most 90 days in public repositories, so pull
  requests merged more than 90 days before their repository was fetched have
  no CI result (deviation 4). A pull request whose last commit was older
  than 90 days can still read as having no CI. The November-only check
  measures how much that matters (deviation 8).
- **Raters.** The headline audit labels are AI judgments. Rater 1 is an AI
  agent, and the pilot thresholds were set by the same model, in a different
  harness, using its own labels. The second AI rater is a different model
  from the same vendor, so the two may share blind spots. No person checked
  any audit label. Blinding covers the sheets, not the GitHub pages.
- **Frame.** Popular, active repositories where agents already open pull
  requests, with the largest projects under-represented (see Sample).
- **Size.** The primary comparison is shown with and without size bands.
  The planned review-signal comparisons (RQ3) are within repository only;
  the size-band version was added after they were seen (deviation 10), so it
  is exploratory. Three coarse bands leave some size effect inside each.
- **One tool.** 87% of agent pull requests carry a Claude Code marker. The
  agent figures say little about other tools; Copilot coding agent and Devin
  appear in 16 and 10 repositories.
- **Agent fixing agent.** Most fixes of agent bad merges were themselves
  agent pull requests by the same author. Some may be planned iteration
  across several pull requests rather than repair. The audit counts a unit
  as a defect fix only when it repairs something the pull request got wrong
  or left out.

## Disclosure

The author builds agent-trace, an open source tool that records what coding
agents do, and a product in the same area. A section that drew product
conclusions from these results is left out of this public copy.
