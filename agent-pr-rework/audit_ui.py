"""A local page for coding an audit sheet one row at a time. See PROTOCOL.md, "Audit".

  python3 audit_ui.py rater2               # http://127.0.0.1:8765/ for data/rater2/rater2.csv
  python3 audit_ui.py rater1 --port 8766   # rater 1's sheet in data/audit/

It is optional: it shows the same rows, reading file, codes, and instructions
as the sheet, and writes the same sheet. It reads only the chosen rater's
sheet, the reading file next to it (rater.md), and the instructions file, and
writes only that sheet. It never opens the key or the other rater's folder.

Each save checks the codes, rewrites the sheet through a temporary file, and
keeps its columns and row order. The sheet as it was at start-up is copied to
<sheet>.bak first. The server listens on 127.0.0.1 only.
"""

import argparse
import csv
import json
import os
import re
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import analyze_rework as an

LABELS = ("is_defect", "introduced_by_pr", "defect_type", "how_missed", "severity", "notes")
DETAIL = ("defect_type", "how_missed", "severity")
SECTION = re.compile(r"^## (A\d{4})\s*$")


def read_rows(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_rows(path, fields, rows):
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def parse_dossier(text):
    """Split a reading file into its head and one block of lines per audit id."""
    head, sections, cur = [], {}, None
    for line in text.splitlines():
        m = SECTION.match(line)
        if m:
            cur = sections.setdefault(m.group(1), [])
        elif cur is None:
            head.append(line)
        else:
            cur.append(line)
    return "\n".join(head).strip(), {k: "\n".join(v).strip() for k, v in sections.items()}


def clean(labels):
    """Validate one row's labels against the codes. Returns (labels, error)."""
    out = {k: " ".join(str(labels.get(k) or "").split()) for k in LABELS}
    for k in LABELS[:-1]:
        out[k] = out[k].lower()
        if out[k] and out[k] not in an.CODES[k]:
            return None, f"{k}: '{out[k]}' is not one of {', '.join(an.CODES[k])}"
    if not out["is_defect"]:
        if any(out[k] for k in LABELS):
            return None, "set is_defect, or clear the whole row"
        return out, None
    if out["is_defect"] == "yes" and not out["introduced_by_pr"]:
        return None, "introduced_by_pr is needed when is_defect is yes"
    if out["is_defect"] == "yes" and out["introduced_by_pr"] == "yes":
        missing = [k for k in DETAIL if not out[k]]
        if missing:
            return None, f"both are yes, so fill in {', '.join(missing)}"
    elif any(out[k] for k in DETAIL):
        return None, "defect_type, how_missed, and severity are only for rows where both are yes"
    if not out["notes"]:
        return None, "notes: one line naming the defect, or why not"
    return out, None


class Sheet:
    def __init__(self, path, rater, first=None):
        self.path, self.rater = path, rater
        self.lock = threading.Lock()
        self.fields, self.rows = read_rows(path)
        # Show only the first rows of the sheet (deviation 9's human subset, planned and dropped).
        self.shown = self.rows[:first] if first else self.rows
        missing = [f for f in an.AUDIT_FIELDS if f not in self.fields]
        if missing:
            raise SystemExit(f"{path} lacks columns: {', '.join(missing)}")
        dossier = path.with_suffix(".md")
        self.head, self.sections = parse_dossier(dossier.read_text()) if dossier.exists() else ("", {})
        instr = path.parent / f"{path.stem}_instructions.txt"
        self.instructions = instr.read_text() if instr.exists() else ""

    def state(self):
        return {
            "rater": self.rater, "sheet": self.path.name, "codes": an.CODES, "labels": LABELS,
            "instructions": self.instructions, "head": self.head,
            "rows": [{**r, "dossier": self.sections.get(r["audit_id"], "")} for r in self.shown],
        }

    def coded(self):
        return sum(bool((r.get("is_defect") or "").strip()) for r in self.shown)

    def save(self, aid, labels):
        out, err = clean(labels)
        if err:
            return {"ok": False, "error": err}
        with self.lock:
            row = next((r for r in self.shown if r["audit_id"] == aid), None)
            if row is None:
                return {"ok": False, "error": f"no row {aid} on this page"}
            row.update(out)
            write_rows(self.path, self.fields, self.rows)
            coded = self.coded()
        return {"ok": True, "row": {k: row[k] for k in LABELS}, "coded": coded}


def handler(sheet):
    page = PAGE.encode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send(200, page, "text/html; charset=utf-8")
            elif self.path == "/api/state":
                self.send(200, json.dumps(sheet.state()).encode(), "application/json")
            else:
                self.send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/save":
                return self.send(404, b"not found", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                res = sheet.save(str(body.get("audit_id")), body.get("labels") or {})
            except (ValueError, OSError) as e:
                res = {"ok": False, "error": f"save failed: {e}"}
            self.send(200 if res["ok"] else 400, json.dumps(res).encode(), "application/json")

    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rater", choices=an.RATERS)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--sheet", help="another copy of the sheet to code (for testing)")
    ap.add_argument("--first", type=int, help="show and code only the sheet's first N rows")
    args = ap.parse_args()
    path = Path(args.sheet) if args.sheet else an.sheet_path(args.rater)
    if not path.exists():
        raise SystemExit(f"{path} not found; run analyze_rework.py audit and dossier first")
    shutil.copyfile(path, path.with_name(path.name + ".bak"))
    sheet = Sheet(path, args.rater, args.first)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), handler(sheet))
    print(f"{path}: {sheet.coded()}/{len(sheet.shown)} rows coded; "
          f"open http://127.0.0.1:{args.port}/ (Ctrl-C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Audit coding</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --fg:#1d1d1f; --muted:#6e6e73; --line:#e3e3e8; --bg:#fafafa; --accent:#2156c9; --mine:#fff2c2; }
* { box-sizing:border-box; }
body { margin:0; font:14px/1.45 -apple-system, system-ui, sans-serif; color:var(--fg); background:var(--bg); }
header { position:sticky; top:0; z-index:2; background:#fff; border-bottom:1px solid var(--line);
  display:flex; gap:8px; align-items:center; padding:8px 14px; flex-wrap:wrap; }
header .grow { flex:1; }
button { font:inherit; padding:4px 10px; border:1px solid var(--line); border-radius:6px; background:#fff; cursor:pointer; }
button.primary { background:var(--accent); border-color:var(--accent); color:#fff; }
button:disabled { opacity:.45; cursor:default; }
.bar { height:4px; background:var(--line); border-radius:2px; width:160px; overflow:hidden; }
.bar > i { display:block; height:100%; background:var(--accent); }
main { display:grid; grid-template-columns:minmax(0,1fr) 340px; gap:14px; padding:14px; }
.card { background:#fff; border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
h2 { font-size:16px; margin:0 0 6px; }
h3 { font-size:13px; margin:14px 0 4px; }
.muted { color:var(--muted); }
a { color:var(--accent); word-break:break-all; }
pre { background:#f5f5f7; border-radius:6px; padding:8px; overflow-x:auto; font:12px/1.4 ui-monospace, Menlo, monospace; margin:6px 0; }
pre span { display:block; white-space:pre; }
pre .mine { background:var(--mine); }
pre .add { color:#1a7f37; } pre .del { color:#b42318; } pre .file { font-weight:600; color:var(--fg); }
pre .hunk { color:var(--muted); }
ul { margin:4px 0; padding-left:18px; }
aside { position:sticky; top:58px; align-self:start; }
fieldset { border:0; margin:0 0 10px; padding:0; }
legend { font-weight:600; margin-bottom:3px; }
.opts label { display:inline-block; margin:0 10px 2px 0; }
select, textarea { width:100%; font:inherit; padding:4px; border:1px solid var(--line); border-radius:6px; }
textarea { height:70px; resize:vertical; }
.off { opacity:.45; }
#msg { min-height:20px; margin-top:6px; }
#msg.err { color:#b42318; } #msg.ok { color:#1a7f37; }
details pre { white-space:pre-wrap; }
.dot { display:inline-block; width:8px; height:8px; border-radius:4px; background:var(--line); margin-right:6px; }
.dot.done { background:#1a7f37; }
kbd { font:11px ui-monospace, monospace; border:1px solid var(--line); border-radius:3px; padding:0 3px; }
</style></head><body>
<header>
  <button id="prev" title="Alt+Left">&larr; Prev</button>
  <button id="next" title="Alt+Right">Next &rarr;</button>
  <button id="uncoded">Next uncoded</button>
  <span id="where" class="muted"></span>
  <input id="jump" placeholder="Go to A0001 or 12" size="14">
  <span class="grow"></span>
  <span id="count" class="muted"></span><div class="bar"><i id="fill"></i></div>
</header>
<main>
  <section class="card" id="row"></section>
  <aside class="card">
    <form id="form" autocomplete="off">
      <fieldset><legend>is_defect</legend><div class="opts" id="is_defect"></div></fieldset>
      <fieldset id="f_intro"><legend>introduced_by_pr</legend><div class="opts" id="introduced_by_pr"></div></fieldset>
      <div id="detail">
        <fieldset><legend>defect_type</legend><select id="defect_type"></select></fieldset>
        <fieldset><legend>how_missed</legend><select id="how_missed"></select></fieldset>
        <fieldset><legend>severity</legend><select id="severity"></select></fieldset>
      </div>
      <fieldset><legend>notes</legend><textarea id="notes" placeholder="One line naming the defect, or why not"></textarea></fieldset>
      <button type="submit" class="primary">Save and next</button>
      <button type="button" id="clear">Clear row</button>
      <div id="msg"></div>
      <p class="muted"><kbd>Ctrl</kbd>/<kbd>Cmd</kbd>+<kbd>Enter</kbd> saves. <kbd>Alt</kbd>+<kbd>&larr;</kbd>/<kbd>&rarr;</kbd> moves.</p>
    </form>
    <details><summary>Instructions</summary><pre id="instr"></pre></details>
  </aside>
</main>
<script>
"use strict";
let S = null, i = 0, dirty = false;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const link = (s) => esc(s).replace(/https?:\/\/[^\s<>"'`)\]]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`);
const coded = (r) => !!(r.is_defect || "").trim();

function render(md) {
  const out = []; let pre = null, list = false;
  const closeList = () => { if (list) { out.push("</ul>"); list = false; } };
  for (const line of md.split("\n")) {
    if (line.startsWith("```")) {
      if (pre) { out.push(`<pre>${pre.join("")}</pre>`); pre = null; } else { closeList(); pre = []; }
      continue;
    }
    if (pre) {
      const cls = line.startsWith("*") ? "mine" : line.startsWith("###") ? "file" : line.startsWith("@@") ? "hunk"
        : /^ ?\+/.test(line) ? "add" : /^ ?-/.test(line) ? "del" : "";
      pre.push(`<span class="${cls}">${esc(line) || " "}</span>`);
      continue;
    }
    if (line.startsWith("### ")) { closeList(); out.push(`<h3>${link(line.slice(4))}</h3>`); continue; }
    if (line.startsWith("- ")) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${link(line.slice(2))}</li>`); continue; }
    closeList();
    if (line.trim()) out.push(`<p>${link(line)}</p>`);
  }
  closeList(); if (pre) out.push(`<pre>${pre.join("")}</pre>`);
  return out.join("\n");
}

function radios(name) {
  $(name).innerHTML = S.codes[name].map((v) =>
    `<label><input type="radio" name="${name}" value="${v}"> ${v}</label>`).join("") +
    `<label class="muted"><input type="radio" name="${name}" value=""> blank</label>`;
}
function options(name) {
  $(name).innerHTML = `<option value="">(choose)</option>` + S.codes[name].map((v) => `<option>${v}</option>`).join("");
}
const radio = (name) => (document.querySelector(`input[name=${name}]:checked`) || {}).value || "";
function setRadio(name, v) { document.querySelectorAll(`input[name=${name}]`).forEach((x) => { x.checked = x.value === (v || ""); }); }

function gate() {
  const d = radio("is_defect"), both = d === "yes" && radio("introduced_by_pr") === "yes";
  $("f_intro").classList.toggle("off", !d);
  $("detail").classList.toggle("off", !both);
  for (const k of ["defect_type", "how_missed", "severity"]) $(k).disabled = !both;
}

function show(n) {
  if (dirty && !confirm("This row has unsaved changes. Leave it?")) return;
  i = Math.max(0, Math.min(S.rows.length - 1, n)); dirty = false;
  const r = S.rows[i];
  const units = r.unit_urls.split(" ; ").map((u, k) =>
    `<li>${link(u)} ${esc((r.unit_titles.split(" ; ")[k]) || "")}</li>`).join("");
  $("row").innerHTML =
    `<h2>${esc(r.audit_id)} <span class="muted">row ${i + 1} of ${S.rows.length}</span></h2>` +
    `<p><span class="dot ${coded(r) ? "done" : ""}"></span>${link(r.pr_url)}<br>${esc(r.pr_title)}</p>` +
    `<p class="muted">First listed unit ${esc(r.first_unit_hours)}h after merge; the listed units changed ${esc(r.unit_lines)} of its lines.</p>` +
    `<ul>${units}</ul><hr>` + (r.dossier ? render(r.dossier) : `<p class="muted">No reading-file section for this row.</p>`);
  setRadio("is_defect", r.is_defect); setRadio("introduced_by_pr", r.introduced_by_pr);
  for (const k of ["defect_type", "how_missed", "severity"]) $(k).value = r[k] || "";
  $("notes").value = r.notes || ""; msg("", "");
  $("where").textContent = `${r.audit_id} (${i + 1}/${S.rows.length})`;
  $("prev").disabled = i === 0; $("next").disabled = i === S.rows.length - 1;
  gate(); progress(); window.scrollTo(0, 0);
  history.replaceState(null, "", `#${r.audit_id}`);
}

function progress() {
  const n = S.rows.filter(coded).length;
  $("count").textContent = `${n}/${S.rows.length} coded`;
  $("fill").style.width = `${(100 * n) / S.rows.length}%`;
}
function msg(t, cls) { $("msg").textContent = t; $("msg").className = cls; }

async function save(advance) {
  const labels = { is_defect: radio("is_defect"), introduced_by_pr: radio("introduced_by_pr"), notes: $("notes").value };
  for (const k of ["defect_type", "how_missed", "severity"]) labels[k] = $(k).disabled ? "" : $(k).value;
  const res = await fetch("/api/save", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ audit_id: S.rows[i].audit_id, labels }) }).then((x) => x.json()).catch((e) => ({ ok: false, error: String(e) }));
  if (!res.ok) return msg(res.error, "err");
  Object.assign(S.rows[i], res.row); dirty = false; progress();
  if (advance && i < S.rows.length - 1) show(i + 1); else { show(i); msg("Saved.", "ok"); }
}

function nextUncoded() {
  for (let k = 1; k <= S.rows.length; k++) { const j = (i + k) % S.rows.length; if (!coded(S.rows[j])) return show(j); }
  msg("Every row is coded.", "ok");
}

async function init() {
  S = await fetch("/api/state").then((x) => x.json());
  document.title = `Audit coding: ${S.rater}`;
  radios("is_defect"); radios("introduced_by_pr");
  for (const k of ["defect_type", "how_missed", "severity"]) options(k);
  $("instr").textContent = S.instructions + (S.head ? "\n\n" + S.head : "");
  $("form").addEventListener("input", () => { dirty = true; gate(); });
  $("form").addEventListener("change", () => { dirty = true; gate(); });
  $("form").addEventListener("submit", (e) => { e.preventDefault(); save(true); });
  $("clear").onclick = () => { setRadio("is_defect", ""); setRadio("introduced_by_pr", "");
    for (const k of ["defect_type", "how_missed", "severity"]) $(k).value = ""; $("notes").value = ""; dirty = true; gate(); };
  $("prev").onclick = () => show(i - 1); $("next").onclick = () => show(i + 1); $("uncoded").onclick = nextUncoded;
  $("jump").addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const v = e.target.value.trim().toUpperCase(); e.target.value = "";
    const j = /^\d+$/.test(v) ? Number(v) - 1 : S.rows.findIndex((r) => r.audit_id === v);
    if (j >= 0 && j < S.rows.length) show(j); else msg(`No row ${v}`, "err");
  });
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); save(true); }
    else if (e.altKey && e.key === "ArrowLeft") { e.preventDefault(); show(i - 1); }
    else if (e.altKey && e.key === "ArrowRight") { e.preventDefault(); show(i + 1); }
  });
  window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  const start = S.rows.findIndex((r) => r.audit_id === location.hash.slice(1));
  const first = S.rows.findIndex((r) => !coded(r));
  show(start >= 0 ? start : first >= 0 ? first : 0);
}
init();
</script></body></html>
"""

if __name__ == "__main__":
    main()
