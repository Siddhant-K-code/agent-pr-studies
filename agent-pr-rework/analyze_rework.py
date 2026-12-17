"""Analysis for the agent PR rework study. See PROTOCOL.md.

  pilot    Mechanics only: mapping, tracing, unit classes, timings, and a list
           of detected reverts and fixes to check by hand. No group comparison.
  analyze  Rates, within-repository differences, cost, review signals, and
           patterns. Writes aggregate-only files to results/.
  audit    A seeded audit sample of detected bad merges and controls: one blank
           sheet per rater, each in its own row order, with the group label held
           in a separate key. Rater 1's sheet and the key go to data/audit/;
           rater 2's sheet goes alone to data/rater2/.
  dossier  A reading file next to each rater's sheet, in its order: revising
           units' text and diffs, fetched from GitHub. No group, tool, or author.
  score    Detector precision, defect types, and miss codes per rater, and
           Cohen's kappa between each pair of raters: rater 1, the second AI
           rater, and the human rater's subset (deviation 9). Writes
           results/audit.json.
  cases    Dossiers for bad merges that meet the naming rule in PROTOCOL.md
           ("Naming cases"). Written to data/cases/ for review, not published.
  repos    The repository frame in visit order, with each repository's frame
           decision and window counts. No outcomes. Writes results/repos.csv.
"""

import argparse
import csv
import json
import random
import statistics
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

import rework as rw

base, a11 = rw.base, rw.a11
INDEX = rw.DATA / "collect.json"
FRAME = rw.DATA / "frame.json"
BOOTSTRAP = a11.BOOTSTRAP
MIN_GROUP = 5

PRIMARY = "bad_merge"
SECONDARY = ["reverted", "fixed_forward", "bad_merge_14", "bad_merge_any", "reworked"]
ROBUSTNESS = [
    "bad_merge_ins", "bad_merge_triv", "bad_merge_code", "referenced_fix",
    "bad_merge_72h", "bad_merge_uncapped", "bad_merge_loose",
]
OUTCOMES = [PRIMARY] + SECONDARY + ROBUSTNESS
REVIEW_SIGNALS = [
    "human_review", "human_review_loose", "human_approval", "approved_silent", "changes_requested",
    "automated_review", "self_merged", "has_threads", "tests_in_diff", "ci_success", "open_under_1h",
]
# PROTOCOL.md, "Secondary analysis: issue-linked pull requests"
ISSUE_LINK_OUTCOMES = [PRIMARY, "reverted", "bad_merge_72h", "human_review", "human_approval"]
COST_DIST = [
    "revised_lines", "fix_line_share", "fix_units", "fix_prs", "fix_commits", "fix_churn",
    "fix_people", "hours_to_first_fix",
]
COST_FLAGS = [
    "reverted", "fast_fix", "released_before_fix", "release_published_between", "fix_by_agent",
    "fix_same_author", "fix_touched_tests", "fix_has_issue",
]
FIX_HOUR_BUCKETS = ((24, "<1d"), (72, "1-3d"), (168, "3-7d"), (10 ** 9, "7-28d"))
CASE_MIN_STARS = 1000
# PROTOCOL.md, deviation 4: GitHub deletes checks and statuses in public repositories after 90 days.
CI_RETENTION = timedelta(days=90)
# PROTOCOL.md, deviation 8: repositories fetched before this time are the November-only CI subset.
CI_NOVEMBER_CUTOFF = "2026-12-01T00:00:00Z"


# --- loading --------------------------------------------------------------


def frame_entries():
    frame = rw.read_json(FRAME) or {}
    return {e["repo"]: e for e in frame.get("eligible", [])}


def selected():
    index = rw.read_json(INDEX)
    if not index:
        raise SystemExit("data/collect.json missing; run collect_rework.py collect first")
    return index


def iter_repos(names=None):
    frame = frame_entries()
    for name in names or selected()["selected"]:
        repo = rw.load_repo(name, frame.get(name))
        if repo is not None:
            yield repo


def ci_readable(rec):
    """Merged within the check retention period before its repository was fetched (deviation 4).
    Applies to every state, not only NONE, so the excluded rows do not depend on the CI result."""
    if not rec.get("fetched_at"):
        return True
    return rw.parse_ts(rec["merged_at"]) >= rw.parse_ts(rec["fetched_at"]) - CI_RETENTION


def derive(rec):
    rec["has_threads"] = rec["review_threads"] > 0
    rec["ci_readable"] = ci_readable(rec)
    rec["ci_success"] = rec["ci_state"] == "SUCCESS" if rec["ci_readable"] else None
    rec["open_under_1h"] = rec["hours_open"] < 1
    rec["revised_lines"] = rec["fixed_lines"] + rec["reverted_lines"]
    rec["fix_has_issue"] = rec["fix_closing_issues"] > 0
    rec["vs_strict"] = True if rec["group"] == "agent" else (False if rec["strict_baseline"] else None)
    rec["vs_baseline"] = True if rec["group"] == "agent" else (False if rec["group"] == "baseline" else None)
    return rec


def load_records(names=None):
    recs = []
    for repo in iter_repos(names):
        recs.extend(derive(r) for r in repo.records())
    return recs


# --- statistics -----------------------------------------------------------


def cluster_ratio(records, num, den, label):
    """Ratio of sums with a repository-resampling 95% interval."""
    by_repo = defaultdict(lambda: [0.0, 0.0])
    for r in records:
        by_repo[r["repo"]][0] += num(r)
        by_repo[r["repo"]][1] += den(r)
    repos = sorted(by_repo)
    if not repos:
        return None

    def est(weights):
        n = sum(w * by_repo[r][0] for r, w in weights.items())
        d = sum(w * by_repo[r][1] for r, w in weights.items())
        return n / d if d else None

    point = est({r: 1 for r in repos})
    if point is None:
        return None
    rng = random.Random(f"{rw.SEED}:{label}")
    draws = sorted(
        d for d in (est(Counter(rng.choices(repos, k=len(repos)))) for _ in range(BOOTSTRAP)) if d is not None
    )
    return {
        "value": round(point, 4),
        "lo": round(draws[int(0.025 * len(draws))], 4),
        "hi": round(draws[min(len(draws) - 1, int(0.975 * len(draws)))], 4),
        "n": len(records),
        "repos": len(repos),
    }


def rate(records, key, label):
    rs = [r for r in records if r.get(key) is not None]
    return cluster_ratio(rs, lambda r: float(bool(r[key])), lambda r: 1.0, label)


def adjusted(records, group_key, outcome, cell_fn, label):
    res = a11.adjusted_diff(records, group_key, outcome, cell_fn, label, min_group=MIN_GROUP)
    if res:
        res["cells"] = len(res["cells"])  # cell labels name repositories
    return res


