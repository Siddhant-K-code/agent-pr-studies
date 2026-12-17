#!/usr/bin/env python3
"""Analyze collected data for the agent PR evidence study.

Reads data/ written by collect.py and writes aggregate-only outputs:
    results/summary.json
    results/tables.md

Usage:
    python3 analyze.py
"""

import json
import math
import random
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import collect

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
FOLLOW_UP = timedelta(days=14)
BOOTSTRAP = 2000
OUTCOMES = ["human_review", "ai_review", "merged_14d", "merged_without_human_review", "human_touch"]


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def actor(node, pr_author):
    if not node or not node.get("login"):
        return "unknown"
    login = node["login"].lower()
    if login.removesuffix("[bot]") == (pr_author or "").lower().removesuffix("[bot]"):
        return "author"
    if node.get("__typename") == "Bot" or login.endswith("[bot]") or login in collect.AI_REVIEW_LOGINS:
        return "automated"
    if node.get("__typename") == "User":
        return "human"
    return "other"


def outcomes(pr):
    created = ts(pr["createdAt"])
    cutoff = created + FOLLOW_UP
    author = (pr.get("author") or {}).get("login")
    reviews = [
        (ts(r["submittedAt"]), actor(r.get("author"), author))
        for r in (pr.get("reviews") or {}).get("nodes") or []
        if r.get("submittedAt") and r.get("state") != "PENDING"
    ]
    reviews = [(t, a) for t, a in reviews if t <= cutoff]
    human_times = sorted(t for t, a in reviews if a == "human")
    human_review = bool(human_times)
    ai_review = any(a == "automated" for _, a in reviews)
    merged_at = ts(pr.get("mergedAt"))
    merged_14d = bool(merged_at and merged_at <= cutoff)
    human_before_merge = any(t <= merged_at for t in human_times) if merged_14d else False

    def human_events():
        for c in (pr.get("comments") or {}).get("nodes") or []:
            yield c.get("createdAt"), c.get("author")
        for thread in (pr.get("reviewThreads") or {}).get("nodes") or []:
            for c in (thread.get("comments") or {}).get("nodes") or []:
                yield c.get("createdAt"), c.get("author")

    commented = any(
        t and ts(t) <= cutoff and actor(a, author) == "human" for t, a in human_events()
    )
    merged_by_human = merged_14d and actor(pr.get("mergedBy"), author) == "human"
    hours = (human_times[0] - created).total_seconds() / 3600 if human_times else None
    return {
        "human_review": human_review,
        "ai_review": ai_review,
        "review_class": "human" if human_review else ("ai_only" if ai_review else "none"),
        "hours_to_human_review": hours,
        "merged_14d": merged_14d,
        "merged_without_human_review": merged_14d and not human_before_merge,
        "human_touch": human_review or commented or merged_by_human,
    }


def record(pr):
    ok, reason, primary = collect.eligibility(pr)
    rec = {
        "id": pr["id"],
        "repo": pr["repository"]["nameWithOwner"].lower(),
        "owner": pr["repository"]["owner"]["login"].lower(),
        "created_at": pr["createdAt"],
        "eligible": ok,
        "reason": reason,
        "primary": primary,
        "author_type": (pr.get("author") or {}).get("__typename"),
    }
    rec.update(collect.classify(pr))
    rec.update(outcomes(pr))
    return rec


def load_pr(node_id):
    return (collect.read_json(collect.pr_path(node_id)) or {}).get("pr")


# --- Statistics -----------------------------------------------------------


def wilson(k, n, z=1.959964):
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo, hi = max(0.0, centre - half), min(1.0, centre + half)
    return {"k": k, "n": n, "p": round(p, 4), "lo": round(lo, 4), "hi": round(hi, 4)}


def prop(records, key):
    return wilson(sum(bool(r[key]) for r in records), len(records))


