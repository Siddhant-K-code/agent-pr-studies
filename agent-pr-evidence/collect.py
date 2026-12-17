#!/usr/bin/env python3
"""Collect public pull-request data for the agent PR evidence study.

Implements the discovery, sampling, and eligibility rules in PROTOCOL.md.
Uses only the Python standard library and an authenticated `gh` CLI.
Raw responses are cached under data/, which is ignored by Git.

Usage:
    python3 collect.py strata [--target N] [--strata a,b]
    python3 collect.py case-study [--max-repos N]
"""

import argparse
import json
import math
import random
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

SEED = 20261004
WINDOW_START = date(2026, 9, 1)
WINDOW_END = date(2026, 9, 19)
CASE_FIRST_LINK_START = date(2026, 7, 1)
CASE_HISTORY_START = date(2026, 1, 1)
CASE_LOOKBACK_DAYS = 28
PER_REPO_CAP = 5
DEFAULT_TARGET = 300
MAX_SEARCH_PAGES = 10
SEARCH_PAUSE_S = 3.0
GRAPHQL_BATCH = 20

VENDOR_ORGS = {
    o.lower()
    for o in (
        "entireio", "anthropics", "cursor", "getcursor", "openai", "github",
        "cognition-ai", "CognitionAI", "google-labs-code",
        # Deviation 6: vendor-owned or vendor demo/QA organizations found in the pilot.
        "githubnext", "github-early-access", "Cognition-Partner-Workshops",
        "Custom-Devin-Demos", "cursor-qaw",
    )
}

STRATA = {
    "claude": '"Generated with Claude Code"',
    "claude_web": '"claude.ai/code/session"',
    "entire": '"entire.io/gh" -org:entireio',
    "cursor": '"cursor.com/agents"',
    "codex": '"chatgpt.com/codex"',
    "copilot": "author:app/copilot-swe-agent",
    "devin": "author:app/devin-ai-integration",
}

# Candidate AI-review accounts. Accounts typed as Bot are automated regardless.
AI_REVIEW_LOGINS = {
    "copilot-pull-request-reviewer", "copilot", "copilot-swe-agent",
    "coderabbitai", "greptile-apps", "cursor", "bugbot", "claude",
    "gemini-code-assist", "sourcery-ai", "qodo-merge", "qodo-merge-pro",
    "ellipsis-dev", "korbit-ai", "codeant-ai", "graphite-app",
    "chatgpt-codex-connector", "devin-ai-integration",
}

# --- Classification -------------------------------------------------------

RE_CLAUDE = re.compile(
    r"Generated with \[?Claude Code|claude\.com/claude-code|claude\.ai/code"
    r"|Co-Authored-By:\s*Claude",
    re.I,
)
RE_CURSOR_BODY = re.compile(r"cursor\.com/agents|CURSOR_AGENT_PR_BODY_BEGIN", re.I)
RE_CURSOR_TRAILER = re.compile(r"cursoragent@cursor\.com", re.I)
RE_CODEX = re.compile(r"chatgpt\.com/codex/(?:cloud/)?tasks/", re.I)
RE_JULES = re.compile(r"jules\.google\.com", re.I)
RE_ENTIRE_TRAIL = re.compile(r"entire\.io/gh/[^\s)\"'<>]+/trails/", re.I)
RE_ENTIRE_SECTION = re.compile(
    r"<!--\s*entire-checkpoints:start\s*-->(.*?)<!--\s*entire-checkpoints:end\s*-->",
    re.S | re.I,
)
RE_ENTIRE_TRAILER = re.compile(r"^Entire-Checkpoint:", re.I | re.M)
RE_LINKS = [
    RE_ENTIRE_TRAIL,
    re.compile(r"claude\.ai/code/session_", re.I),
    re.compile(r"cursor\.com/agents", re.I),
    RE_CODEX,
    re.compile(r"app\.devin\.ai/sessions/", re.I),
    re.compile(r"jules\.google\.com/session/", re.I),
    re.compile(r"^Agent-Logs-Url:", re.I | re.M),
    RE_ENTIRE_TRAILER,
]

STRATUM_BODY_MARKERS = {
    "claude": re.compile(r"Generated with \[?Claude Code", re.I),
    "claude_web": re.compile(r"claude\.ai/code/session_", re.I),
    "entire": RE_ENTIRE_TRAIL,
    "cursor": re.compile(r"cursor\.com/agents", re.I),
    "codex": RE_CODEX,
}


def is_copilot_login(login):
    return (login or "").lower().removesuffix("[bot]") in {"copilot", "copilot-swe-agent"}


def is_devin_login(login):
    return (login or "").lower().removesuffix("[bot]") == "devin-ai-integration"


