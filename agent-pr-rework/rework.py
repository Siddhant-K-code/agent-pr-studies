"""Shared configuration, GitHub access, and outcome logic for the rework study.

The October and November modules in ../agent-pr-evidence are imported, not
modified, so their results stay reproducible. See PROTOCOL.md for definitions.
"""

import bisect
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "agent-pr-evidence"))

import analyze as base  # noqa: E402
import analyze_2026_11 as a11  # noqa: E402
import collect  # noqa: E402

DATA = ROOT / "data"
RESULTS = ROOT / "results"

# --- Frozen parameters (PROTOCOL.md, "Parameters") -------------------------

SEED = 20261125
WINDOW_START = "2026-09-01T00:00:00Z"
WINDOW_END = "2026-10-27T00:00:00Z"  # exclusive; PRs merged through 2026-10-26 UTC
HORIZON_DAYS = 28
HORIZON_SHORT_DAYS = 14
HORIZONS = (HORIZON_DAYS, HORIZON_SHORT_DAYS)
FAST_FIX_HOURS = 72
# Confirmed fix-forward (primary): the unit references the PR, or it revises at
# least CONFIRM_MIN_LINES of the PR's lines, at least CONFIRM_MIN_SHARE of the
# tracked lines it revises are the PR's, and it lands within CONFIRM_MAX_HOURS.
CONFIRM_MIN_LINES = 2
CONFIRM_MIN_SHARE = 0.5
CONFIRM_MAX_HOURS = 14 * 24
CLONE_SINCE = "2026-08-01"
DEEPEN_STEPS = (500, 2000, 8000)

NOMINATE_MIN_ITEMS = 2
MIN_STARS = 1000
PUSHED_SINCE = "2026-11-01T00:00:00Z"
MAX_DISK_KB = 4_000_000
FRAME_MIN_MERGED = 30
FRAME_MIN_AUTHORS = 5
FRAME_MIN_AGENT = 5
FRAME_MIN_BASELINE = 5
FRAME_MIN_MAPPED = 0.8
FRAME_TARGET = 200
MAX_PR_PAGES = 400
MECHANICAL_FILES = 100
STAR_BANDS = ((20000, "20k+"), (5000, "5k-20k"), (1000, "1k-5k"), (0, "<1k"))


def parse_ts(value):
    return base.ts(value)


FOLLOW_UP_END = parse_ts(WINDOW_END) + timedelta(days=HORIZON_DAYS)

RE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def slug(repo):
    return repo.lower().replace("/", "__")


def visit_key(repo):
    return hashlib.sha256(f"{SEED}:{repo.lower()}".encode()).hexdigest()


def star_band(stars):
    return next(label for floor, label in STAR_BANDS if (stars or 0) >= floor)


read_json = collect.read_json
write_json = collect.write_json


# --- GitHub GraphQL -------------------------------------------------------


class GraphQLError(RuntimeError):
    pass


def _reset_wait():
    proc = subprocess.run(
        ["gh", "api", "rate_limit", "--jq", ".resources.graphql.reset"],
        capture_output=True, text=True,
    )
    try:
        return max(30, int(proc.stdout.strip()) - int(time.time()) + 5)
    except ValueError:
        return 300


def _respect_rate_limit(res):
    rl = (res.get("data") or {}).get("rateLimit") or {}
    if rl and (rl.get("remaining") or 0) < 100 and rl.get("resetAt"):
        wait = (parse_ts(rl["resetAt"]) - datetime.now(timezone.utc)).total_seconds() + 5
        if wait > 0:
            print(f"  rate limit low ({rl['remaining']}); sleeping {int(wait)}s", file=sys.stderr)
            time.sleep(wait)


def graphql(query, variables=None, retries=3):
    """Run a GraphQL query through gh. Partial data with only NOT_FOUND errors is returned."""
    payload = json.dumps({"query": query, "variables": variables or {}})
    delay, last = 5, ""
    for attempt in range(retries + 1):
        proc = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"], input=payload, capture_output=True, text=True
        )
        res = None
        if proc.returncode == 0:
            try:
                res = json.loads(proc.stdout)
            except json.JSONDecodeError:
                res = None
        else:
            res = collect.partial_not_found(proc.stdout)
        if res is not None:
            _respect_rate_limit(res)
            return res
        last = (proc.stderr or proc.stdout or "").strip()[-400:]
        low = last.lower()
        if "secondary rate limit" in low or "abuse" in low:
            wait = 120
        elif "rate limit" in low:
            wait = _reset_wait()
        else:
            wait = delay
            delay = min(delay * 3, 120)
        if attempt < retries:
            print(f"  graphql retry {attempt + 1} in {wait}s: {last[:160]}", file=sys.stderr)
            time.sleep(wait)
    raise GraphQLError(last)


