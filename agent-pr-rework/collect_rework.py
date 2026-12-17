"""Collection for the agent PR rework study. See PROTOCOL.md and README.md.

Stages, each resumable from the cache under data/:

  frame    Nominate repositories from cached agent PR pools, look them up on
           GitHub, apply the eligibility filters, and fix a seeded visit order.
  collect  Visit repositories in that order. For each: enumerate merged PRs,
           apply the frame rule, clone the default branch, map commits to PRs,
           and trace every line the in-window PRs added. Stops once
           FRAME_TARGET repositories are included.
  details  Fetch review threads, changed files, and closing issues for each
           bad merge and the units that revised it.

Raw responses, clones, and traces stay under data/, which is gitignored.
"""

import argparse
import json
import os
import shutil
import subprocess
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

import linetrace as lt
import rework as rw

collect = rw.collect

EVIDENCE_DATA = rw.ROOT.parent / "agent-pr-evidence" / "data"
DEFAULT_POOLS = (EVIDENCE_DATA / "search", EVIDENCE_DATA / "2026-11" / "search")
FRAME = rw.DATA / "frame.json"
LOOKUPS = rw.DATA / "frame" / "lookups.json"
INDEX = rw.DATA / "collect.json"
CLONES = rw.DATA / "clones"
LOOKUP_BATCH = 100
DETAILS_BATCH = 20
CLONE_TIMEOUT_S = 3600
MESSAGE_MAX = 4000
REVIEW_BODY_MAX = 500
RELEASES_MAX = 100
PAGE_SIZES = (50, 25, 10)
GIT_ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true")

_print_lock = threading.Lock()


def log(*parts):
    with _print_lock:
        print(*parts, flush=True)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- frame ---------------------------------------------------------------

LOOKUP_FIELDS = (
    "nameWithOwner stargazerCount isFork isArchived isPrivate isMirror pushedAt diskUsage "
    "primaryLanguage { name } owner { login __typename } defaultBranchRef { name }"
)
FILTER_ORDER = (
    "not_found", "private", "vendor", "fork", "mirror", "archived", "stars", "inactive",
    "no_branch", "too_large",
)


def read_pools(pools):
    """Confirmed agent PR items per repository across the cached search pools."""
    repos = defaultdict(lambda: {"items": set(), "strata": set(), "pools": set()})
    stats = Counter()
    for i, pool in enumerate(pools):
        pool = Path(pool)
        if not pool.is_dir():
            raise SystemExit(f"pool not found: {pool} (run the agent-pr-evidence discovery first)")
        for stratum in sorted(collect.STRATA):
            for path in sorted((pool / stratum).glob("*.json")):
                for item in (rw.read_json(path) or {}).get("items") or []:
                    stats["items"] += 1
                    if not collect.stratum_confirms(stratum, item.get("body"), item.get("author")):
                        stats["unconfirmed"] += 1
                        continue
                    repo = item.get("repo") or ""
                    if not rw.RE_REPO.match(repo):
                        stats["bad_name"] += 1
                        continue
                    if repo.split("/")[0].lower() in collect.VENDOR_ORGS:
                        stats["vendor"] += 1
                        continue
                    r = repos[repo.lower()]
                    r["name"] = repo
                    r["items"].add(item.get("node_id") or item.get("url"))
                    r["strata"].add(stratum)
                    r["pools"].add(i)
                    stats["confirmed"] += 1
    return repos, stats


def _lookup_query(names):
    parts = []
    for i, name in enumerate(names):
        owner, repo = name.split("/", 1)
        parts.append(
            f"r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(repo)}) {{ {LOOKUP_FIELDS} }}"
        )
    return "query {\n" + "\n".join(parts) + "\nrateLimit { cost remaining resetAt }\n}"