def stratum_confirms(stratum, body, author_login):
    if stratum == "copilot":
        return is_copilot_login(author_login)
    if stratum == "devin":
        return is_devin_login(author_login)
    return bool(STRATUM_BODY_MARKERS[stratum].search(body or ""))


def entire_section_populated(text):
    for m in RE_ENTIRE_SECTION.finditer(text or ""):
        section = m.group(1)
        if "no entire checkpoints found" in section.lower():
            continue
        if re.search(r"entire\.io|^\s*[-*]\s+\S", section, re.M | re.I):
            return True
    return False


def has_session_link(text):
    text = text or ""
    return any(r.search(text) for r in RE_LINKS) or entire_section_populated(text)


def commit_messages(pr):
    return [
        (n.get("commit") or {}).get("message") or ""
        for n in ((pr.get("commits") or {}).get("nodes") or [])
    ]


def classify(pr):
    """Return tool, entire, body_link, any_link for a GraphQL PR node."""
    body = pr.get("body") or ""
    commits = "\n\n".join(commit_messages(pr))
    author = (pr.get("author") or {}).get("login")
    if is_copilot_login(author):
        tool = "copilot"
    elif is_devin_login(author):
        tool = "devin"
    elif RE_CURSOR_BODY.search(body) or RE_CURSOR_TRAILER.search(commits):
        tool = "cursor"
    elif RE_CODEX.search(body):
        tool = "codex"
    elif RE_JULES.search(body):
        tool = "jules"
    elif RE_CLAUDE.search(body) or RE_CLAUDE.search(commits):
        tool = "claude"
    else:
        tool = None
    entire = bool(
        RE_ENTIRE_TRAIL.search(body)
        or RE_ENTIRE_SECTION.search(body)
        or RE_ENTIRE_TRAILER.search(commits)
    )
    body_link = has_session_link(body)
    any_link = body_link or has_session_link(commits)
    return {"tool": tool, "entire": entire, "body_link": body_link, "any_link": any_link}


def eligibility(pr):
    """Return (eligible, reason, primary)."""
    repo = pr.get("repository") or {}
    owner = ((repo.get("owner") or {}).get("login") or "").lower()
    if repo.get("isPrivate"):
        return False, "private", False
    if repo.get("isArchived"):
        return False, "archived", False
    if repo.get("isFork"):
        return False, "fork", False
    if owner in VENDOR_ORGS:
        return False, "vendor", False
    if pr.get("isDraft"):
        return False, "draft", False
    if classify(pr)["tool"] is None and not classify(pr)["entire"]:
        return False, "no_marker", False
    primary = ((repo.get("assignableUsers") or {}).get("totalCount") or 0) >= 2
    return True, "ok", primary


# --- GitHub access --------------------------------------------------------


def partial_not_found(stdout):
    """GraphQL data where every error is a deleted or inaccessible node."""
    try:
        res = json.loads(stdout)
    except (json.JSONDecodeError, TypeError):
        return None
    errors = res.get("errors") or []
    if res.get("data") and errors and all(e.get("type") == "NOT_FOUND" for e in errors):
        return res
    return None


def gh(args, stdin=None, retries=6):
    delay = 30
    for attempt in range(retries):
        proc = subprocess.run(
            ["gh", *args], input=stdin, capture_output=True, text=True
        )
        if proc.returncode == 0:
            return json.loads(proc.stdout)
        partial = partial_not_found(proc.stdout)
        if partial is not None:
            return partial
        err = (proc.stderr or proc.stdout)[-400:]
        print(f"  gh error (attempt {attempt + 1}): {err.strip()}", file=sys.stderr)
        time.sleep(delay)
        delay = min(delay * 2, 300)
    raise RuntimeError(f"gh failed: {args[:4]}")


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else None


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True))
    tmp.replace(path)


def slim_item(item):
    return {
        "node_id": item["node_id"],
        "url": item["html_url"],
        "repo": item["repository_url"].split("/repos/", 1)[1],
        "created_at": item["created_at"],
        "author": (item.get("user") or {}).get("login"),
        "draft": item.get("draft", False),
        "body": item.get("body") or "",
    }


def search(query, page, cache_path, order="desc"):
    cached = read_json(cache_path)
    if cached is not None:
        return cached
    started = time.monotonic()
    res = gh([
        "api", "-X", "GET", "search/issues",
        "-f", f"q={query}", "-f", "sort=created", "-f", f"order={order}",
        "-f", "per_page=100", "-f", f"page={page}",
    ])
    out = {
        "query": query,
        "page": page,
        "total_count": res.get("total_count", 0),
        "incomplete_results": res.get("incomplete_results", False),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": [slim_item(i) for i in res.get("items", [])],
    }
    write_json(cache_path, out)
    time.sleep(max(0.0, SEARCH_PAUSE_S - (time.monotonic() - started)))
    return out


