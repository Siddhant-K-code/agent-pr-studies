"""Detector calibration on pilot repositories. See PROTOCOL.md, "Pilot calibration".

  sheet  A seeded sample of (pull request, revising unit) pairs behind the
         detector's flags, with no group, tool, or author shown. Each pair
         shows the unit's diff hunks with the pull request's lines marked, from
         first-parent blame in a clone kept by `collect --keep-clones`.
         Written to data/calibrate/<name>.md and <name>.csv. With --by-pr it
         samples flagged PRs (all their units, up to three) for PR-level
         precision; --exclude leaves out PRs already on earlier sheets.
  score  Joins the coded label column with each pair's detector features and
         prints precision by feature and for each candidate rule.

Labels: `yes` when the unit reverts the pull request or corrects a defect or
omission in what it added; `no` when it changes those lines for another reason
(a new feature, refactor, redesign, rename, or unrelated fix); `unclear` when
the excerpt and titles cannot decide it. Unclear pairs count as not confirmed.
"""

import argparse
import csv
import os
import random
import re
import subprocess
from collections import Counter, defaultdict

import rework as rw

OUT = rw.DATA / "calibrate"
CLONES = rw.DATA / "clones"
RE_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
RE_BLAME = re.compile(r"^\^?([0-9a-f]{7,40})\s+(\d+)\)")
FIELDS = [
    "pair_id", "repo", "pr", "unit", "cls", "strong", "referenced", "explicit_revert", "hours",
    "lines", "pr_tracked", "unit_prs", "unit_share", "unit_churn",
]
MAX_EXCERPT = 40
MAX_UNITS_PER_PR = 3


GIT_ENV = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", LC_ALL="C")


def git(git_dir, *args):
    proc = subprocess.run(["git", f"--git-dir={git_dir}", *args], capture_output=True, text=True,
                          env=GIT_ENV, errors="replace")
    return proc.stdout if proc.returncode == 0 else ""


def unit_shas(repo, unit):
    if unit["number"] is not None:
        return list((repo.landed.get(unit["number"]) or {}).get("shas") or [])
    return [unit["key"][2:]]


def strong_fix(unit):
    return bool(
        rw.RE_FIX_STRONG.search(unit["title"] or "") or rw.RE_FIX_BRANCH_STRONG.search(unit["branch"] or "")
        or any(rw.RE_BUG_LABEL.search(lab) for lab in unit["labels"])
    )


def pairs_for(repo, recs, field="fixes"):
    """Every (flagged PR, unit behind the flag) pair, with features and no group information."""
    out = []
    for r in recs:
        for f in r[field]:
            u = repo.units[f["unit"]]
            out.append({
                "repo": repo.name, "pr": r["number"], "unit": f["unit"], "cls": f["cls"],
                "strong": strong_fix(u), "referenced": f["referenced"], "explicit_revert": f["explicit_revert"],
                "hours": f["hours"], "lines": f["lines"], "pr_tracked": r["tracked_lines"],
                "unit_prs": f["unit_prs"], "unit_share": f["unit_share"], "unit_churn": u["churn"],
            })
    return out


def excerpt(repo, pr_number, unit):
    git_dir = CLONES / f"{rw.slug(repo.name)}.git"
    if not git_dir.exists():
        return ["(clone not kept; rerun collect with --keep-clones)"]
    pr_shas = set((repo.landed.get(pr_number) or {}).get("shas") or [])
    paths = defaultdict(set)
    for sha, path, kind, _n in repo.events.get(pr_number, []):
        if kind != "inserted_within":
            paths[sha].add(path)
    out = []
    for sha in unit_shas(repo, unit):
        for path in sorted(paths.get(sha, ())):
            owned = set()
            for line in git(git_dir, "blame", "--first-parent", "-l", "-s", f"{sha}^", "--", path).splitlines():
                m = RE_BLAME.match(line)
                if m and any(s.startswith(m.group(1)) for s in pr_shas):
                    owned.add(int(m.group(2)))
            diff = git(git_dir, "diff", "-U0", "--no-color", f"{sha}^", sha, "--", path).splitlines()
            hunk, keep, old = [], False, 0
            out.append(f"### {path}")
            for line in diff + ["@@ -0 +0 @@"]:
                m = RE_HUNK.match(line)
                if m:
                    if keep:
                        out.extend(hunk[:12] + (["  ..."] if len(hunk) > 12 else []))
                    hunk, keep, old = [line], False, int(m.group(1))
                    continue
                if not hunk:
                    continue
                if line.startswith("-"):
                    mine = old in owned
                    keep = keep or mine
                    hunk.append(("*" if mine else " ") + line[:160])
                    old += 1
                elif line.startswith("+"):
                    hunk.append(" " + line[:160])
            if len(out) > MAX_EXCERPT:
                return out[:MAX_EXCERPT] + ["  (truncated)"]
    return out


