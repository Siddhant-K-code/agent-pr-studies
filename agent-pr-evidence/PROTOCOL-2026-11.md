# Study Protocol: Reviewability Debt Proxies on AI-Assisted Pull Requests

**Protocol date:** November 9, 2026
**Status:** Frozen before outcome collection. Changes after this date are
listed under [Deviations](#deviations) with a reason.
**Extends:** the October study ([`PROTOCOL.md`](PROTOCOL.md), frozen October 4,
2026). The October protocol, scripts, and results are unchanged.

## Purpose

An internal November 2026 landscape note
cites a 239-practitioner survey (Rahman, Alam, Roy, and Roy,
arXiv 2610.11179) that names *reviewability debt*: the rationale, validation,
and ownership that AI-authored pull requests leave for reviewers to supply.
Respondents said they condition review effort on bounded scope,
project-grounded rationale, validation beyond CI, contributor responsiveness,
and post-merge ownership.

This study measures public proxies for four of those items on AI-assisted pull
requests, and how the proxies co-vary with review and merge outcomes:

| Survey item | Public proxy in this study |
|---|---|
| Project-grounded rationale | **Attached request**: a linked issue, a closing keyword, a tracker link, or a quoted task |
| Validation beyond CI | **Test mention**: tests named in the description, or a test file in the diff |
| (Evidence of how the work was done) | **Session link**: the October classifier |
| Contributor responsiveness | **Author response**: the author replies after human review feedback |

Bounded scope (pull-request size) is recorded as a covariate, not a proxy.
Post-merge ownership is not observable within 14 days and is out of scope.

These are proxies. They are not reviewability scores. A proxy can be present
while the underlying property is absent (a "Fixes #12" pointing at an
unrelated issue), and absent while the property is present (tests run but not
named). Every comparison is an association.

This study also prepares a planned controlled reviewer experiment. The proxy
profiles give a sampling frame for choosing cases that differ in what
arrived with the pull request. It does not run that experiment.

## Research questions

1. **Prevalence.** In each discovery stratum, what share of pull requests carry
   each proxy and each proxy component?
2. **Co-occurrence.** How many of the three pre-review proxies (attached
   request, test mention, session link) does each pull request carry, and how
   often do they appear together?
3. **Association with review.** Do pull requests with a pre-review proxy
   differ from those without it in formal human review, human touch, 14-day
   merge, and merge without human review? Estimated within stratum and pooled
   across the human-authored strata.
4. **Author response.** Among pull requests that received human feedback
   within 14 days, how often did the author respond, and is responding
   associated with 14-day merge?
5. **Replication.** Does the October finding hold in the new window: Claude
   Code pull requests with a session link in the description got formal human
   review less often than those without one?

## Data source and window

- Public GitHub pull requests created from **October 1 to October 25, 2026**,
  inclusive (UTC). Collection starts on November 9, 2026, so every sampled pull
  request has at least 14 days of follow-up.
- Discovery uses the GitHub search API. Details use the GitHub GraphQL API.
- Outcomes and proxies are read at collection time.

## Discovery strata

The seven October strata, queries, and confirmation rules are reused without
change, including October deviations 1 (busy-day hourly slices), 5 (Codex task
links), and 6 (vendor exclusions). The discovery code is `collect.py`'s
`discover()`, called with the new window, seed, and data directory.

| Stratum | Search marker | Author account |
|---|---|---|
| `claude` | `"Generated with Claude Code"` | Human |
| `claude_web` | `"claude.ai/code/session"` | Human |
| `entire` | `"entire.io/gh"`, excluding `entireio` | Human |
| `cursor` | `"cursor.com/agents"` | Human |
| `codex` | `"chatgpt.com/codex"`, confirmed by a task link | Human |
| `copilot` | `author:app/copilot-swe-agent` | Bot |
| `devin` | `author:app/devin-ai-integration` | Bot |

"Human-authored strata" are the first five. In them the pull request is opened
under a person's account. In `copilot` and `devin` it is opened by a bot, so
the delegating person counts as a non-author human. Those two strata are
reported separately and are not pooled with the others.

Sampling: seed `20261109`; candidates visited in seeded random order; at most
five pull requests per repository per stratum; collection for a stratum stops
at 300 pull requests in the primary set or when candidates run out.

## Eligibility and analysis set

Eligibility is the October rule (`collect.eligibility`): public, not archived,
not a fork, not a vendor organization, not a draft at collection time, and at
least one tool marker or the Entire flag.

**Analysis set:** eligible pull requests in repositories with at least two
assignable users (the October primary set). Unlike October, only this set is
fetched in full. Eligible pull requests in smaller repositories are counted in
the sampling funnel but not analyzed. Reason: the expensive fetch now includes
changed files, and the October results showed formal human review of 1 to 3%
outside the primary set, too rare to compare.

## Fetch

Two GraphQL stages, both cached under `data/2026-11/`:

1. **Screen:** body, author, draft state, and repository fields, enough to
   apply eligibility and the primary-set rule.
2. **Full:** for analysis-set pull requests only. Adds additions, deletions,
   changed-file count, `lastEditedAt`, `closingIssuesReferences`, up to 30
   reviews, 50 conversation comments, 20 review threads with up to 5 comments
   each, 100 commits (message and committed date), and 100 changed file paths.

## Proxy definitions

All proxies are computed by `analyze_2026_11.py` from the full fetch.
"Description" means the pull-request body at collection time. Patterns are
case-insensitive unless noted. Patterns were drafted on the descriptions of
pull requests created September 25 to 28, 2026, outside the study window,
without viewing any outcome.

### A. Attached request (`request`)

True if any component is true.

| Component | Definition |
|---|---|
| `linked_issue` | GitHub reports at least one closing issue reference (`closingIssuesReferences.totalCount >= 1`). This covers closing keywords that GitHub resolved to an issue and issues linked in the Development sidebar. |
| `closing_keyword` | The description, with fenced code blocks removed, contains `close`, `closes`, `closed`, `fix`, `fixes`, `fixed`, `resolve`, `resolves`, or `resolved`, an optional colon, whitespace, and then `#N`, `owner/repo#N`, a GitHub `/issues/N` URL, or a tracker key matching `[A-Z][A-Z0-9]+-\d+` (case-sensitive). |
| `tracker_link` | The description, with fenced code removed, contains a GitHub issue URL (`github.com/<owner>/<repo>/issues/<n>`), a Linear issue URL (`linear.app/<workspace>/issue/`), or a Jira issue URL (`/browse/<KEY>-<n>`). |
| `quoted_task` | The description contains the Copilot marker `START COPILOT ORIGINAL PROMPT`, or a line whose label, after optional Markdown heading, quote, bold, or `<summary>` markup, is one of: original prompt, original request, original task, original issue, user request, user prompt, prompt, task, request, the ask, requested change, requested changes. The label must end the line or be followed by a colon or `</summary>`. |

Bare `#N` references are not counted. In the calibration descriptions they
mostly pointed at other pull requests (stacking, changelogs, prior art).

False-positive risks: a closing keyword aimed at a pull request number or an
unrelated issue; a tracker link to a related rather than originating issue;
`linked_issue` added by a maintainer after review; an empty `## Task` template
heading; a "Prompt:" label in a pull request that edits an LLM prompt.
False negatives: requests in Slack, chat, or private trackers; tasks
paraphrased in prose; Devin's "Requested by: @user", which names a requester
but not a request, is deliberately not counted.

### B. Test mention (`tests`)

True if either component is true.

| Component | Definition |
|---|---|
| `test_named` | The description, including code blocks, names a test command or a test file. Commands: `pytest`, `unittest`, `tox`, `npm test`, `npm run test`, `yarn test`, `pnpm test`, `pnpm run test`, `bun test`, `deno test`, `jest`, `vitest`, `mocha`, `playwright test`, `cypress run`, `go test`, `cargo test`, `cargo nextest`, `mvn test`, `gradle test`, `gradlew test`, `rspec`, `phpunit`, `dotnet test`, `make test`, `swift test`, `flutter test`, `mix test`, `ctest`. Test files: the path patterns below, appearing in the description. |
| `test_file_diff` | At least one of the first 100 changed file paths matches a test path pattern. |

Test path patterns: a path segment `test`, `tests`, `__tests__`, `spec`, or
`specs`; or a file name matching `test_*.py`, `*_test.{go,py,rb,exs}`,
`*.test.*` or `*.spec.*` for JavaScript and TypeScript extensions,
`*Test.java`, `*Tests.java`, `*Test.kt`, `*Tests.cs`, `*Test.cs`,
`*Tests.swift`, or `*_spec.rb`.

Recorded but not part of the proxy: `test_section` (a heading named test plan,
testing, tests, verification, or validation), and `test_named_strict`
(`test_named` on a line that is not an unchecked checklist item `- [ ]` and does
not say the tests were not run, skipped, or could not run).

False-positive risks: a command in "how to run" instructions, not a report of
a run; an unchecked test plan (Claude Code's default template); "tests not
run"; a diff that only touches fixtures or snapshots. False negatives: "ran
the unit tests" without a name; test files beyond the first 100; languages or
layouts the patterns miss. `test_file_diff` reads the final diff, so tests
added after review count.

### C. Session link (`body_link`, `any_link`)

The October classifier (`collect.classify`), unchanged. `body_link` (a session
link in the description) is the proxy; `any_link` adds commit messages. The
`claude_web`, `entire`, `cursor`, and `codex` strata are selected on a session
link, so their link rate is 100% by construction and they carry no
within-stratum contrast. Copilot shows its session in the timeline, so a
missing link there does not mean missing evidence (October deviation 7).

### D. Author response (`author_response`)

Defined only for pull requests with **human feedback**: at least one
conversation comment, review-thread comment, or review in state `COMMENTED` or
`CHANGES_REQUESTED`, by a human other than the author (the October `actor()`
rule), within 14 days of creation.

| Measure | Definition |
|---|---|
| `author_response` | The author account posts a conversation comment, review-thread comment, or review after the first human feedback item and within 14 days of creation. |
| `author_thread_reply` | The author comments in a review thread after a human comment in that same thread. Denominator: pull requests with a human comment in at least one review thread. |
| `author_response_or_commit` | `author_response`, or a commit with a committed date after the first human feedback item and within 14 days. |
| `author_response_automated` | The same as `author_response`, but after the first feedback item from an automated account. Denominator: pull requests with automated feedback. |

False-positive risks: an unrelated author comment ("bump"); an agent posting
through the author's token, which public data cannot tell apart from the
person; rebased commits with new committed dates. In `copilot` and `devin` the
author is the agent itself, which replies to mentions automatically, so their
rates measure agent behavior, not contributor responsiveness. False negatives:
responses beyond the fetched limits, responses after 14 days, and responses
made by pushing code without a comment (partly covered by
`author_response_or_commit`).

Author response happens after review starts, so it cannot predict whether
review starts. It is analyzed only among pull requests that already received
human feedback.

### Covariates

- `size_band` from additions plus deletions: `S` (50 or fewer), `M` (51 to
  500), `L` (more than 500).
- `body_pre_feedback`: the description was never edited, or was last edited
  before the first human feedback item. Pull requests with no human feedback
  in 14 days count as true.

## Outcomes

The October outcomes, unchanged, measured within 14 days of creation:
`human_review`, `ai_review` (reported as automated review), `review_class`,
`merged_14d`, `merged_without_human_review`, and `human_touch`. Added:
`human_feedback`, as defined in D.

## Analysis

- Proportions use Wilson 95% intervals.
- Differences use a repository-clustered bootstrap with 2,000 resamples, seed
  `20261109`.
- **RQ1 and RQ2** are reported by stratum.
- **RQ3.** For each pre-review proxy (attached request, test mention, session
  link) and each outcome (`human_review`, `human_touch`, `merged_14d`,
  `merged_without_human_review`):
  - per stratum, the raw difference (with minus without);
  - for the human-authored strata pooled, a **stratum-adjusted difference**:
    the average of within-stratum differences, weighted by stratum size, over
    strata with at least five pull requests in each group. A pull request
    sampled in more than one stratum is assigned to the first in the table
    order above;
  - sensitivity 1: the same, adjusted for stratum and size band;
  - sensitivity 2: for description-based proxies, restricted to
    `body_pre_feedback`.
  Copilot and Devin are reported per stratum only.
- **RQ4.** Prevalence of each author-response measure by stratum, and the
  difference in `merged_14d` between responders and non-responders among pull
  requests with human feedback, stratum-adjusted over the human-authored
  strata.
- **RQ5.** The October RQ3 table on the new window: Claude Code pull requests
  (tool `claude`) pooled across strata, `body_link` vs not, overall and in
  repositories that contain both.
- **Classifier audit.** Before any outcome aggregate is computed, a seeded
  sample of up to 20 positives and 20 negatives per proxy component group
  (attached request, test named, test file in diff, author response) is
  labeled by hand from the description, file list, or comment sequence. The
  labeler sees no outcome aggregate. Counts of disagreements are published.
  Labels stay in `data/`.

No hypothesis test decides success. Results are published whatever they show.

## What each number can and cannot claim

| Number | Can claim | Cannot claim |
|---|---|---|
| Proxy prevalence | How often public descriptions and diffs carry the marker, in this sample | That the request was real, the tests passed, or the session was complete |
| Proxy count (0 to 3) | How many markers co-occur | A reviewability score or a quality rank |
| Proxy vs outcome difference | Whether review and merge rates differ between groups after adjusting for stratum (and size) | That adding the proxy changes review; workflow, repository, and author confounding remain |
| Author response rate | How often authors posted after human feedback | That the response addressed the feedback, or that a person wrote it |
| Bot-authored strata | Agent and operator behavior on those platforms | Comparison with human-authored strata |
| RQ5 replication | Whether the October direction recurs in a new window | Why it occurs |

## Known limitations

- **Confounding.** Proxies track templates, tools, workflows, repositories,
  and authors. Stratum and size adjustment remove only part of it.
- **Templates.** Some proxies are written by the tool (Copilot's "Fixes #N" and
  original prompt, Cursor's test plan, Codex's testing section), so their
  prevalence measures tool defaults as much as author effort.
- **Collection-time state.** Descriptions and diffs are read after review, so
  proxies added in response to review count as present. Sensitivity 2 covers
  description edits only.
- **Search sampling, marker coverage, public repositories, and review
  semantics:** as in the October protocol.

## Privacy and publication

- Raw data stays local in `data/2026-11/`, which Git ignores.
- Published outputs contain aggregates only. They do not name authors,
  reviewers, or repositories outside the vendor organizations in the October
  protocol.
- No individual productivity scoring.

## Deviations

1. **Search pacing (November 9, during discovery).** The pause between search
   calls was raised from 3 s to 5 s after repeated secondary rate limit
   responses (HTTP 403). This changes timing only. Queries, pages, seeds, and
   the sample are unchanged, and cached responses are reused on resume.
2. **Comment text for the audit (November 10, before any outcome aggregate).**
   To label author-response decisions, the analyzer fetched the bodies of
   comments, reviews, and review-thread comments for the 40 audited
   author-response pull requests only (`AUDIT_TEXT_QUERY` in
   `analyze_2026_11.py`, cached under the gitignored data directory). The
   classifier does not use this text, and it is not published.
3. **Author-response negatives in the audit.** The first analyzer draft skipped
   author-response negatives. This was corrected before labeling, so the audit
   samples 20 positives and 20 negatives for every group, as specified above.
   The labeler was the study author, not an independent rater, and saw no
   outcome aggregate before labeling.
4. **Post hoc within-repository check (exploratory).** After the analysis ran,
   the attached-request versus human-review difference was recomputed within
   the repositories that have pull requests both with and without a request.
   This check is not in the protocol, has no interval, and is reported as
   exploratory only.
