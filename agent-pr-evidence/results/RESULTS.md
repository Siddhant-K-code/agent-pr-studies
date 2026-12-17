# Results: session evidence and review on public AI-assisted pull requests

**Collected:** October 4, 2026. **Sample window:** pull requests created
September 1–19, 2026, each with at least 14 days of follow-up.
**Design:** [`PROTOCOL.md`](../PROTOCOL.md), including deviations 1–8.
**Full tables:** [`tables.md`](tables.md) and [`summary.json`](summary.json).

This is a descriptive baseline. It shows associations, not effects. Nothing
here shows that session evidence changes how people review.

## Summary

- **Most agent pull requests merge without formal human review.** The primary
  set is limited to repositories where at least two accounts can be assigned,
  so a second reviewer exists. Even there, pull requests opened under a human
  account were merged within 14 days with no prior human review 81% (Claude
  Code), 83% (Cursor background agents), 86–90% (Codex cloud, Entire), and 87%
  (Claude Code on the web) of the time. Across all eligible repositories,
  including single-maintainer ones, formal human review was 1–3%.
- **Session links are common only where the tool writes them.** 89% of Devin
  pull requests and 38% of Claude Code pull requests link a session in the
  description. Copilot coding agent pull requests almost never do (0% in the
  description, 1% anywhere), because GitHub shows the session in the pull
  request timeline instead.
- **A link does not come with more review.** Claude Code pull requests with a
  session link got formal human review less often than those without one: 7%
  vs 16%, a difference of −9 points (95% interval −14 to −3). Links mark a
  workflow, such as cloud or background agents, not reviewer attention. The
  within-repository comparison is too small to separate the two.
- **Automated review is already common.** An automated reviewer reviewed 60% of
  Entire-linked, 37% of Copilot, and 23% of Cursor pull requests in the primary
  set.
- **The Entire before-and-after case study cannot answer the question.** In 11
  qualifying repositories, human review rose and the 14-day merge rate fell
  after the first Entire link. But one owner contributed 77% of the pull
  requests, and most intervals include zero.

## Sample

| | Pull requests | Repositories |
|---|---:|---:|
| Eligible, unique across strata | 7,388 | 5,633 |
| Primary set (≥2 assignable accounts), unique | 1,578 | 1,177 |

Seven strata were each found with a different public marker: a "Generated with
Claude Code" footer, a Claude Code on the web session link, an Entire trail
link, a Cursor background agent link, a Codex cloud task link, the Copilot
coding agent author, and the Devin author. Five strata reached the target of
300 pull requests in the primary set. Entire (50) and Codex (29) used up their
candidates; most of their pull requests come from a small number of
repositories, and the five-per-repository cap removed many of them.

Eligibility checks excluded drafts, forks, archived repositories, and vendor
organizations. Drafts were common in two strata: 23% of visited Cursor and 21%
of visited Copilot pull requests.

## Findings

### 1. Link prevalence (RQ1)

| Stratum | How the stratum was found | Session link in description |
|---|---|---|
| Claude Code | Footer text | 38% (32–43) |
| Devin | Author account | 89% (85–92) |
| Copilot coding agent | Author account | 0% (0–1); session is in the timeline |
| Claude Code on the web, Entire, Cursor, Codex | The link itself | 100% by construction |

Only the Claude Code, Devin, and Copilot rows measure prevalence. The other
four strata were found by searching for the link, so their link rate says
nothing about how often the tool links.

### 2. Review and merge (RQ2), primary set

| Stratum | Author account | Human review | Automated review | Merged in 14 days | Merged without human review |
|---|---|---|---|---|---|
| Claude Code | Human | 12% | 15% | 92% | 81% |
| Claude Code on the web | Human | 8% | 12% | 94% | 87% |
| Entire | Human | 6% | 60% | 96% | 90% |
| Cursor | Human | 5% | 23% | 88% | 83% |
| Codex cloud | Human | 7% | 0% | 93% | 86% |
| Copilot coding agent | Bot | 44% | 37% | 91% | 53% |
| Devin | Bot | 27% | 18% | 81% | 56% |

Wilson 95% intervals are in [`tables.md`](tables.md). Copilot and Devin are
not directly comparable with the other rows. Their pull requests are opened by
a bot account, so the person who delegated the task counts as a non-author
human when they review or merge. Humans merged 276 of 300 Copilot pull
requests. In the bot-authored strata, the higher "human review" rate partly
reflects the operator reviewing their own delegated work. The same caveat
makes the "human touch" outcome (any human review, comment, or merge) almost
automatic for Copilot (96%) and Devin (77%).

### 3. Linked vs unlinked Claude Code pull requests (RQ3)

| Scope | Linked | Unlinked | Human review, linked vs unlinked | Difference |
|---|---:|---:|---|---|
| Primary set, all repositories | 443 | 187 | 7% vs 16% | −9 pp (−14 to −3) |
| Primary set, repositories with both kinds | 11 | 9 | 18% vs 0% | +18 pp (0 to +50) |
| All eligible, all repositories | 1,869 | 589 | 2% vs 5% | −4 pp (−5 to −2) |

Differences use repository-clustered bootstrap intervals. Pooled across
repositories, linked pull requests got less formal review and merged slightly
more often within 14 days (+6 pp, +1 to +11). Within repositories that use
both workflows, the direction reverses, but only 20 pull requests qualify.
The pooled gap is best read as a difference between workflows and
repositories, not as an effect of the link.

### 4. Entire before and after (RQ4)

47 repositories added their first Entire trail link between July 1 and
September 19. Eleven, across five owners, had at least five AI-assisted pull
requests in both the 28 days before and the period after. One repository hit
the 1,000-result search limit and was analyzed only up to its last collected
pull request (deviation 8).

| Window | Pull requests | Human review | Automated review | Merged in 14 days | Merged without human review |
|---|---:|---|---|---|---|
| Before | 637 | 5% | 63% | 94% | 90% |
| After | 164 | 24% | 81% | 77% | 63% |
| Before, excluding largest owner | 96 | 31% | 67% | 78% | 57% |
| After, excluding largest owner | 92 | 43% | 89% | 59% | 35% |

After minus before, with repository-clustered intervals: human review +19 pp
(−1 to +30), automated review +18 pp (+5 to +27), 14-day merge −17 pp (−29 to
+4), merged without human review −27 pp (−42 to +5). The largest owner
contributed 77% of the included pull requests. The trend points the same way
without them, but the case study has no comparison group. Repository growth,
new collaborators, or new review bots over the same weeks could explain all
of it.

## How to read these numbers

- **Association only.** Tool, workflow, repository, and author all vary with
  link presence.
- **Formal review is narrow.** It counts only submitted GitHub reviews. Comment
  threads, chat, and pairing are not captured, so review may happen without
  appearing here.
- **Marked work only.** Pull requests with tool markers removed are invisible.
- **Search sampling.** Busy days were subsampled by hour and result page.
  Strata are not simple random samples of each tool's pull requests.
- **Public repositories only.** Teams with required review and branch
  protection may look very different.

## Disclosure

The author builds agent-trace, an open source tool that records what coding
agents do, and a product in the same area. A section that drew product
conclusions from these results is left out of this public copy.
