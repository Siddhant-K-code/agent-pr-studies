#!/usr/bin/env python3
"""Collect data for the November 2026 reviewability-proxy study.

Implements PROTOCOL-2026-11.md. Reuses discovery, search, caching, and
eligibility from collect.py, pointed at the new window, seed, and data
directory. collect.py itself is not modified, so the October study stays
reproducible.

Usage:
    python3 collect_2026_11.py [--target N] [--strata a,b]
"""

import argparse
import json
import sys
import time
from collections import Counter
from datetime import date, datetime, timezone

import collect

SEED = 20261109
WINDOW_START = date(2026, 10, 1)
WINDOW_END = date(2026, 10, 25)
DATA = collect.ROOT / "data" / "2026-11"
SCREEN_BATCH = 50
FULL_BATCH = 10


def configure():
    """Point collect.py's discovery and search cache at this study."""
    collect.SEED = SEED
    collect.WINDOW_START = WINDOW_START
    collect.WINDOW_END = WINDOW_END
    collect.DATA = DATA
    # Slower than October's 3 s to stay under GitHub's secondary search limit.
    collect.SEARCH_PAUSE_S = 5.0


SCREEN_QUERY = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on PullRequest {
      id url createdAt isDraft body
      author { login __typename }
      repository {
        nameWithOwner isFork isArchived isPrivate
        owner { login }
        assignableUsers { totalCount }
      }
    }
  }
  rateLimit { cost remaining resetAt }
}
"""

FULL_QUERY = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on PullRequest {
      id url number createdAt mergedAt closedAt isDraft state body lastEditedAt
      additions deletions changedFiles
      author { login __typename }
      mergedBy { login __typename }
      repository {
        nameWithOwner isFork isArchived isPrivate stargazerCount
        owner { login }
        assignableUsers { totalCount }
      }
      closingIssuesReferences(first: 5) { totalCount }
      reviews(first: 30) { totalCount nodes { author { login __typename } state submittedAt } }
      comments(first: 50) { totalCount nodes { author { login __typename } createdAt } }
      reviewThreads(first: 20) {
        totalCount
        nodes { comments(first: 5) { nodes { author { login __typename } createdAt } } }
      }
      commits(first: 100) { totalCount nodes { commit { message committedDate } } }
      files(first: 100) { totalCount nodes { path } }
    }
  }
  rateLimit { cost remaining resetAt }
}
"""


def screen_path(node_id):
    return DATA / "screen" / f"{node_id}.json"


def full_path(node_id):
    return DATA / "pr" / f"{node_id}.json"


def wait_for_budget(res):
    rl = (res.get("data") or {}).get("rateLimit") or {}
    if rl.get("remaining", 5000) < 300:
        reset = datetime.fromisoformat(rl["resetAt"].replace("Z", "+00:00"))
        wait = max(0, (reset - datetime.now(timezone.utc)).total_seconds()) + 5
        print(f"  GraphQL budget low; sleeping {wait:.0f}s", file=sys.stderr)
        time.sleep(wait)


def fetch(node_ids, query, path_fn, batch):
    """Fetch and cache PR nodes with one query. Returns {node_id: pr or None}."""
    out, missing = {}, []
    for nid in node_ids:
        cached = collect.read_json(path_fn(nid))
        if cached is not None:
            out[nid] = cached.get("pr")
        else:
            missing.append(nid)
    for i in range(0, len(missing), batch):
        chunk = missing[i:i + batch]
        payload = json.dumps({"query": query, "variables": {"ids": chunk}})
        res = collect.gh(["api", "graphql", "--input", "-"], stdin=payload)
        nodes = (res.get("data") or {}).get("nodes") or [None] * len(chunk)
        fetched_at = datetime.now(timezone.utc).isoformat()
        for nid, node in zip(chunk, nodes):
            collect.write_json(path_fn(nid), {"fetched_at": fetched_at, "pr": node})
            out[nid] = node
        wait_for_budget(res)
    return out


def sample_stratum(stratum, target):
    candidates = collect.discover(stratum)
    print(f"[{stratum}] {len(candidates)} confirmed candidates", file=sys.stderr)
    kept_per_repo = Counter()
    visited, primary_ids = [], []
    i = 0
    while i < len(candidates) and len(primary_ids) < target:
        window = candidates[i:i + SCREEN_BATCH]
        fetch(
            [c["node_id"] for c in window if kept_per_repo[c["repo"].lower()] < collect.PER_REPO_CAP],
            SCREEN_QUERY, screen_path, SCREEN_BATCH,
        )
        for cand in window:
            if len(primary_ids) >= target:
                break
            i += 1
            repo = cand["repo"].lower()
            if kept_per_repo[repo] >= collect.PER_REPO_CAP:
                visited.append({"node_id": cand["node_id"], "status": "repo_cap"})
                continue
            pr = fetch([cand["node_id"]], SCREEN_QUERY, screen_path, 1)[cand["node_id"]]
            if pr is None:
                visited.append({"node_id": cand["node_id"], "status": "missing"})
                continue
            author = (pr.get("author") or {}).get("login")
            if not collect.stratum_confirms(stratum, pr.get("body"), author):
                visited.append({"node_id": cand["node_id"], "status": "marker_removed"})
                continue
            ok, reason, primary = collect.eligibility(pr)
            visited.append({"node_id": cand["node_id"], "status": reason, "primary": primary})
            if ok:
                kept_per_repo[repo] += 1
                if primary:
                    primary_ids.append(cand["node_id"])
    fetch(primary_ids, FULL_QUERY, full_path, FULL_BATCH)
    result = {
        "stratum": stratum,
        "query": collect.STRATA[stratum],
        "target": target,
        "candidates": len(candidates),
        "visited": visited,
        "eligible": sum(v["status"] == "ok" for v in visited),
        "primary": len(primary_ids),
        "primary_ids": primary_ids,
        "exhausted": len(primary_ids) < target,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    collect.write_json(DATA / "strata" / f"{stratum}.json", result)
    print(
        f"[{stratum}] visited {len(visited)}, eligible {result['eligible']}, "
        f"primary {len(primary_ids)}{' (exhausted)' if result['exhausted'] else ''}",
        file=sys.stderr,
    )
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", type=int, default=collect.DEFAULT_TARGET)
    ap.add_argument("--strata", default=",".join(collect.STRATA))
    args = ap.parse_args()
    configure()
    for name in args.strata.split(","):
        sample_stratum(name.strip(), args.target)


if __name__ == "__main__":
    main()