def by_repo_cell(r):
    return r["repo"]


def by_repo_size(r):
    return (r["repo"], r["size_band"])


def dist(values):
    v = sorted(x for x in values if x is not None)
    if not v:
        return None

    def q(p):
        return v[min(len(v) - 1, int(p * len(v)))]

    return {
        "n": len(v), "mean": round(statistics.fmean(v), 2), "median": round(statistics.median(v), 2),
        "p75": round(q(0.75), 2), "p90": round(q(0.9), 2), "max": round(v[-1], 2),
    }


def share(records, key):
    rs = [r for r in records if r.get(key) is not None]
    return {"k": sum(bool(r[key]) for r in rs), "n": len(rs),
            "p": round(sum(bool(r[key]) for r in rs) / len(rs), 4) if rs else None}


def hour_bucket(h):
    return next(label for limit, label in FIX_HOUR_BUCKETS if h < limit)


# --- pilot ----------------------------------------------------------------


def pilot_cmd(args):
    index = selected()
    names = [d["repo"] for d in index["visited"]]
    frame = frame_entries()
    out = {"visited": len(names), "reasons": index["reasons"], "repos": [], "checks": []}
    totals = Counter()
    for name in names:
        trace_doc = rw.read_json(rw.DATA / "trace" / f"{rw.slug(name)}.json")
        prs_doc = rw.read_json(rw.DATA / "prs" / f"{rw.slug(name)}.json")
        row = {"repo": name}
        if prs_doc:
            row.update(prs=len(prs_doc["prs"]), pages=prs_doc["pages"], cost=prs_doc["cost"],
                       counts=prs_doc["frame_counts"], frame_reasons=prs_doc["frame_reasons"])
        if trace_doc:
            row.update({k: trace_doc.get(k) for k in (
                "status", "reason", "window_prs", "tracked_prs", "mapped_share", "unmapped",
                "land_methods", "deepened", "clone_kb", "timings")})
        if trace_doc and trace_doc.get("status") == "ok":
            tr = trace_doc["trace"]
            row["commits"] = len(trace_doc["commits"])
            row["tags"] = len(trace_doc["tags"])
            row["tracked_lines"] = sum(a["lines"] for a in tr["added"].values())
            row["skipped_lines"] = dict(sum((Counter(v) for v in tr["skipped"].values()), Counter()))
            row["events"] = dict(sum((Counter({e[3]: e[4]}) for e in tr["events"]), Counter()))
            repo = rw.Repo(prs_doc, trace_doc, frame.get(name))
            row["unit_classes"] = dict(Counter(u["cls"] for u in repo.units.values()))
            recs = [derive(r) for r in repo.records()]
            row["records"] = len(recs)
            row["groups"] = dict(Counter(r["group"] for r in recs))
            row["outcomes"] = {k: sum(bool(r[k]) for r in recs) for k in OUTCOMES}
            for k, v in row["outcomes"].items():
                totals[k] += v
            totals["records"] += len(recs)
            for r in recs:
                if r[PRIMARY]:
                    for f in r["fixes"]:
                        unit = repo.units[f["unit"]]
                        out["checks"].append({
                            "pr": r["url"], "pr_title": repo.prs[r["number"]]["title"],
                            "fix": f["url"], "fix_title": unit["title"], "cls": f["cls"],
                            "hours": f["hours"], "lines": f["lines"],
                            "explicit_revert": f["explicit_revert"], "referenced": f["referenced"],
                        })
        out["repos"].append(row)
    out["totals"] = dict(totals)
    rw.write_json(rw.DATA / "pilot.json", out)
    for row in out["repos"]:
        print(json.dumps(row, sort_keys=True))
    print(f"\ntotals: {dict(totals)}")
    rng = random.Random(rw.SEED)
    sample = rng.sample(out["checks"], min(args.checks, len(out["checks"])))
    print(f"\n{len(out['checks'])} revising units on bad merges; {len(sample)} to check by hand:")
    for c in sample:
        print(f"- [{c['cls']}{' revert' if c['explicit_revert'] else ''}{' ref' if c['referenced'] else ''}"
              f" {c['hours']}h {c['lines']}l] {c['pr']} {c['pr_title'][:60]!r}\n    <- {c['fix']} {c['fix_title'][:70]!r}")
    print(f"\nwrote {rw.DATA / 'pilot.json'}")


# --- analyze --------------------------------------------------------------


def group_rates(recs, keys, groups, label):
    out = {}
    for gname, members in groups.items():
        out[gname] = {k: rate(members, k, f"{label}:{gname}:{k}") for k in keys}
    return out


def comparisons(recs, outcomes, label):
    out = {}
    for key in ("vs_strict", "vs_baseline"):
        out[key] = {}
        for o in outcomes:
            out[key][o] = {
                "repo": adjusted(recs, key, o, by_repo_cell, f"{label}:{key}:{o}:repo"),
                "repo_size": adjusted(recs, key, o, by_repo_size, f"{label}:{key}:{o}:repo_size"),
            }
    return out


def cost_block(bad, label):
    return {
        "n": len(bad),
        "dist": {k: dist(r[k] for r in bad) for k in COST_DIST},
        "flags": {k: share(bad, k) for k in COST_FLAGS},
        "first_fix_after": dict(Counter(hour_bucket(r["hours_to_first_fix"]) for r in bad
                                        if r["hours_to_first_fix"] is not None)),
    }


def workload(members, label):
    """Organization-level rates: revised lines per 1,000 tracked lines and fix units per 100 PRs."""
    return {
        "revised_per_kloc": cluster_ratio(
            members, lambda r: r["revised_lines"], lambda r: r["tracked_lines"] / 1000, f"{label}:kloc"),
        "fix_units_per_100": cluster_ratio(
            members, lambda r: r["fix_units"] if r["bad_merge"] else 0, lambda r: 0.01, f"{label}:units"),
        "people_per_100": cluster_ratio(
            members, lambda r: r["fix_people"] if r["bad_merge"] else 0, lambda r: 0.01, f"{label}:people"),
    }


def signal_block(members, s, label):
    """Bad-merge rate with and without one review signal, plus the within-repository difference."""
    with_s = [r for r in members if r[s]]
    without = [r for r in members if r[s] is not None and not r[s]]
    return {
        "prevalence": share(members, s),
        "bad_with": rate(with_s, PRIMARY, f"{label}:{s}:with"),
        "bad_without": rate(without, PRIMARY, f"{label}:{s}:without"),
        "adjusted": adjusted(members, s, PRIMARY, by_repo_cell, f"{label}:{s}:adj"),
        # PROTOCOL.md, deviation 10 (exploratory): the same comparison within repository and size band.
        "adjusted_size": adjusted(members, s, PRIMARY, by_repo_size, f"{label}:{s}:adj_size"),
    }