# --- Groups ---------------------------------------------------------------

KNOWN_BOTS = {
    "dependabot", "dependabot-preview", "renovate", "renovate-bot", "github-actions",
    "pre-commit-ci", "mergify", "allcontributors", "imgbot", "snyk-bot", "greenkeeper",
    "depfu", "pyup-bot", "weblate", "transifex-integration", "crowdin-bot", "release-please",
    "changeset-bot", "copybara-service", "k8s-ci-robot", "openshift-ci-robot",
    "dotnet-maestro", "nx-cloud", "lingohub", "restyled-io", "autofix-ci", "deepsource-autofix",
}

RE_OTHER_AI = re.compile(
    r"^co-authored-by:[^\n]*(?:\b(?:copilot|claude|cursor ?agent|codex|gemini|jules|devin|aider"
    r"|openhands|junie|kiro|windsurf|cline)\b|<amp@ampcode\.com>|@anthropic\.com|@cursor\.com"
    r"|@aider\.chat|@all-hands\.dev)"
    r"|\b(?:generated|written|created|authored|made)\s+(?:with|by|using)\s+\[?(?:github\s+copilot"
    r"|copilot|claude(?:\s+code)?|cursor|codex|chatgpt|gpt-?[0-9][\w.-]*|gemini|jules|devin|aider"
    r"|windsurf|cline|openhands|junie|kiro|amp|an?\s+(?:ai|llm))\b"
    r"|\U0001F916\s*generated",
    re.I | re.M,
)
RE_NOREPLY = re.compile(r"^(?:\d+\+)?([A-Za-z0-9-]+(?:\[bot\])?)@users\.noreply\.github\.com$", re.I)


def is_bot_login(login, typename=None):
    login = (login or "").lower()
    if not login:
        return False
    return (
        typename == "Bot" or login.endswith("[bot]") or login.endswith("-bot")
        or login.endswith("_bot") or login.removesuffix("[bot]") in KNOWN_BOTS
    )


def is_bot(node):
    return bool(node) and is_bot_login(node.get("login"), node.get("__typename"))


# Automation that posts from a User account, so `__typename` and `[bot]` miss it.
USER_BOTS = {
    "claassistant", "cla-assistant", "codecov-commenter", "idealbot", "sre-ci-robot",
    "kody-bot", "airbyte-support-bot", "flashinfer-bot", "mm-cloud-bot", "zwave-js-bot",
    "grokbot-1", "vercel", "netlify", "sonarcloud", "sonarqubecloud", "github-advanced-security",
}
RE_AUTOMATION_LOGIN = re.compile(
    r"(?:bot|robot)(?:[-_]?\d+)?$|[-_]ci$|[-_](?:agent|review|reviewer)$"
    r"|(?:^|[-_])claude(?:[-_]|$)|codex|chatgpt|gpt-?\d|copilot",
    re.I,
)
RE_AI_REVIEW_BODY = re.compile(
    r"(?:generated|written|created|produced)\s+(?:by|with|using)\s+\[?(?:claude(?:\s+code)?|codex|chatgpt"
    r"|gpt-?\d[\w.-]*|gemini|cursor|github\s+copilot|an?\s+(?:ai|llm))\b"
    r"|\bai[- ]generated\s+(?:code\s+)?review|\U0001F916\s*(?:generated|automated)"
    r"|<!--\s*(?:auto-generated|generated by)",
    re.I,
)


def is_automation(node):
    """A Bot, a known bot, or a User account whose login marks it as automation."""
    if not node or not node.get("login"):
        return False
    login = node["login"].lower()
    return (
        is_bot(node) or login in collect.AI_REVIEW_LOGINS or login in USER_BOTS
        or bool(RE_AUTOMATION_LOGIN.search(login))
    )


def review_actor(node, pr_author, body=""):
    """author, automated, human, unknown, or other for one review.

    Extends analyze.actor (which counts every User account as human) with
    automation that posts from User accounts, by login or by a generated-review
    marker in the review body. Agents that post through a person's own token
    with no marker stay `human`; see PROTOCOL.md, "Review signals".
    """
    a = base.actor(node, pr_author)
    if a == "human" and (is_automation(node) or RE_AI_REVIEW_BODY.search(body or "")):
        return "automated"
    return a


def commit_login(name, email):
    m = RE_NOREPLY.match(email or "")
    return m.group(1).lower() if m else None