def lookup(names):
    """{name: node or None}; splits a failing batch so one bad name cannot block it."""
    try:
        res = rw.graphql(_lookup_query(names), retries=2)
    except rw.GraphQLError as err:
        if len(names) == 1:
            log(f"  lookup failed for {names[0]}: {str(err)[:120]}")
            return {names[0]: {"error": str(err)[:200]}}
        mid = len(names) // 2
        return {**lookup(names[:mid]), **lookup(names[mid:])}
    data = res.get("data") or {}
    return {name: data.get(f"r{i}") for i, name in enumerate(names)}


def filter_reason(node):
    if not node or node.get("error"):
        return "not_found"
    if node.get("isPrivate"):
        return "private"
    if (node.get("owner") or {}).get("login", "").lower() in collect.VENDOR_ORGS:
        return "vendor"
    if node.get("isFork"):
        return "fork"
    if node.get("isMirror"):
        return "mirror"
    if node.get("isArchived"):
        return "archived"
    if (node.get("stargazerCount") or 0) < rw.MIN_STARS:
        return "stars"
    if (node.get("pushedAt") or "") < rw.PUSHED_SINCE:
        return "inactive"
    if not node.get("defaultBranchRef"):
        return "no_branch"
    if (node.get("diskUsage") or 0) > rw.MAX_DISK_KB:
        return "too_large"
    return None


def frame_entry(node, items=0, strata=()):
    stars = node.get("stargazerCount") or 0
    return {
        "repo": node["nameWithOwner"],
        "stars": stars,
        "star_band": rw.star_band(stars),
        "pushed_at": node.get("pushedAt"),
        "disk_kb": node.get("diskUsage"),
        "language": (node.get("primaryLanguage") or {}).get("name"),
        "owner_type": (node.get("owner") or {}).get("__typename"),
        "default_branch": (node.get("defaultBranchRef") or {}).get("name"),
        "items": items,
        "strata": sorted(strata),
        "visit_key": rw.visit_key(node["nameWithOwner"]),
    }


def build_frame(args):
    pools = [Path(p) for p in (args.pool or DEFAULT_POOLS)]
    repos, pool_stats = read_pools(pools)
    nominated = sorted(
        (r for r in repos.values() if len(r["items"]) >= args.min_items), key=lambda r: r["name"].lower()
    )
    log(f"pools: {dict(pool_stats)}; {len(repos)} repos, {len(nominated)} with >= {args.min_items} items")
    cache = rw.read_json(LOOKUPS) or {}
    todo = [r["name"] for r in nominated if r["name"] not in cache]
    if args.limit:
        todo = todo[: args.limit * LOOKUP_BATCH]
    for start in range(0, len(todo), LOOKUP_BATCH):
        cache.update(lookup(todo[start:start + LOOKUP_BATCH]))
        rw.write_json(LOOKUPS, cache)
        log(f"  looked up {min(start + LOOKUP_BATCH, len(todo))}/{len(todo)}")
    reasons = Counter()
    eligible = {}
    for r in nominated:
        if r["name"] not in cache:
            reasons["not_looked_up"] += 1
            continue
        node = cache[r["name"]]
        why = filter_reason(node)
        if why:
            reasons[why] += 1
            continue
        key = node["nameWithOwner"].lower()
        if key in eligible:  # a renamed repository nominated under two names
            prev = eligible[key]
            prev["items"] += len(r["items"])
            prev["strata"] = sorted(set(prev["strata"]) | r["strata"])
            reasons["duplicate"] += 1
            continue
        eligible[key] = frame_entry(node, len(r["items"]), r["strata"])
    order = sorted(eligible.values(), key=lambda e: e["visit_key"])
    doc = {
        "built_at": now_iso(),
        "params": {
            "seed": rw.SEED, "min_items": args.min_items, "min_stars": rw.MIN_STARS,
            "pushed_since": rw.PUSHED_SINCE, "max_disk_kb": rw.MAX_DISK_KB,
        },
        "pools": [str(p) for p in pools],
        "pool_stats": dict(pool_stats),
        "repos_in_pools": len(repos),
        "nominated": len(nominated),
        "filtered": {k: reasons[k] for k in (*FILTER_ORDER, "duplicate", "not_looked_up") if reasons[k]},
        "eligible": order,
    }
    rw.write_json(FRAME, doc)
    bands = Counter(e["star_band"] for e in order)
    log(f"wrote {FRAME}: {len(order)} eligible {dict(bands)}; filtered {doc['filtered']}")