def review_block(members, label):
    """Bad-merge rate by review signal within one group, plus within-repository differences."""
    return {s: signal_block(members, s, label) for s in REVIEW_SIGNALS}


def fetched_before_ci_cutoff(rec):
    """The repository was fetched before CI_NOVEMBER_CUTOFF (deviation 8)."""
    return bool(rec.get("fetched_at")) and rw.parse_ts(rec["fetched_at"]) < rw.parse_ts(CI_NOVEMBER_CUTOFF)


def ci_november_block(members, label):
    """Deviation 8: the CI analyses again, on repositories fetched in November only."""
    sub = [r for r in members if fetched_before_ci_cutoff(r)]
    bad = [r for r in sub if r[PRIMARY]]
    rest = [r for r in sub if not r[PRIMARY]]
    out = signal_block(sub, "ci_success", label)
    out.update({
        "repos": len({r["repo"] for r in sub}),
        "records": len(sub),
        "ci_not_read": sum(not r["ci_readable"] for r in sub),
        "miss": {"bad": share(bad, "ci_success"), "rest": share(rest, "ci_success")},
        "ci_state_bad": dict(Counter(r["ci_state"] if r["ci_readable"] else "not_read" for r in bad)),
    })
    return out


def miss_block(members):
    """Review and verification signals among bad merges versus the rest of the group."""
    bad = [r for r in members if r[PRIMARY]]
    rest = [r for r in members if not r[PRIMARY]]
    return {s: {"bad": share(bad, s), "rest": share(rest, s)} for s in REVIEW_SIGNALS}


def pattern_block(bad):
    paths = Counter()
    for r in bad:
        for p in r["fixed_paths"]:
            paths[rw.path_kind(p)] += 1
    first_cls = Counter(r["fixes"][0]["cls"] for r in bad if r["fixes"])
    return {
        "size_band": dict(Counter(r["size_band"] for r in bad)),
        "land_method": dict(Counter(r["land_method"] for r in bad)),
        "star_band": dict(Counter(r["star_band"] for r in bad)),
        "ci_state": dict(Counter(r["ci_state"] if r["ci_readable"] else "not_read" for r in bad)),
        "fixed_path_kinds": dict(paths),
        "first_revision_class": dict(first_cls),
    }


def heterogeneity(recs, key="vs_strict", outcome=PRIMARY):
    """Repositories where the agent rate is above, equal to, or below the comparison rate."""
    cells = defaultdict(lambda: [[0, 0], [0, 0]])
    for r in recs:
        if r[key] is None:
            continue
        c = cells[r["repo"]][int(r[key])]
        c[0] += 1
        c[1] += int(bool(r[outcome]))
    tally = Counter()
    for (n0, k0), (n1, k1) in cells.values():
        if n0 >= MIN_GROUP and n1 >= MIN_GROUP:
            d = k1 / n1 - k0 / n0
            tally["agent_higher" if d > 0 else ("agent_lower" if d < 0 else "equal")] += 1
    return dict(tally)


def issue_link_block(members, label):
    """Issue-linked minus unlinked pull requests, within repository, for one group."""
    sub = [dict(r, vs_linked=bool(r["issue_linked"])) for r in members]
    return {
        "prevalence": share(members, "issue_linked"),
        "repos_with_both": sum(
            1 for cell in _repo_counts(sub, "vs_linked").values() if min(cell) >= MIN_GROUP),
        "outcomes": {o: {
            "linked": rate([r for r in sub if r["vs_linked"]], o, f"{label}:{o}:linked"),
            "unlinked": rate([r for r in sub if not r["vs_linked"]], o, f"{label}:{o}:unlinked"),
            "adjusted": adjusted(sub, "vs_linked", o, by_repo_cell, f"{label}:{o}:adj"),
        } for o in ISSUE_LINK_OUTCOMES},
    }


def precision_weighted(rates, audit):
    """PROTOCOL.md, "Audit" and "Analysis": the bad-merge rate times the audit's precision (the
    confirmed share in the bad_merge sample), per group and per rater. The bounds multiply the
    rate's interval by the precision's Wilson interval, so they are wide on purpose."""
    if not audit:
        return None
    out = {"headline_rater": audit.get("headline_rater")}
    for rater, cells in audit.get("raters", {}).items():
        out[rater] = {}
        for g in ("agent", "strict_baseline"):
            r, p = rates[g][PRIMARY], (cells.get(f"{g}:bad_merge") or {}).get("confirmed")
            if not r or not p or not p.get("n"):
                out[rater][g] = None
                continue
            out[rater][g] = {"value": round(r["value"] * p["p"], 4), "lo": round(r["lo"] * p["lo"], 4),
                             "hi": round(r["hi"] * p["hi"], 4), "precision": p["p"], "audited": p["n"]}
    return out


def _repo_counts(records, key):
    cells = defaultdict(lambda: [0, 0])
    for r in records:
        cells[r["repo"]][int(bool(r[key]))] += 1
    return cells


