#!/usr/bin/env python3
"""Analyze the November 2026 reviewability-proxy study.

Implements the proxies and analysis in PROTOCOL-2026-11.md. Reads
data/2026-11/ written by collect_2026_11.py and writes aggregate-only files:
    results/summary-2026-11.json
    results/tables-2026-11.md

Reuses outcome, actor, and interval code from analyze.py, which is not
modified, so the October results stay reproducible.

Usage:
    python3 analyze_2026_11.py           # analysis
    python3 analyze_2026_11.py audit     # write the classifier audit sheet to data/
"""

import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

import analyze as base
import collect
import collect_2026_11 as c11

DATA = c11.DATA
RESULTS = collect.ROOT / "results"
SEED = c11.SEED
BOOTSTRAP = 2000
MIN_GROUP = 5
HUMAN_STRATA = ["claude", "claude_web", "entire", "cursor", "codex"]
BOT_STRATA = ["copilot", "devin"]
PROXIES = ["request", "tests", "body_link"]
RQ3_OUTCOMES = ["human_review", "human_touch", "merged_14d", "merged_without_human_review"]
BODY_PROXIES = {"request", "tests"}

# --- Proxy classifiers ----------------------------------------------------

RE_FENCE = re.compile(r"```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)", re.S)
RE_CLOSING = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+"
    r"(?:[\w.-]+/[\w.-]+#\d+|#\d+|https?://github\.com/[\w.-]+/[\w.-]+/issues/\d+"
    r"|(?-i:[A-Z][A-Z0-9]+-\d+)\b)",
    re.I,
)
RE_TRACKER = re.compile(
    r"github\.com/[\w.-]+/[\w.-]+/issues/\d+|linear\.app/[\w-]+/issue/|/browse/[A-Z][A-Z0-9]+-\d+",
    re.I,
)
RE_COPILOT_PROMPT = re.compile(r"START COPILOT ORIGINAL PROMPT")
TASK_LABELS = (
    r"original prompt|original request|original task|original issue|user request|user prompt"
    r"|requested changes?|the ask|prompt|task|request"
)
RE_TASK_LABEL = re.compile(
    r"^[ \t]*(?:(?:#{1,6}|>|<details>)[ \t]*)*(?:<summary>[ \t]*)?(?:<b>|<strong>)?(?:\*\*|__)?[ \t]*"
    rf"(?:{TASK_LABELS})[ \t]*(?:(?:\*\*|__|</b>|</strong>)[ \t]*)?(?::|</summary>|$)",
    re.I | re.M,
)
TEST_CMDS = (
    r"pytest|unittest|tox|npm (?:run )?test|yarn test|pnpm (?:run )?test|bun test|deno test"
    r"|jest|vitest|mocha|playwright test|cypress run|go test|cargo test|cargo nextest|mvn test"
    r"|gradlew? test|rspec|phpunit|dotnet test|make test|swift test|flutter test|mix test|ctest"
)
RE_TEST_CMD = re.compile(rf"(?<![\w-])(?:{TEST_CMDS})(?![\w-])", re.I)
TEST_FILE = (
    r"test_[^/\s`'\")\]]+\.py\b|[\w.-]+_test\.(?:go|py|rb|exs?)\b"
    r"|[\w-]+\.(?:test|spec)\.[cm]?[jt]sx?\b"
    r"|[\w-]+(?:Tests?\.(?:java|cs)|Test\.kt|Tests\.swift)\b|[\w-]+_spec\.rb\b"
)
TEST_DIR = r"(?i:tests?|__tests__|specs?)/"
RE_TEST_PATH = re.compile(rf"(?:^|/)(?:{TEST_DIR}|{TEST_FILE})")
RE_TEST_IN_BODY = re.compile(rf"(?:^|(?<=[\s/`'\"(\[])){TEST_DIR}|(?<![\w.-])(?:{TEST_FILE})", re.M)
RE_TEST_SECTION = re.compile(
    r"^[ \t]*#{1,6}[ \t]*(?:test plan|testing|tests|verification|validation)\b", re.I | re.M
)
RE_UNCHECKED = re.compile(r"^\s*[-*+]\s*\[ \]")
RE_NOT_RUN = re.compile(
    r"\b(?:not|never)\s+(?:been\s+)?(?:run|ran|executed)\b|n't\s+(?:been\s+)?(?:run|ran|execute)\b"
    r"|\bskipped\b|\bunable to run\b|\bcould not run\b|\bwithout running\b",
    re.I,
)