def cluster_diff(records, group_key, outcome, seed_suffix):
    """Bootstrap CI for P(outcome | group) - P(outcome | not group), resampling repos."""
    by_repo = defaultdict(list)
    for r in records:
        by_repo[r["repo"]].append(r)
    repos = sorted(by_repo)

    def diff(rs):
        a = [r[outcome] for r in rs if r[group_key]]
        b = [r[outcome] for r in rs if not r[group_key]]
        if not a or not b:
            return None
        return sum(a) / len(a) - sum(b) / len(b)

    point = diff(records)
    if point is None:
        return None
    rng = random.Random(f"{collect.SEED}:{seed_suffix}")
    draws = []
    for _ in range(BOOTSTRAP):
        sample = [r for repo in rng.choices(repos, k=len(repos)) for r in by_repo[repo]]
        d = diff(sample)
        if d is not None:
            draws.append(d)
    draws.sort()
    lo = draws[int(0.025 * len(draws))]
    hi = draws[min(len(draws) - 1, int(0.975 * len(draws)))]
    return {"diff": round(point, 4), "lo": round(lo, 4), "hi": round(hi, 4), "repos": len(repos), "draws": len(draws)}


def timing(records):
    reviewed = [r["hours_to_human_review"] for r in records if r["hours_to_human_review"] is not None]
    n = len(records)
    return {
        "within_24h": wilson(sum(h <= 24 for h in reviewed), n),
        "within_72h": wilson(sum(h <= 72 for h in reviewed), n),
        "within_14d": wilson(len(reviewed), n),
        "median_hours_among_reviewed": round(statistics.median(reviewed), 1) if reviewed else None,
    }


def summarize(records):
    return {
        "n": len(records),
        "repos": len({r["repo"] for r in records}),
        "body_link": prop(records, "body_link"),
        "any_link": prop(records, "any_link"),
        **{k: prop(records, k) for k in OUTCOMES},
        "review_class": dict(Counter(r["review_class"] for r in records)),
        "timing": timing(records),
        "tool_mix": dict(Counter(r["tool"] or "entire_only" for r in records)),
    }


# --- Analyses -------------------------------------------------------------


def strata_records():
    out = {}
    for name in collect.STRATA:
        meta = collect.read_json(DATA / "strata" / f"{name}.json")
        if not meta:
            continue
        recs = []
        for v in meta["visited"]:
            if v["status"] != "ok":
                continue
            pr = load_pr(v["node_id"])
            # Guard against stratum files written by an older collector version.
            author = (pr.get("author") or {}).get("login")
            if not collect.stratum_confirms(name, pr.get("body"), author) or not collect.eligibility(pr)[0]:
                raise SystemExit(f"{name}: stale stratum file; rerun `collect.py strata`")
            recs.append(record(pr))
        funnel = Counter(v["status"] for v in meta["visited"])
        out[name] = {"meta": meta, "records": recs, "funnel": dict(funnel)}
    return out


def rq3(strata):
    seen = {}
    for s in strata.values():
        for r in s["records"]:
            if r["tool"] == "claude":
                seen[r["id"]] = r
    out = {}
    for label, recs in {
        "primary": [r for r in seen.values() if r["primary"]],
        "all_eligible": list(seen.values()),
    }.items():
        mixed_repos = {
            repo for repo in {r["repo"] for r in recs}
            if len({r["body_link"] for r in recs if r["repo"] == repo}) == 2
        }
        for scope, subset in {
            "all": recs,
            "mixed_repos": [r for r in recs if r["repo"] in mixed_repos],
        }.items():
            linked = [r for r in subset if r["body_link"]]
            unlinked = [r for r in subset if not r["body_link"]]
            out[f"{label}/{scope}"] = {
                "linked": summarize(linked),
                "unlinked": summarize(unlinked),
                "diff": {
                    k: cluster_diff(subset, "body_link", k, f"rq3:{label}:{scope}:{k}")
                    for k in ("human_review", "merged_14d", "human_touch")
                },
            }
    return out