def analyze_cmd(args):
    index = selected()
    all_recs = load_records()
    recs = [r for r in all_recs if r["tracked_lines"] > 0]
    agent = [r for r in recs if r["group"] == "agent"]
    strict = [r for r in recs if r["strict_baseline"]]
    baseline = [r for r in recs if r["group"] == "baseline"]
    groups = {"agent": agent, "strict_baseline": strict, "baseline": baseline}
    tools = sorted({r["tool"] for r in agent if r["tool"]})
    summary = {
        "params": {
            "seed": rw.SEED, "window": [rw.WINDOW_START, rw.WINDOW_END], "horizon_days": rw.HORIZON_DAYS,
            "frame_target": rw.FRAME_TARGET, "bootstrap": BOOTSTRAP, "min_group": MIN_GROUP,
        },
        "frame": {
            "visited": len(index["visited"]), "selected": len(index["selected"]),
            "exclusions": index["reasons"],
            "star_bands": dict(Counter(frame_entries().get(n, {}).get("star_band") for n in index["selected"])),
        },
        "records": {
            "landed_in_window": len(all_recs),
            "no_tracked_lines": dict(Counter(r["group"] for r in all_recs if r["tracked_lines"] == 0)),
            "analyzed": dict(Counter(r["group"] for r in recs)),
            "strict_baseline": len(strict),
            "agent_by_tool": dict(Counter(r["tool"] for r in agent)),
            "ci_not_read": {g: sum(not r["ci_readable"] for r in m) for g, m in groups.items()},
        },
        "rates": group_rates(recs, OUTCOMES, groups, "rate"),
        "comparisons": comparisons(recs, OUTCOMES, "cmp"),
        "by_tool": {},
        "by_star_band": {},
        "heterogeneity": heterogeneity(recs),
        "workload": {g: workload(m, f"work:{g}") for g, m in groups.items()},
        "cost": {g: cost_block([r for r in m if r[PRIMARY]], g) for g, m in groups.items()},
        "review": {g: review_block(m, f"review:{g}") for g, m in (("agent", agent), ("strict_baseline", strict))},
        "miss_signals": {g: miss_block(m) for g, m in (("agent", agent), ("strict_baseline", strict))},
        "ci_november_only": {g: ci_november_block(m, f"ci_nov:{g}")
                             for g, m in (("agent", agent), ("strict_baseline", strict))},
        "patterns": {g: pattern_block([r for r in m if r[PRIMARY]]) for g, m in groups.items()},
        "issue_link": {g: issue_link_block(m, f"issue:{g}") for g, m in (("agent", agent), ("strict_baseline", strict))},
    }
    for t in tools:
        sub = [dict(r, vs_tool=(r["tool"] == t) if r["group"] == "agent" else (False if r["strict_baseline"] else None))
               for r in recs if r["tool"] == t or r["strict_baseline"]]
        summary["by_tool"][t] = {
            "n": sum(r["tool"] == t for r in recs),
            "rate": rate([r for r in agent if r["tool"] == t], PRIMARY, f"tool:{t}"),
            "adjusted": adjusted(sub, "vs_tool", PRIMARY, by_repo_cell, f"tool:{t}:adj"),
        }
    for band in sorted({r["star_band"] for r in recs}):
        sub = [r for r in recs if r["star_band"] == band]
        summary["by_star_band"][band] = {
            "agent": rate([r for r in sub if r["group"] == "agent"], PRIMARY, f"band:{band}:agent"),
            "strict_baseline": rate([r for r in sub if r["strict_baseline"]], PRIMARY, f"band:{band}:strict"),
            "adjusted": adjusted(sub, "vs_strict", PRIMARY, by_repo_cell, f"band:{band}:adj"),
        }
    summary["precision_weighted"] = precision_weighted(summary["rates"], rw.read_json(rw.RESULTS / "audit.json"))
    rw.RESULTS.mkdir(exist_ok=True)
    (rw.RESULTS / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    (rw.RESULTS / "tables.md").write_text(tables(summary) + "\n")
    print(f"wrote {rw.RESULTS / 'summary.json'} and {rw.RESULTS / 'tables.md'}")


def fmt_rate(x):
    return "n/a" if not x else f"{100 * x['value']:.1f}% [{100 * x['lo']:.1f}, {100 * x['hi']:.1f}] (n={x['n']})"


def fmt_diff(x):
    if not x:
        return "n/a"
    return f"{100 * x['diff']:+.1f} pp [{100 * x['lo']:+.1f}, {100 * x['hi']:+.1f}] ({x['n_with']} vs {x['n_without']}, {x['repos']} repos)"


def fmt_share(x):
    return "n/a" if not x or not x["n"] else f"{100 * x['p']:.1f}% ({x['k']}/{x['n']})"


def tables(s):
    L = ["# Generated tables: agent PR rework study\n"]
    L.append(f"Frame: {s['frame']['selected']} repositories selected of {s['frame']['visited']} visited. "
             f"Records: {s['records']['analyzed']}.\n")
    L.append("## Outcome rates within 28 days (repository-resampled 95% intervals)\n")
    L.append("| Outcome | Agent | Strict baseline | Baseline |")
    L.append("|---|---|---|---|")
    for o in OUTCOMES:
        L.append(f"| {o} | " + " | ".join(fmt_rate(s["rates"][g][o]) for g in ("agent", "strict_baseline", "baseline")) + " |")
    L.append("\n## Agent minus comparison, within repository\n")
    L.append("| Outcome | vs strict baseline (repo) | vs strict baseline (repo x size) | vs baseline (repo) |")
    L.append("|---|---|---|---|")
    for o in OUTCOMES:
        c = s["comparisons"]
        L.append(f"| {o} | {fmt_diff(c['vs_strict'][o]['repo'])} | {fmt_diff(c['vs_strict'][o]['repo_size'])} "
                 f"| {fmt_diff(c['vs_baseline'][o]['repo'])} |")
    L.append(f"\nRepositories by sign of the agent minus strict-baseline difference: {s['heterogeneity']}\n")
    pw = s.get("precision_weighted")
    if pw:
        L.append(f"## Bad-merge rate times audit precision (sensitivity; headline rater {pw['headline_rater']})\n")
        L.append("| Rater | Agent | Strict baseline |")
        L.append("|---|---|---|")
        for rater, v in pw.items():
            if rater == "headline_rater" or not any(v.values()):
                continue
            L.append(f"| {rater} | " + " | ".join(
                "n/a" if not v.get(g) else f"{100 * v[g]['value']:.1f}% [{100 * v[g]['lo']:.1f}, {100 * v[g]['hi']:.1f}]"
                f" (precision {100 * v[g]['precision']:.0f}% of {v[g]['audited']})"
                for g in ("agent", "strict_baseline")) + " |")
        L.append("")
    L.append("## By agent tool (bad merge, 28 days)\n")
    L.append("| Tool | Rate | Within repository vs strict baseline |")
    L.append("|---|---|---|")
    for t, v in s["by_tool"].items():
        L.append(f"| {t} | {fmt_rate(v['rate'])} | {fmt_diff(v['adjusted'])} |")
    L.append("\n## By star band (bad merge, 28 days)\n")
    L.append("| Stars | Agent | Strict baseline | Within repository |")
    L.append("|---|---|---|---|")
    for b, v in s["by_star_band"].items():
        L.append(f"| {b} | {fmt_rate(v['agent'])} | {fmt_rate(v['strict_baseline'])} | {fmt_diff(v['adjusted'])} |")
    L.append("\n## Workload\n")
    L.append("| Measure | Agent | Strict baseline | Baseline |")
    L.append("|---|---|---|---|")
    for k in ("revised_per_kloc", "fix_units_per_100", "people_per_100"):
        L.append(f"| {k} | " + " | ".join(_fmt_value(s["workload"][g][k])
                                          for g in ("agent", "strict_baseline", "baseline")) + " |")
    L.append("\n## Cost of bad merges (median / p75 / p90)\n")
    L.append("| Measure | Agent | Strict baseline |")
    L.append("|---|---|---|")
    for k in COST_DIST:
        L.append(f"| {k} | " + " | ".join(_fmt_dist(s["cost"][g]["dist"][k]) for g in ("agent", "strict_baseline")) + " |")
    for k in COST_FLAGS:
        L.append(f"| {k} | " + " | ".join(fmt_share(s["cost"][g]["flags"][k]) for g in ("agent", "strict_baseline")) + " |")
    L.append("\n## Review and bad merges\n")
    L.append("| Signal | Group | Prevalence | Bad with | Bad without | Within repository "
             "| Within repository and size band (exploratory, deviation 10) |")
    L.append("|---|---|---|---|---|---|---|")
    for g in ("agent", "strict_baseline"):
        for sig, v in s["review"][g].items():
            L.append(f"| {sig} | {g} | {fmt_share(v['prevalence'])} | {fmt_rate(v['bad_with'])} "
                     f"| {fmt_rate(v['bad_without'])} | {fmt_diff(v['adjusted'])} "
                     f"| {fmt_diff(v.get('adjusted_size'))} |")
    L.append("\n## CI success, repositories fetched in November only (sensitivity, deviation 8)\n")
    L.append("| Group | Repos | Records | CI not read | Prevalence | Bad with | Bad without | Within repository "
             "| Within repository and size band (exploratory) | Among bad | Among the rest |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for g in ("agent", "strict_baseline"):
        v = s["ci_november_only"][g]
        L.append(f"| {g} | {v['repos']} | {v['records']} | {v['ci_not_read']} | {fmt_share(v['prevalence'])} "
                 f"| {fmt_rate(v['bad_with'])} | {fmt_rate(v['bad_without'])} | {fmt_diff(v['adjusted'])} "
                 f"| {fmt_diff(v.get('adjusted_size'))} | {fmt_share(v['miss']['bad'])} | {fmt_share(v['miss']['rest'])} |")
    for g in ("agent", "strict_baseline"):
        L.append(f"- {g}, CI state among bad merges: "
                 + json.dumps(s["ci_november_only"][g]["ci_state_bad"], sort_keys=True))
    L.append("\n## Patterns among bad merges\n")
    for g in ("agent", "strict_baseline"):
        L.append(f"- {g}: " + json.dumps(s["patterns"][g], sort_keys=True))
    L.append("\n## Issue-linked minus unlinked pull requests (secondary, within repository)\n")
    L.append("| Group | Outcome | Linked | Unlinked | Within repository |")
    L.append("|---|---|---|---|---|")
    for g in ("agent", "strict_baseline"):
        v = s["issue_link"][g]
        for o, x in v["outcomes"].items():
            L.append(f"| {g} | {o} | {fmt_rate(x['linked'])} | {fmt_rate(x['unlinked'])} | {fmt_diff(x['adjusted'])} |")
        L.append(f"| {g} | linked share | {fmt_share(v['prevalence'])} | | {v['repos_with_both']} repos with both |")
    return "\n".join(L)


def _fmt_value(x):
    return "n/a" if not x else f"{x['value']:.2f} [{x['lo']:.2f}, {x['hi']:.2f}]"


def _fmt_dist(x):
    return "n/a" if not x else f"{x['median']} / {x['p75']} / {x['p90']} (n={x['n']})"


# --- audit ----------------------------------------------------------------

AUDIT_FIELDS = [
    "audit_id", "pr_url", "pr_title", "unit_urls", "unit_titles", "first_unit_hours", "unit_lines",
    "is_defect", "introduced_by_pr", "defect_type", "how_missed", "severity", "notes",
]
KEY_FIELDS = ["audit_id", "repo", "number", "group", "tool", "sample"]
RATERS = ("rater1", "rater2")
HEADLINE_RATER = "rater2"  # the human rater; PROTOCOL.md, "Raters"
# PROTOCOL.md, deviation 9: a second AI rater codes the whole sample in data/rater2_ai/. A human
# subset (the first HUMAN_SUBSET rows of rater 2's seeded-order sheet) was planned and dropped;
# score still reads rater 2's sheet, which stays blank.
SCORED_RATERS = ("rater1", "rater2_ai", "rater2")
HUMAN_SUBSET = 40
CODES = {
    "is_defect": ("yes", "no", "unclear"),
    "introduced_by_pr": ("yes", "no", "unclear"),
    "defect_type": ("logic", "edge_case", "crash", "regression", "api_misuse", "build_ci",
                    "config_dependency", "security", "performance", "test_only", "documentation", "other"),
    "how_missed": ("no_human_review", "approved_without_comments", "review_missed_defect", "no_tests",
                   "tests_insufficient", "ci_failing_at_merge", "outside_diff", "environment_specific",
                   "unclear"),
    "severity": ("user_facing", "build_ci", "degraded", "minor"),
}
KEEP_OUT = {
    "rater1": "Do not open key.csv. Rater 2 codes later; their labels stay\nin data/rater2/.",
    "rater2": "This folder holds only your sheet and these instructions.\nDo not open data/audit/, which holds the key and rater 1's sheet, until\nyour labels are final.",
}
INSTRUCTIONS = """Rework study audit: instructions for {rater}

Code every row of {rater}.csv on your own. {keep_out}

The sheet hides the group, the tool, the author, and why each row was drawn.
The linked GitHub pages show the author and sometimes a tool marker. Do not
look these up or use them.

For each row, read the pull request (pr_url) and its revising units
(unit_urls; "(direct commit)" means a commit pushed without a pull request).
Every row has at least one: a later change to lines the pull request added.
first_unit_hours is the time from merge to the first listed unit; unit_lines
is how many of the pull request's added lines the listed units changed.

is_defect         Does a revising unit revert this pull request, or fix a
                  defect or omission in what it added? A planned revert
                  (feature flag, experiment, temporary change) is no.
introduced_by_pr  Was that defect in this pull request's change?
notes             One line naming the defect, or why not.

Only when is_defect and introduced_by_pr are both yes, also fill in
defect_type, how_missed (the main reason only), and severity.

Allowed values:
{codes}
"""


def sheet_path(name):
    """Rater 1's sheet sits with the key in data/audit/; rater 2's has its own folder, so it cannot show either."""
    return rw.DATA / ("audit" if name == "rater1" else name) / f"{name}.csv"


def shown_units(r):
    """The revising units an auditor sees: confirmed, else loose, else any rework (controls)."""
    return r["fixes"] or r["fixes_loose"] or r["rework_units"][:5]


def read_sheet(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("is_defect") or "").strip()]


def audit_cmd(args):
    out = rw.DATA / "audit"
    coded = [str(sheet_path(name)) for name in RATERS if read_sheet(sheet_path(name))]
    if coded and not args.force:
        raise SystemExit(f"{', '.join(coded)} already has labels; refusing to overwrite (use --force)")
    recs = [r for r in load_records() if r["tracked_lines"] > 0]
    rng = random.Random(f"{rw.SEED}:audit")
    picks = []
    for gname, pred in (("agent", lambda r: r["group"] == "agent"), ("strict_baseline", lambda r: r["strict_baseline"])):
        bad = sorted((r for r in recs if pred(r) and r[PRIMARY]), key=lambda r: r["id"])
        loose = sorted((r for r in recs if pred(r) and r["bad_merge_loose"] and not r[PRIMARY]), key=lambda r: r["id"])
        ctrl = sorted((r for r in recs if pred(r) and r["reworked"] and not r["bad_merge_loose"]), key=lambda r: r["id"])
        picks += [(r, gname, "bad_merge") for r in rng.sample(bad, min(args.per_group, len(bad)))]
        picks += [(r, gname, "loose_only") for r in rng.sample(loose, min(args.misses, len(loose)))]
        picks += [(r, gname, "reworked_control") for r in rng.sample(ctrl, min(args.controls, len(ctrl)))]
    rng.shuffle(picks)
    titles = {}
    for name in {r["repo"] for r, _, _ in picks}:
        doc = rw.read_json(rw.DATA / "prs" / f"{rw.slug(name)}.json") or {}
        titles.update({(name.lower(), p["number"]): p["title"] for p in doc.get("prs", [])})
    rows, keys = [], []
    for i, (r, gname, sample) in enumerate(picks, 1):
        aid = f"A{i:04d}"
        units = shown_units(r)
        # Computed the same way for every sample; the detector's own counts would reveal the sample.
        rows.append({
            "audit_id": aid, "pr_url": r["url"], "pr_title": titles.get((r["repo"], r["number"]), ""),
            "unit_urls": " ; ".join(f["url"] for f in units),
            "unit_titles": " ; ".join(titles.get((r["repo"], f["number"]), "") if f["number"] else "(direct commit)"
                                      for f in units),
            "first_unit_hours": min((f["hours"] for f in units), default=""),
            "unit_lines": sum(f["lines"] for f in units),
        })
        keys.append({"audit_id": aid, "repo": r["repo"], "number": r["number"], "group": gname,
                     "tool": r["tool"], "sample": sample})
    out.mkdir(parents=True, exist_ok=True)
    codes = "\n".join(f"  {field}: {' | '.join(vals)}" for field, vals in CODES.items())
    for name in RATERS:
        # Each rater gets the same rows in an independent order, so order effects do not align.
        order = rows[:] if name == "rater1" else random.Random(f"{rw.SEED}:audit:{name}").sample(rows, len(rows))
        path = sheet_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as f:
            sheet = csv.DictWriter(f, AUDIT_FIELDS)
            sheet.writeheader()
            sheet.writerows(order)
        (path.parent / f"{name}_instructions.txt").write_text(
            INSTRUCTIONS.format(rater=name, keep_out=KEEP_OUT[name], codes=codes))
    with open(out / "key.csv", "w", newline="") as k:
        key = csv.DictWriter(k, KEY_FIELDS)
        key.writeheader()
        key.writerows(keys)
    print(f"wrote {len(rows)} rows to {', '.join(str(sheet_path(n)) for n in RATERS)} (key in {out / 'key.csv'})")


def _code(row, field):
    return (row.get(field) or "").strip().lower()


def _confirmed(row):
    return "yes" if _code(row, "is_defect") == "yes" and _code(row, "introduced_by_pr") == "yes" else "no"


def cohen_kappa(pairs):
    """Unweighted Cohen's kappa for paired labels."""
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in ca) / n ** 2
    return None if pe == 1 else (po - pe) / (1 - pe)


