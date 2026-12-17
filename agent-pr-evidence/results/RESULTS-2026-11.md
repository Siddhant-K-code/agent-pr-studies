# Results: reviewability debt, measured with public proxies

**Collected:** November 9–10, 2026. **Sample window:** pull requests created
October 1–25, 2026, each with at least 14 days of follow-up.
**Design:** [`PROTOCOL-2026-11.md`](../PROTOCOL-2026-11.md), frozen in commit
`512bb69` before any outcome data was fetched, with deviations listed at its
end. **Full tables:** [`tables-2026-11.md`](tables-2026-11.md) and
[`summary-2026-11.json`](summary-2026-11.json).

The reviewability debt survey
([arXiv 2610.11179](https://arxiv.org/abs/2610.11179)) asked 239 practitioners
what makes an AI-authored pull request worth reviewing. This study checks
whether public markers for some of those items appear on real agent pull
requests, and whether they go together with review and merge. The markers are
proxies. They are not reviewability scores, and they do not measure the
quality of what they point to. Every comparison below is an association, not
an effect.

## Summary

- **An attached request is rare, and it goes with more human review.** 13% of
  pull requests from the human-authored strata link an issue, use a closing
  keyword, link a tracker, or quote the task. Those pull requests got formal
  human review 23% of the time, against 7% for the rest: a stratum-adjusted
  difference of +16 points (95% interval +8 to +24). Caveat: in the 23
  repositories that have both kinds, the gap almost disappears, so the
  association mostly separates repositories with an issue-driven process from
  those without one.
- **A test mention is common and goes with nothing measured.** 64% of
  human-authored pull requests name a test in the description or change a test
  file. Human review was 10% with a test mention and 8% without: +2 points
  (−2 to +6). Merge rates did not differ either. Caveat: the proxy marks a
  mention, not a passing or meaningful test, and the description part of it
  was wrong in 8 of 40 audited cases.
- **The October session-link gap shrank.** Claude Code pull requests with a
  session link got human review 8% of the time, against 13% without: −4 points
  (−10 to +1). October found −9 points (−14 to −3). The direction is the same
  and the interval now includes zero. Caveat: linked and unlinked pull requests
  come from different workflows and repositories; only four pull requests sit
  in repositories that have both.
- **Human feedback is rare, so author response is thinly measured.** Only 60
  of 1,050 human-authored pull requests (6%) got a comment or non-approving
  review from another person within 14 days. The author replied in 28 of those
  60 (47%). Responders merged more often (+23 points, +1 to +47), but that
  estimate rests on 43 pull requests.
- **Most pull requests still merge without human review.** Across the
  human-authored strata, 92% merged within 14 days and 84% merged with no
  formal human review, close to the October baseline.

## Sample

| Stratum | How it was found | Author account | Confirmed candidates | Visited | Eligible | Analysis set |
|---|---|---|---:|---:|---:|---:|
| `claude` | "Generated with Claude Code" footer | Human | 19,750 | 1,130 | 1,083 | 300 |
| `claude_web` | Claude Code on the web session link | Human | 19,955 | 1,750 | 1,662 | 300 |
| `entire` | Entire trail link | Human | 2,460 | 2,460 | 325 | 138 (exhausted) |
| `cursor` | Cursor background agent link | Human | 17,173 | 2,678 | 1,966 | 300 |
| `codex` | Codex cloud task link | Human | 386 | 386 | 61 | 13 (exhausted) |
| `copilot` | Copilot coding agent author | Bot | 8,283 | 2,245 | 1,517 | 300 |
| `devin` | Devin author | Bot | 6,492 | 2,563 | 1,519 | 300 |

The analysis set is eligible pull requests in repositories where at least two
accounts can be assigned, capped at five per repository, as in October. One
pull request matched two human-authored strata and is counted once, so the
human-authored pool has 1,050 pull requests from 835 repositories. Entire and
Codex used up their candidates. Codex has 13 pull requests and is shown for
completeness only; no Codex estimate below is informative.

Copilot and Devin pull requests are opened by a bot account. The person who
delegated the task counts as a non-author human when they review, comment, or
merge. Their rows are reported separately and are never pooled with the
others.

## Proxies

| Survey item | Proxy | Observable as |
|---|---|---|
| Project-grounded rationale | Attached request (`request`) | A linked closing issue, a closing keyword, a GitHub issue, Linear, or Jira link, or a quoted task |
| Validation beyond CI | Test mention (`tests`) | A test command or test file named in the description, or a test file in the diff |
| None; evidence of how the work was done | Session link (`body_link`) | The October session-link classifier, applied to the description |
| Contributor responsiveness | Author response (`author_response`) | The author posts after the first human comment or non-approving review |
| Bounded scope | Size band (covariate only) | Lines added plus deleted |

Post-merge ownership has no public proxy and is not measured.

## Findings

### 1. Prevalence (RQ1)

| Stratum | Attached request | Test mention | Session link in description |
|---|---|---|---|
| `claude` | 15% (12–20) | 66% (60–71) | 18% (14–22) |
| `claude_web` | 10% (7–14) | 65% (59–70) | 100% by construction |
| `entire` | 16% (11–23) | 46% (38–55) | 100% by construction |
| `cursor` | 11% (8–15) | 70% (64–75) | 100% by construction |
| `codex` | 23% (8–50) | 54% (29–77) | 100% by construction |
| `copilot` | 41% (36–47) | 40% (34–45) | 0% (0–1) |
| `devin` | 12% (9–17) | 62% (56–67) | 87% (83–91) |

Wilson 95% intervals in parentheses. Most attached requests are a closing
keyword or a linked issue. Copilot leads this column because its agent is
usually started from an issue and writes "Fixes #N" into its own description
(linked issue 36%), so for Copilot the proxy reflects how the task was
assigned more than how the description was written. Test mentions split about evenly between a test
file in the diff (56% of human-authored pull requests) and a test named in the
description (45%). The session-link column measures prevalence only for
`claude`, `copilot`, and `devin`; the other strata were found by searching for
the link.

### 2. How many proxies a pull request carries (RQ2)

| Proxies present (of request, tests, session link) | Human-authored pull requests |
|---|---:|
| 0 | 71 (7%) |
| 1 | 417 (40%) |
| 2 | 493 (47%) |
| 3 | 69 (7%) |

The most common profile is a test mention plus a session link (435 pull
requests). All 71 pull requests in the zero row come from the `claude` stratum, the only
human-authored stratum not found through a link. Per-stratum counts and size
bands are in [`tables-2026-11.md`](tables-2026-11.md).

### 3. Proxies and review outcomes (RQ3), human-authored strata

| Proxy | Outcome | With | Without | Stratum-adjusted difference | Stratum and size | Description not edited after feedback |
|---|---|---:|---:|---|---|---|
| Attached request | Human review | 23% | 7% | +16 pp (+8 to +24) | +17 pp (+9 to +24) | +11 pp (+4 to +19) |
| Attached request | Human touch | 32% | 13% | +18 pp (+9 to +26) | +18 pp (+9 to +27) | +11 pp (+4 to +20) |
| Attached request | Merged in 14 days | 92% | 93% | +0 pp (−5 to +4) | +1 pp (−4 to +5) | +1 pp (−4 to +5) |
| Attached request | Merged without human review | 72% | 86% | −14 pp (−23 to −6) | −14 pp (−23 to −5) | −8 pp (−17 to +0) |
| Test mention | Human review | 10% | 8% | +2 pp (−2 to +6) | +3 pp (−1 to +7) | +1 pp (−2 to +5) |
| Test mention | Merged in 14 days | 92% | 93% | −1 pp (−4 to +2) | −2 pp (−5 to +1) | −1 pp (−4 to +3) |
| Test mention | Merged without human review | 83% | 86% | −2 pp (−7 to +2) | −4 pp (−9 to +1) | −2 pp (−6 to +3) |
| Session link | Human review | 9% | 13% | −3 pp (−11 to +6) | −4 pp (−12 to +6) | not applicable |
| Session link | Merged in 14 days | 91% | 92% | −1 pp (−10 to +7) | −1 pp (−12 to +7) | not applicable |

"With" and "Without" are raw pooled rates. Differences are with minus without,
averaged within strata and weighted by stratum size, with repository-clustered
bootstrap intervals. For the session link, only `claude` has both groups, so
that row is a single-stratum comparison of 53 linked and 247 unlinked pull
requests. The full table, including human touch for every proxy and the
per-stratum raw differences, is in [`tables-2026-11.md`](tables-2026-11.md).

What this shows:

- The attached-request association holds after adjusting for size. It shrinks
  by a third when pull requests whose description was edited after the first
  human feedback are removed, so some descriptions gained their issue link
  during review.
- The attached-request association appears in every human-authored stratum
  with enough data, from +9 pp (`claude`, interval includes zero) to +26 pp
  (`entire`). It is larger in the bot-authored strata: +16 pp for Copilot and
  +57 pp for Devin.
- **Post hoc check, not in the protocol.** 23 repositories contain both kinds
  of human-authored pull request (35 with a request, 42 without). Human review
  was 29% vs 21% in that subset, and the mean within-repository difference was
  0 pp. The subset is too small to give an interval that means anything, but
  it is consistent with the pooled gap being mostly a difference between
  repositories.
- Test mentions show no association with human review or merge in the pooled
  estimate. Of the 28 per-stratum test cells, one interval excludes zero
  (`entire`, merged without human review, −12 pp, −25 to −1) and one touches
  it (`copilot`, human touch, +4 pp, +0 to +8). At that many comparisons, read
  both as noise until repeated.

### 4. Author response (RQ4)

| Stratum | Human feedback in 14 days | Author response (of those) | Response or new commit | Response to automated feedback |
|---|---|---|---|---|
| `claude` | 8% (23) | 52% (33–71) | 65% (45–81) | 30% (22–40) |
| `claude_web` | 7% (20) | 45% (26–66) | 55% (34–74) | 29% (22–37) |
| `entire` | 3% (4) | 4 of 4 | 4 of 4 | 38% (28–47) |
| `cursor` | 4% (12) | 25% (9–53) | 67% (39–86) | 16% (11–22) |
| `codex` | 1 of 13 | 0 of 1 | 0 of 1 | 22% (6–55) |
| `copilot` | 29% (86) | 56% (45–66) | 80% (71–87) | 20% (14–27) |
| `devin` | 13% (40) | 62% (47–76) | 72% (57–84) | 38% (30–46) |

Counts of pull requests with human feedback are in parentheses. Across the
human-authored strata, 60 pull requests had human feedback and 28 of them got
an author reply (47%, 35 to 59). Counting a new commit as a response raises
that to 63%. Automated feedback is far more common (47% of human-authored pull
requests) and gets a reply less often (26%).

Among pull requests with human feedback, responders merged within 14 days more
often than non-responders: +23 pp (+1 to +47), stratum-adjusted over 21
responders and 22 non-responders in strata with enough of both. Adding size
cells leaves 14 pull requests and an interval from −9 to +100. In Copilot (+11
pp, −4 to +27) and Devin (−3 pp, −22 to +19), where the agent is the author
and replies automatically, there is no clear difference.

Author response can only follow review. It cannot explain whether review
started, and a merge can prompt a thank-you reply as easily as a reply can
prompt a merge.

### 5. October replication: Claude Code linked vs unlinked (RQ5)

| Scope | Linked | Unlinked | Human review, linked vs unlinked | Difference | October |
|---|---:|---:|---|---|---|
| Analysis set, all repositories | 406 | 247 | 8% vs 13% | −4 pp (−10 to +1) | −9 pp (−14 to −3) |
| Repositories with both kinds | 2 | 2 | 0% vs 0% | not informative | +18 pp (0 to +50), 20 pull requests |

Linked pull requests also had less human touch (12% vs 22%, −10 pp, −17 to −4)
and merged at about the same rate (+2 pp, −2 to +7). The October reading
holds: the link marks a workflow (cloud and background agents), not reviewer
attention. This window has even fewer repositories that use both workflows, so
it cannot separate the two.

## How to read these numbers

- A positive difference means pull requests with the proxy got the outcome more
  often. It does not mean the proxy caused it. Repositories that link issues,
  write tests, or use a given agent differ in team size, process, and norms,
  and the sample cannot hold those fixed.
- "Human review" is a formal review by a non-author human account. It misses
  review done in chat, in person, or by reading without submitting a review.
- The samples come from public markers. They describe pull requests that carry
  those markers in public repositories with at least two assignable accounts,
  not agent pull requests in general.

## Validation limits

A seeded hand audit of 160 classifier decisions was labeled before any outcome
aggregate was computed. The labeler saw the description, file list, or comment
text, and no outcome.

| Proxy component | Positives checked | False positives | Negatives checked | False negatives |
|---|---:|---:|---:|---:|
| Attached request | 20 | 0 | 20 | 2 |
| Test named in description | 20 | 4 | 20 | 4 |
| Test file in diff | 20 | 0 | 20 | 0 |
| Author response | 20 | 2 | 20 | 0 |

- **Attached request** missed a Fibery task link (the tracker list covers
  GitHub, Linear, and Jira only) and a bare parent reference written in another
  language.
  Bare `#N` references are excluded by design because most point to other pull
  requests. The proxy therefore undercounts requests somewhat.
- **Test named in description** is the weakest component. False positives
  named test paths without reporting a test: a `.gitattributes` rule, Lean
  guard files, a packing glob, and a table row showing zero tests. False
  negatives described tests in prose without a command or file name, such as
  a count of unit tests that passed locally. Errors run both ways at
  about 20%, which biases RQ3 differences for tests toward zero.
- **Test file in diff** matched its path rule in all 40 cases. It cannot see
  tests that live inside source files, such as Rust `#[cfg(test)]` modules, and
  it reads only the first 100 changed files (3% of pull requests had more).
- **Author response** was checked against comment text fetched for the audit
  only. In 2 of 20 positives the author answered a bot, not a person: a CI bot
  posting from a User account, and a "@greptileai" command. In 4 of 20
  negatives the qualifying "human feedback" was a bot posting from a User
  account (CLA checks, an approval notifier, an auto-review), and 3 more were
  one-word acknowledgements that need no reply. The response rate is
  therefore a lower bound on how often authors answer real review requests.
- **Session link** reuses the October classifier and was not re-audited.
- **Account type.** The October `actor()` rule treats any non-author `User`
  account as human. Some bots run from `User` accounts, so human review and
  human feedback are slightly overcounted.
- **Agent tokens.** When an agent posts through its operator's account, public
  data cannot tell the agent from the person. This affects author response in
  every human-authored stratum.
- **Edited descriptions.** Descriptions are read as of collection, up to 40
  days after creation. The "not edited after feedback" column limits this for
  the description-based proxies.
- **Small strata.** Codex (13) and Entire (138) did not reach the target. The
  human-feedback denominator for RQ4 is 60 pull requests in total.
- **Search sampling.** Busy days were sampled by seeded random hours and
  search pages, as in October. GitHub search totals and ordering are not
  guaranteed to be stable, so a rerun may draw a slightly different sample from
  the same seed.

## What this means for a controlled reviewer experiment

A controlled reviewer experiment should not rely on organic
review. In this window, only 6% of human-authored agent pull requests got a
comment from another person, and 84% merged without formal review. Any
reviewer signal has to come from recruited reviewers.

The public data also gives the experiment its baseline conditions. Most agent
pull requests already carry a test mention, and most found through a link
carry a session link, yet neither goes with more human review. An attached
request does, but probably because of the repositories that use one. A
controlled comparison of the same pull request with and without a request,
test evidence, and session evidence is the only way to tell whether these
items change what a reviewer does.
