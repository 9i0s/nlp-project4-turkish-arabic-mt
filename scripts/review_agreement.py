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
ROUNDS = ROOT / "review" / "labelling_rounds.json"          # every labelling round, its timing and consistency
READING = ROOT / "review" / "disagreement_reading.json"     # our reading of the clearest disagreements


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", default=cfg["judge"]["model"])
    ap.add_argument("--reviewer", default="a team member",
                    help="who labelled, as it should appear in results/CALIBRATION.md")
    args = ap.parse_args()
    key = read_json(ROOT / "review" / "calibration_key.json")
    system = key["system"]
    rounds = read_json(ROUNDS) if ROUNDS.exists() else {}
    discussed = rounds.get("discussed_before_pass2", {})
    reading = ({(r["direction"], r["item_id"]): r for r in read_json(READING)["items"]} if READING.exists() else {})
    out = {"judge": args.judge, "system": system, "reviewer": args.reviewer, "directions": {},
           "rounds": rounds.get("rounds", []), "round_to_round": rounds.get("round_to_round", {})}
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
        gold = [(h, m) for h, m in zip(human, machine) if h != "review"]   # the reviewer's own "review" has no gold
        decided = [(h, m) for h, m in gold if m != "review"]               # the judge's "review" is an abstention
        agrees = sum(h == m for h, m in decided)
        out["directions"][dkey]["lecture_table"] = {
            "gold_items": len(gold), "decided": len(decided), "agrees": agrees,
            "agrees_of_decided": agrees / len(decided) if decided else None,
            "coverage": len(decided) / len(gold) if gold else None,
            "correct_of_all": agrees / len(gold) if gold else None}
        read = []
        for dis in disagreements:
            r = reading.get((dkey, dis["item_id"]))
            if r:
                dis["reading"] = {"better": r["better"], "clear_error": r["clear_error"], "note": r["note"]}
                read.append(r)
        if read:
            out["directions"][dkey]["reading"] = {
                "read": len(read), "judge": sum(r["better"] == "judge" for r in read),
                "close": sum(r["better"] == "close" for r in read),
                "reviewer": sum(r["better"] == "reviewer" for r in read),
                "clear_errors_in_reviewer_pick": sum(bool(r["clear_error"]) for r in read)}
        print(f"{dkey}: n={len(human)} agreement {percent_agreement(human, machine):.0%} "
              f"kappa {k:.2f} [{lo:.2f}, {hi:.2f}] ({interpret(k)}); {len(disagreements)} disagreements to inspect")
    out["label_check"] = label_check(cfg, out)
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


def k2(x):
    """Two decimals, with no minus sign on a value that rounds to zero."""
    return f"{(x if abs(x) >= 0.005 else 0.0):.2f}"


def arrow_of(cfg):
    return lambda k: " → ".join(cfg["languages"][x]["name"] for x in k.split("-"))


def label_check(cfg, out):
    """Can these labels calibrate the judge? Consistency across rounds plus our reading of the disagreements."""
    dirs = out["directions"]
    reads = [v["reading"] for v in dirs.values() if v.get("reading")]
    rr = [x["kappa"] for v in out.get("round_to_round", {}).values() for x in v.values()]
    if not dirs or not reads:
        return {}
    tot = {f: sum(r[f] for r in reads) for f in ("read", "judge", "close", "reviewer", "clear_errors_in_reviewer_pick")}
    flagged = [(k, d) for k, v in dirs.items() for d in v["disagreements"] if d.get("reading")]
    example = next(({"item_id": d["item_id"], "direction": k, "note": d["reading"]["note"]} for k, d in flagged
                    if d["reading"]["clear_error"]), None)
    judge_debatable = [{"item_id": d["item_id"], "direction": k, "note": d["reading"]["note"]} for k, d in flagged
                       if d["reading"]["better"] == "reviewer"]
    unreliable = bool(rr) and max(rr) < 0.2 and tot["judge"] >= 0.6 * tot["read"]
    return {"reading": tot, "round_to_round_max_kappa": max(rr) if rr else None, "labels_unreliable": unreliable,
            "example": example, "judge_debatable": judge_debatable}