def agreement(pairs, label):
    """Kappa with a 95% bootstrap interval over rows, and raw agreement."""
    k = cohen_kappa(pairs)
    if k is None:
        # Undefined when both raters used one label throughout; raw agreement still holds.
        return {"n": len(pairs), "kappa": None, "kappa_ci": None,
                "agreement": round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None}
    rng = random.Random(f"{rw.SEED}:kappa:{label}")
    draws = sorted(v for v in (cohen_kappa([rng.choice(pairs) for _ in pairs]) for _ in range(BOOTSTRAP))
                   if v is not None)
    lo, hi = (draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]) if draws else (None, None)
    return {"n": len(pairs), "kappa": round(k, 3), "kappa_ci": [round(lo, 3), round(hi, 3)] if draws else None,
            "agreement": round(sum(a == b for a, b in pairs) / len(pairs), 3)}


def rater_estimates(rows, key):
    out = {}
    for gname in ("agent", "strict_baseline"):
        for sample in ("bad_merge", "loose_only", "reworked_control"):
            rs = [r for r in rows if key[r["audit_id"]]["group"] == gname and key[r["audit_id"]]["sample"] == sample]
            confirmed = [r for r in rs if _confirmed(r) == "yes"]
            out[f"{gname}:{sample}"] = {
                "coded": len(rs),
                "confirmed": base.wilson(len(confirmed), len(rs)),
                "defect_type": dict(Counter(_code(r, "defect_type") for r in confirmed)),
                "how_missed": dict(Counter(_code(r, "how_missed") for r in confirmed)),
                "severity": dict(Counter(_code(r, "severity") for r in confirmed)),
            }
    return out