def commit_is_bot(name, email):
    text = f"{name} {email}".lower()
    login = commit_login(name, email)
    return "[bot]" in text or (login is not None and is_bot_login(login)) or (
        (name or "").lower() in KNOWN_BOTS
    )


def group_of(pr):
    """agent (marked tool or Entire), bot, unknown, or baseline; plus the broad marker."""
    c = collect.classify(pr)
    tool = c["tool"] or ("entire" if c["entire"] else None)
    body = pr.get("body") or ""
    commits = "\n\n".join(collect.commit_messages(pr))
    broad = bool(tool) or bool(RE_OTHER_AI.search(body) or RE_OTHER_AI.search(commits))
    author = pr.get("author")
    if tool:
        group = "agent"
    elif not author or not author.get("login"):
        group = "unknown"
    elif is_automation(author):
        group = "bot"
    else:
        group = "baseline"
    return {"group": group, "tool": tool, "agent_broad": broad}


def in_window(pr):
    merged = pr.get("mergedAt") or ""
    return WINDOW_START <= merged < WINDOW_END


def frame_counts(doc):
    """GitHub-side frame rule inputs for one repository's PR enumeration."""
    window = [p for p in doc["prs"] if in_window(p)]
    groups = Counter(group_of(p)["group"] for p in window)
    authors = {
        (p.get("author") or {}).get("login", "").lower()
        for p in window
        if p.get("author") and not is_automation(p["author"])
    }
    return {
        "merged": len(window),
        "agent": groups["agent"],
        "baseline": groups["baseline"],
        "bot": groups["bot"],
        "authors": len(authors - {""}),
    }


def frame_rule(counts):
    reasons = []
    if counts["merged"] < FRAME_MIN_MERGED:
        reasons.append("few_merged")
    if counts["authors"] < FRAME_MIN_AUTHORS:
        reasons.append("few_authors")
    if counts["agent"] < FRAME_MIN_AGENT:
        reasons.append("few_agent")
    if counts["baseline"] < FRAME_MIN_BASELINE:
        reasons.append("few_baseline")
    return reasons


# --- Commit to PR mapping -------------------------------------------------

RE_SQUASH_REF = re.compile(r"\(#(\d+)\)\s*$")
RE_MERGE_REF = re.compile(r"^Merge pull request #(\d+) from ")


def subject(msg):
    return (msg or "").split("\n", 1)[0].strip()


def map_commits(prs, order, meta, default_branch):
    """Return (commit_pr, landed, unmapped) for PRs merged into the default branch.

    commit_pr maps each first-parent commit a PR landed as to its number. A
    merge commit or squash lands as one commit; a rebase merge lands as the
    run of first-parent commits ending at mergeCommit whose subjects match the
    PR's commits (or share its committer time when the PR has more than 20).
    """
    idx = {s: i for i, s in enumerate(order)}
    commit_pr, landed, unmapped = {}, {}, {}
    for pr in sorted(prs, key=lambda p: (p.get("mergedAt") or "", p["number"])):
        n = pr["number"]
        if pr.get("baseRefName") != default_branch:
            unmapped[n] = "other_base"
            continue
        oid = (pr.get("mergeCommit") or {}).get("oid")
        if not oid or oid not in idx or oid not in meta:
            unmapped[n] = "not_on_mainline"
            continue
        if oid in commit_pr:
            unmapped[n] = "shared_commit"
            continue
        m = meta[oid]
        shas = [oid]
        method = "merge" if m["parents"] > 1 else "squash"
        k = (pr.get("commits") or {}).get("totalCount") or 1
        nodes = (pr.get("commits") or {}).get("nodes") or []
        last = ((pr.get("lastCommit") or {}).get("nodes") or [{}])[0].get("commit") or {}
        if method == "squash" and k > 1 and subject(m["message"]) == subject(last.get("message")):
            subjects = {subject((x.get("commit") or {}).get("message")) for x in nodes}
            ct0 = parse_ts(m["ct"])
            j = idx[oid] - 1
            while len(shas) < k and j >= 0:
                s = order[j]
                mm = meta.get(s)
                if s in commit_pr or mm is None or mm["parents"] > 1:
                    break
                same_time = abs((parse_ts(mm["ct"]) - ct0).total_seconds()) <= 120
                if subject(mm["message"]) in subjects or (k > len(nodes) and same_time):
                    shas.append(s)
                    j -= 1
                else:
                    break
            if len(shas) > 1:
                method = "rebase"
        for s in shas:
            commit_pr[s] = n
        landed[n] = {"shas": shas[::-1], "method": method}
    refs = defaultdict(list)
    for s in order:
        if s in commit_pr or s not in meta:
            continue
        subj = subject(meta[s]["message"])
        m = RE_SQUASH_REF.search(subj) or RE_MERGE_REF.match(subj)
        if m:
            refs[int(m.group(1))].append(s)
    for n, reason in list(unmapped.items()):
        if reason == "not_on_mainline" and len(refs.get(n, [])) == 1:
            s = refs[n][0]
            commit_pr[s] = n
            landed[n] = {"shas": [s], "method": "subject"}
            del unmapped[n]
    return commit_pr, landed, unmapped