def rq4():
    cs = collect.read_json(DATA / "case_study.json")
    if not cs:
        return None
    rows, per_repo, truncated = [], {}, 0
    for repo, info in cs["repos"].items():
        first = ts(info["first_link"])
        # Deviation 8: search returns at most 1,000 results, oldest first. For a
        # truncated repository, keep only PRs created before the last collected one.
        p1 = collect.read_json(DATA / "search" / "case_repos" / repo.replace("/", "__") / "p1.json")
        cutoff = None
        if p1 and p1["total_count"] > 1000:
            truncated += 1
            cutoff = max(ts(load_pr(n)["createdAt"]) for n in info["prs"] if load_pr(n))
        recs = []
        for nid in info["prs"]:
            pr = load_pr(nid)
            if not pr or ts(pr["createdAt"]).date() > collect.WINDOW_END:
                continue
            if cutoff and ts(pr["createdAt"]) >= cutoff:
                continue
            r = record(pr)
            if not r["eligible"]:
                continue
            r["after"] = ts(pr["createdAt"]) >= first
            recs.append(r)
        before = sum(not r["after"] for r in recs)
        after = sum(r["after"] for r in recs)
        per_repo[repo] = (before, after)
        if before >= 5 and after >= 5:
            rows.extend(recs)
    included = sorted({r["repo"] for r in rows})
    owners = Counter(r["owner"] for r in rows)
    top_owner_share = round(owners.most_common(1)[0][1] / len(rows), 4) if rows else None
    before = [r for r in rows if not r["after"]]
    after = [r for r in rows if r["after"]]
    return {
        "candidate_repos": len(per_repo),
        "truncated_repos": truncated,
        "included_repos": len(included),
        "included_owners": len(owners),
        "largest_owner_share_of_prs": top_owner_share,
        "before": summarize(before),
        "after": summarize(after),
        "diff_after_minus_before": {
            k: cluster_diff(rows, "after", k, f"rq4:{k}")
            for k in ("human_review", "ai_review", "merged_14d", "merged_without_human_review", "human_touch")
        },
        "after_excluding_largest_owner": summarize(
            [r for r in after if owners and r["owner"] != owners.most_common(1)[0][0]]
        ),
        "before_excluding_largest_owner": summarize(
            [r for r in before if owners and r["owner"] != owners.most_common(1)[0][0]]
        ),
    }


# --- Output ---------------------------------------------------------------


OUTCOME_LABELS = {
    "human_review": "Human review",
    "ai_review": "Automated review",
    "merged_14d": "Merged 14d",
    "merged_without_human_review": "Merged w/o human review",
    "human_touch": "Human touch",
}


def pct(c):
    if not c:
        return "–"
    return f"{100 * c['p']:.0f}% ({100 * c['lo']:.0f}–{100 * c['hi']:.0f})"


def dpp(d):
    if not d:
        return "–"
    f = lambda x: f"{round(100 * x) + 0:+d}"
    return f"{f(d['diff'])} pp ({f(d['lo'])} to {f(d['hi'])})"