# --- collect: PR enumeration ---------------------------------------------

PR_FIELDS = """
id number url title body createdAt mergedAt updatedAt baseRefName headRefName
isCrossRepository additions deletions changedFiles authorAssociation
author { login __typename } mergedBy { login __typename } mergeCommit { oid }
labels(first: 10) { nodes { name } }
closingIssuesReferences(first: 5) { totalCount nodes { number } }
comments { totalCount } reviewThreads { totalCount }
reviews(first: 20) { nodes { author { login __typename } state submittedAt body } }
commits(first: 20) { totalCount nodes { commit { oid message committedDate } } }
lastCommit: commits(last: 1) { nodes { commit { message statusCheckRollup { state } } } }
"""
PRS_QUERY = """
query($owner: String!, $name: String!, $first: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(states: MERGED, first: $first, after: $after,
                 orderBy: {field: UPDATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes { %s }
    }
  }
  rateLimit { cost remaining resetAt }
}
""" % PR_FIELDS
RELEASES_QUERY = """
query($owner: String!, $name: String!, $first: Int!) {
  repository(owner: $owner, name: $name) {
    releases(first: $first, orderBy: {field: CREATED_AT, direction: DESC}) {
      nodes { tagName publishedAt createdAt isDraft isPrerelease tagCommit { oid } }
    }
  }
  rateLimit { cost remaining resetAt }
}
"""


def slim_pr(pr):
    for r in (pr.get("reviews") or {}).get("nodes") or []:
        if r.get("body") and len(r["body"]) > REVIEW_BODY_MAX:
            r["body"] = r["body"][:REVIEW_BODY_MAX]
    return pr


def _pages(repo, stop_before, max_pages, stats):
    """Yield merged PR nodes by updatedAt, newest first, until updatedAt < stop_before."""
    owner, name = repo.split("/", 1)
    after, sizes = None, list(PAGE_SIZES)
    stats.update(pages=0, cost=0, min_page=sizes[0], truncated=False)
    while True:
        try:
            res = rw.graphql(PRS_QUERY, {"owner": owner, "name": name, "first": sizes[0], "after": after}, retries=2)
        except rw.GraphQLError:
            if len(sizes) == 1:
                raise
            sizes.pop(0)
            stats["min_page"] = sizes[0]
            continue
        data = res.get("data") or {}
        if not data.get("repository"):
            raise RuntimeError("repository not found")
        conn = data["repository"]["pullRequests"]
        stats["pages"] += 1
        stats["cost"] += ((data.get("rateLimit") or {}).get("cost") or 0)
        done = False
        for pr in conn["nodes"]:
            if not pr:
                continue
            if pr["updatedAt"] < stop_before:
                done = True
                break
            yield pr
        if done or not conn["pageInfo"]["hasNextPage"]:
            return
        if stats["pages"] >= max_pages:
            stats["truncated"] = True
            return
        after = conn["pageInfo"]["endCursor"]