# --- Revising-unit classification (PROTOCOL.md, "Revising units") ---------

RE_REVERT = re.compile(r"^\s*(?:\[[^\]]*\]\s*)?revert(?:s|ed|ing)?\b", re.I)
RE_REVERTS_COMMIT = re.compile(r"\breverts? commit ([0-9a-f]{7,40})\b", re.I)
RE_REVERTS_PR = re.compile(r"\breverts?\s+(?:[\w.-]+/[\w.-]+)?#(\d+)", re.I)
RE_QUOTED = re.compile(r'"(.+)"')
RE_HASH_REF = re.compile(r"(?<![\w/])#(\d+)\b")
RE_SHA_REF = re.compile(r"\b([0-9a-f]{7,40})\b")

RE_FIX_STRONG = re.compile(
    r"\b(?:bugs?|bugfix(?:es)?|hot-?fix(?:es|ed)?|regress(?:ion|ions|ed)|broken|broke|breaks"
    r"|crash(?:es|ed|ing)?|segfaults?|panic(?:s|ked|king)?|null pointer|npe|incorrect(?:ly)?"
    r"|wrong(?:ly)?|faulty|unbreak)\b",
    re.I,
)
RE_FIX_WORD = re.compile(r"\bfix(?:e[sd]|ing|up)?\b|^\s*(?:\[[^\]]*\]\s*)?fix(?:\([^)]*\))?!?:", re.I)
RE_FIX_BRANCH_STRONG = re.compile(r"^(?:[\w.-]+/)?(?:hotfix|bugfix|bug)[/_-]", re.I)
RE_FIX_BRANCH = re.compile(r"^(?:[\w.-]+/)?fix(?:es)?[/_-]", re.I)
RE_BUG_LABEL = re.compile(r"\b(?:bug|regression|hotfix|defect)\b", re.I)
RE_TRIVIAL = re.compile(
    r"\b(?:typos?|spelling|misspell\w*|lint(?:s|er|ers|ing)?|eslint|prettier|clippy|rubocop|ruff"
    r"|mypy|format(?:ting|ted)?|fmt|whitespace|indent(?:ation)?|docs?|documentation|readme"
    r"|changelog|comments?|wording|grammar|style|links?)\b"
    r"|^\s*(?:docs|style|ci|chore)(?:\([^)]*\))?!?:",
    re.I,
)
RE_MECHANICAL = re.compile(
    r"\b(?:bump(?:s|ed)?|dependabot|renovate|update (?:deps|dependencies|lock ?files?)"
    r"|upgrade (?:deps|dependencies)|regenerat\w*|codemod|auto-?generated|version packages"
    r"|release v?\d[\w.-]*|prepare release|sync (?:from|with) upstream)\b"
    r"|^\s*(?:chore|build)\((?:deps|deps-dev|release)\)",
    re.I,
)
RE_DOC_PATH = re.compile(
    r"(?:^|/)(?:docs?|documentation)/|\.(?:md|mdx|rst|txt|adoc)$|(?:^|/)(?:CHANGELOG|README|LICENSE)[^/]*$",
    re.I,
)
UNIT_CLASSES = ("revert", "mechanical", "fix", "fix_trivial", "other")


def unit_class(title, branch="", labels=(), bot=False, files=0):
    if RE_REVERT.search(title or ""):
        return "revert"
    if bot or files > MECHANICAL_FILES:
        return "mechanical"
    strong = (
        RE_FIX_STRONG.search(title or "") or RE_FIX_BRANCH_STRONG.search(branch or "")
        or any(RE_BUG_LABEL.search(l) for l in labels)
    )
    if strong:
        return "fix"
    if RE_FIX_WORD.search(title or "") or RE_FIX_BRANCH.search(branch or ""):
        return "fix_trivial" if RE_TRIVIAL.search(title or "") else "fix"
    if RE_MECHANICAL.search(title or ""):
        return "mechanical"
    return "other"


def path_kind(path):
    if a11.RE_TEST_PATH.search(path or ""):
        return "test"
    if RE_DOC_PATH.search(path or ""):
        return "doc"
    return "code"