def tables(summary):
    L = []
    L.append("# Generated tables\n")
    L.append(f"Generated {summary['generated_at']} by `analyze.py`. Percentages show "
             "Wilson 95% intervals; differences show repository-clustered bootstrap "
             "95% intervals. Aggregates only.\n")
    L.append("## Sampling funnel\n")
    L.append("| Stratum | Confirmed candidates | Visited | Eligible | Primary set | Target reached |")
    L.append("|---|---:|---:|---:|---:|---|")
    for name, s in summary["strata"].items():
        L.append(f"| `{name}` | {s['candidates']} | {s['visited']} | {s['eligible']} | "
                 f"{s['primary']['n']} | {'no' if s['exhausted'] else 'yes'} |")
    L.append("")
    L.append("## RQ1 and RQ2 by stratum (primary set)\n")
    L.append("| Stratum | PRs | Repos | Body link | Any link | Human review | Automated review | "
             "Merged 14d | Merged w/o human review | Human touch |")
    L.append("|---|---:|---:|---|---|---|---|---|---|---|")
    for name, s in summary["strata"].items():
        p = s["primary"]
        L.append(f"| `{name}` | {p['n']} | {p['repos']} | {pct(p['body_link'])} | {pct(p['any_link'])} | "
                 f"{pct(p['human_review'])} | {pct(p['ai_review'])} | {pct(p['merged_14d'])} | "
                 f"{pct(p['merged_without_human_review'])} | {pct(p['human_touch'])} |")
    L.append("")
    L.append("### Review class and timing (primary set)\n")
    L.append("| Stratum | Human | Automated only | None | Human review ≤24h | ≤72h | Median hours (reviewed) | Tool mix |")
    L.append("|---|---:|---:|---:|---|---|---:|---|")
    for name, s in summary["strata"].items():
        p = s["primary"]
        rc, t = p["review_class"], p["timing"]
        mix = ", ".join(f"{k} {v}" for k, v in sorted(p["tool_mix"].items(), key=lambda x: -x[1]))
        L.append(f"| `{name}` | {rc.get('human', 0)} | {rc.get('ai_only', 0)} | {rc.get('none', 0)} | "
                 f"{pct(t['within_24h'])} | {pct(t['within_72h'])} | "
                 f"{t['median_hours_among_reviewed'] if t['median_hours_among_reviewed'] is not None else '–'} | {mix} |")
    L.append("")
    L.append("### Secondary set (all eligible)\n")
    L.append("| Stratum | PRs | Body link | Human review | Merged 14d | Merged w/o human review |")
    L.append("|---|---:|---|---|---|---|")
    for name, s in summary["strata"].items():
        a = s["all_eligible"]
        L.append(f"| `{name}` | {a['n']} | {pct(a['body_link'])} | {pct(a['human_review'])} | "
                 f"{pct(a['merged_14d'])} | {pct(a['merged_without_human_review'])} |")
    L.append("")
    L.append("## RQ3: Claude Code, linked vs unlinked\n")
    L.append("| Set / scope | Linked PRs | Unlinked PRs | Human review (linked) | Human review (unlinked) | "
             "Difference | Merged 14d diff | Human touch diff |")
    L.append("|---|---:|---:|---|---|---|---|---|")
    for key, v in summary["rq3"].items():
        L.append(f"| {key} | {v['linked']['n']} | {v['unlinked']['n']} | {pct(v['linked']['human_review'])} | "
                 f"{pct(v['unlinked']['human_review'])} | {dpp(v['diff']['human_review'])} | "
                 f"{dpp(v['diff']['merged_14d'])} | {dpp(v['diff']['human_touch'])} |")
    L.append("")
    r4 = summary.get("rq4")
    if r4:
        L.append("## RQ4: Entire before and after (case study)\n")
        L.append(f"Candidate repositories: {r4['candidate_repos']}. Included (≥5 AI-assisted PRs "
                 f"in each window): {r4['included_repos']} across {r4['included_owners']} owners. "
                 f"Largest single owner's share of included PRs: "
                 f"{100 * (r4['largest_owner_share_of_prs'] or 0):.0f}%.\n")
        L.append("| Window | PRs | Body link | Human review | Automated review | Merged 14d | Merged w/o human review | Human touch |")
        L.append("|---|---:|---|---|---|---|---|---|")
        for label, key in (("Before", "before"), ("After", "after"),
                           ("Before, excl. largest owner", "before_excluding_largest_owner"),
                           ("After, excl. largest owner", "after_excluding_largest_owner")):
            w = r4[key]
            L.append(f"| {label} | {w['n']} | {pct(w['body_link'])} | {pct(w['human_review'])} | "
                     f"{pct(w['ai_review'])} | {pct(w['merged_14d'])} | "
                     f"{pct(w['merged_without_human_review'])} | {pct(w['human_touch'])} |")
        L.append("")
        L.append("| After minus before | Difference |")
        L.append("|---|---|")
        for k, d in r4["diff_after_minus_before"].items():
            label = OUTCOME_LABELS.get(k, k)
            L.append(f"| {label} | {dpp(d)} |")
        L.append("")
    return "\n".join(L)


def main():
    strata = strata_records()
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "protocol": "PROTOCOL.md",
        "strata": {},
    }
    for name, s in strata.items():
        recs = s["records"]
        summary["strata"][name] = {
            "query": s["meta"]["query"],
            "candidates": s["meta"]["candidates"],
            "visited": len(s["meta"]["visited"]),
            "eligible": len(recs),
            "exhausted": s["meta"]["exhausted"],
            "funnel": s["funnel"],
            "primary": summarize([r for r in recs if r["primary"]]),
            "all_eligible": summarize(recs),
        }
    summary["rq3"] = rq3(strata)
    summary["rq4"] = rq4()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=False) + "\n")
    (RESULTS / "tables.md").write_text(tables(summary) + "\n")
    print(f"wrote {RESULTS / 'summary.json'} and {RESULTS / 'tables.md'}")


if __name__ == "__main__":
    main()