PR_FIELDS = """
... on PullRequest {
  id url number createdAt mergedAt closedAt isDraft state body
  author { login __typename }
  mergedBy { login __typename }
  repository {
    nameWithOwner isFork isArchived isPrivate stargazerCount
    owner { login }
    assignableUsers { totalCount }
  }
  reviews(first: 50) { totalCount nodes { author { login __typename } state submittedAt } }
  comments(first: 50) { totalCount nodes { author { login __typename } createdAt } }
  reviewThreads(first: 30) {
    nodes { comments(first: 5) { nodes { author { login __typename } createdAt } } }
  }
  commits(first: 100) { totalCount nodes { commit { message } } }
}
"""
PR_QUERY = (
    "query($ids: [ID!]!) { nodes(ids: $ids) { %s } rateLimit { cost remaining resetAt } }"
    % PR_FIELDS
)


def pr_path(node_id):
    return DATA / "pr" / f"{node_id}.json"


def fetch_prs(node_ids):
    """Fetch and cache PR nodes. Returns {node_id: pr or None}."""
    out, missing = {}, []
    for nid in node_ids:
        cached = read_json(pr_path(nid))
        if cached is not None:
            out[nid] = cached.get("pr")
        else:
            missing.append(nid)
    for i in range(0, len(missing), GRAPHQL_BATCH):
        chunk = missing[i:i + GRAPHQL_BATCH]
        payload = json.dumps({"query": PR_QUERY, "variables": {"ids": chunk}})
        res = gh(["api", "graphql", "--input", "-"], stdin=payload)
        nodes = (res.get("data") or {}).get("nodes") or [None] * len(chunk)
        fetched_at = datetime.now(timezone.utc).isoformat()
        for nid, node in zip(chunk, nodes):
            write_json(pr_path(nid), {"fetched_at": fetched_at, "pr": node})
            out[nid] = node
        rl = (res.get("data") or {}).get("rateLimit") or {}
        if rl.get("remaining", 5000) < 200:
            reset = datetime.fromisoformat(rl["resetAt"].replace("Z", "+00:00"))
            wait = max(0, (reset - datetime.now(timezone.utc)).total_seconds()) + 5
            print(f"  GraphQL budget low; sleeping {wait:.0f}s", file=sys.stderr)
            time.sleep(wait)
    return out


# --- Strata ---------------------------------------------------------------


def days(start, end):
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def slice_pages(stratum, query, key, cache_dir):
    """Page 1 plus one seeded random page from 2..10 for one search slice."""
    first = search(query, 1, cache_dir / f"{key}_p1.json")
    pages = [first]
    n_pages = min(MAX_SEARCH_PAGES, math.ceil(min(first["total_count"], 1000) / 100))
    if n_pages >= 2:
        page = random.Random(f"{SEED}:{stratum}:{key}").randint(2, n_pages)
        pages.append(search(query, page, cache_dir / f"{key}_p{page}.json"))
    return first, pages


def discover(stratum):
    """Return confirmed candidate search items for one stratum, deduplicated."""
    marker = STRATA[stratum]
    candidates = {}
    cache_dir = DATA / "search" / stratum
    for d in days(WINDOW_START, WINDOW_END):
        day = d.isoformat()
        day_query = f"is:pr {marker} created:{day}..{day}"
        first = search(day_query, 1, cache_dir / f"{day}_p1.json")
        if first["total_count"] <= 1000:
            _, pages = slice_pages(stratum, day_query, day, cache_dir)
        else:
            # Deviation 1: newest-first pages only reach the last minutes of a busy
            # day, so busy days query one seeded random hour in each six-hour block.
            pages = []
            hour_rng = random.Random(f"{SEED}:{stratum}:{day}:hours")
            for block in range(0, 24, 6):
                h = block + hour_rng.randint(0, 5)
                window = f"{day}T{h:02d}:00:00Z..{day}T{h:02d}:59:59Z"
                _, sp = slice_pages(
                    stratum, f"is:pr {marker} created:{window}", f"{day}T{h:02d}", cache_dir
                )
                pages.extend(sp)
        for res in pages:
            for item in res["items"]:
                if item["repo"].split("/")[0].lower() in VENDOR_ORGS:
                    continue
                if not stratum_confirms(stratum, item["body"], item["author"]):
                    continue
                candidates[item["node_id"]] = item
    ordered = sorted(candidates.values(), key=lambda i: i["node_id"])
    random.Random(f"{SEED}:{stratum}").shuffle(ordered)
    return ordered


