"""Calibrate the judge: Cohen's kappa between the bilingual reviewer and the LLM judge, per direction
(announcement: "Compare its decisions with independent bilingual decisions on held-out items, separately
for each direction. Report Cohen's kappa, and read the disagreements before you trust the score.")

    python scripts/review_agreement.py [--judge claude-haiku-5-5]
Reads the reviewer's labels (review/labels_<direction>.csv from the review desk, or the filled
review/calibration_<direction>.csv) and results/judge/<judge>/rows/routes__ntrex__<direction>.jsonl.
Writes results/judge/calibration.json and results/CALIBRATION.md with every disagreement. Council members
and Jev, when they have run, are calibrated against the same labels.
"""
import argparse
import csv

import _bootstrap  # noqa: F401

from mt4.config import ROOT, load_config, results_dir
from mt4.io_utils import read_json, read_jsonl, write_json
from mt4.judge.agreement import cohen_kappa_ci, confusion, interpret, percent_agreement

LABELS = ["direct", "pivot", "tie", "review"]


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", default=cfg["judge"]["model"])
    ap.add_argument("--reviewer", default="a team member who reads both Turkish and Arabic",
                    help="who labelled, as it should appear in results/CALIBRATION.md")
    args = ap.parse_args()
    key = read_json(ROOT / "review" / "calibration_key.json")
    system = key["system"]
    aside_path = ROOT / "review" / "pass1_set_aside.json"
    aside = read_json(aside_path) if aside_path.exists() else {}
    discussed = aside.get("discussed_before_pass2", {})
    out = {"judge": args.judge, "system": system, "reviewer": args.reviewer, "directions": {}}
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        sheet = ROOT / "review" / f"calibration_{dkey}.csv"
        rows_path = results_dir() / "judge" / args.judge / "rows" / f"routes__ntrex__{dkey}.jsonl"
        if not sheet.exists() or not rows_path.exists():
            print(f"{dkey}: missing sheet or judge rows")
            continue
        judge = {r["item_id"]: r for r in read_jsonl(rows_path)}
        human, machine, blind, disagreements, human_ids, seconds = [], [], [], [], [], []
        labels_csv = ROOT / "review" / f"labels_{dkey}.csv"        # from the review desk (desk_labels_to_csv.py)
        source = labels_csv if labels_csv.exists() else sheet
        with open(source, encoding="utf-8-sig") as f:
            for rec in csv.DictReader(f):
                label = (rec.get("label (A/B/tie/review)") or rec.get("label") or "").strip()
                if not label:
                    continue
                ab = key["items"][f"{dkey}|{rec['item_id']}"]
                h = {"a": ab["A"], "b": ab["B"], "tie": "tie", "review": "review"}.get(label.lower())
                j = judge.get(rec["item_id"])
                if h is None or j is None:
                    continue
                if (rec.get("seconds") or "").strip():
                    seconds.append(float(rec["seconds"]))
                human.append(h)
                human_ids.append(rec["item_id"])
                machine.append(j["final"])
                blind.append(j["round1"])
                if h != j["final"]:
                    disagreements.append({"item_id": rec["item_id"], "human": h, "judge": j["final"],
                                          "judge_rationale": j["rationale_round1"], "notes": rec.get("notes", "")})
        if not human:
            print(f"{dkey}: no labels yet")
            continue
        ids_labelled = [i for i in human_ids]
        k, lo, hi = cohen_kappa_ci(human, machine)
        kb = cohen_kappa_ci(human, blind)
        out["directions"][dkey] = {
            "n": len(human), "percent_agreement": percent_agreement(human, machine),
            "kappa": {"value": k, "lo": lo, "hi": hi, "reading": interpret(k)},
            "kappa_blind_pass_only": {"value": kb[0], "lo": kb[1], "hi": kb[2]},
            "labels": LABELS, "confusion_human_rows_judge_cols": confusion(human, machine, LABELS),
            "disagreements": disagreements,
            "others": other_judges(dkey, dict(zip(ids_labelled, human))),
            "source": str(source.relative_to(ROOT)),
        }
        if seconds:
            s = sorted(seconds)
            out["directions"][dkey]["seconds"] = {"n": len(s), "median": s[len(s) // 2] if len(s) % 2 else
                                                  (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2,
                                                  "under_8": sum(x < 8 for x in s)}
        seen = set(discussed.get(dkey, []))
        keep = [i for i, item in enumerate(human_ids) if item not in seen]
        if seen & set(human_ids) and len(keep) >= 5:
            kx = cohen_kappa_ci([human[i] for i in keep], [machine[i] for i in keep])
            out["directions"][dkey]["kappa_without_discussed"] = {
                "n": len(keep), "excluded": sorted(seen & set(human_ids)), "value": kx[0], "lo": kx[1], "hi": kx[2]}
        print(f"{dkey}: n={len(human)} agreement {percent_agreement(human, machine):.0%} "
              f"kappa {k:.2f} [{lo:.2f}, {hi:.2f}] ({interpret(k)}); {len(disagreements)} disagreements to inspect")
    write_json(results_dir() / "judge" / "calibration.json", out)
    write_markdown(cfg, out)


def other_judges(dkey, human_by_id):
    """Council members, the council's majority and Jev against the same reviewer labels."""
    out = {}
    base = results_dir() / "judge"
    for rows_path in sorted(base.glob(f"*/rows/routes__ntrex__{dkey}.jsonl")):
        tag = rows_path.parts[-3]
        rows = {r["item_id"]: r for r in read_jsonl(rows_path)}
        pairs = [(h, rows[i]["final"]) for i, h in human_by_id.items() if i in rows]
        if len(pairs) >= 5:
            k = cohen_kappa_ci([a for a, _ in pairs], [b for _, b in pairs])
            out[tag] = {"n": len(pairs), "kappa": {"value": k[0], "lo": k[1], "hi": k[2]}}
    for name in ("council", "jev"):
        path = base / f"{name}.json"
        if not path.exists():
            continue
        finals = read_json(path).get("finals", {}).get(dkey, {})
        pairs = [(h, finals[i]) for i, h in human_by_id.items() if i in finals]
        if len(pairs) >= 5:
            k = cohen_kappa_ci([a for a, _ in pairs], [b for _, b in pairs])
            out[f"{name} (final)"] = {"n": len(pairs), "kappa": {"value": k[0], "lo": k[1], "hi": k[2]}}
    return out


def write_markdown(cfg, out):
    lines = ["# Calibration: the judge against the bilingual reviewer", "",
             f"Judge `{out['judge']}`, baseline `{out['system']}`, direct vs pivot on the held-out calibration items "
             "(50 frozen items per direction, listed in `data/frozen/MANIFEST.json`). The reviewer labels them blind, "
             "without the judge's answers, on the review desk or in `review/calibration_*.csv`.", ""]
    aside_path = ROOT / "review" / "pass1_set_aside.json"
    aside = read_json(aside_path) if aside_path.exists() else {}
    if out["directions"]:
        from_desk = any(v.get("seconds") for v in out["directions"].values())
        lines += [f"**Reviewer:** {out.get('reviewer', 'a bilingual team member')}. "
                  + ("Labels from the careful pass on the blind review desk (one item at a time, source first, "
                     "candidates A and B in the sealed random order of `review/calibration_key.json`), exported with "
                     "`scripts/desk_labels_to_csv.py`." if from_desk else "Labels from `review/`."), ""]
        if aside.get("note"):
            p1 = aside.get("pass1", {}).get("kappa", {})
            arrow = lambda k: " → ".join(cfg["languages"][x]["name"] for x in k.split("-"))  # noqa: E731
            lines += ["**Set aside:** " + aside["note"] + (" Its κ: " + "; ".join(
                f"{arrow(k)} {x:.2f}" for k, x in p1.items()) + "." if p1 else ""), ""]
    missing = [d for d in cfg["directions"] if f"{d['src']}-{d['tgt']}" not in out["directions"]]
    if missing:
        names = ("both directions" if len(missing) == len(cfg["directions"]) else
                 ", ".join(f"{cfg['languages'][d['src']]['name']} → {cfg['languages'][d['tgt']]['name']}" for d in missing))
        lines += [f"**Status: pending for {names}.** There are no usable labels from a bilingual reviewer yet, so "
                  "this file reports no reviewer kappa there. We use labels only from a reviewer who reads both "
                  "languages well and has read each item.", ""]
    for dkey, v in out["directions"].items():
        s, t = dkey.split("-")
        k = v["kappa"]
        lines += [f"## {cfg['languages'][s]['name']} → {cfg['languages'][t]['name']}", "",
                  f"n = {v['n']}, agreement {v['percent_agreement']:.0%}, Cohen's κ = {k['value']:.2f} "
                  f"[{k['lo']:.2f}, {k['hi']:.2f}] ({k['reading']}).", ""]
        if v.get("seconds"):
            sec = v["seconds"]
            lines += [f"Time: median {sec['median']:.0f} s per item; {sec['under_8']} of {sec['n']} items under 8 s.", ""]
        if v.get("kappa_without_discussed"):
            kx = v["kappa_without_discussed"]
            lines += [f"Without the {len(kx['excluded'])} items whose earlier labels we discussed in chat before this "
                      f"pass ({', '.join('`' + i + '`' for i in kx['excluded'])}): n = {kx['n']}, κ = {kx['value']:.2f} "
                      f"[{kx['lo']:.2f}, {kx['hi']:.2f}].", ""]
        if v.get("others"):
            lines += ["| Judge | n | Cohen's κ vs reviewer [95% CI] |", "|---|---|---|"]
            for name, o in v["others"].items():
                lines.append(f"| {name} | {o['n']} | {o['kappa']['value']:.2f} [{o['kappa']['lo']:.2f}, {o['kappa']['hi']:.2f}] |")
            lines.append("")
        lines += ["Disagreements (read before trusting the judge's win rates):", "",
                  "| Item | Reviewer | Judge | Judge's reasoning (round 1) | Reviewer's note |", "|---|---|---|---|---|"]
        for d in v["disagreements"]:
            lines.append(f"| {d['item_id']} | {d['human']} | {d['judge']} | {d['judge_rationale']} | {d.get('notes', '')} |")
        lines.append("")
    lines += interim_evidence(cfg, pending=bool(missing))
    (results_dir() / "CALIBRATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def interim_evidence(cfg, pending=True):
    """What we can say about the judge without a person (kept next to the reviewer's kappa once it is in)."""
    lines = ["## " + ("Meanwhile: checks" if pending else "Other checks") + " on the judge that need no person", ""]
    summ = results_dir() / "judge" / "summary.json"
    if summ.exists():
        routes = read_json(summ).get(cfg["judge"]["model"], {}).get("routes", {}).get("ntrex", {})
        arrow = lambda k: " → ".join(cfg["languages"][x]["name"] for x in k.split("-"))  # noqa: E731
        cells = [f"{arrow(k)} κ = {v['kappa_round1_vs_round2']:.2f} ({v['position_consistency']:.0%} same choice)"
                 for k, v in routes.items() if v.get("kappa_round1_vs_round2") is not None]
        if cells:
            lines += ["* **Position bias (round 1 vs round 2, A and B swapped):** " + "; ".join(cells) + ".", ""]
    chk = results_dir() / "judge" / "judge_vs_checks.json"
    if chk.exists():
        c = read_json(chk)
        t = c["total"]
        lines += [f"* **Judge vs rule-based fact checks:** on the {t['items']} challenge probes where exactly one of "
                  f"the two translations keeps the checked fact (all judged comparisons, both directions), the judge "
                  f"picks that translation {t['agrees']} times, sends {t['review']} to review and disagrees "
                  f"{t['disagrees']} time(s). Reading the items where they differ:", ""]
        for it in c["items"]:
            if it["verdict"] != "agrees":
                lines.append(f"  * `{it['item_id']}` ({it['comparison']}, "
                             f"{' → '.join(cfg['languages'][x]['name'] for x in it['direction'].split('-'))}): check prefers "
                             f"{it['check_prefers']}, judge {it['judge_final']}. {it['note']}")
        lines.append("")
    lines += ["* **Other judges:** Jev and the council of four vendors, with their kappa against Claude, are in "
              "`results/REPORT.md` (section 4).", ""]
    return lines


if __name__ == "__main__":
    main()