def norm_title(title):
    return re.sub(r"\s+", " ", RE_SQUASH_REF.sub("", title or "")).strip().lower()


# --- Records --------------------------------------------------------------


def human_logins(pr, before=None):
    """Non-bot reviewers (excluding the author) who submitted a review, optionally before a time."""
    author = (pr.get("author") or {}).get("login")
    out = set()
    for r in (pr.get("reviews") or {}).get("nodes") or []:
        if not r.get("submittedAt") or r.get("state") == "PENDING":
            continue
        if before and r["submittedAt"] > before:
            continue
        if review_actor(r.get("author"), author, r.get("body")) == "human":
            out.add(r["author"]["login"].lower())
    return out


def review_signals(pr):
    merged = pr.get("mergedAt")
    author = (pr.get("author") or {}).get("login")
    reviews = [
        r for r in (pr.get("reviews") or {}).get("nodes") or []
        if r.get("submittedAt") and r.get("state") != "PENDING" and r["submittedAt"] <= merged
    ]
    kinds = [(review_actor(r.get("author"), author, r.get("body")), r) for r in reviews]
    human = [r for a, r in kinds if a == "human"]
    approvals = [r for r in human if r.get("state") == "APPROVED"]
    threads = (pr.get("reviewThreads") or {}).get("totalCount") or 0
    comments = (pr.get("comments") or {}).get("totalCount") or 0
    merger = base.actor(pr.get("mergedBy"), author)
    last = ((pr.get("lastCommit") or {}).get("nodes") or [{}])[0].get("commit") or {}
    opened = parse_ts(pr["createdAt"])
    return {
        "human_review": bool(human),
        "human_review_loose": any(base.actor(r.get("author"), author) == "human" for r in reviews),
        "human_approval": bool(approvals),
        "approved_silent": bool(approvals) and threads == 0
        and not any((r.get("body") or "").strip() for r in human),
        "changes_requested": any(r.get("state") == "CHANGES_REQUESTED" for r in human),
        "automated_review": any(a == "automated" for a, _ in kinds),
        "self_merged": merger == "author",
        "review_threads": threads,
        "comments": comments,
        "issue_linked": ((pr.get("closingIssuesReferences") or {}).get("totalCount") or 0) > 0,
        "hours_open": round((parse_ts(merged) - opened).total_seconds() / 3600, 2),
        "ci_state": ((last.get("statusCheckRollup") or {}).get("state") or "NONE"),
    }


def _unit_refs(text, own):
    nums = {int(n) for n in RE_HASH_REF.findall(text)} - {own}
    return nums, set(RE_SHA_REF.findall(text.lower()))