def norm(body):
    return (body or "").replace("\r\n", "\n")


def strip_fences(body):
    return RE_FENCE.sub(" ", body)


def test_named_lines(body):
    return [
        line for line in body.split("\n")
        if RE_TEST_CMD.search(line) or RE_TEST_IN_BODY.search(line)
    ]


def proxies(pr):
    body = norm(pr.get("body"))
    prose = strip_fences(body)
    linked_issue = ((pr.get("closingIssuesReferences") or {}).get("totalCount") or 0) >= 1
    closing_keyword = bool(RE_CLOSING.search(prose))
    tracker_link = bool(RE_TRACKER.search(prose))
    quoted_task = bool(RE_COPILOT_PROMPT.search(body) or RE_TASK_LABEL.search(prose))
    named = test_named_lines(body)
    test_named = bool(named)
    test_named_strict = any(not RE_UNCHECKED.search(l) and not RE_NOT_RUN.search(l) for l in named)
    paths = [n.get("path") or "" for n in ((pr.get("files") or {}).get("nodes") or [])]
    test_file_diff = any(RE_TEST_PATH.search(p) for p in paths)
    return {
        "linked_issue": linked_issue,
        "closing_keyword": closing_keyword,
        "tracker_link": tracker_link,
        "quoted_task": quoted_task,
        "request": linked_issue or closing_keyword or tracker_link or quoted_task,
        "test_named": test_named,
        "test_named_strict": test_named_strict,
        "test_file_diff": test_file_diff,
        "test_section": bool(RE_TEST_SECTION.search(body)),
        "tests": test_named or test_file_diff,
    }


# --- Author response ------------------------------------------------------


def events(pr):
    """Yield (time, kind, actor class, thread index) within the follow-up window."""
    created = base.ts(pr["createdAt"])
    cutoff = created + base.FOLLOW_UP
    author = (pr.get("author") or {}).get("login")
    out = []
    for c in (pr.get("comments") or {}).get("nodes") or []:
        out.append((c.get("createdAt"), "comment", base.actor(c.get("author"), author), None))
    for i, th in enumerate((pr.get("reviewThreads") or {}).get("nodes") or []):
        for c in (th.get("comments") or {}).get("nodes") or []:
            out.append((c.get("createdAt"), "thread", base.actor(c.get("author"), author), i))
    for r in (pr.get("reviews") or {}).get("nodes") or []:
        if r.get("state") in ("COMMENTED", "CHANGES_REQUESTED"):
            out.append((r.get("submittedAt"), "review", base.actor(r.get("author"), author), None))
    return sorted(
        (base.ts(t), k, a, i) for t, k, a, i in out if t and base.ts(t) <= cutoff
    ), cutoff


def response(pr):
    evs, cutoff = events(pr)
    first_h = next((t for t, _, a, _ in evs if a == "human"), None)
    first_a = next((t for t, _, a, _ in evs if a == "automated"), None)

    def responded_after(t0):
        return t0 is not None and any(t > t0 and a == "author" for t, _, a, _ in evs)

    threads = defaultdict(list)
    for t, k, a, i in evs:
        if k == "thread":
            threads[i].append((t, a))
    human_threads = [th for th in threads.values() if any(a == "human" for _, a in th)]
    thread_reply = any(
        any(a == "author" and t > min(tt for tt, aa in th if aa == "human") for t, a in th)
        for th in human_threads
    )
    commit_after = first_h is not None and any(
        first_h < base.ts(cd) <= cutoff
        for cd in (
            (n.get("commit") or {}).get("committedDate")
            for n in ((pr.get("commits") or {}).get("nodes") or [])
        )
        if cd
    )
    edited = base.ts(pr.get("lastEditedAt"))
    return {
        "human_feedback": first_h is not None,
        "automated_feedback": first_a is not None,
        "author_response": responded_after(first_h) if first_h else None,
        "author_thread_reply": thread_reply if human_threads else None,
        "author_response_or_commit": (responded_after(first_h) or commit_after) if first_h else None,
        "author_response_automated": responded_after(first_a) if first_a else None,
        "body_pre_feedback": edited is None or first_h is None or edited < first_h,
    }