def unit_text(unit):
    text = rw.RE_OTHER_AI.sub("", unit["text"] or "")
    body = re.sub(r"\s+", " ", text.split("\n", 1)[1] if "\n" in text else "").strip()
    return body[:400]


def sheet_cmd(args):
    import analyze_rework as ar
    frame = ar.frame_entries()
    pairs, repos = [], {}
    for name in ar.selected()["selected"]:
        repo = rw.load_repo(name, frame.get(name))
        if not repo:
            continue
        repos[repo.name] = repo
        recs = [r for r in repo.records() if r[args.flag]]
        pairs.extend(pairs_for(repo, recs, args.units))
    pairs.sort(key=lambda p: (p["repo"], p["pr"], p["unit"]))
    seen = set()
    for prior in args.exclude:
        seen |= {(r["repo"], int(r["pr"])) for r in csv.DictReader(open(OUT / f"{prior}.csv"))}
    pairs = [p for p in pairs if (p["repo"], p["pr"]) not in seen]
    rng = random.Random(f"{rw.SEED}:calibrate:{args.name}")
    if args.by_pr:
        by_pr = defaultdict(list)
        for p in pairs:
            by_pr[(p["repo"], p["pr"])].append(p)
        keys = rng.sample(sorted(by_pr), min(args.n, len(by_pr)))
        sample = [p for k in keys for p in sorted(by_pr[k], key=lambda p: p["hours"])[:MAX_UNITS_PER_PR]]
        what = f"{len(keys)} of {len(by_pr)} flagged pull requests ({len(sample)} pairs, up to {MAX_UNITS_PER_PR} each)"
    else:
        sample = rng.sample(pairs, min(args.n, len(pairs)))
        what = f"{len(sample)} of {len(pairs)} pairs"
    OUT.mkdir(parents=True, exist_ok=True)
    md = [f"# Calibration sheet {args.name}", "",
          f"{what} behind `{args.flag}`. Seed {rw.SEED}:calibrate:{args.name}.",
          "Lines marked `*` are the pull request's lines that the unit removed or replaced.", ""]
    with open(OUT / f"{args.name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS + ["label", "note"])
        w.writeheader()
        for i, p in enumerate(sample, 1):
            pid = f"{args.name}-{i:03d}"
            repo = repos[p["repo"]]
            pr, unit = repo.prs[p["pr"]], repo.units[p["unit"]]
            w.writerow({"pair_id": pid, **p, "label": "", "note": ""})
            md += [f"## {pid}", "",
                   f"- PR: {pr['url']} — {pr['title']}",
                   f"- Unit: {unit['url']} — {unit['title']}",
                   f"- {p['hours']}h after merge; {p['lines']} of the PR's {p['pr_tracked']} lines;"
                   f" unit revised {p['unit_prs']} tracked PRs",
                   f"- Unit text: {unit_text(unit) or '(none)'}", "", "```diff",
                   *excerpt(repo, p["pr"], unit), "```", ""]
    (OUT / f"{args.name}.md").write_text("\n".join(md) + "\n")
    print(f"wrote {len(sample)} pairs to {OUT / (args.name + '.md')} and .csv")


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def wilson(k, n):
    w = rw.base.wilson(k, n)
    return f"{w['p']:.2f} [{w['lo']:.2f}, {w['hi']:.2f}]" if w else "-"


def score_cmd(args):
    rows = []
    for name in args.names:
        rows += [r for r in csv.DictReader(open(OUT / f"{name}.csv")) if r["label"].strip()]
    for r in rows:
        r["yes"] = r["label"].strip().lower() == "yes"
        for k in ("strong", "referenced", "explicit_revert"):
            r[k] = truthy(r[k])
        for k in ("hours", "unit_share"):
            r[k] = float(r[k])
        for k in ("lines", "pr_tracked", "unit_prs", "unit_churn"):
            r[k] = int(r[k])
    print(f"{len(rows)} coded pairs; labels {dict(Counter(r['label'].strip().lower() for r in rows))}")

    def show(label, pred):
        sub = [r for r in rows if pred(r)]
        k = sum(r["yes"] for r in sub)
        print(f"  {label:<44} {k:>3}/{len(sub):<3} {wilson(k, len(sub))}")

    print("All pairs:")
    show("all", lambda r: True)
    prs = defaultdict(list)
    for r in rows:
        prs[(r["repo"], r["pr"])].append(r["yes"])
    k = sum(any(v) for v in prs.values())
    print(f"  {'PR level (any pair yes)':<44} {k:>3}/{len(prs):<3} {wilson(k, len(prs))}")
    print("By feature:")
    for k in ("strong", "referenced", "explicit_revert"):
        show(f"{k}", lambda r, k=k: r[k])
        show(f"not {k}", lambda r, k=k: not r[k])
    for lo, hi in ((0, 72), (72, 168), (168, 10 ** 6)):
        show(f"hours {lo}-{hi}", lambda r, lo=lo, hi=hi: lo <= r["hours"] < hi)
    for lo, hi in ((1, 2), (2, 5), (5, 10 ** 9)):
        show(f"lines {lo}-{hi}", lambda r, lo=lo, hi=hi: lo <= r["lines"] < hi)
    for lo, hi in ((1, 2), (2, 4), (4, 10 ** 9)):
        show(f"unit revised PRs {lo}-{hi}", lambda r, lo=lo, hi=hi: lo <= r["unit_prs"] < hi)
    for lo, hi in ((0, 0.5), (0.5, 1.01)):
        show(f"unit share {lo}-{hi}", lambda r, lo=lo, hi=hi: lo <= r["unit_share"] < hi)
    print("Candidate rules (pairs):")
    for name, rule in CANDIDATES.items():
        show(name, rule)


CANDIDATES = {
    "revert or referenced": lambda r: r["explicit_revert"] or r["referenced"],
    "revert, referenced, or strong": lambda r: r["explicit_revert"] or r["referenced"] or r["strong"],
    "... or (fix, <=72h)": lambda r: r["explicit_revert"] or r["referenced"] or r["strong"] or r["hours"] < 72,
    "... or (fix, unit revised 1 PR)": lambda r: r["explicit_revert"] or r["referenced"] or r["strong"]
    or r["unit_prs"] == 1,
    "revert or referenced or (strong, share>=0.5)": lambda r: r["explicit_revert"] or r["referenced"]
    or (r["strong"] and r["unit_share"] >= 0.5),
    "revert or referenced or (fix, 1 PR, <=7d)": lambda r: r["explicit_revert"] or r["referenced"]
    or (r["unit_prs"] == 1 and r["hours"] < 168),
    "revert or referenced or (fix, share>=0.5, <=7d)": lambda r: r["explicit_revert"] or r["referenced"]
    or (r["unit_share"] >= 0.5 and r["hours"] < 168),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sheet")
    p.add_argument("--name", default="c1")
    p.add_argument("--flag", default="bad_merge", help="record flag whose units are sampled")
    p.add_argument("--units", default="fixes", choices=("fixes", "fixes_loose"),
                   help="record field listing the units behind the flag (c1 used fixes_loose)")
    p.add_argument("--n", type=int, default=80)
    p.add_argument("--by-pr", action="store_true", help="sample flagged PRs, not pairs; PR-level precision")
    p.add_argument("--exclude", nargs="*", default=[], help="earlier sheets whose PRs are left out")
    p = sub.add_parser("score")
    p.add_argument("names", nargs="+")
    args = ap.parse_args()
    {"sheet": sheet_cmd, "score": score_cmd}[args.cmd](args)


if __name__ == "__main__":
    main()
