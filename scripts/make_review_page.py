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
<title>Bilingual review desk</title>
<meta name="claude:search" content="A blind review desk for comparing two machine translations of the same sentence, Turkish to Arabic and Arabic to Turkish. The reviewer reads the source, picks candidate A, B, a tie, or review when context is missing, and adds a note. It works like an exam answer sheet, one item at a time with keyboard shortcuts and a progress bar.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Spectral:wght@500&family=Noto+Naskh+Arabic:wght@400;600&display=swap">
<style>
/* VOICE: calm annotation tool, exam-sheet clarity. IDEA: the YDS answer sheet from the lecture: pick the closer option.
   PICTURE: the working desk itself, source on top, two candidates side by side, four big answer keys.
   COLOUR and TYPE: white paper, ink, one ultramarine accent; Spectral for headings, Inter for UI, Noto Naskh for Arabic.
   LAYOUT: one centred column up to 980px; candidates stack under 700px. */
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#0d0e18);--paper:light-dark(#f6f6f9,#151729);--ink:light-dark(#14110f,#eceaf4);--ink2:light-dark(#5b5866,#a6a3b8);--line:light-dark(#e2e1ea,#2a2c45);--acc:light-dark(#1d2bd8,#8b94ff);--ok:light-dark(#00704a,#4fd1a0)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
button,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<style>
.top{position:sticky;top:0;z-index:2;background:var(--bg);border-bottom:1px solid var(--line);padding:12px max(4vw,16px);display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
.top h1{font:500 22px/1.1 Spectral,Georgia,serif;margin:0 8px 0 0}
.top select{min-height:44px;padding:0 10px;border:1px solid var(--line);border-radius:10px;background:var(--paper)}
.meter{flex:1 1 160px;display:flex;align-items:center;gap:10px;font-size:14px;color:var(--ink2)}
.bar{flex:1;height:8px;border-radius:4px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;width:0;background:var(--ok);transition:width .25s}
.store{font-size:13px;color:var(--ink2)}
</style>
<header class="top">
  <h1>Bilingual review desk</h1>
  <select id="dir" aria-label="Direction"></select>
  <div class="meter"><span id="count">0 labelled</span><div class="bar"><i id="fill"></i></div></div>
  <span class="store" id="store">Saving in this browser</span>
</header>
<style>
main{max-width:980px;margin:0 auto;padding:clamp(18px,3vw,36px) max(4vw,16px) 48px}
.how{color:var(--ink2);margin:0 0 18px;max-width:70ch}
.card{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:16px 20px;margin-bottom:14px}
.lab{font-size:13px;color:var(--ink2);margin-bottom:4px}
.txt{font-size:19px;line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere}
.txt[dir=rtl]{font:21px/1.9 "Noto Naskh Arabic","Geeza Pro",Tahoma,sans-serif}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
@media(max-width:700px){.pair{grid-template-columns:minmax(0,1fr)}}
.keys{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:16px 0 12px}
@media(max-width:600px){.keys{grid-template-columns:repeat(2,minmax(0,1fr))}}
.keys button{min-height:56px;border:1px solid var(--line);border-radius:12px;background:var(--bg);cursor:pointer;font-weight:600}
.keys button small{display:block;font-weight:400;color:var(--ink2);font-size:13px}
.keys button.on{border-color:var(--acc);box-shadow:0 0 0 2px var(--acc) inset}
textarea{width:100%;min-height:64px;border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--bg);font-size:16px}
.nav{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:14px}
.nav button,.copy{min-height:44px;padding:0 18px;border:1px solid var(--line);border-radius:12px;background:var(--bg);cursor:pointer}
.copy{background:var(--acc);border-color:var(--acc);color:#fff}
.id{font-size:13px;color:var(--ink2);text-align:center}
.foot{margin-top:28px;color:var(--ink2);font-size:14px;display:flex;flex-wrap:wrap;gap:12px;align-items:center}
.msg{font-size:14px;color:var(--ok)}
.how.pass{border-left:3px solid var(--acc);padding-left:12px}
.hint{min-height:1.4em;margin:0 0 8px;font-size:14px;color:var(--acc)}
</style>
<main>
  <p class="how">Read the <b>source</b> first: who does what to whom, numbers, dates, names, negation. Then pick the candidate that keeps the meaning better. You do not know which system wrote A or B. Choose <b>review</b> when the source cannot be decided without more context. Keys: 1 A, 2 B, 3 tie, 4 review, arrows to move.</p>
  <p class="how"><b>How much:</b> 50 items per direction; switch direction at the top. About half a minute an item, and every choice is saved at once. Short on time? Label at least the first 25 in <b>each</b> direction, in order and without skipping: the items are in random order, so that is already enough for a first Cohen’s kappa.</p>
  <p class="how pass"><b>Careful pass:</b> this desk starts empty; earlier quick labels are kept aside and not counted. It records how many seconds each item took, and a choice in an item’s first 3 seconds is not taken, so a held key cannot skip ahead. Tie when neither candidate is clearly better.</p>
  <section class="card"><div class="lab" id="srclab">Source</div><div class="txt" id="src" dir="auto"></div></section>
  <div class="pair">
    <section class="card"><div class="lab">Candidate A</div><div class="txt" id="a"></div></section>
    <section class="card"><div class="lab">Candidate B</div><div class="txt" id="b"></div></section>
  </div>
  <div class="keys" role="group" aria-label="Your verdict">
    <button data-v="A">A is better<small>key 1</small></button>
    <button data-v="B">B is better<small>key 2</small></button>
    <button data-v="tie">Tie<small>key 3</small></button>
    <button data-v="review">Review<small>needs context, key 4</small></button>
  </div>
  <p class="hint" id="hint" role="status"></p>
  <textarea id="notes" placeholder="Note (optional): what decided it?" aria-label="Note"></textarea>
  <div class="nav"><button id="prev">Previous</button><span class="id" id="itemid"></span><button id="next">Next</button></div>
  <div class="foot"><button class="copy" id="copy">Copy labels as CSV</button><span class="msg" id="msg" role="status"></span>
  <span>Labels are blind to the system. When the desk says "Saved to the project", Claude can read them to compute Cohen's kappa.</span></div>
</main>
<script>
{
const DATA = __DATA__;
const $ = id => document.getElementById(id);
const local = {get(k){try{return JSON.parse(localStorage.getItem(k)||"{}")}catch(e){return {}}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
let dkey = Object.keys(DATA)[0], idx = 0, labels = {}, db = null, uid = null, unsub = null;
// Pass 2 is the careful pass: its own document ids and browser key, so pass-1 labels never show or count.
const PASS = 2, MIN_MS = 3000, LOCAL = () => "p4-labels-p" + PASS + "-" + dkey;
let shown = "", shownAt = Date.now(), hintTimer = null;
function hint(t) { $("hint").textContent = t; clearTimeout(hintTimer); hintTimer = setTimeout(() => { $("hint").textContent = ""; }, 4000); }
for (const k of Object.keys(DATA)) { const o = document.createElement("option"); o.value = k; o.textContent = DATA[k].title; $("dir").appendChild(o); }
function render() {
  const d = DATA[dkey], it = d.items[idx], lab = labels[it.item_id] || {};
  if (shown !== dkey + ":" + idx) { shown = dkey + ":" + idx; shownAt = Date.now(); }
  $("srclab").textContent = "Source, " + d.src_name;
  $("src").textContent = it.source;
  for (const s of ["a", "b"]) { $(s).textContent = it[s]; $(s).dir = d.tgt_rtl ? "rtl" : "ltr"; }
  document.querySelectorAll(".keys button").forEach(b => b.classList.toggle("on", b.dataset.v === lab.label));
  if (document.activeElement !== $("notes")) $("notes").value = lab.notes || "";
  $("itemid").textContent = (idx + 1) + " of " + d.items.length + " · " + it.item_id;
  const n = d.items.filter(x => (labels[x.item_id] || {}).label).length;
  $("count").textContent = n + " of " + d.items.length + " labelled";
  $("fill").style.width = (100 * n / d.items.length) + "%";
}
function key(item) { return uid + "__p" + PASS + "__" + dkey + "__" + item; }
function persist(item) {
  const rec = labels[item] || {};
  local.set(LOCAL(), labels);
  if (db && uid) {
    db.doc("labels/" + key(item)).set({reviewer: uid, pass: PASS, direction: dkey, item_id: item, label: rec.label || "", notes: rec.notes || "", ms: rec.ms || 0, ts: Date.now()})
      .catch(() => { $("store").textContent = "Saving in this browser (project save refused)"; });
  }
}
function choose(v) {
  const it = DATA[dkey].items[idx], ms = Date.now() - shownAt;
  if (ms < MIN_MS) { hint("Not taken: read the source and both candidates first."); return; }
  labels[it.item_id] = Object.assign({}, labels[it.item_id], {label: v, ms: ms});
  persist(it.item_id);
  if (idx < DATA[dkey].items.length - 1) idx++;
  render();
}
function subscribe() {
  if (unsub) { unsub(); unsub = null; }
  labels = local.get(LOCAL());
  render();
  if (!db || !uid) return;
  unsub = db.collection("labels").where("reviewer", "==", uid).onSnapshot(snap => {
    for (const docSnap of snap.docs) {
      const r = docSnap.data();
      if (r.pass === PASS && r.direction === dkey && r.label) labels[r.item_id] = {label: r.label, notes: r.notes, ms: r.ms};
    }
    render();
  }, () => { $("store").textContent = "Saving in this browser"; });
}
document.querySelectorAll(".keys button").forEach(b => b.addEventListener("click", () => choose(b.dataset.v)));
let noteTimer = null;
$("notes").addEventListener("input", e => {
  const it = DATA[dkey].items[idx];
  labels[it.item_id] = Object.assign({}, labels[it.item_id], {notes: e.target.value});
  clearTimeout(noteTimer); noteTimer = setTimeout(() => persist(it.item_id), 600);
});
$("prev").onclick = () => { if (idx > 0) { idx--; render(); } };
$("next").onclick = () => { if (idx < DATA[dkey].items.length - 1) { idx++; render(); } };
$("dir").onchange = () => { dkey = $("dir").value; idx = 0; subscribe(); };
document.addEventListener("keydown", e => {
  if (e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
  const map = {"1": "A", "2": "B", "3": "tie", "4": "review"};
  if (e.repeat) return;
  if (map[e.key]) choose(map[e.key]);
  if (e.key === "ArrowLeft") $("prev").click();
  if (e.key === "ArrowRight") $("next").click();
});
$("copy").onclick = async () => {
  const esc = s => '"' + String(s || "").replace(/"/g, '""') + '"';
  const rows = [["item_id", "label", "notes", "seconds"]].concat(DATA[dkey].items.map(it => { const r = labels[it.item_id] || {}; return [it.item_id, r.label || "", r.notes || "", r.ms ? (r.ms / 1000).toFixed(1) : ""]; }));
  try { await navigator.clipboard.writeText(rows.map(r => r.map(esc).join(",")).join("\n")); $("msg").textContent = "Copied: paste it into review/labels_" + dkey + ".csv"; }
  catch (e) { $("msg").textContent = "Copy was refused by the browser"; }
};
subscribe();
(async () => {
  try {
    const user = await window.claude?.use?.("user");
    db = await window.claude?.use?.("db");
    if (user && db) { uid = await user.id(); $("store").textContent = "Saved to the project"; subscribe(); }
  } catch (e) { db = null; }
})();
}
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
