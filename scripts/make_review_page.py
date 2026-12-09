"""Build review/review.html: a single-file page for the bilingual reviewer.

One item at a time, source first, candidates A and B in random order (the reviewer never sees which
route produced which), keys 1-4 for A / B / tie / review, labels kept in the browser, and an export
button that downloads review/labels_<direction>.csv for scripts/review_agreement.py.

    python scripts/make_review_page.py
"""
import csv
import html
import json

import _bootstrap  # noqa: F401

from mt4.config import ROOT, load_config

REVIEW_DIR = ROOT / "review"

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Project 4 bilingual review</title>
<style>
  :root { --ink:#191919; --ink2:#5f5f5f; --line:#e4e4e4; --bg:#fafaf8; --card:#ffffff; --accent:#257de0; --done:#00895f; }
  @media (prefers-color-scheme: dark) { :root { --ink:#efefef; --ink2:#a3a3a3; --line:#333; --bg:#141414; --card:#1d1d1d; --accent:#4d9bf0; --done:#2fbf8f; } }
  * { box-sizing: border-box; }
  body { margin:0; font:16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; color:var(--ink); background:var(--bg); }
  header { position:sticky; top:0; background:var(--bg); border-bottom:1px solid var(--line); padding:12px 24px; display:flex; gap:16px; align-items:center; flex-wrap:wrap; z-index:2; }
  header h1 { font-size:16px; margin:0 12px 0 0; }
  select, button, textarea { font:inherit; color:inherit; }
  select { padding:6px 8px; border:1px solid var(--line); border-radius:8px; background:var(--card); }
  .progress { color:var(--ink2); font-size:14px; }
  .bar { flex:1; min-width:120px; height:6px; background:var(--line); border-radius:3px; overflow:hidden; }
  .bar > div { height:100%; background:var(--done); width:0; transition:width .2s; }
  main { max-width:920px; margin:0 auto; padding:24px; }
  .help { color:var(--ink2); font-size:14px; margin:0 0 20px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 20px; margin-bottom:14px; }
  .label { font-size:12px; letter-spacing:.04em; text-transform:uppercase; color:var(--ink2); margin-bottom:6px; }
  .text { font-size:19px; white-space:pre-wrap; }
  .text[dir=rtl] { font-size:21px; line-height:1.8; font-family: "Noto Naskh Arabic", "Geeza Pro", "Segoe UI", system-ui, sans-serif; }
  .cands { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
  @media (max-width:760px) { .cands { grid-template-columns:1fr; } }
  .choices { display:flex; gap:10px; flex-wrap:wrap; margin:18px 0 10px; }
  .choices button { flex:1; min-width:120px; padding:12px; border-radius:10px; border:1px solid var(--line); background:var(--card); cursor:pointer; }
  .choices button kbd { color:var(--ink2); font-size:12px; margin-left:6px; }
  .choices button.on { border-color:var(--accent); outline:2px solid var(--accent); }
  textarea { width:100%; min-height:56px; border:1px solid var(--line); border-radius:10px; padding:10px; background:var(--card); }
  nav { display:flex; justify-content:space-between; margin-top:16px; gap:10px; }
  nav button, .export { padding:10px 16px; border-radius:10px; border:1px solid var(--line); background:var(--card); cursor:pointer; }
  .export { background:var(--accent); color:#fff; border-color:var(--accent); }
  .muted { color:var(--ink2); font-size:13px; }
</style>
</head>
<body>
<header>
  <h1>Bilingual review · Project 4</h1>
  <select id="dir" aria-label="Direction"></select>
  <span class="progress" id="progress"></span>
  <div class="bar" aria-hidden="true"><div id="barfill"></div></div>
  <button class="export" id="export">Export labels CSV</button>
</header>
<main>
  <p class="help">Read the <b>source</b> first: who does what to whom, numbers, dates, names, negation. Then choose the candidate that keeps the meaning better.
  Use <b>review</b> when the source cannot be decided without more context. Keys: <b>1</b> A · <b>2</b> B · <b>3</b> tie · <b>4</b> review · ← → move.</p>
  <div class="card"><div class="label" id="srclabel">Source</div><div class="text" id="src" dir="auto"></div></div>
  <div class="cands">
    <div class="card"><div class="label">Candidate A</div><div class="text" id="a"></div></div>
    <div class="card"><div class="label">Candidate B</div><div class="text" id="b"></div></div>
  </div>
  <div class="choices" role="group" aria-label="Your verdict">
    <button data-v="A">A is better <kbd>1</kbd></button>
    <button data-v="B">B is better <kbd>2</kbd></button>
    <button data-v="tie">Tie <kbd>3</kbd></button>
    <button data-v="review">Review: needs context <kbd>4</kbd></button>
  </div>
  <textarea id="notes" placeholder="Notes (optional): what decided it?"></textarea>
  <nav><button id="prev">← Previous</button><span class="muted" id="itemid"></span><button id="next">Next →</button></nav>
  <p class="muted">Labels are saved in this browser only. When you finish a direction, press Export and commit the CSV to <code>review/</code> in the repository.</p>
</main>
<script>
const DATA = __DATA__;
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k) || "{}"); } catch (e) { return {}; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
};
const dirSel = document.getElementById("dir");
let dkey = Object.keys(DATA)[0], idx = 0, labels = {};
for (const k of Object.keys(DATA)) { const o = document.createElement("option"); o.value = k; o.textContent = DATA[k].title; dirSel.appendChild(o); }
function load() { labels = store.get("p4-labels-" + dkey); idx = Math.min(idx, DATA[dkey].items.length - 1); render(); }
function save() { store.set("p4-labels-" + dkey, labels); }
function render() {
  const d = DATA[dkey], it = d.items[idx], lab = labels[it.item_id] || {};
  document.getElementById("srclabel").textContent = "Source · " + d.src_name;
  document.getElementById("src").textContent = it.source;
  for (const side of ["a", "b"]) {
    const el = document.getElementById(side);
    el.textContent = it[side];
    el.dir = d.tgt_rtl ? "rtl" : "ltr";
  }
  document.querySelectorAll(".choices button").forEach(b => b.classList.toggle("on", b.dataset.v === lab.label));
  document.getElementById("notes").value = lab.notes || "";
  document.getElementById("itemid").textContent = (idx + 1) + " / " + d.items.length + " · " + it.item_id;
  const n = d.items.filter(x => labels[x.item_id] && labels[x.item_id].label).length;
  document.getElementById("progress").textContent = n + " of " + d.items.length + " labelled";
  document.getElementById("barfill").style.width = (100 * n / d.items.length) + "%";
}
function choose(v) {
  const it = DATA[dkey].items[idx];
  labels[it.item_id] = Object.assign({}, labels[it.item_id], { label: v });
  save();
  if (idx < DATA[dkey].items.length - 1) idx++;
  render();
}
document.querySelectorAll(".choices button").forEach(b => b.addEventListener("click", () => choose(b.dataset.v)));
document.getElementById("notes").addEventListener("input", e => {
  const it = DATA[dkey].items[idx];
  labels[it.item_id] = Object.assign({}, labels[it.item_id], { notes: e.target.value });
  save();
});
document.getElementById("prev").onclick = () => { if (idx > 0) { idx--; render(); } };
document.getElementById("next").onclick = () => { if (idx < DATA[dkey].items.length - 1) { idx++; render(); } };
dirSel.onchange = () => { dkey = dirSel.value; idx = 0; load(); };
document.addEventListener("keydown", e => {
  if (e.target.tagName === "TEXTAREA") return;
  const map = { "1": "A", "2": "B", "3": "tie", "4": "review" };
  if (map[e.key]) choose(map[e.key]);
  if (e.key === "ArrowLeft") document.getElementById("prev").click();
  if (e.key === "ArrowRight") document.getElementById("next").click();
});
document.getElementById("export").onclick = () => {
  const esc = s => '"' + String(s || "").replace(/"/g, '""') + '"';
  const rows = [["item_id", "label", "notes"]].concat(DATA[dkey].items.map(it => [it.item_id, (labels[it.item_id] || {}).label || "", (labels[it.item_id] || {}).notes || ""]));
  const blob = new Blob(["﻿" + rows.map(r => r.map(esc).join(",")).join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "labels_" + dkey + ".csv";
  a.click();
};
load();
</script>
</body>
</html>
"""


def main():
    cfg = load_config()
    data = {}
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        sheet = REVIEW_DIR / f"calibration_{dkey}.csv"
        if not sheet.exists():
            continue
        with open(sheet, encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))[1:]
        src, tgt = cfg["languages"][d["src"]], cfg["languages"][d["tgt"]]
        data[dkey] = {
            "title": f"{src['name']} → {tgt['name']} ({len(rows)} items)",
            "src_name": src["variety"], "tgt_rtl": tgt["script"] == "Arab",
            "items": [{"item_id": r[1], "source": r[2], "a": r[3], "b": r[4]} for r in rows],
        }
    if not data:
        raise SystemExit("no calibration sheets yet: run scripts/make_review_sheet.py first")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    (REVIEW_DIR / "review.html").write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
    print(f"wrote review/review.html ({sum(len(v['items']) for v in data.values())} items)")
    _ = html


if __name__ == "__main__":
    main()
