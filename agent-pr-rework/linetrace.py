"""Line-level survival tracing over a repository's first-parent history.

Given a clone, the commits each tracked pull request landed as, and the order
of the default branch, this module follows every non-blank line a tracked PR
added and records which later commits modified or deleted it. It needs only
git and the Python standard library.

The model is the one `git blame` uses, run forward in time:

* Each first-parent commit's diff against its first parent is applied in
  order, so a merge commit counts as one change, the way it reached the branch.
* Whitespace-only edits (`-w`) and renames (`-M`) do not count as revisions.
* A tracked line inside a removed range is revised by that commit: "modified"
  if the hunk also adds lines, "deleted" if it only removes them.
* A pure insertion between two lines added by the same PR is recorded as a
  separate, weaker "inserted_within" event.
* Commits that belong to the same PR (rebase merges) revise its lines
  silently, so a PR is measured as it finally landed.

Moved code is not followed across files; a move counts as a deletion.
"""

import re
import subprocess
import tempfile
from collections import defaultdict

RE_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

# Paths whose lines are not attributed to any PR: dependency locks, vendored
# or generated code, bundles, notebooks, and snapshots.
RE_EXCLUDED_PATH = re.compile(
    r"(?:^|/)(?:package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?"
    r"|Cargo\.lock|poetry\.lock|uv\.lock|Pipfile\.lock|pdm\.lock|composer\.lock|Gemfile\.lock"
    r"|go\.sum|flake\.lock|mix\.lock|pubspec\.lock|Podfile\.lock|packages\.lock\.json"
    r"|gradle\.lockfile|deno\.lock)$"
    r"|(?:^|/)(?:vendor|node_modules|third_party|third-party|dist|__snapshots__)/"
    r"|\.(?:min\.(?:js|css)|map|snap|lock|svg|ipynb|pb\.go|g\.dart|freezed\.dart)$"
    r"|(?:^|/)[^/]*(?:_pb2(?:_grpc)?\.pyi?|\.generated\.\w+|\.gen\.\w+|_generated\.\w+)$",
    re.I,
)
# A PR adding more lines than this to one file is treated as generated output.
MAX_FILE_LINES = 3000
GIT_TIMEOUT_S = 3600


