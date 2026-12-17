"""Tests for linetrace on a synthetic repository. Run: python3 -m unittest test_linetrace"""

import os
import subprocess
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import linetrace


class Repo:
    def __init__(self, root):
        self.root = Path(root)
        self.n = 0
        self.run("init", "-q", "-b", "main")
        self.run("config", "user.name", "Test")
        self.run("config", "user.email", "test@example.com")

    def run(self, *args):
        self.n += 1
        env = dict(os.environ, GIT_AUTHOR_DATE=f"2026-09-01T00:{self.n % 60:02d}:00Z",
                   GIT_COMMITTER_DATE=f"2026-09-01T00:{self.n % 60:02d}:00Z")
        out = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True,
                             text=True, env=env, check=True)
        return out.stdout.strip()

    def write(self, path, lines):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(f"{l}\n" for l in lines))

    def commit(self, msg):
        self.run("add", "-A")
        self.run("commit", "-q", "-m", msg)
        return self.run("rev-parse", "HEAD")


class TraceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.repo = Repo(self.tmp.name)
        a_base = ["base 1", "base 2", "base 3"]
        r.write("a.py", a_base)
        self.base = r.commit("base")

        # PR 1: appends seven lines (and a blank) to a.py, adds b.py and a lockfile.
        p1 = [f"p1 line {k}" for k in range(1, 8)]
        r.write("a.py", a_base + p1[:3] + [""] + p1[3:])
        r.write("b.py", ["b1", "b2", "b3", "b4"])
        r.write("package-lock.json", ["{", '"lock": 1', "}"])
        self.c_p1 = r.commit("PR one (#1)")

        # Untracked PR 2: modifies p1 line 2, deletes p1 line 4, inserts between 6 and 7.
        r.write("a.py", a_base + ["p1 line 1", "p1 line 2 fixed", "p1 line 3", ""]
                + ["p1 line 5", "p1 line 6", "inserted", "p1 line 7"])
        self.c_p2 = r.commit("fix: PR two (#2)")

        # Direct commit: rename b.py -> c.py; then a whitespace-only change in a.py.
        r.run("mv", "b.py", "c.py")
        self.c_mv = r.commit("rename b to c")
        r.write("a.py", a_base + ["p1 line 1", "p1 line 2 fixed", "    p1 line 3", ""]
                + ["p1 line 5", "p1 line 6", "inserted", "p1 line 7"])
        self.c_ws = r.commit("reindent")

        # Direct commit modifies c.py line b2 (followed through the rename).
        r.write("c.py", ["b1", "b2 changed", "b3", "b4"])
        self.c_z = r.commit("tweak c")

        # Merge commit: a side branch deletes p1 line 5; merged with --no-ff.
        r.run("checkout", "-q", "-b", "side")
        r.write("a.py", a_base + ["p1 line 1", "p1 line 2 fixed", "    p1 line 3", ""]
                + ["p1 line 6", "inserted", "p1 line 7"])
        r.commit("drop line 5")
        r.run("checkout", "-q", "main")
        r.run("merge", "-q", "--no-ff", "side", "-m", "Merge pull request #4 from side")
        self.c_merge = r.run("rev-parse", "HEAD")

        # Rebase-merged PR 3: two commits; the second rewrites one of its own lines.
        r.write("d.py", ["p3 one", "p3 two", "p3 three"])
        self.c_p3a = r.commit("p3 part 1")
        r.write("d.py", ["p3 one", "p3 two revised", "p3 three"])
        self.c_p3b = r.commit("p3 part 2")

        # Direct commit deletes c.py.
        r.run("rm", "-q", "c.py")
        self.c_del = r.commit("remove c")

        self.git_dir = str(Path(self.tmp.name) / ".git")

    def tearDown(self):
        self.tmp.cleanup()

    def run_trace(self):
        order = linetrace.mainline(self.git_dir)
        base_i = order.index(self.base)
        rng = order[base_i + 1:]
        commit_pr = {self.c_p1: 1, self.c_p2: 2, self.c_merge: 4, self.c_p3a: 3, self.c_p3b: 3}
        stats = linetrace.numstat(self.git_dir, f"{self.base}..HEAD")
        return linetrace.trace(self.git_dir, self.base, rng, commit_pr, {1, 3}, stats)

    def test_events(self):
        out = self.run_trace()
        ev = defaultdict(int)
        for pr, sha, path, kind, n in out["events"]:
            ev[(pr, sha, path, kind)] += n
        expected = {
            ("1", self.c_p2, "a.py", "modified"): 1,
            ("1", self.c_p2, "a.py", "deleted"): 1,
            ("1", self.c_p2, "a.py", "inserted_within"): 1,
            ("1", self.c_z, "c.py", "modified"): 1,
            ("1", self.c_merge, "a.py", "deleted"): 1,
            ("1", self.c_del, "c.py", "deleted"): 3,
        }
        self.assertEqual(dict(ev), expected)

    def test_added_and_skipped(self):
        out = self.run_trace()
        self.assertEqual(out["added"]["1"]["lines"], 11)  # 7 in a.py + 4 in b.py; blank skipped
        self.assertEqual(out["added"]["1"]["files"], {"a.py": 7, "b.py": 4})
        self.assertEqual(out["skipped"]["1"], {"excluded_path": 3})
        self.assertEqual(out["added"]["3"]["lines"], 3)  # same-PR rewrite is silent
        self.assertFalse(any(e[0] == "3" for e in out["events"]))

    def test_pathspec_matches_full(self):
        order = linetrace.mainline(self.git_dir)
        rng = order[order.index(self.base) + 1:]
        commit_pr = {self.c_p1: 1, self.c_p2: 2, self.c_merge: 4, self.c_p3a: 3, self.c_p3b: 3}
        stats = linetrace.numstat(self.git_dir, f"{self.base}..HEAD")
        limited = linetrace.trace(self.git_dir, self.base, rng, commit_pr, {1, 3}, stats)
        full = linetrace.trace(self.git_dir, self.base, rng, commit_pr, {1, 3}, stats,
                               max_pathspec_chars=0)
        self.assertIsNone(full["pathspec_paths"])
        self.assertEqual(sorted(limited["events"]), sorted(full["events"]))

    def test_metadata(self):
        meta = linetrace.commit_meta(self.git_dir, f"{self.base}..HEAD")
        self.assertEqual(meta[self.c_merge]["parents"], 2)
        self.assertEqual(meta[self.c_p2]["message"], "fix: PR two (#2)")
        stats = linetrace.numstat(self.git_dir, f"{self.base}..HEAD")
        self.assertIn(("c.py", 0, 0, "b.py"), stats[self.c_mv])


if __name__ == "__main__":
    unittest.main()