def read_first(cfg, out):
    """The verdict on the labels themselves, before anyone reads the kappa as a verdict on the judge."""
    arrow = arrow_of(cfg)
    dirs, chk = out["directions"], out.get("label_check") or {}
    lines = ["## Read this before the kappa", "",
             "Against this reviewer the judge reaches " + "; ".join(
                 f"{arrow(k)} κ = {k2(v['kappa']['value'])}" for k, v in dirs.items()) + ". Two checks say whether that "
             "measures the judge or the labels.", ""]
    if out.get("rounds"):
        lines += ["**1. Are the labels consistent with themselves?** The same reviewer labelled the same items in "
                  f"{len(out['rounds'])} rounds, with A and B in the same places each time:", "",
                  "| Round | Time | Median seconds per item | κ vs judge |", "|---|---|---|---|"]
        for r in out["rounds"]:
            med = r.get("median_seconds")
            lines.append(f"| {r['round']}{' (reported here)' if r.get('reported') else ''} | about {r['minutes_total']} min "
                         f"for {sum(r['labels'].values())} items | "
                         + (", ".join(f"{arrow(k)} {x:.1f}" for k, x in med.items()) if med else "not recorded") + " | "
                         + ", ".join(f"{arrow(k)} {k2(x)}" for k, x in r["kappa_vs_judge"].items()) + " |")
        cells = [f"{arrow(k)} rounds {p}: {x['same_choice']:.0%} same choice, κ {k2(x['kappa'])}"
                 for k, v in out.get("round_to_round", {}).items() for p, x in v.items()]
        if cells:
            lines += ["", "Between rounds: " + "; ".join(cells) + ". Someone who reads each item mostly repeats their "
                      "own choices; agreement at chance level means the choices were not made from the text.", ""]
    if chk.get("reading"):
        t = chk["reading"]
        lines += [f"**2. Who is right where they disagree?** We read all {t['read']} disagreements in which the judge "
                  "gave the same answer in every round and both sides picked a translation (`review/disagreement_reading.json`, "
                  f"and the tables below). The judge's pick is the better translation in {t['judge']}, the two are close "
                  f"in {t['close']}, and the reviewer's pick holds up in {t['reviewer']}. In {t['clear_errors_in_reviewer_pick']} "
                  "the reviewer's pick has an obvious meaning error"
                  + (f", for example `{chk['example']['item_id']}`: {chk['example']['note'].rstrip('.')}" if chk.get("example") else "")
                  + ".", ""]
    rows = [(k, v["lecture_table"]) for k, v in dirs.items() if v.get("lecture_table")]
    if rows:
        lines += ["**The judge per direction, in the lecture's format** (a judge \"review\" is an abstention; gold is "
                  "the reviewer's A, B or tie):", "",
                  "| Direction | Agrees / decided | Coverage | Correct / all |", "|---|---|---|---|"]
        for k, t in rows:
            lines.append(f"| {arrow(k)} | {t['agrees']}/{t['decided']} = {t['agrees_of_decided']:.0%} | "
                         f"{t['decided']}/{t['gold_items']} = {t['coverage']:.0%} | "
                         f"{t['agrees']}/{t['gold_items']} = {t['correct_of_all']:.0%} |")
        lines += ["", "Against these labels the table inherits their problems; it is here so that the format is in place "
                  "for a careful reviewer. The lecture also asks for two bilingual readers who settle their differences "
                  "before seeing the judge, and for their disagreement with each other. We had one reviewer; the "
                  "nearest measure we have is the same reviewer across rounds (above).", ""]
    if chk.get("labels_unreliable"):
        deb = chk.get("judge_debatable") or []
        lines += ["**Conclusion.** These labels cannot calibrate the judge: the low κ reflects the labels, not the judge. "
                  "The κ alone would have said the judge is no better than chance; reading the disagreements shows the "
                  "opposite"
                  + (", and it also found where the judge is debatable (" + ", ".join(f"`{d['item_id']}`" for d in deb)
                     + ", in the table below)" if deb else "")
                  + ". A κ we can trust still needs a reviewer who reads both languages well and reads every item; "
                  "until then the judge's reliability rests on the checks at the end of this file.", ""]
    return lines