def git(git_dir, *args, timeout=GIT_TIMEOUT_S):
    proc = subprocess.run(
        ["git", f"--git-dir={git_dir}", "-c", "core.quotePath=false", *args],
        capture_output=True, timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {proc.stderr.decode(errors='replace')[-400:]}")
    return proc.stdout.decode("utf-8", errors="replace")


def excluded(path):
    return bool(path and RE_EXCLUDED_PATH.search(path))


def mainline(git_dir, head="HEAD"):
    """First-parent chain available in the clone, oldest first."""
    return git(git_dir, "rev-list", "--first-parent", "--reverse", head).split()


def commit_meta(git_dir, rev_range):
    """{sha: metadata} for the first-parent commits in rev_range."""
    fmt = "%H%x1f%P%x1f%an%x1f%ae%x1f%aI%x1f%cI%x1f%B"
    out = git(git_dir, "log", "--first-parent", "-z", f"--format={fmt}", rev_range)
    meta = {}
    for rec in out.split("\0"):
        parts = rec.lstrip("\n").split("\x1f", 6)
        if len(parts) < 7:
            continue
        sha, parents, an, ae, at, ct, body = parts
        meta[sha] = {
            "parents": len(parents.split()),
            "an": an, "ae": ae, "at": at, "ct": ct,
            "message": body.strip(),
        }
    return meta


def numstat(git_dir, rev_range):
    """{sha: [(path, added, deleted, old_path_or_None)]} against the first parent."""
    out = git(
        git_dir, "log", "--first-parent", "--diff-merges=first-parent", "-M",
        "--numstat", "-z", "--format=%x01%H", rev_range,
    )
    stats = {}
    for chunk in out.split("\x01")[1:]:
        sha, _, rest = chunk.partition("\0")
        fields = rest.lstrip("\n").split("\0")
        files = []
        i = 0
        while i < len(fields):
            entry = fields[i].lstrip("\n")
            i += 1
            cols = entry.split("\t", 2)
            if len(cols) < 3:
                continue
            a, d, path = cols
            old = None
            if path == "" and i + 1 < len(fields):
                old, path = fields[i], fields[i + 1]
                i += 2
            files.append((path, int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0, old))
        stats[sha.strip()] = files
    return stats


def _unquote(path, prefix):
    if len(path) > 1 and path.startswith('"') and path.endswith('"'):
        raw = path[1:-1].encode("utf-8").decode("unicode_escape")
        path = raw.encode("latin-1", errors="replace").decode("utf-8", errors="replace")
    return path[len(prefix):] if prefix and path.startswith(prefix) else path


def _split_git_header(line):
    """a/ and b/ path from a 'diff --git' line when both sides are equal."""
    s = line[len("diff --git "):]
    if (len(s) - 5) % 2 == 0:
        n = (len(s) - 5) // 2
        if s.startswith("a/") and s[n + 2:n + 5] == " b/" and s[2:n + 2] == s[n + 5:]:
            return s[2:n + 2]
    return None


class FileDiff:
    __slots__ = ("old", "new", "hunks", "gitlink", "binary", "created", "removed")

    def __init__(self, path):
        self.old = self.new = path
        self.hunks = []  # (a, b, c, d, added_texts or None)
        self.gitlink = self.binary = self.created = self.removed = False


def iter_patches(git_dir, rev_range, keep_content, paths=None):
    """Yield (sha, [FileDiff]) for first-parent commits in rev_range, oldest first.

    keep_content(sha) says whether to keep added-line text for that commit.
    Other commits keep only hunk coordinates, which bounds memory.
    """
    args = [
        "git", f"--git-dir={git_dir}", "-c", "core.quotePath=false", "--literal-pathspecs",
        "log", "--first-parent", "--reverse", "--diff-merges=first-parent", "-M", "-p",
        "-U0", "-w", "--no-color", "--no-ext-diff", "--no-textconv", "--format=%x01%H", rev_range,
    ]
    if paths:
        args += ["--", *paths]
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=err)
        sha, files, cur = None, [], None
        keep = False
        minus = plus = 0
        buf = None
        try:
            for raw in proc.stdout:
                line = raw.decode("utf-8", errors="replace").rstrip("\n")
                if minus or plus:
                    if line.startswith("\\"):
                        continue
                    if minus and line.startswith("-"):
                        minus -= 1
                    elif plus and line.startswith("+"):
                        plus -= 1
                        if buf is not None:
                            buf.append(line[1:])
                    else:
                        raise RuntimeError(f"patch parse error in {sha}: {line[:80]!r}")
                    continue
                if line.startswith("\x01"):
                    if sha is not None:
                        yield sha, files
                    sha, files, cur = line[1:].strip(), [], None
                    keep = keep_content(sha)
                elif line.startswith("diff --git "):
                    cur = FileDiff(_split_git_header(line))
                    files.append(cur)
                elif cur is None or cur.hunks and not line.startswith("@@"):
                    continue
                elif line.startswith("@@"):
                    m = RE_HUNK.match(line)
                    if not m:
                        raise RuntimeError(f"bad hunk header in {sha}: {line[:80]!r}")
                    a, b, c, d = (int(x) if x is not None else 1 for x in m.groups())
                    buf = [] if keep else None
                    cur.hunks.append((a, b, c, d, buf))
                    minus, plus = b, d
                elif line.startswith("--- "):
                    cur.old = None if line[4:] == "/dev/null" else _unquote(line[4:], "a/")
                elif line.startswith("+++ "):
                    cur.new = None if line[4:] == "/dev/null" else _unquote(line[4:], "b/")
                elif line.startswith("rename from "):
                    cur.old = _unquote(line[len("rename from "):], "")
                elif line.startswith("rename to "):
                    cur.new = _unquote(line[len("rename to "):], "")
                elif line.startswith("new file mode"):
                    cur.created = True
                    cur.gitlink |= line.endswith("160000")
                elif line.startswith("deleted file mode"):
                    cur.removed = True
                    cur.gitlink |= line.endswith("160000")
                elif line.startswith("index ") and line.endswith(" 160000"):
                    cur.gitlink = True
                elif line.startswith("Binary files"):
                    cur.binary = True
            if sha is not None:
                yield sha, files
        finally:
            proc.stdout.close()
            code = proc.wait()
        if code != 0:
            err.seek(0)
            raise RuntimeError(f"git log -p failed: {err.read().decode(errors='replace')[-400:]}")