def size_band(pr):
    lines = (pr.get("additions") or 0) + (pr.get("deletions") or 0)
    return "S" if lines <= 50 else ("M" if lines <= 500 else "L")


def record(pr, stratum):
    rec = base.record(pr)
    rec.update(proxies(pr))
    rec.update(response(pr))
    rec["stratum"] = stratum
    rec["size_band"] = size_band(pr)
    rec["proxy_count"] = sum(bool(rec[p]) for p in PROXIES)
    rec["files_truncated"] = ((pr.get("files") or {}).get("totalCount") or 0) > 100
    return rec


# --- Loading --------------------------------------------------------------


def load():
    strata = {}
    for name in collect.STRATA:
        meta = collect.read_json(DATA / "strata" / f"{name}.json")
        if not meta:
            continue
        recs = []
        for nid in meta["primary_ids"]:
            pr = (collect.read_json(c11.full_path(nid)) or {}).get("pr")
            if pr is None:
                continue
            author = (pr.get("author") or {}).get("login")
            ok, _, primary = collect.eligibility(pr)
            # Re-check on the full fetch; a PR edited between the two stages is dropped.
            if not (ok and primary and collect.stratum_confirms(name, pr.get("body"), author)):
                continue
            recs.append(record(pr, name))
        strata[name] = {"meta": meta, "records": recs}
    return strata


def pooled(strata, names):
    """Deduplicate across strata, assigning each PR to the first stratum in table order."""
    seen = {}
    for name in collect.STRATA:
        if name not in names or name not in strata:
            continue
        for r in strata[name]["records"]:
            seen.setdefault(r["id"], r)
    return list(seen.values())


# --- Statistics -----------------------------------------------------------


def adjusted_diff(records, group_key, outcome, cell_fn, label, min_group=MIN_GROUP):
    """Size-weighted mean of within-cell differences (with minus without).

    Cells qualify if they have at least min_group PRs in each group in the full
    sample. Intervals resample repositories with replacement.
    """
    recs = [r for r in records if r[group_key] is not None and r[outcome] is not None]
    by_cell = defaultdict(lambda: [[0, 0], [0, 0]])
    for r in recs:
        by_cell[cell_fn(r)][int(bool(r[group_key]))][0] += 1
    cells = sorted(c for c, g in by_cell.items() if g[0][0] >= min_group and g[1][0] >= min_group)
    if not cells:
        return None
    cell_idx = {c: i for i, c in enumerate(cells)}
    repo_stats = defaultdict(lambda: [[0, 0, 0, 0] for _ in cells])
    for r in recs:
        c = cell_fn(r)
        if c not in cell_idx:
            continue
        g = int(bool(r[group_key]))
        s = repo_stats[r["repo"]][cell_idx[c]]
        s[2 * g] += 1
        s[2 * g + 1] += int(bool(r[outcome]))
    repos = sorted(repo_stats)

    def estimate(totals):
        num = den = 0.0
        for n0, k0, n1, k1 in totals:
            if n0 and n1:
                num += (n0 + n1) * (k1 / n1 - k0 / n0)
                den += n0 + n1
        return num / den if den else None

    def sums(mult):
        totals = [[0, 0, 0, 0] for _ in cells]
        for repo, m in mult.items():
            for t, s in zip(totals, repo_stats[repo]):
                for j in range(4):
                    t[j] += m * s[j]
        return totals

    point_totals = sums({r: 1 for r in repos})
    point = estimate(point_totals)
    rng = random.Random(f"{SEED}:{label}")
    draws = []
    for _ in range(BOOTSTRAP):
        d = estimate(sums(Counter(rng.choices(repos, k=len(repos)))))
        if d is not None:
            draws.append(d)
    draws.sort()
    n_with = sum(t[2] for t in point_totals)
    n_without = sum(t[0] for t in point_totals)
    return {
        "diff": round(point, 4),
        "lo": round(draws[int(0.025 * len(draws))], 4),
        "hi": round(draws[min(len(draws) - 1, int(0.975 * len(draws)))], 4),
        "n_with": n_with,
        "n_without": n_without,
        "p_with": round(sum(t[3] for t in point_totals) / n_with, 4),
        "p_without": round(sum(t[1] for t in point_totals) / n_without, 4),
        "cells": [str(c) for c in cells],
        "repos": len(repos),
    }