def write_markdown(cfg, out):
    lines = ["# Calibration: the judge against a human reviewer", "",
             f"Judge `{out['judge']}`, baseline `{out['system']}`, direct vs pivot on the held-out calibration items "
             "(50 frozen items per direction, listed in `data/frozen/MANIFEST.json`). The reviewer labels them blind, "
             "without the judge's answers, on the review desk or in `review/calibration_*.csv`.", ""]
    if out["directions"]:
        from_desk = any(v.get("seconds") for v in out["directions"].values())
        lines += [f"**Reviewer:** {out.get('reviewer', 'a team member')}. "
                  + ("Labels from the blind review desk (one item at a time, candidates A and B in the sealed random "
                     "order of `review/calibration_key.json`), exported with `scripts/desk_labels_to_csv.py`."
                     if from_desk else "Labels from `review/`."), ""]
        lines += read_first(cfg, out)
    missing = [d for d in cfg["directions"] if f"{d['src']}-{d['tgt']}" not in out["directions"]]
    if missing:
        names = ("both directions" if len(missing) == len(cfg["directions"]) else
                 ", ".join(f"{cfg['languages'][d['src']]['name']} → {cfg['languages'][d['tgt']]['name']}" for d in missing))
        lines += [f"**Status: pending for {names}.** There are no usable labels from a bilingual reviewer yet, so "
                  "this file reports no reviewer kappa there. We use labels only from a reviewer who reads both "
                  "languages well and has read each item.", ""]
    better = {"judge": "Judge's pick better", "close": "Close", "reviewer": "Reviewer's pick better"}
    key = read_json(ROOT / "review" / "calibration_key.json")["items"]
    for dkey, v in out["directions"].items():
        s, t = dkey.split("-")
        k = v["kappa"]
        lines += [f"## {cfg['languages'][s]['name']} → {cfg['languages'][t]['name']}", "",
                  f"n = {v['n']}, agreement {v['percent_agreement']:.0%}, Cohen's κ = {k['value']:.2f} "
                  f"[{k['lo']:.2f}, {k['hi']:.2f}] ({k['reading']}).", ""]
        if v.get("seconds"):
            sec = v["seconds"]
            lines += [f"Time: median {sec['median']:.1f} s per item; {sec['under_8']} of {sec['n']} items under 8 s.", ""]
        if v.get("kappa_without_discussed"):
            kx = v["kappa_without_discussed"]
            lines += [f"Without the {len(kx['excluded'])} items whose earlier labels we discussed in chat before rounds "
                      f"2 and 3 ({', '.join('`' + i + '`' for i in kx['excluded'])}): n = {kx['n']}, κ = {kx['value']:.2f} "
                      f"[{kx['lo']:.2f}, {kx['hi']:.2f}].", ""]
        if v.get("others"):
            lines += ["| Judge | n | Cohen's κ vs reviewer [95% CI] |", "|---|---|---|"]
            for name, o in v["others"].items():
                lines.append(f"| {name} | {o['n']} | {o['kappa']['value']:.2f} [{o['kappa']['lo']:.2f}, {o['kappa']['hi']:.2f}] |")
            lines.append("")
        lines += ["Disagreements (read before trusting the judge's win rates). Our reading covers every one where both "
                  "sides picked a translation; in the others one side said tie or review. Its letters are the desk's A "
                  "and B, with the route of each in brackets; the letters in the judge's reasoning follow its own "
                  "round-1 order, which may differ.", "",
                  "| Item | Reviewer | Judge | Our reading | Judge's reasoning (round 1) | Reviewer's note |",
                  "|---|---|---|---|---|---|"]
        for d in v["disagreements"]:
            rd = d.get("reading")
            ab = key[f"{dkey}|{d['item_id']}"]
            ours = (better[rd["better"]] + (" (obvious error in the reviewer's pick)" if rd["clear_error"] else "")
                    + f" [A = {ab['A']}, B = {ab['B']}]: " + rd["note"]) if rd else "—"
            lines.append(f"| {d['item_id']} | {d['human']} | {d['judge']} | {ours} | {d['judge_rationale']} | "
                         f"{d.get('notes', '')} |")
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