def pair_agreement(a, b, both, prefix=""):
    """Kappa and raw agreement between two sheets on the rows both coded."""
    agree = {f: agreement([(_code(a[i], f), _code(b[i], f)) for i in both], prefix + f)
             for f in ("is_defect", "introduced_by_pr")}
    agree["confirmed"] = agreement([(_confirmed(a[i]), _confirmed(b[i])) for i in both], prefix + "confirmed")
    both_confirmed = [i for i in both if _confirmed(a[i]) == _confirmed(b[i]) == "yes"]
    for f in ("defect_type", "how_missed", "severity"):
        agree[f] = agreement([(_code(a[i], f), _code(b[i], f)) for i in both_confirmed], prefix + f)
    return agree


def sheet_order(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return [r["audit_id"] for r in csv.DictReader(f)]


def score_cmd(args):
    with open(rw.DATA / "audit" / "key.csv", newline="") as f:
        key = {row["audit_id"]: row for row in csv.DictReader(f)}
    paths = {name: Path(getattr(args, name, None) or sheet_path(name)) for name in SCORED_RATERS}
    sheets = {name: {r["audit_id"]: r for r in read_sheet(path)} for name, path in paths.items()}
    for name, rows in sheets.items():
        bad = sorted({f"{f}={_code(r, f)}" for r in rows.values() for f, vals in CODES.items()
                      if _code(r, f) and _code(r, f) not in vals})
        if bad:
            print(f"warning: {name} has values outside the codes: {', '.join(bad[:10])}")
    complete = {name: len(rows) == len(key) for name, rows in sheets.items()}
    # PROTOCOL.md, "Raters": the human rater is the headline only with a complete sheet.
    headline = HEADLINE_RATER if complete[HEADLINE_RATER] else "rater1"
    subset = set(sheet_order(paths["rater2"])[:HUMAN_SUBSET])
    out = {
        "rows": len(key),
        "coded": {name: len(rows) for name, rows in sheets.items()},
        "headline_rater": headline,
        "human_subset": {"planned": HUMAN_SUBSET, "coded_in_subset": len(subset & set(sheets["rater2"])),
                         "coded_outside_subset": len(set(sheets["rater2"]) - subset)},
        "raters": {name: rater_estimates(list(rows.values()), key) for name, rows in sheets.items()},
        "agreement": {},
    }
    for i, a in enumerate(SCORED_RATERS):
        for b in SCORED_RATERS[i + 1:]:
            both = sorted(set(sheets[a]) & set(sheets[b]))
            if both:
                # The planned pair keeps its frozen bootstrap labels; deviation 9's pairs get their own.
                prefix = "" if (a, b) == RATERS else f"{a}~{b}:"
                out["agreement"][f"{a}~{b}"] = pair_agreement(sheets[a], sheets[b], both, prefix)
    rw.RESULTS.mkdir(exist_ok=True)
    (rw.RESULTS / "audit.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps(out, indent=1, sort_keys=True))


# --- dossier --------------------------------------------------------------

DOSSIER_HUNK_LINES = 12
DOSSIER_UNIT_LINES = 40
DOSSIER_HEAD = """# Audit dossier for {rater}

Reading aid for {sheet}, in the same row order. It shows what the sheet
shows, plus each revising unit's text and its diff on the files where it
revised the pull request's lines. It shows no group, tool, author, or
branch. The links still open GitHub pages that do; see the instructions.

In each diff, `*` marks a removed line whose text matches a line the pull
request added (a text match, not blame). Context lines are omitted.
"""


def _patches(repo, sha, cache):
    """A commit's changed files and patches from the REST API, cached across runs."""
    key = f"{repo}@{sha}"
    if key not in cache:
        try:
            doc = rw.collect.gh(["api", f"repos/{repo}/commits/{sha}"], retries=2)
            cache[key] = {f["filename"]: f.get("patch") or "" for f in doc.get("files") or []}
        except RuntimeError:
            cache[key] = None
    return cache[key]


def _excerpt(repo, pr_number, unit, cache):
    import calibrate
    added = defaultdict(set)
    for sha in ((repo.landed.get(pr_number) or {}).get("shas") or [])[:20]:
        for path, patch in (_patches(repo.name, sha, cache) or {}).items():
            added[path] |= {x[1:].strip() for x in patch.splitlines() if x.startswith("+") and len(x[1:].strip()) > 2}
    paths = defaultdict(set)
    for sha, path, kind, _n in repo.events.get(pr_number, []):
        if kind != "inserted_within":
            paths[sha].add(path)
    out = []
    for sha in calibrate.unit_shas(repo, unit):
        if not paths.get(sha):
            continue
        files = _patches(repo.name, sha, cache)
        if files is None:
            out.append(f"(could not fetch commit {sha[:10]})")
            continue
        for path in sorted(paths[sha]):
            hunks, cur = [], None
            for line in (files.get(path) or "").splitlines():
                if line.startswith("@@"):
                    cur = [line.split(" @@")[0] + " @@"]
                    hunks.append(cur)
                elif cur is not None and line.startswith(("+", "-")):
                    mine = line.startswith("-") and line[1:].strip() in added[path]
                    cur.append(("*" if mine else " ") + line[:160])
            marked = [h for h in hunks if any(x.startswith("*") for x in h[1:])]
            note = "" if marked else (" (no text match; first hunk)" if hunks else " (no patch: binary, large, or renamed)")
            out.append(f"### {path}{note}")
            for h in marked or hunks[:1]:
                out += h[:DOSSIER_HUNK_LINES] + (["  ..."] if len(h) > DOSSIER_HUNK_LINES else [])
    return out[:DOSSIER_UNIT_LINES] + (["  (truncated)"] if len(out) > DOSSIER_UNIT_LINES else [])


def dossier_cmd(args):
    """One reading file per rater, next to their sheet and in its order. Needs the network."""
    import calibrate
    key = {row["audit_id"]: row for row in csv.DictReader(open(rw.DATA / "audit" / "key.csv"))}
    cache_path = rw.DATA / "audit" / "patches.json"
    cache = rw.read_json(cache_path) or {}
    repos, recs = {}, {}
    for name in sorted({row["repo"] for row in key.values()}):
        repo = rw.load_repo(name)
        if repo is None:
            raise SystemExit(f"cannot load {name}")
        repos[name] = repo
        recs.update({(name, r["number"]): r for r in repo.records()})
    sections = {}
    for i, (aid, row) in enumerate(sorted(key.items()), 1):
        repo, r = repos[row["repo"]], recs[(row["repo"], int(row["number"]))]
        pr = repo.prs[r["number"]]
        md = [f"## {aid}", "", f"- PR: {pr['url']} — {pr['title']}",
              f"- {r['tracked_lines']} of its added lines are tracked", ""]
        for j, f in enumerate(shown_units(r), 1):
            u = repo.units[f["unit"]]
            md += [f"### Unit {j}: {u['url']} — {u['title']}", "",
                   f"- {f['hours']}h after merge; revised {f['lines']} of the PR's lines;"
                   f" revised {f['unit_prs']} tracked PRs in all",
                   f"- Unit text: {calibrate.unit_text(u) or '(none)'}", "",
                   "```diff", *_excerpt(repo, r["number"], u, cache), "```", ""]
        sections[aid] = md
        if i % 20 == 0:
            rw.write_json(cache_path, cache)
            print(f"  {i}/{len(key)} rows")
    rw.write_json(cache_path, cache)
    for name in RATERS:
        path = sheet_path(name)
        order = [row["audit_id"] for row in csv.DictReader(open(path))]
        lines = [DOSSIER_HEAD.format(rater=name, sheet=path.name)] + [x for aid in order for x in sections[aid]]
        (path.parent / f"{name}.md").write_text("\n".join(lines) + "\n")
        print(f"wrote {path.parent / (name + '.md')}")


# --- cases ----------------------------------------------------------------


def case_eligible(rec, entry):
    """PROTOCOL.md, "Naming cases", vignette candidates: an agent bad merge with an explicit revert,
    a fix that names the PR, or a fix that closes an issue (checked by hand for naming the PR),
    in an organization-owned repository with 1,000+ stars. None is named (deviation 5)."""
    documented = rec["reverted"] or rec["referenced_fix"] or rec["fix_closing_issues"] > 0
    return (
        rec["group"] == "agent" and rec["bad_merge"] and documented
        and (entry or {}).get("owner_type") == "Organization"
        and (rec["stars"] or 0) >= CASE_MIN_STARS
    )


def cases_cmd(args):
    frame = frame_entries()
    out = rw.DATA / "cases"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for repo in iter_repos():
        details = rw.read_json(rw.DATA / "details" / f"{rw.slug(repo.name)}.json") or {}
        for rec in map(derive, repo.records()):
            if not case_eligible(rec, frame.get(repo.name)):
                continue
            pr = repo.prs[rec["number"]]
            d = details.get(rec["id"]) or {}
            threads = (d.get("reviewThreads") or {}).get("nodes") or []
            fixed = set(rec["fixed_paths"])
            rows.append({
                "case": f"{rw.slug(repo.name)}__{rec['number']}", "url": rec["url"], "tool": rec["tool"],
                "merged_at": rec["merged_at"], "revised_lines": rec["revised_lines"], "fix_units": rec["fix_units"],
                "fix_people": rec["fix_people"], "hours_to_first_fix": rec["hours_to_first_fix"],
                "reverted": rec["reverted"], "released_before_fix": rec["released_before_fix"],
                "human_review": rec["human_review"], "threads_on_fixed_paths": sum(t.get("path") in fixed for t in threads),
            })
            lines = [
                f"# {pr['title']}", "", f"- PR: {rec['url']} ({rec['tool']}, merged {rec['merged_at']})",
                f"- Size: +{rec['additions']} -{rec['deletions']} in {rec['changed_files']} files; "
                f"{rec['tracked_lines']} tracked lines; tests in diff: {rec['tests_in_diff']}",
                f"- Review: human review {rec['human_review']}, approval {rec['human_approval']}, "
                f"silent approval {rec['approved_silent']}, threads {rec['review_threads']}, "
                f"self-merged {rec['self_merged']}, automated review {rec['automated_review']}, "
                f"CI {rec['ci_state']}, open {rec['hours_open']}h",
                f"- Review threads on later-fixed paths: {rows[-1]['threads_on_fixed_paths']} of {len(threads)}",
                f"- Cost: {rec['revised_lines']} revised lines ({rec['fix_line_share']} of tracked), "
                f"{rec['fix_units']} revising units, {rec['fix_commits']} commits, {rec['fix_churn']} churn, "
                f"{rec['fix_people']} people, first fix after {rec['hours_to_first_fix']}h",
                f"- Release tagged before the first fix: {rec['released_before_fix']}; "
                f"GitHub release published between: {rec['release_published_between']}", "", "## Revisions", "",
            ]
            for f in rec["fixes"]:
                unit = repo.units[f["unit"]]
                fd = details.get((repo.prs.get(f["number"]) or {}).get("id")) or {}
                issues = (fd.get("closingIssuesReferences") or {}).get("nodes") or []
                lines.append(f"- {f['url']} [{f['cls']}{', explicit revert' if f['explicit_revert'] else ''}"
                             f"{', references the PR' if f['referenced'] else ''}] after {f['hours']}h, "
                             f"{f['lines']} lines: {unit['title']}")
                for i in issues:
                    lines.append(f"  - closes {i['url']} (opened by {i.get('authorAssociation')}, "
                                 f"{(i.get('reactions') or {}).get('totalCount')} reactions, "
                                 f"{(i.get('comments') or {}).get('totalCount')} comments)")
            lines += ["", "## Coding (fill in)", "", "- Defect confirmed:", "- Defect type:", "- How missed:",
                      "- Public document (explicit revert, fix PR or issue naming the PR, postmortem):",
                      "- Vignette (star band, domain, tool, visible cost; no repository, person, "
                      "or quote that finds either by search):"]
            (out / f"{rows[-1]['case']}.md").write_text("\n".join(lines) + "\n")
    rows.sort(key=lambda r: (-r["fix_people"], -r["revised_lines"]))
    if rows:
        with open(out / "index.csv", "w", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote {len(rows)} case dossiers to {out}")


REPO_FIELDS = [
    "visit_rank", "repo", "stars", "star_band", "owner_type", "language", "pool_items",
    "status", "reasons", "window_merged", "window_agent", "window_baseline", "window_authors",
]


def repos_cmd(args):
    """PROTOCOL.md, "Repository frame": the published frame list. Frame metadata only."""
    frame = rw.read_json(FRAME)
    if not frame:
        raise SystemExit("data/frame.json missing; run collect_rework.py frame first")
    index = rw.read_json(INDEX) or {"visited": [], "selected": []}
    visited = {d["repo"]: d for d in index["visited"]}
    chosen = set(index["selected"])
    rw.RESULTS.mkdir(exist_ok=True)
    path = rw.RESULTS / "repos.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, REPO_FIELDS)
        w.writeheader()
        for rank, e in enumerate(frame["eligible"], 1):
            d = visited.get(e["repo"])
            counts = (d or {}).get("counts") or {}
            status = "not_visited" if d is None else "included" if e["repo"] in chosen else (
                "excluded" if d.get("reasons") else "over_target")
            w.writerow({
                "visit_rank": rank, "repo": e["repo"], "stars": e["stars"], "star_band": e["star_band"],
                "owner_type": e["owner_type"], "language": e.get("language") or "",
                "pool_items": e["items"], "status": status, "reasons": ";".join((d or {}).get("reasons") or []),
                "window_merged": counts.get("merged", ""), "window_agent": counts.get("agent", ""),
                "window_baseline": counts.get("baseline", ""), "window_authors": counts.get("authors", ""),
            })
    print(f"wrote {path}: {len(frame['eligible'])} eligible, {len(visited)} visited, {len(chosen)} included")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pilot")
    p.add_argument("--checks", type=int, default=20, help="revising units to list for checking")
    sub.add_parser("analyze")
    p = sub.add_parser("audit")
    p.add_argument("--per-group", type=int, default=60)
    p.add_argument("--misses", type=int, default=20, help="loose-only flags per group, for recall")
    p.add_argument("--controls", type=int, default=20)
    p.add_argument("--force", action="store_true", help="overwrite rater sheets that already have labels")
    sub.add_parser("dossier", help="reading file for each rater's sheet (fetches diffs from GitHub)")
    p = sub.add_parser("score")
    p.add_argument("--rater1", help="rater 1 sheet (default data/audit/rater1.csv)")
    p.add_argument("--rater2", help="rater 2 sheet (default data/rater2/rater2.csv)")
    p.add_argument("--rater2-ai", help="second AI rater's sheet (default data/rater2_ai/rater2_ai.csv)")
    sub.add_parser("cases")
    sub.add_parser("repos")
    args = ap.parse_args()
    {"pilot": pilot_cmd, "analyze": analyze_cmd, "audit": audit_cmd, "dossier": dossier_cmd, "score": score_cmd, "cases": cases_cmd,
     "repos": repos_cmd}[args.cmd](args)


if __name__ == "__main__":
    main()