def prop(records, key):
    rs = [r for r in records if r.get(key) is not None]
    return base.wilson(sum(bool(r[key]) for r in rs), len(rs))


PREVALENCE_KEYS = [
    "request", "linked_issue", "closing_keyword", "tracker_link", "quoted_task",
    "tests", "test_named", "test_named_strict", "test_file_diff", "test_section",
    "body_link", "any_link",
    "human_feedback", "automated_feedback",
    "author_response", "author_thread_reply", "author_response_or_commit",
    "author_response_automated",
    "body_pre_feedback", "files_truncated",
] + base.OUTCOMES


def summarize(records):
    return {
        "n": len(records),
        "repos": len({r["repo"] for r in records}),
        **{k: prop(records, k) for k in PREVALENCE_KEYS},
        "proxy_count": dict(sorted(Counter(r["proxy_count"] for r in records).items())),
        "size_band": dict(sorted(Counter(r["size_band"] for r in records).items())),
        "tool_mix": dict(Counter(r["tool"] or "entire_only" for r in records)),
        "review_class": dict(Counter(r["review_class"] for r in records)),
    }


def profiles(records):
    out = Counter()
    for r in records:
        key = "+".join(p for p in PROXIES if r[p]) or "none"
        out[key] += 1
    return dict(out.most_common())


# --- Analyses -------------------------------------------------------------


def rq3(strata):
    human = pooled(strata, HUMAN_STRATA)
    by_stratum = lambda r: r["stratum"]
    by_stratum_size = lambda r: (r["stratum"], r["size_band"])
    out = {}
    for proxy in PROXIES:
        for outcome in RQ3_OUTCOMES:
            key = f"{proxy}/{outcome}"
            entry = {
                "pooled_stratum_adjusted": adjusted_diff(human, proxy, outcome, by_stratum, f"rq3:{key}:s"),
                "pooled_stratum_size_adjusted": adjusted_diff(
                    human, proxy, outcome, by_stratum_size, f"rq3:{key}:ss"),
                "per_stratum": {},
            }
            if proxy in BODY_PROXIES:
                entry["pooled_body_pre_feedback"] = adjusted_diff(
                    [r for r in human if r["body_pre_feedback"]], proxy, outcome, by_stratum,
                    f"rq3:{key}:pre")
            for name in HUMAN_STRATA + BOT_STRATA:
                if name in strata:
                    entry["per_stratum"][name] = adjusted_diff(
                        strata[name]["records"], proxy, outcome, lambda r: 0, f"rq3:{key}:{name}")
            out[key] = entry
    return out