class Repo:
    """Joins one repository's PR enumeration and trace into per-PR records."""

    def __init__(self, prs_doc, trace_doc, frame_entry=None):
        self.name = prs_doc["repo"]
        self.fetched_at = prs_doc.get("fetched_at")
        self.prs = {p["number"]: p for p in prs_doc["prs"]}
        self.trace = trace_doc
        self.stars = (frame_entry or {}).get("stars") or prs_doc.get("stars")
        self.commits = trace_doc["commits"]
        self.landed = {int(k): v for k, v in trace_doc["landed"].items()}
        self.commit_pr = {s: n for n, v in self.landed.items() for s in v["shas"]}
        self.groups = {n: group_of(p) for n, p in self.prs.items()}
        self.sha_index = sorted(self.commit_pr)
        self.titles = defaultdict(set)
        for n in self.landed:
            self.titles[norm_title(self.prs[n]["title"])].add(n)
        self.agent_authors = {
            (self.prs[n].get("author") or {}).get("login", "").lower()
            for n, g in self.groups.items() if g["agent_broad"]
        } - {""}
        self.units = {}
        self.unit_of = {}
        for sha, c in self.commits.items():
            key = f"pr:{self.commit_pr[sha]}" if sha in self.commit_pr else f"c:{sha}"
            self.unit_of[sha] = key
            if key not in self.units:
                self.units[key] = self._new_unit(key, sha, c)
            u = self.units[key]
            u["commits"] += 1
            u["churn"] += c["churn"]
            u["files"] += c["files"]
            u["test_files"] += c["test_files"]
            u["first_idx"] = min(u["first_idx"], c["idx"])
        for u in self.units.values():
            u["cls"] = self._classify(u)
        self.events = defaultdict(list)
        # Per unit: tracked PRs and tracked lines it revises, to tell a fix aimed
        # at one PR from a sweeping change that touches many (CONFIRM_MIN_SHARE).
        self.spread_prs = defaultdict(set)
        self.spread_lines = Counter()
        self.spread_lines_ins = Counter()
        for pr, sha, path, kind, n in trace_doc["trace"]["events"]:
            self.events[int(pr)].append((sha, path, kind, n))
            key = self.unit_of.get(sha)
            if key is None:
                continue
            self.spread_lines_ins[key] += n
            if kind != "inserted_within":
                self.spread_prs[key].add(int(pr))
                self.spread_lines[key] += n
        self.tags = sorted(t["idx"] for t in trace_doc.get("tags", []) if t.get("idx") is not None)
        self.releases = sorted(
            r["publishedAt"] for r in prs_doc.get("releases", [])
            if r.get("publishedAt") and not r.get("isDraft")
        )
        self.reverts = self._revert_targets()
        self.fix_refs = self._fix_references()

    def _new_unit(self, key, sha, c):
        if key.startswith("pr:"):
            n = int(key[3:])
            pr = self.prs[n]
            g = self.groups[n]
            author = (pr.get("author") or {}).get("login")
            people = {author.lower()} if author and not is_automation(pr.get("author")) else set()
            if pr.get("mergedBy") and not is_automation(pr["mergedBy"]):
                people.add(pr["mergedBy"]["login"].lower())
            people |= human_logins(pr)
            return {
                "key": key, "number": n, "url": pr["url"], "title": pr["title"],
                "text": "\n".join([pr["title"], pr.get("body") or "", c["message"]]),
                "branch": pr.get("headRefName") or "",
                "labels": [l["name"] for l in (pr.get("labels") or {}).get("nodes") or []],
                "time": pr["mergedAt"], "author": (author or "").lower() or None,
                "bot": g["group"] == "bot", "agent": g["group"] == "agent", "tool": g["tool"],
                "people": people,
                "closing_issues": [
                    x["number"] for x in (pr.get("closingIssuesReferences") or {}).get("nodes") or []
                ],
                "commits": 0, "churn": 0, "files": 0, "test_files": 0, "first_idx": c["idx"],
            }
        login = commit_login(c["an"], c["ae"])
        bot = commit_is_bot(c["an"], c["ae"])
        return {
            "key": key, "number": None, "url": f"https://github.com/{self.name}/commit/{sha}",
            "title": subject(c["message"]), "text": c["message"], "branch": "", "labels": [],
            "time": c["ct"], "author": login, "bot": bot, "agent": bool(RE_OTHER_AI.search(c["message"])),
            "tool": None, "people": {login} if login and not bot else set(), "closing_issues": [],
            "commits": 0, "churn": 0, "files": 0, "test_files": 0, "first_idx": c["idx"],
        }

    def _classify(self, u):
        return unit_class(u["title"], u["branch"], u["labels"], u["bot"] and not u["agent"], u["files"])

    def _sha_owner(self, h):
        i = bisect.bisect_left(self.sha_index, h)
        if i < len(self.sha_index) and self.sha_index[i].startswith(h):
            return self.commit_pr[self.sha_index[i]]
        return None

    def last_idx(self, n):
        shas = (self.landed.get(n) or {}).get("shas") or []
        return max((self.commits[s]["idx"] for s in shas if s in self.commits), default=-1)

    def _earlier(self, targets, unit):
        return {t for t in targets - {unit["number"]} if 0 <= self.last_idx(t) < unit["first_idx"]}

    def _revert_targets(self):
        """{pr: [unit keys]} for revert units that explicitly reference an earlier PR.

        References are the title's #N, "Reverts owner/repo#N", "This reverts
        commit <sha>", or a quoted title matching the latest earlier PR with it.
        """
        out = defaultdict(list)
        for key, u in self.units.items():
            if u["cls"] != "revert":
                continue
            targets = {int(n) for n in RE_HASH_REF.findall(u["title"])}
            targets |= {int(n) for n in RE_REVERTS_PR.findall(u["text"])}
            for h in RE_REVERTS_COMMIT.findall(u["text"]):
                owner = self._sha_owner(h.lower())
                if owner is not None:
                    targets.add(owner)
            m = RE_QUOTED.search(u["title"])
            if m:
                cands = self._earlier(self.titles.get(norm_title(m.group(1)), set()), u)
                if cands:
                    targets.add(max(cands, key=self.last_idx))
            for t in self._earlier(targets, u):
                out[t].append(key)
        return out

    def _fix_references(self):
        """{pr: [unit keys]} for later fix or revert units whose text references the PR."""
        out = defaultdict(list)
        repo = re.escape(self.name.lower())
        same_repo = re.compile(rf"(?:github\.com/{repo}/pull/|\b{repo}#)(\d+)\b", re.I)
        for key, u in self.units.items():
            if u["cls"] not in ("fix", "revert"):
                continue
            nums, shas = _unit_refs(u["text"], u["number"])
            nums |= {int(n) for n in same_repo.findall(u["text"])}
            for h in shas:
                owner = self._sha_owner(h)
                if owner is not None:
                    nums.add(owner)
            for t in self._earlier(nums, u):
                out[t].append(key)
        return out

    def hours_after(self, pr, unit):
        return max(0.0, (parse_ts(unit["time"]) - parse_ts(pr["mergedAt"])).total_seconds() / 3600)

    def records(self):
        added = self.trace["trace"]["added"]
        out = []
        for n, land in sorted(self.landed.items()):
            pr = self.prs[n]
            if not in_window(pr):
                continue
            a = added.get(str(n)) or {"lines": 0, "files": {}}
            out.append(self.record(pr, land, a))
        return out

    def record(self, pr, land, added):
        n = pr["number"]
        g = self.groups[n]
        author = ((pr.get("author") or {}).get("login") or "").lower()
        files = added["files"]
        kinds = Counter()
        for path, k in files.items():
            kinds[path_kind(path)] += k
        last_idx = max(self.commits[s]["idx"] for s in land["shas"])
        rec = {
            "id": pr["id"], "repo": self.name.lower(), "number": n, "url": pr["url"],
            "merged_at": pr["mergedAt"], "fetched_at": self.fetched_at, "group": g["group"], "tool": g["tool"],
            "agent_broad": g["agent_broad"],
            "strict_baseline": g["group"] == "baseline" and not g["agent_broad"]
            and author not in self.agent_authors,
            "stars": self.stars, "star_band": star_band(self.stars),
            "size_band": a11.size_band(pr), "additions": pr.get("additions"),
            "deletions": pr.get("deletions"), "changed_files": pr.get("changedFiles"),
            "land_method": land["method"],
            "tracked_lines": added["lines"], "tracked_code_lines": kinds["code"],
            "tracked_files": len(files),
            "tests_in_diff": any(path_kind(p) == "test" for p in files)
            or any(self.commits[s]["test_files"] for s in land["shas"]),
        }
        rec.update(review_signals(pr))
        revs = defaultdict(lambda: Counter())
        rev_paths = defaultdict(set)
        for sha, path, kind, k in self.events.get(n, []):
            key = self.unit_of.get(sha)
            if key is None:
                continue
            revs[key][kind] += k
            pk = path_kind(path)
            if kind != "inserted_within":
                revs[key][f"{pk}_lines"] += k
            rev_paths[key].add(path)
        for h in HORIZONS:
            rec.update(self._outcomes(pr, rec, revs, rev_paths, h, last_idx))
        return rec

    def _outcomes(self, pr, rec, revs, rev_paths, horizon, last_idx):
        sfx = "" if horizon == HORIZON_DAYS else f"_{horizon}"
        limit = horizon * 24
        n = pr["number"]
        units = {k: self.units[k] for k in revs if self.hours_after(pr, self.units[k]) <= limit}

        def lines(k, kinds=("modified", "deleted")):
            return sum(revs[k][x] for x in kinds)

        reverts = [
            k for k in self.reverts.get(n, []) if self.hours_after(pr, self.units[k]) <= limit
        ]
        fixes = [k for k, u in units.items() if u["cls"] == "fix" and lines(k)]
        fix_ins = [k for k, u in units.items() if u["cls"] == "fix" and lines(k, ("modified", "deleted", "inserted_within"))]
        fix_triv = [k for k, u in units.items() if u["cls"] in ("fix", "fix_trivial") and lines(k)]
        reworked = [k for k, u in units.items() if u["cls"] != "mechanical" and lines(k)]
        referenced = [
            k for k in self.fix_refs.get(n, []) if self.hours_after(pr, self.units[k]) <= limit
            and self.units[k]["first_idx"] > last_idx
        ]
        reverted = bool(reverts)
        ref_set = set(referenced)
        ins_kinds = ("modified", "deleted", "inserted_within")

        def confirmed(keys, kinds=("modified", "deleted"), spread=None, max_hours=CONFIRM_MAX_HOURS):
            spread = self.spread_lines if spread is None else spread
            out = []
            for k in keys:
                k_lines = lines(k, kinds)
                if k in ref_set or (
                    k_lines >= CONFIRM_MIN_LINES and spread[k]
                    and k_lines / spread[k] >= CONFIRM_MIN_SHARE
                    and self.hours_after(pr, self.units[k]) <= max_hours
                ):
                    out.append(k)
            return out

        def order(keys):
            return sorted(set(keys), key=lambda k: self.units[k]["first_idx"])

        fixes_c = confirmed(fixes)
        bad = order(fixes_c + reverts)
        loose = order(fixes + reverts)
        tracked = rec["tracked_lines"]
        out = {
            f"reverted{sfx}": reverted,
            f"fixed_forward{sfx}": bool(fixes_c),
            f"bad_merge{sfx}": bool(bad),
            f"bad_merge_loose{sfx}": bool(loose),
            f"bad_merge_uncapped{sfx}": bool(confirmed(fixes, max_hours=limit)) or reverted,
            f"bad_merge_72h{sfx}": bool(confirmed(fixes, max_hours=FAST_FIX_HOURS)) or reverted,
            f"referenced_fix{sfx}": bool(referenced),
            f"bad_merge_any{sfx}": bool(bad) or bool(referenced),
            f"bad_merge_ins{sfx}": bool(confirmed(fix_ins, ins_kinds, self.spread_lines_ins)) or reverted,
            f"bad_merge_triv{sfx}": bool(confirmed(fix_triv)) or reverted,
            f"bad_merge_code{sfx}": bool([k for k in fixes_c if revs[k]["code_lines"]])
            or (reverted and rec["tracked_code_lines"] > 0),
            f"reworked{sfx}": bool(reworked) or reverted,
            f"fixed_lines{sfx}": sum(lines(k) for k in fixes_c),
            f"reverted_lines{sfx}": sum(lines(k) for k in reverts if k in revs),
            f"churned_lines{sfx}": sum(lines(k) for k in units),
        }
        if horizon != HORIZON_DAYS:
            return out
        revised = out["fixed_lines"] + out["reverted_lines"]
        out["fix_line_share"] = round(revised / tracked, 4) if tracked else None
        out["survival_share"] = round(1 - out["churned_lines"] / tracked, 4) if tracked else None
        out["unit_classes"] = dict(Counter(u["cls"] for k, u in units.items() if lines(k)))
        cost_units = bad or order(referenced)

        def entry(k):
            u = self.units[k]
            k_lines = lines(k) if k in revs else 0
            return {
                "unit": k, "number": u["number"], "url": u["url"], "cls": u["cls"],
                "hours": round(self.hours_after(pr, u), 2), "lines": k_lines,
                "unit_prs": len(self.spread_prs.get(k, ())),
                "unit_share": round(k_lines / self.spread_lines[k], 3) if self.spread_lines[k] else 0.0,
                "explicit_revert": k in reverts, "referenced": k in ref_set,
                "confirmed": k in bad, "churn": u["churn"], "agent": u["agent"],
            }

        cost = [self.units[k] for k in cost_units]
        first = cost[0] if cost else None
        people = set().union(*(u["people"] for u in cost)) if cost else set()
        out.update({
            "fix_units": len(cost),
            "fix_prs": sum(u["number"] is not None for u in cost),
            "fix_commits": sum(u["commits"] for u in cost),
            "fix_churn": sum(u["churn"] for u in cost),
            "fix_people": len(people),
            "fix_by_agent": any(u["agent"] for u in cost),
            "fix_same_author": any(u["author"] and u["author"] == rec_author(pr) for u in cost),
            "fix_touched_tests": any(u["test_files"] for u in cost),
            "fix_closing_issues": sum(len(u["closing_issues"]) for u in cost),
            "hours_to_first_fix": round(self.hours_after(pr, first), 2) if first else None,
            "fast_fix": bool(bad) and self.hours_after(pr, self.units[bad[0]]) <= FAST_FIX_HOURS,
            "released_before_fix": bool(first) and any(
                last_idx <= t < first["first_idx"] for t in self.tags
            ),
            "release_published_between": bool(first) and any(
                parse_ts(pr["mergedAt"]) < parse_ts(t) < parse_ts(first["time"]) for t in self.releases
            ),
            "fixed_paths": sorted(set().union(*(rev_paths[k] for k in cost_units if k in rev_paths)))
            if cost_units else [],
            "fixes": [entry(k) for k in cost_units],
            "fixes_loose": [entry(k) for k in loose],
            "rework_units": [entry(k) for k in order(reworked + reverts)],
        })
        return out


def rec_author(pr):
    return ((pr.get("author") or {}).get("login") or "").lower() or None


def load_repo(repo, frame_entry=None):
    prs_doc = read_json(DATA / "prs" / f"{slug(repo)}.json")
    trace_doc = read_json(DATA / "trace" / f"{slug(repo)}.json")
    if not prs_doc or not trace_doc or trace_doc.get("status") != "ok":
        return None
    return Repo(prs_doc, trace_doc, frame_entry)
