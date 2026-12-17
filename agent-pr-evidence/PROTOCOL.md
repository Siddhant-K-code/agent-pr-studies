# Study Protocol: Session Evidence and Human Review on AI-Assisted Pull Requests

**Protocol date:** October 4, 2026
**Status:** Frozen before outcome collection. Changes after this date are
listed under [Deviations](#deviations) with a reason.

## Purpose

Produce public, reproducible baseline numbers for a field note, "What the pull
request cannot tell you":

- how often AI-assisted pull requests carry a reviewer-visible link to the
  agent session that produced them; and
- how often those pull requests receive human review, AI-only review, or no
  review.

This is not a controlled reviewer experiment. It cannot show that session
evidence changes review behavior. It is descriptive, and every comparison is an
association.

## Research questions

1. **Prevalence.** What share of sampled AI-assisted pull requests carry a
   session link in the pull-request description, and in the description or a
   commit trailer? Report by tool.
2. **Review coverage.** Within 14 days of creation, what share receive a formal
   human review, AI-only review, or no review? What share are merged without a
   formal human review? Report by tool.
3. **Within-tool association.** For Claude Code pull requests, where link
   presence varies within one tool, do linked and unlinked pull requests differ
   in human-review rate, time to first human review, or 14-day merge rate?
   Report overall and restricted to repositories that contain both.
4. **Entire before-and-after case study.** In repositories that began adding
   Entire trail links between July 1 and September 19, 2026, how did review
   coverage of AI-assisted pull requests compare in the 28 days before and the
   period after the first link?

## Data source and window

- Public GitHub pull requests created from September 1 to September 19, 2026,
  inclusive. Every sampled pull request therefore has at least 14 days of
  follow-up when collected on or after October 4, 2026.
- The case study (RQ4) uses pull requests created from 28 days before each
  repository's first Entire trail link through September 19, 2026.
- Discovery uses the GitHub search API. Details use the GitHub GraphQL API.

## Discovery strata

Each stratum is a search query. GitHub search tokenizes URLs loosely, so the
query only builds a candidate pool. A candidate enters the stratum only if the
local classifier confirms the stratum's marker. Each one-day slice contributes
search page 1 and, when more results exist, one seeded random page from pages
2 to 10, sorted by creation time.

| Stratum | Search marker |
|---|---|
| `claude` | `"Generated with Claude Code"` |
| `claude_web` | `"claude.ai/code/session"` |
| `entire` | `"entire.io/gh"`, excluding the `entireio` organization |
| `cursor` | `"cursor.com/agents"` |
| `codex` | `"chatgpt.com/codex"` |
| `copilot` | `author:app/copilot-swe-agent` |
| `devin` | `author:app/devin-ai-integration` |

Candidates are visited in seeded random order (seed `20261004`), with at most
five pull requests per repository per stratum. Collection for a stratum stops
when it has 300 pull requests in the primary analysis set, or when its
candidates run out. Every eligible pull request visited before stopping is kept
for the secondary set.

## Eligibility

Include a pull request only if:

- the base repository is public, not archived, and not itself a fork;
- the repository owner is not a coding-agent vendor dogfooding its own product
  (`entireio`, `anthropics`, `cursor`, `getcursor`, `openai`, `github`,
  `cognition-ai`, `CognitionAI`, `google-labs-code`);
- the pull request is not still a draft at collection time; and
- at least one tool marker is detected (see Classification).

**Primary analysis set:** eligible pull requests in repositories with at least
two assignable users (GitHub `assignableUsers.totalCount >= 2`). This is a
pre-treatment proxy for "a reviewer other than the author exists." All
eligible pull requests are reported as a secondary set.

## Classification

### Tool

A pull request can match several tools. Its primary tool is the first match in
this order:

1. `copilot`: author is the Copilot coding agent.
2. `devin`: author is the Devin integration.
3. `cursor`: `cursor.com/agents` or the `CURSOR_AGENT_PR_BODY_BEGIN` marker
   in the description, or a `cursoragent@cursor.com` co-author trailer.
4. `codex`: `chatgpt.com/codex` in the description.
5. `jules`: `jules.google.com` in the description.
6. `claude`: `Generated with [Claude Code]`, `claude.com/claude-code`,
   `claude.ai/code`, or a `Co-Authored-By: Claude` trailer in the description
   or commits.

`entire` is recorded as a separate flag. Entire is a capture layer, not an
agent.

### Session link

A session link is a URL or trailer that points to a record of the agent
session:

- `entire.io/gh/.../trails/...` or an Entire checkpoint list containing at
  least one checkpoint;
- `claude.ai/code/session_...`;
- `cursor.com/agents...`;
- `chatgpt.com/codex/tasks/...`;
- `app.devin.ai/sessions/...`;
- `jules.google.com/session/...`;
- an `Agent-Logs-Url:` commit trailer; or
- an `Entire-Checkpoint:` commit trailer.

Two flags are recorded:

- `body_link`: a session link in the pull-request description. This is the
  primary exposure because reviewers see it without opening commits.
- `any_link`: a session link in the description or any of the first 100
  commit messages.

### Reviewers

- **Human:** a GraphQL `User` account, other than the pull-request author,
  whose login does not end in `[bot]`.
- **Automated:** any `Bot` account, any login ending in `[bot]`, or a known
  AI-review account listed in `collect.py`.

## Outcomes

All outcomes are measured within 14 days of pull-request creation.

| Outcome | Definition |
|---|---|
| `human_review` | At least one formal pull-request review by a human |
| `ai_review` | At least one formal review by an automated account |
| `review_class` | `human` (human review, with or without AI), `ai_only`, or `none` |
| `hours_to_human_review` | Hours from creation to the first human review; censored at 14 days |
| `merged_14d` | Merged within 14 days |
| `merged_without_human_review` | Merged within 14 days with no human review before the merge |
| `human_touch` | Human review, human review comment, human conversation comment, or merge by a human other than the author |

`human_review` is the primary outcome. `human_touch` is a sensitivity check
because many maintainers merge after a comment without a formal review.

## Analysis

- Proportions use Wilson 95% intervals.
- Differences in proportions use a repository-clustered bootstrap with 2,000
  resamples and the same seed.
- Time to human review is summarized as the share reviewed within 24 hours,
  72 hours, and 14 days, plus the median among reviewed pull requests.
- RQ3 is reported twice: across all Claude Code pull requests, and restricted to
  repositories that contain both linked and unlinked Claude Code pull requests.
- RQ4 case-study repositories are those whose earliest pull request matching
  `"entire.io/gh"` (excluding `entireio`) was created from July 1 to
  September 19, 2026, as confirmed by the classifier. That creation time is the
  repository's first-link date. All pull requests created in the repository from
  28 days before the first-link date through September 19 are collected with
  `repo:` searches, and only AI-assisted ones (any tool marker or the Entire
  flag) are kept. The analysis compares pooled before and after rates in
  repositories with at least five AI-assisted pull requests in each window. It
  reports the share contributed by the largest single owner. After-window pull
  requests created later than September 19 are excluded to keep 14 days of
  follow-up.

No hypothesis test decides success. Results are published whether or not they
favor the thesis of the author's product.

## Known limitations

- **Confounding.** Link presence is tied to tool, workflow, author, and
  repository. Autonomous cloud agents add links; interactive local use usually
  does not.
- **Search sampling.** Search returns at most 1,000 results per query, and
  quoted phrases match loosely. Busy days are subsampled by result page, so the
  sample is not a simple random sample of each tool's pull requests.
- **Marker coverage.** Pull requests whose authors remove tool markers are
  invisible. The sample describes marked AI-assisted work only.
- **Public repositories only.** Enterprise review norms may differ.
- **Review semantics.** A formal review does not prove careful review, and an
  absent review does not prove none occurred off-platform.

## Privacy and publication

- Raw collected data stays local in `data/`, which is ignored by Git.
- Published outputs contain aggregates only. They do not name individual
  authors, reviewers, or repositories, except vendor-owned repositories named
  in this protocol.
- No individual productivity scoring.

## Deviations

All deviations below were made on October 4, 2026, during the pilot. None was
made after outcome aggregates had been computed. Deviations 1 and 2 were made
before any pull-request outcome data was fetched.

1. **Busy-day discovery.** Search returns the newest 1,000 results, so for a
   day with more than 1,000 matches, pages 1 to 10 only reach the last minutes
   of that UTC day. For such days, discovery instead queries one seeded random
   hour in each six-hour block (four hours per day), taking page 1 and one
   seeded random page per hour. Days with 1,000 or fewer matches use the
   original day slice. Reason: avoid sampling only late-UTC pull requests.
2. **Reporting unit for RQ1 and RQ2.** Prevalence and review coverage are
   reported by discovery stratum, with each stratum's primary-tool mix shown,
   rather than by pooled primary tool. Reason: the `claude_web` and `entire`
   strata are selected on link presence, so pooling them into a Claude total
   would bias per-tool estimates. RQ3 still pools Claude Code pull requests
   across strata, because it compares linked and unlinked groups rather than
   estimating prevalence.
3. **Entire-only pull requests are eligible.** In the pilot, 16 of 38 eligible
   `entire` pull requests carried Entire markers (trail link and
   `Entire-Checkpoint:` trailers) but no agent-specific marker. Entire records
   agent sessions, and RQ4 already defines AI-assisted as "any tool marker or
   the Entire flag," so the same rule now applies to every stratum. These pull
   requests are reported with tool `entire_only`. Decided after the pilot fetch
   and before any outcome aggregates were computed.
4. **"AI review" is reported as "automated review."** The protocol counts any
   `Bot` account as automated, which includes non-AI bots such as
   `github-actions`. Output labels say "automated review" so they do not
   overstate AI review. The definition is unchanged. Reviews and comments by
   the pull request's own author account, including an agent bot replying on
   its own pull request, count as neither human nor automated review.
5. **Codex marker narrowed to task links.** In the pilot, 20 of 47 eligible
   `codex` pull requests matched `chatgpt.com/codex` only through Codex
   settings, install, or security-finding URLs, mostly in pull requests about
   Codex rather than by it. Pilot pull requests also used the
   `chatgpt.com/codex/cloud/tasks/` form. The Codex tool marker, the `codex`
   stratum confirmation, and the Codex session-link pattern are now all
   `chatgpt.com/codex/tasks/` or `chatgpt.com/codex/cloud/tasks/`. The search
   query is unchanged. As a result, the `codex` stratum, like `cursor`,
   `claude_web`, and `entire`, is selected on a session link, so its link
   prevalence is 100% by construction.
6. **Vendor exclusions extended.** The pilot candidate pools contained
   organizations run by coding-agent vendors that the original list missed.
   Two are verified GitHub-owned from their profiles (`githubnext`, GitHub
   Next; `github-early-access`, GitHub Previews). Three are vendor demo,
   workshop, or QA organizations by name and content (`Cognition-Partner-Workshops`,
   `Custom-Devin-Demos`, `cursor-qaw`). All five are excluded. Personal accounts
   are not excluded, because affiliation cannot be verified.
7. **Copilot session evidence is not in the description.** Pilot Copilot
   coding agent pull requests had no session link in the description, and only
   1 of 61 had an `Agent-Logs-Url:` trailer on a branch commit. GitHub shows the
   Copilot session in the pull-request timeline instead. The `copilot` link
   rates are therefore reported but flagged as not comparable: a missing link
   there does not mean a reviewer lacks access to session evidence.
8. **Truncated case-study repositories and deleted pull requests.** One RQ4
   repository had more than 1,000 pull requests in its collection window, and
   search returns at most 1,000 (oldest first). For a truncated repository, the
   analysis keeps only pull requests created before the last one collected, so
   neither window is partially observed. Separately, pull requests deleted
   between search and fetch are recorded as `missing` rather than stopping the
   run. Both were decided before any RQ4 aggregate was computed.