def rq4(strata):
    human = [r for r in pooled(strata, HUMAN_STRATA) if r["human_feedback"]]
    out = {
        "merged_14d_by_response_stratum_adjusted": adjusted_diff(
            human, "author_response", "merged_14d", lambda r: r["stratum"], "rq4:merge"),
        "merged_14d_by_response_stratum_size_adjusted": adjusted_diff(
            human, "author_response", "merged_14d", lambda r: (r["stratum"], r["size_band"]),
            "rq4:merge:ss"),
        "per_stratum": {},
    }
    for name in HUMAN_STRATA + BOT_STRATA:
        if name in strata:
            recs = [r for r in strata[name]["records"] if r["human_feedback"]]
            out["per_stratum"][name] = adjusted_diff(
                recs, "author_response", "merged_14d", lambda r: 0, f"rq4:{name}")
    return out


def rq5(strata):
    claude = [r for r in pooled(strata, list(collect.STRATA)) if r["tool"] == "claude"]
    mixed = {
        repo for repo in {r["repo"] for r in claude}
        if len({r["body_link"] for r in claude if r["repo"] == repo}) == 2
    }
    out = {}
    for scope, subset in {"all": claude, "mixed_repos": [r for r in claude if r["repo"] in mixed]}.items():
        out[scope] = {
            "linked": summarize([r for r in subset if r["body_link"]]),
            "unlinked": summarize([r for r in subset if not r["body_link"]]),
            "diff": {
                k: adjusted_diff(subset, "body_link", k, lambda r: 0, f"rq5:{scope}:{k}", min_group=1)
                for k in ("human_review", "merged_14d", "human_touch")
            },
        }
    return out


# --- Classifier audit -----------------------------------------------------