class Tracer:
    """Forward blame over a stream of first-parent diffs."""

    def __init__(self, commit_pr, tracked):
        self.commit_pr = commit_pr      # sha -> PR key, for every mapped commit
        self.tracked = set(tracked)     # PR keys whose added lines are followed
        self.state = {}                 # path -> sorted [(line, pr), ...]
        self.lines = defaultdict(int)   # pr -> surviving lines as landed
        self.files = defaultdict(lambda: defaultdict(int))     # pr -> path -> lines added
        self.skipped = defaultdict(lambda: defaultdict(int))   # pr -> reason -> lines
        self.events = defaultdict(int)  # (pr, sha, path, kind) -> lines

    def apply(self, sha, files):
        owner = self.commit_pr.get(sha)
        adding = owner in self.tracked
        moved = {}
        for f in files:
            if f.old and f.new and f.old != f.new and f.old in self.state:
                moved[f.new] = self.state.pop(f.old)
        for f in files:
            if f.gitlink:
                continue
            removed = f.removed or f.new is None
            path = f.old if removed else f.new
            if path is None:
                continue
            if f.created:
                entries = []
            elif f.old != f.new and f.new in moved:
                entries = moved.pop(f.new)
            else:
                entries = self.state.get(path) or []
            if f.binary:
                if removed:
                    for _, pr in self.state.pop(path, []):
                        self._event(pr, sha, path, "deleted", owner)
                continue
            if entries:
                entries = self._apply_hunks(entries, f.hunks, sha, owner, path)
            if adding and not removed:
                entries = self._add_lines(entries, f.hunks, owner, path)
            if removed or not entries:
                self.state.pop(path, None)
            else:
                self.state[path] = entries
        for path, entries in moved.items():
            self.state[path] = entries

    def _event(self, pr, sha, path, kind, owner):
        if pr == owner:
            if kind != "inserted_within":
                self.lines[pr] -= 1
            return
        self.events[(pr, sha, path, kind)] += 1

    def _apply_hunks(self, entries, hunks, sha, owner, path):
        out = []
        i, n, offset = 0, len(entries), 0
        last_old = last_pr = None
        for a, b, c, d, _ in hunks:
            lo, hi = (a, a + b - 1) if b else (a + 1, a)
            while i < n and entries[i][0] < lo:
                last_old, last_pr = entries[i]
                out.append((last_old + offset, last_pr))
                i += 1
            if b == 0:
                if d and last_old == a and i < n and entries[i] == (a + 1, last_pr):
                    self._event(last_pr, sha, path, "inserted_within", owner)
            else:
                kind = "modified" if d else "deleted"
                while i < n and entries[i][0] <= hi:
                    self._event(entries[i][1], sha, path, kind, owner)
                    i += 1
            offset += d - b
        out.extend((line + offset, pr) for line, pr in entries[i:])
        return out

    def _add_lines(self, entries, hunks, owner, path):
        new = [
            (c + k, owner)
            for a, b, c, d, texts in hunks if d and texts
            for k, text in enumerate(texts) if text.strip()
        ]
        if not new:
            return entries
        reason = None
        if excluded(path):
            reason = "excluded_path"
        elif self.files[owner][path] + len(new) > MAX_FILE_LINES:
            reason = "oversize_file"
        if reason:
            self.skipped[owner][reason] += len(new)
            return entries
        self.files[owner][path] += len(new)
        self.lines[owner] += len(new)
        return sorted(entries + new)

    def result(self):
        added = {
            str(pr): {"lines": max(self.lines.get(pr, 0), 0), "files": dict(self.files.get(pr, {}))}
            for pr in self.tracked
        }
        events = [[str(pr), sha, path, kind, n] for (pr, sha, path, kind), n in self.events.items()]
        skipped = {str(pr): dict(v) for pr, v in self.skipped.items()}
        return {"added": added, "skipped": skipped, "events": events}


def follow_paths(order, stats, tracked_commits):
    """Paths touched by tracked commits, extended forward through renames."""
    paths = set()
    for sha in order:
        files = stats.get(sha) or []
        if sha in tracked_commits:
            paths.update(p for p, _, _, _ in files)
        for p, _, _, old in files:
            if old and old in paths:
                paths.add(p)
    return paths


def trace(git_dir, base, order, commit_pr, tracked, stats, max_pathspec_chars=100_000):
    """Trace tracked PRs over first-parent commits base..HEAD.

    order lists those commits oldest first; stats is numstat() for the range.
    """
    tracked_commits = {s for s, pr in commit_pr.items() if pr in tracked}
    rev_range = f"{base}..HEAD" if base else "HEAD"
    paths = sorted(follow_paths(order, stats, tracked_commits))
    pathspec = paths if sum(len(p) + 1 for p in paths) <= max_pathspec_chars else None
    tracer = Tracer(commit_pr, tracked)
    seen = 0
    for sha, files in iter_patches(git_dir, rev_range, tracked_commits.__contains__, pathspec):
        tracer.apply(sha, files)
        seen += 1
    out = tracer.result()
    out["patch_commits"] = seen
    out["pathspec_paths"] = len(paths) if pathspec else None
    return out