def fetch_prs(entry):
    repo = entry["repo"]
    started = now_iso()
    prs, stats = {}, {}
    for pr in _pages(repo, rw.WINDOW_START, rw.MAX_PR_PAGES, stats):
        if (pr.get("mergedAt") or "") >= rw.CLONE_SINCE:
            prs[pr["number"]] = slim_pr(pr)
    # Items updated during enumeration move to the top and can be skipped; re-read them.
    refreshed = 0
    for pr in _pages(repo, started, 10, {}):
        if (pr.get("mergedAt") or "") >= rw.CLONE_SINCE:
            refreshed += pr["number"] not in prs
            prs[pr["number"]] = slim_pr(pr)
    owner, name = repo.split("/", 1)
    res = rw.graphql(RELEASES_QUERY, {"owner": owner, "name": name, "first": RELEASES_MAX}, retries=2)
    releases = (((res.get("data") or {}).get("repository") or {}).get("releases") or {}).get("nodes") or []
    doc = {
        "repo": repo,
        "fetched_at": started,
        "default_branch": entry["default_branch"],
        "stars": entry.get("stars"),
        "prs": [prs[n] for n in sorted(prs)],
        "releases": [r for r in releases if r and (r.get("createdAt") or "") >= rw.CLONE_SINCE],
        "releases_truncated": len(releases) >= RELEASES_MAX
        and all((r or {}).get("createdAt", "") >= rw.WINDOW_START for r in releases),
        "pages": stats.get("pages", 0),
        "cost": stats.get("cost", 0),
        "min_page": stats.get("min_page"),
        "truncated": stats.get("truncated", False),
        "refreshed": refreshed,
    }
    doc["frame_counts"] = rw.frame_counts(doc)
    doc["frame_reasons"] = rw.frame_rule(doc["frame_counts"]) + (["truncated"] if doc["truncated"] else [])
    return doc


# --- collect: clone and trace --------------------------------------------


def run(cmd, timeout):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=GIT_ENV)
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {proc.stderr.strip()[-300:]}")
    return proc.stdout