AUDIT_TEXT_QUERY = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on PullRequest {
      id
      author { login }
      comments(first: 50) { nodes { author { login __typename } createdAt body } }
      reviews(first: 30) { nodes { author { login __typename } state submittedAt body } }
      reviewThreads(first: 20) {
        nodes { comments(first: 5) { nodes { author { login __typename } createdAt body } } }
      }
    }
  }
  rateLimit { cost remaining resetAt }
}
"""


def audit_text_path(node_id):
    return DATA / "audit" / "text" / f"{node_id}.json"


def text_events(node):
    """Comment text in time order, for labeling author response by hand."""
    out = []
    author = (node.get("author") or {}).get("login")
    for c in (node.get("comments") or {}).get("nodes") or []:
        out.append((c.get("createdAt"), "comment", c))
    for th in (node.get("reviewThreads") or {}).get("nodes") or []:
        for c in (th.get("comments") or {}).get("nodes") or []:
            out.append((c.get("createdAt"), "thread", c))
    for r in (node.get("reviews") or {}).get("nodes") or []:
        if r.get("state") in ("COMMENTED", "CHANGES_REQUESTED"):
            out.append((r.get("submittedAt"), "review", r))
    lines = []
    for t, kind, c in sorted((e for e in out if e[0]), key=lambda e: e[0]):
        login = (c.get("author") or {}).get("login") or "ghost"
        who = "AUTHOR" if login == author else f"{login} ({(c.get('author') or {}).get('__typename')})"
        text = norm(c.get("body")).strip().replace("\n", " / ")[:300]
        lines.append(f"    {t} {kind} {who}: {text}")
    return lines


AUDIT_GROUPS = {
    "request": "request",
    "test_named": "test_named",
    "test_file_diff": "test_file_diff",
    "author_response": "author_response",
}


def audit_key(rec_id, group):
    return hashlib.sha256(f"{group}:{rec_id}".encode()).hexdigest()[:10]


def context(text, regex, width=90):
    out = []
    for m in regex.finditer(text):
        s, e = max(0, m.start() - width), min(len(text), m.end() + width)
        out.append(text[s:e].replace("\n", " / "))
        if len(out) >= 3:
            break
    return out


def write_audit(strata):
    recs = pooled(strata, list(collect.STRATA))
    prs = {r["id"]: (collect.read_json(c11.full_path(r["id"])) or {}).get("pr") for r in recs}
    rng = random.Random(f"{SEED}:audit")
    lines = ["# Classifier audit sheet (local only; do not commit)\n"]
    for group, key in AUDIT_GROUPS.items():
        pool = [r for r in recs if r[key] is not None]
        for want in (True, False):
            sample = sorted([r for r in pool if bool(r[key]) == want], key=lambda r: r["id"])
            rng.shuffle(sample)
            for r in sample[:20]:
                pr = prs[r["id"]]
                body = norm(pr.get("body"))
                lines.append(f"## {audit_key(r['id'], group)} {group} predicted={want} stratum={r['stratum']}")
                lines.append(f"url: {pr['url']}")
                if group == "request":
                    lines.append(f"closingIssuesReferences: {pr['closingIssuesReferences']['totalCount']}; "
                                 + ", ".join(k for k in ('linked_issue', 'closing_keyword', 'tracker_link', 'quoted_task') if r[k]))
                    prose = strip_fences(body)
                    for rx in (RE_CLOSING, RE_TRACKER, RE_TASK_LABEL, RE_COPILOT_PROMPT):
                        for c in context(prose if rx is not RE_COPILOT_PROMPT else body, rx):
                            lines.append(f"> {c}")
                    if not want:
                        lines.append("body: " + body[:1500].replace("\n", " / "))
                elif group == "test_named":
                    if want:
                        for l in test_named_lines(body)[:4]:
                            lines.append(f"> {l.strip()[:200]}")
                    else:
                        lines.append("body: " + body[:1500].replace("\n", " / "))
                elif group == "test_file_diff":
                    paths = [n["path"] for n in pr["files"]["nodes"]]
                    hits = [p for p in paths if RE_TEST_PATH.search(p)] if want else paths[:40]
                    lines.append("paths: " + ", ".join(hits[:15]))
                else:
                    evs, _ = events(pr)
                    created = base.ts(pr["createdAt"])
                    lines.append("events: " + "; ".join(
                        f"{(t - created).total_seconds() / 3600:.1f}h {k} {a}" for t, k, a, _ in evs[:20]))
                    node = c11.fetch([r["id"]], AUDIT_TEXT_QUERY, audit_text_path, 1)[r["id"]]
                    if node:
                        lines.append(f"created: {pr['createdAt']}")
                        lines.extend(text_events(node)[:25])
                lines.append("label: \n")
    path = DATA / "audit" / "sheet.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    print(f"wrote {path}")


def audit_results():
    labels = collect.read_json(DATA / "audit" / "labels.json")
    if not labels:
        return None
    out = {}
    for item in labels["items"]:
        g = out.setdefault(item["group"], {"positives_checked": 0, "false_positives": 0,
                                           "negatives_checked": 0, "false_negatives": 0})
        if item["predicted"]:
            g["positives_checked"] += 1
            g["false_positives"] += int(not item["correct"])
        else:
            g["negatives_checked"] += 1
            g["false_negatives"] += int(not item["correct"])
    out["notes"] = labels.get("notes", [])
    return out


# --- Output ---------------------------------------------------------------

pct = base.pct
dpp = base.dpp

LABELS = {
    "request": "Attached request",
    "tests": "Test mention",
    "body_link": "Session link (description)",
    "human_review": "Human review",
    "human_touch": "Human touch",
    "merged_14d": "Merged 14d",
    "merged_without_human_review": "Merged w/o human review",
}


def adj(d):
    if not d:
        return "–"
    return f"{dpp(d)} [n {d['n_with']}/{d['n_without']}]"


def tables(summary):
    S = summary["strata"]
    L = ["# Generated tables: November 2026 reviewability proxies\n"]
    L.append(f"Generated {summary['generated_at']} by `analyze_2026_11.py` under "
             "[`PROTOCOL-2026-11.md`](../PROTOCOL-2026-11.md). Percentages show Wilson 95% "
             "intervals. Differences are with-proxy minus without-proxy, in percentage points, "
             "with repository-clustered bootstrap 95% intervals; `[n a/b]` gives the PRs with "
             "and without the proxy that entered the estimate. Analysis set only (repositories "
             "with at least two assignable users). Aggregates only. All comparisons are "
             "associations.\n")
    L.append("## Sampling funnel\n")
    L.append("| Stratum | Confirmed candidates | Visited | Eligible | Analysis set | Analyzed | Target reached |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for name, s in S.items():
        L.append(f"| `{name}` | {s['candidates']} | {s['visited']} | {s['eligible']} | {s['primary_ids']} | "
                 f"{s['all']['n']} | {'no' if s['exhausted'] else 'yes'} |")
    L.append("")
    L.append("## RQ1: proxy prevalence by stratum\n")
    cols = ["request", "linked_issue", "closing_keyword", "tracker_link", "quoted_task",
            "tests", "test_named", "test_named_strict", "test_file_diff", "test_section",
            "body_link", "any_link"]
    L.append("| Stratum | PRs | " + " | ".join(cols) + " |")
    L.append("|---|---:|" + "---|" * len(cols))
    for name, s in S.items():
        a = s["all"]
        L.append(f"| `{name}` | {a['n']} | " + " | ".join(pct(a[c]) for c in cols) + " |")
    L.append("")
    L.append("## RQ2: number of pre-review proxies present (attached request, test mention, session link)\n")
    L.append("| Stratum | PRs | 0 | 1 | 2 | 3 | Size S/M/L |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for name, s in S.items():
        a = s["all"]
        pc = a["proxy_count"]
        sb = a["size_band"]
        L.append(f"| `{name}` | {a['n']} | " + " | ".join(str(pc.get(str(i), pc.get(i, 0))) for i in range(4))
                 + f" | {sb.get('S', 0)}/{sb.get('M', 0)}/{sb.get('L', 0)} |")
    L.append("")
    L.append("### Proxy profiles, human-authored strata pooled\n")
    L.append("| Profile | PRs |")
    L.append("|---|---:|")
    for k, v in summary["profiles_human"].items():
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("## Outcomes by stratum (context)\n")
    L.append("| Stratum | PRs | Human review | Automated review | Human feedback | Merged 14d | "
             "Merged w/o human review | Human touch |")
    L.append("|---|---:|---|---|---|---|---|---|")
    for name, s in S.items():
        a = s["all"]
        L.append(f"| `{name}` | {a['n']} | {pct(a['human_review'])} | {pct(a['ai_review'])} | "
                 f"{pct(a['human_feedback'])} | {pct(a['merged_14d'])} | "
                 f"{pct(a['merged_without_human_review'])} | {pct(a['human_touch'])} |")
    L.append("")
    L.append("## RQ3: outcome differences, with proxy minus without\n")
    L.append("Human-authored strata pooled. Stratum-adjusted is the primary estimate. "
             "Size-adjusted and pre-feedback-description are sensitivity checks.\n")
    L.append("| Proxy | Outcome | With | Without | Stratum-adjusted | Stratum and size | Description not edited after feedback |")
    L.append("|---|---|---|---|---|---|---|")
    for key, e in summary["rq3"].items():
        proxy, outcome = key.split("/")
        p = e["pooled_stratum_adjusted"]
        w = f"{100 * p['p_with']:.0f}%" if p else "–"
        wo = f"{100 * p['p_without']:.0f}%" if p else "–"
        L.append(f"| {LABELS[proxy]} | {LABELS[outcome]} | {w} | {wo} | {adj(p)} | "
                 f"{adj(e['pooled_stratum_size_adjusted'])} | {adj(e.get('pooled_body_pre_feedback'))} |")
    L.append("")
    L.append("### RQ3 per stratum (raw within-stratum difference)\n")
    names = HUMAN_STRATA + BOT_STRATA
    L.append("| Proxy | Outcome | " + " | ".join(f"`{n}`" for n in names) + " |")
    L.append("|---|---|" + "---|" * len(names))
    for key, e in summary["rq3"].items():
        proxy, outcome = key.split("/")
        L.append(f"| {LABELS[proxy]} | {LABELS[outcome]} | "
                 + " | ".join(adj(e["per_stratum"].get(n)) for n in names) + " |")
    L.append("")
    L.append("## RQ4: author response\n")
    L.append("| Stratum | PRs | Human feedback | Author response (of feedback) | Thread reply (of human threads) | "
             "Response or commit | Automated feedback | Response to automated feedback |")
    L.append("|---|---:|---|---|---|---|---|---|")
    for name, s in S.items():
        a = s["all"]
        L.append(f"| `{name}` | {a['n']} | {pct(a['human_feedback'])} | {pct(a['author_response'])} | "
                 f"{pct(a['author_thread_reply'])} | {pct(a['author_response_or_commit'])} | "
                 f"{pct(a['automated_feedback'])} | {pct(a['author_response_automated'])} |")
    L.append("")
    r4 = summary["rq4"]
    L.append("Merged in 14 days, responders minus non-responders, among PRs with human feedback:\n")
    L.append(f"- Human-authored strata, stratum-adjusted: {adj(r4['merged_14d_by_response_stratum_adjusted'])}")
    L.append(f"- Human-authored strata, stratum and size: {adj(r4['merged_14d_by_response_stratum_size_adjusted'])}")
    for n, d in r4["per_stratum"].items():
        L.append(f"- `{n}`: {adj(d)}")
    L.append("")
    L.append("## RQ5: October replication, Claude Code linked vs unlinked\n")
    L.append("| Scope | Linked PRs | Unlinked PRs | Human review (linked) | Human review (unlinked) | "
             "Difference | Merged 14d diff | Human touch diff |")
    L.append("|---|---:|---:|---|---|---|---|---|")
    for scope, v in summary["rq5"].items():
        L.append(f"| {scope} | {v['linked']['n']} | {v['unlinked']['n']} | {pct(v['linked']['human_review'])} | "
                 f"{pct(v['unlinked']['human_review'])} | {dpp(v['diff']['human_review'])} | "
                 f"{dpp(v['diff']['merged_14d'])} | {dpp(v['diff']['human_touch'])} |")
    L.append("")
    au = summary.get("audit")
    if au:
        L.append("## Classifier audit\n")
        L.append("| Proxy component | Positives checked | False positives | Negatives checked | False negatives |")
        L.append("|---|---:|---:|---:|---:|")
        for g in AUDIT_GROUPS:
            if g in au:
                a = au[g]
                L.append(f"| `{g}` | {a['positives_checked']} | {a['false_positives']} | "
                         f"{a['negatives_checked']} | {a['false_negatives']} |")
        L.append("")
    return "\n".join(L)


def main():
    strata = load()
    if len(sys.argv) > 1 and sys.argv[1] == "audit":
        write_audit(strata)
        return
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "protocol": "PROTOCOL-2026-11.md",
        "window": [c11.WINDOW_START.isoformat(), c11.WINDOW_END.isoformat()],
        "strata": {},
    }
    for name, s in strata.items():
        meta = s["meta"]
        summary["strata"][name] = {
            "query": meta["query"],
            "candidates": meta["candidates"],
            "visited": len(meta["visited"]),
            "eligible": meta["eligible"],
            "primary_ids": meta["primary"],
            "exhausted": meta["exhausted"],
            "funnel": dict(Counter(v["status"] for v in meta["visited"])),
            "all": summarize(s["records"]),
        }
    human = pooled(strata, HUMAN_STRATA)
    summary["human_pooled"] = summarize(human)
    summary["profiles_human"] = profiles(human)
    summary["rq3"] = rq3(strata)
    summary["rq4"] = rq4(strata)
    summary["rq5"] = rq5(strata)
    summary["audit"] = audit_results()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "summary-2026-11.json").write_text(json.dumps(summary, indent=1) + "\n")
    (RESULTS / "tables-2026-11.md").write_text(tables(summary) + "\n")
    print(f"wrote {RESULTS / 'summary-2026-11.json'} and {RESULTS / 'tables-2026-11.md'}")


if __name__ == "__main__":
    main()