def sample_stratum(stratum, target):
    candidates = discover(stratum)
    print(f"[{stratum}] {len(candidates)} confirmed candidates", file=sys.stderr)
    kept_per_repo = Counter()
    visited, primary_count = [], 0
    fetched = set()
    i = 0
    while i < len(candidates) and primary_count < target:
        cand = candidates[i]
        repo = cand["repo"].lower()
        if kept_per_repo[repo] >= PER_REPO_CAP:
            visited.append({"node_id": cand["node_id"], "status": "repo_cap"})
            i += 1
            continue
        if cand["node_id"] not in fetched:
            batch = []
            for c in candidates[i:]:
                if len(batch) >= GRAPHQL_BATCH:
                    break
                if c["node_id"] not in fetched and kept_per_repo[c["repo"].lower()] < PER_REPO_CAP:
                    batch.append(c["node_id"])
            fetch_prs(batch)
            fetched.update(batch)
        pr = (read_json(pr_path(cand["node_id"])) or {}).get("pr")
        if pr is None:
            visited.append({"node_id": cand["node_id"], "status": "missing"})
        elif not stratum_confirms(stratum, pr.get("body"), (pr.get("author") or {}).get("login")):
            visited.append({"node_id": cand["node_id"], "status": "marker_removed"})
        else:
            ok, reason, primary = eligibility(pr)
            visited.append({"node_id": cand["node_id"], "status": reason, "primary": primary})
            if ok:
                kept_per_repo[repo] += 1
                primary_count += int(primary)
        i += 1
    result = {
        "stratum": stratum,
        "query": STRATA[stratum],
        "target": target,
        "candidates": len(candidates),
        "visited": visited,
        "eligible": sum(v["status"] == "ok" for v in visited),
        "primary": primary_count,
        "exhausted": primary_count < target,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    write_json(DATA / "strata" / f"{stratum}.json", result)
    print(
        f"[{stratum}] visited {len(visited)}, eligible {result['eligible']}, "
        f"primary {primary_count}{' (exhausted)' if result['exhausted'] else ''}",
        file=sys.stderr,
    )
    return result


# --- Case study -----------------------------------------------------------


def month_slices(start, end, step_days=14):
    d = start
    while d <= end:
        e = min(end, d + timedelta(days=step_days - 1))
        yield d, e
        d = e + timedelta(days=1)


def search_all(query, cache_dir, order="asc"):
    items, page = [], 1
    while page <= MAX_SEARCH_PAGES:
        res = search(query, page, cache_dir / f"p{page}.json", order=order)
        items.extend(res["items"])
        if page * 100 >= min(res["total_count"], 1000):
            if res["total_count"] > 1000:
                print(f"  warning: {query!r} has {res['total_count']} results", file=sys.stderr)
            break
        page += 1
    return items


def case_study(max_repos=None):
    first_link = {}
    for s, e in month_slices(CASE_HISTORY_START, WINDOW_END):
        q = f'is:pr "entire.io/gh" -org:entireio created:{s.isoformat()}..{e.isoformat()}'
        for item in search_all(q, DATA / "search" / "case_links" / s.isoformat()):
            if not RE_ENTIRE_TRAIL.search(item["body"]):
                continue
            repo = item["repo"]
            if repo.split("/")[0].lower() in VENDOR_ORGS:
                continue
            created = item["created_at"]
            if repo not in first_link or created < first_link[repo]:
                first_link[repo] = created
    repos = sorted(
        r for r, t in first_link.items()
        if CASE_FIRST_LINK_START.isoformat() <= t[:10] <= WINDOW_END.isoformat()
    )
    print(f"[case] {len(repos)} repos with first trail link in window", file=sys.stderr)
    if max_repos:
        repos = repos[:max_repos]
    out = {}
    for repo in repos:
        first = datetime.fromisoformat(first_link[repo].replace("Z", "+00:00"))
        start = (first - timedelta(days=CASE_LOOKBACK_DAYS)).date()
        q = f"repo:{repo} is:pr created:{start.isoformat()}..{WINDOW_END.isoformat()}"
        slug = repo.replace("/", "__")
        items = search_all(q, DATA / "search" / "case_repos" / slug)
        ids = sorted({i["node_id"] for i in items})
        fetch_prs(ids)
        out[repo] = {"first_link": first_link[repo], "window_start": start.isoformat(), "prs": ids}
        print(f"[case] {repo}: {len(ids)} PRs", file=sys.stderr)
    write_json(DATA / "case_study.json", {
        "repos": out,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    })


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("strata")
    s.add_argument("--target", type=int, default=DEFAULT_TARGET)
    s.add_argument("--strata", default=",".join(STRATA))
    c = sub.add_parser("case-study")
    c.add_argument("--max-repos", type=int)
    args = ap.parse_args()
    if args.cmd == "strata":
        for name in args.strata.split(","):
            sample_stratum(name.strip(), args.target)
    else:
        case_study(args.max_repos)


if __name__ == "__main__":
    main()