def clone(repo, branch, dest):
    tmp = dest.with_name(dest.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    run(
        ["git", "clone", "-q", "--bare", "--single-branch", "--branch", branch,
         f"--shallow-since={rw.CLONE_SINCE}", f"https://github.com/{repo}.git", str(tmp)],
        CLONE_TIMEOUT_S,
    )
    tmp.rename(dest)


def shallow_cut(git_dir, sha):
    path = Path(git_dir) / "shallow"
    return path.exists() and sha in path.read_text().split()


def deepen(git_dir, branch, steps):
    run(
        ["git", f"--git-dir={git_dir}", "fetch", "-q", "--update-head-ok", f"--deepen={steps}", "origin",
         f"+refs/heads/{branch}:refs/heads/{branch}"],
        CLONE_TIMEOUT_S,
    )


def tags_on(git_dir, pos):
    out = lt.git(git_dir, "for-each-ref", "refs/tags", "--format=%(refname:short)%09%(objectname)%09%(*objectname)")
    tags = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        name, obj, peeled = parts
        idx = pos.get(peeled or obj)
        if idx is not None:
            tags.append({"name": name, "idx": idx})
    return sorted(tags, key=lambda t: (t["idx"], t["name"]))


def trace_clone(git_dir, prs_doc):
    branch = prs_doc["default_branch"]
    prs = prs_doc["prs"]
    window = [p for p in prs if rw.in_window(p) and p.get("baseRefName") == branch]
    timings, deepened = {}, 0
    start_ts = rw.parse_ts(rw.WINDOW_START)
    for step in (0,) + rw.DEEPEN_STEPS:
        if step:
            t = time.time()
            deepen(git_dir, branch, step)
            timings["deepen"] = round(timings.get("deepen", 0) + time.time() - t, 2)
            deepened += step
        t = time.time()
        order = lt.mainline(git_dir, f"refs/heads/{branch}")
        meta = lt.commit_meta(git_dir, f"refs/heads/{branch}")
        timings["meta"] = round(time.time() - t, 2)
        idx = {s: i for i, s in enumerate(order)}
        commit_pr, landed, unmapped = rw.map_commits(prs, order, meta, branch)
        tracked = {p["number"] for p in window if p["number"] in landed}
        first = min((idx[s] for n in tracked for s in landed[n]["shas"]), default=None)
        # Deepen while the shallow boundary falls inside the window or is the
        # parent-less first tracked commit; a true root commit needs nothing.
        cut = shallow_cut(git_dir, order[0]) if order else False
        root_early = bool(order) and rw.parse_ts(meta[order[0]]["ct"]) < start_ts
        if not cut or (root_early and first != 0):
            break
    else:
        return {"status": "error", "reason": "shallow", "deepened": deepened}
    unmapped_window = Counter(unmapped[p["number"]] for p in window if p["number"] in unmapped)
    mapped_share = len(tracked) / len(window) if window else 0.0
    base_doc = {
        "default_branch": branch,
        "window_prs": len(window),
        "tracked_prs": len(tracked),
        "mapped_share": round(mapped_share, 4),
        "unmapped": dict(unmapped_window),
        "land_methods": dict(Counter(landed[n]["method"] for n in tracked)),
        "deepened": deepened,
    }
    if first is None or mapped_share < rw.FRAME_MIN_MAPPED:
        return {"status": "excluded", "reason": "low_mapping", **base_doc, "timings": timings}
    end = max(
        (i for i, s in enumerate(order) if rw.parse_ts(meta[s]["ct"]) <= rw.FOLLOW_UP_END), default=len(order) - 1
    )
    lt.git(git_dir, "update-ref", "--no-deref", "HEAD", order[end])
    base = order[first - 1] if first > 0 else None
    span = order[first:end + 1]
    rev_range = f"{base}..HEAD" if base else "HEAD"
    t = time.time()
    stats = lt.numstat(git_dir, rev_range)
    timings["numstat"] = round(time.time() - t, 2)
    t = time.time()
    result = lt.trace(git_dir, base, span, commit_pr, tracked, stats)
    timings["trace"] = round(time.time() - t, 2)
    pos = {s: i for i, s in enumerate(span)}
    commits = {}
    for s in span:
        m, files = meta[s], stats.get(s) or []
        commits[s] = {
            "idx": pos[s], "an": m["an"], "ae": m["ae"], "ct": m["ct"],
            "message": m["message"][:MESSAGE_MAX],
            "churn": sum(a + d for p, a, d, _ in files if not lt.excluded(p)),
            "files": len(files),
            "test_files": sum(bool(rw.a11.RE_TEST_PATH.search(p)) for p, _, _, _ in files),
        }
    landed_span = {str(n): v for n, v in landed.items() if all(s in pos for s in v["shas"])}
    return {
        "status": "ok", **base_doc, "base": base, "end": order[end], "commits": commits,
        "landed": landed_span, "trace": result, "tags": tags_on(git_dir, pos), "timings": timings,
    }


def run_trace(entry, prs_doc, keep_clone=False):
    repo = entry["repo"]
    dest = CLONES / f"{rw.slug(repo)}.git"
    t0 = time.time()
    try:
        if not dest.exists():
            clone(repo, prs_doc["default_branch"], dest)
        clone_s = round(time.time() - t0, 2)
        size_kb = int(run(["du", "-sk", str(dest)], 60).split()[0])
        doc = trace_clone(dest, prs_doc)
        doc.setdefault("timings", {})["clone"] = clone_s
        doc["clone_kb"] = size_kb
    except Exception as err:  # recorded and retried with --retry-errors
        doc = {"status": "error", "reason": type(err).__name__, "error": str(err)[-400:]}
    finally:
        if not keep_clone:
            shutil.rmtree(dest, ignore_errors=True)
    doc["repo"] = repo
    doc["traced_at"] = now_iso()
    doc.setdefault("timings", {})["total"] = round(time.time() - t0, 2)
    return doc


# --- collect: orchestration ----------------------------------------------


def prs_path(repo):
    return rw.DATA / "prs" / f"{rw.slug(repo)}.json"


def trace_path(repo):
    return rw.DATA / "trace" / f"{rw.slug(repo)}.json"


def visit(entry, args):
    """Collect one repository. Returns its frame decision."""
    repo = entry["repo"]
    out = {"repo": repo, "included": False}
    try:
        prs_doc = rw.read_json(prs_path(repo))
        if prs_doc is None:
            t = time.time()
            prs_doc = fetch_prs(entry)
            rw.write_json(prs_path(repo), prs_doc)
            log(f"  {repo}: {len(prs_doc['prs'])} PRs in {prs_doc['pages']} pages, "
                f"{time.time() - t:.0f}s, counts {prs_doc['frame_counts']}")
    except (rw.GraphQLError, RuntimeError) as err:
        out.update(stage="prs", reasons=["prs_error"], error=str(err)[:200])
        log(f"  {repo}: PR enumeration failed: {str(err)[:160]}")
        return out
    # Recomputed so a cached enumeration follows the current group classifier.
    prs_doc["frame_counts"] = rw.frame_counts(prs_doc)
    prs_doc["frame_reasons"] = rw.frame_rule(prs_doc["frame_counts"]) + (["truncated"] if prs_doc["truncated"] else [])
    out["counts"] = prs_doc["frame_counts"]
    if prs_doc["frame_reasons"]:
        out.update(stage="frame_rule", reasons=prs_doc["frame_reasons"])
        return out
    doc = rw.read_json(trace_path(repo))
    if doc is None or (args.retry_errors and doc.get("status") == "error"):
        doc = run_trace(entry, prs_doc, args.keep_clones)
        rw.write_json(trace_path(repo), doc)
        t = doc.get("timings", {})
        log(f"  {repo}: trace {doc['status']} {doc.get('reason', '')} "
            f"{doc.get('tracked_prs', '-')}/{doc.get('window_prs', '-')} PRs, "
            f"{len(doc.get('commits', {}))} commits, {t.get('total')}s")
    if doc["status"] != "ok":
        out.update(stage="trace", reasons=[doc.get("reason") or doc["status"]])
        return out
    out.update(stage="trace", reasons=[], included=True)
    return out


def load_frame():
    frame = rw.read_json(FRAME)
    if not frame:
        raise SystemExit("data/frame.json missing; run `collect_rework.py frame` first")
    return frame


def entries_for(args, frame):
    eligible = frame["eligible"]
    if not args.repos_file:
        return eligible
    by_name = {e["repo"].lower(): e for e in eligible}
    names = [l.strip() for l in Path(args.repos_file).read_text().splitlines() if l.strip() and not l.startswith("#")]
    out, missing = [], []
    for name in names:
        if name.lower() in by_name:
            out.append(by_name[name.lower()])
        else:
            missing.append(name)
    if missing:
        nodes = lookup(missing)
        for name in missing:
            node = nodes.get(name)
            why = filter_reason(node)
            if why == "not_found":
                log(f"  {name}: not found, skipped")
                continue
            if why:
                log(f"  {name}: outside the frame filters ({why}); collected because it was listed")
            out.append(frame_entry(node))
    return out


def write_index(decisions, target, entries, args):
    order = {e["repo"]: i for i, e in enumerate(entries)}
    visited = sorted(decisions.values(), key=lambda d: order[d["repo"]])
    included = [d["repo"] for d in visited if d["included"]]
    doc = {
        "updated": now_iso(),
        "target": target,
        "source": "repos_file" if args.repos_file else "frame",
        "visited": visited,
        "selected": included[:target],
        "reasons": dict(Counter(r for d in visited for r in d.get("reasons", []))),
    }
    rw.write_json(INDEX, doc)
    return doc


def collect_cmd(args):
    frame = load_frame()
    entries = entries_for(args, frame)
    target = args.target
    if args.limit:
        entries = entries[: args.limit]
    log(f"visiting up to {len(entries)} repositories; target {target} included; {args.workers} workers")
    decisions = {}
    pending = {}
    it = iter(entries)

    def included_count():
        return sum(d["included"] for d in decisions.values())

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        while True:
            while len(pending) < args.workers and included_count() < target:
                entry = next(it, None)
                if entry is None:
                    break
                pending[pool.submit(visit, entry, args)] = entry
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for fut in done:
                entry = pending.pop(fut)
                try:
                    decisions[entry["repo"]] = fut.result()
                except Exception as err:  # keep going; the repo is retried on the next run
                    log(f"  {entry['repo']}: unexpected {type(err).__name__}: {err}")
                    decisions[entry["repo"]] = {"repo": entry["repo"], "included": False,
                                                "stage": "crash", "reasons": ["crash"]}
            doc = write_index(decisions, target, entries, args)
            log(f"visited {len(decisions)}, included {len(doc['selected'])}/{target}")
    doc = write_index(decisions, target, entries, args)
    log(f"done: visited {len(doc['visited'])}, selected {len(doc['selected'])}; reasons {doc['reasons']}")


# --- details --------------------------------------------------------------

DETAILS_QUERY = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on PullRequest {
      id number
      participants(first: 1) { totalCount }
      files(first: 100) { totalCount nodes { path additions deletions } }
      reviewThreads(first: 50) {
        totalCount
        nodes {
          path isResolved isOutdated
          comments(first: 3) { totalCount nodes { author { login __typename } createdAt body } }
        }
      }
      closingIssuesReferences(first: 5) {
        nodes {
          number url createdAt authorAssociation author { login __typename }
          labels(first: 10) { nodes { name } }
          reactions { totalCount } comments { totalCount } participants(first: 1) { totalCount }
        }
      }
    }
  }
  rateLimit { cost remaining resetAt }
}
"""


def details_targets(repo):
    """Node IDs of loosely flagged merges (so audit and case samples have details) and of the
    units that revised them."""
    ids = set()
    for rec in repo.records():
        if rec["group"] not in ("agent", "baseline") or not rec["bad_merge_loose"]:
            continue
        ids.add(rec["id"])
        for f in rec["fixes_loose"]:
            if f["number"] in repo.prs:
                ids.add(repo.prs[f["number"]]["id"])
    return ids


def details_cmd(args):
    index = rw.read_json(INDEX)
    if not index:
        raise SystemExit("data/collect.json missing; run `collect_rework.py collect` first")
    frame = {e["repo"]: e for e in load_frame()["eligible"]}
    for name in index["selected"]:
        repo = rw.load_repo(name, frame.get(name))
        if repo is None:
            continue
        path = rw.DATA / "details" / f"{rw.slug(name)}.json"
        have = rw.read_json(path) or {}
        todo = sorted(details_targets(repo) - set(have))
        failed = 0
        for start in range(0, len(todo), DETAILS_BATCH):
            try:
                res = rw.graphql(DETAILS_QUERY, {"ids": todo[start:start + DETAILS_BATCH]})
            except rw.GraphQLError as err:
                failed += 1
                log(f"  {name}: details batch at {start} failed ({str(err)[:120]}); rerun to retry")
                continue
            for node in (res.get("data") or {}).get("nodes") or []:
                if node:
                    have[node["id"]] = node
            rw.write_json(path, have)
        log(f"  {name}: details for {len(have)} PRs ({len(todo)} new, {failed} failed batches)")


# --- main -----------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("frame", help="nominate and look up repositories")
    p.add_argument("--pool", action="append", help="search cache directory (repeatable)")
    p.add_argument("--min-items", type=int, default=rw.NOMINATE_MIN_ITEMS)
    p.add_argument("--limit", type=int, help="look up at most this many batches (testing)")
    p = sub.add_parser("collect", help="enumerate, apply the frame rule, clone, and trace")
    p.add_argument("--repos-file", help="visit these repositories (one owner/name per line) instead")
    p.add_argument("--limit", type=int, help="visit at most this many repositories")
    p.add_argument("--target", type=int, default=rw.FRAME_TARGET)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--keep-clones", action="store_true")
    p.add_argument("--retry-errors", action="store_true")
    sub.add_parser("details", help="review threads and closing issues for bad merges")
    args = ap.parse_args()
    {"frame": build_frame, "collect": collect_cmd, "details": details_cmd}[args.cmd](args)


if __name__ == "__main__":
    main()
