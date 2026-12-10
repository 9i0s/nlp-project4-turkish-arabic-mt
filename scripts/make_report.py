"""Build results/REPORT.md and results/figures/*.png from metrics, analysis and judge outputs.

    python scripts/make_report.py
"""
import _bootstrap  # noqa: F401

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from mt4.config import load_config, results_dir  # noqa: E402
from mt4.io_utils import read_json  # noqa: E402

R = results_dir()
FIG = R / "figures"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
ROUTE_COLOR = {"direct": "#257de0", "pivot": "#f47230"}
ROUTE_LABEL = {"direct": "Direct", "pivot": "English pivot"}
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK, "axes.edgecolor": GRID, "font.family": "DejaVu Sans"})


def load(name):
    p = R / name
    return read_json(p) if p.exists() else None


def arrow(cfg, dkey):
    s, t = dkey.split("-")
    return f"{cfg['languages'][s]['name']} → {cfg['languages'][t]['name']}"


def sys_label(cfg, s):
    return cfg["systems"].get(s, {}).get("label", s)


def fmt_ci(v, nd=1):
    return f"{v['value']:.{nd}f} [{v['lo']:.{nd}f}, {v['hi']:.{nd}f}]"


def pval(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def pct(x):
    return "–" if x is None else f"{x:.0%}" if x == x else "–"


# =========================================================================== figures

def fig_scores(cfg, metrics, metric, title):
    dirs = [f"{d['src']}-{d['tgt']}" for d in cfg["directions"]]
    systems = [s for s, v in ordered(cfg, metrics) if "ntrex" in v]
    if not systems:
        return None
    fig, axes = plt.subplots(1, len(dirs), figsize=(10, 1.0 + 0.9 * len(systems)), sharey=True)
    axes = axes if len(dirs) > 1 else [axes]
    for ax, dkey in zip(axes, dirs):
        ylabels = []
        for k, s in enumerate(systems):
            routes = metrics[s]["ntrex"].get(dkey, {}).get("routes", {})
            for j, route in enumerate(["direct", "pivot"]):
                if route not in routes:
                    continue
                v = routes[route][metric]
                y = k + (j - 0.5) * 0.3
                ax.plot([v["lo"], v["hi"]], [y, y], color=ROUTE_COLOR[route], lw=2, solid_capstyle="round")
                ax.plot(v["value"], y, "o", ms=7, color=ROUTE_COLOR[route], mec="white", mew=1.5,
                        label=ROUTE_LABEL[route] if (k == 0 and ax is axes[0]) else None)
                ax.annotate(f"{v['value']:.1f}", (v["hi"], y), xytext=(4, 0), textcoords="offset points",
                            va="center", fontsize=8, color=INK2)
            ylabels.append(sys_label(cfg, s))
        ax.set_yticks(range(len(systems)), ylabels)
        ax.set_title(arrow(cfg, dkey), fontsize=11, loc="left", color=INK)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlabel(f"{title} (95% CI, document-level bootstrap)")
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].invert_yaxis()                      # shared y: invert once, first system on top
    fig.legend(loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    FIG.mkdir(parents=True, exist_ok=True)
    path = FIG / f"scores_{metric}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_judge(cfg, by_comp, judge):
    rows = []
    for dkey, v in by_comp.get("routes", {}).get("ntrex", {}).items():
        if v.get("n"):
            rows.append((f"NLLB-200\n{arrow(cfg, dkey)}", v))
    if not rows:
        return None
    parts = [("direct_wins", "Direct wins", ROUTE_COLOR["direct"]), ("ties", "Tie", "#c9c9c9"),
             ("review", "Review (human check)", "#9c9c9c"), ("pivot_wins", "Pivot wins", ROUTE_COLOR["pivot"])]
    fig, ax = plt.subplots(figsize=(10, 0.8 + 0.75 * len(rows)))
    for i, (label, v) in enumerate(rows):
        left = 0.0
        for key, name, color in parts:
            share = v[key] / v["n"]
            ax.barh(i, share, left=left, color=color, edgecolor="white", linewidth=2, height=0.62,
                    label=name if i == 0 else None)
            if share >= 0.06:
                ax.text(left + share / 2, i, f"{share:.0%}", ha="center", va="center", fontsize=9,
                        color="white" if key in ("direct_wins", "pivot_wins") else INK)
            left += share
        ax.text(1.01, i, f"n={v['n']}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel(f"Share of judged NTREX items: final verdict of {judge} after rounds 1-2 (A/B swapped)")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 1.12))
    fig.tight_layout()
    path = FIG / "judge_outcomes.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_challenge(cfg, analysis, system):
    dirs = [f"{d['src']}-{d['tgt']}" for d in cfg["directions"]]
    data = {d: analysis.get(system, {}).get("challenge", {}).get(d, {}).get("challenge", {}) for d in dirs}
    if not any(data.values()):
        return None
    n_cats = max(len({c for r in ch.values() for c in r["by_category"]}) for ch in data.values() if ch)
    fig, axes = plt.subplots(1, len(dirs), figsize=(10, 1.6 + 0.5 * n_cats))
    axes = axes if len(dirs) > 1 else [axes]
    for ax, dkey in zip(axes, dirs):
        ch = data[dkey]
        if not ch:
            ax.set_visible(False)
            continue
        cats = sorted({c for r in ch.values() for c in r["by_category"]})
        for j, route in enumerate(["direct", "pivot"]):
            if route not in ch:
                continue
            vals = [ch[route]["by_category"].get(c, {"passed": 0, "checked": 0}) for c in cats]
            share = [v["passed"] / v["checked"] if v["checked"] else 0 for v in vals]
            ys = [i + (j - 0.5) * 0.38 for i in range(len(cats))]
            ax.barh(ys, share, height=0.34, color=ROUTE_COLOR[route], edgecolor="white", linewidth=1,
                    label=ROUTE_LABEL[route] if ax is axes[0] else None)
            for y, x, v in zip(ys, share, vals):
                ax.text(x + 0.015, y, f"{v['passed']}/{v['checked']}", va="center", fontsize=7.5, color=INK2)
        ax.set_yticks(range(len(cats)), [c.replace("_", " ") for c in cats])
        ax.invert_yaxis()
        ax.set_xlim(0, 1.12)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.set_title(arrow(cfg, dkey), fontsize=11, loc="left")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Items whose fact checks pass")
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.legend(loc="upper right", ncol=2, frameon=False, bbox_to_anchor=(1.0, 0.99))
    fig.suptitle(f"Challenge set: fact checks passed, {sys_label(cfg, system)}", x=0.01, ha="left", y=0.98, fontsize=11)
    path = FIG / f"challenge_{system}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


# =========================================================================== markdown

def ordered(cfg, d):
    keys = [k for k in cfg["systems"] if k in d] + sorted(k for k in d if k not in cfg["systems"])
    return [(k, d[k]) for k in keys if not k.startswith("_")]


def metric_settings(cfg):
    """How the scores were computed, so that a classmate can reproduce them (sacreBLEU signatures)."""
    from sacrebleu.metrics import BLEU, CHRF
    sig = {}
    for name, m in (("BLEU", BLEU()), ("chrF++", CHRF(word_order=2))):
        m.corpus_score(["x"], [["x"]])
        sig[name] = str(m.get_signature())
    conf = cfg["metrics"]["confidence"]
    return [f"**Metric settings.** sacreBLEU with one reference per segment, scores on a 0–100 scale. "
            f"BLEU signature `{sig['BLEU']}`; chrF++ `{sig['chrF++']}`; spBLEU is the same BLEU with "
            f"`tok:flores200`. {conf:.0%} intervals and paired p-values come from "
            f"{cfg['metrics']['bootstrap_samples']:,} bootstrap resamples of whole NTREX documents (seed 13); the "
            "challenge set resamples items.", ""]


def section_scores(cfg, metrics, lines):
    names = ["bleu", "chrf"] + (["spbleu"] if any("spbleu" in r for k, s in metrics.items() if not k.startswith("_")
                                                  for t in s.values() for d in t.values()
                                                  for r in d.get("routes", {}).values()) else [])
    head = {"bleu": "BLEU", "chrf": "chrF++", "spbleu": "spBLEU"}
    for testset, title in [("ntrex", "NTREX-128 news test set"), ("challenge", "Challenge set (source-original)")]:
        lines += [f"### {title}", "", "| System | Direction | Route | n | " + " | ".join(head[m] for m in names) + " |",
                  "|---|---|---|---|" + "---|" * len(names)]
        for s, by_ts in ordered(cfg, metrics):
            for dkey, e in by_ts.get(testset, {}).items():
                for route in ["direct", "pivot"]:
                    if route in e["routes"]:
                        v = e["routes"][route]
                        cells = " | ".join(fmt_ci(v[m]) if m in v else "–" for m in names)
                        lines.append(f"| {sys_label(cfg, s)} | {arrow(cfg, dkey)} | {ROUTE_LABEL[route]} | {e['n']}"
                                     f"{' (partial)' if e['partial'] else ''} | {cells} |")
        if testset == "challenge":
            lines += ["", "The challenge references were drafted with Claude's help and await bilingual review, so "
                      "reference-based scores on this set favour Claude-written outputs; for Claude rows use the "
                      "per-item fact checks in section 3 instead."]
        lines.append("")
    lines += metric_settings(cfg)
    lines += ["### Paired tests: direct minus pivot", "",
              "Positive Δ means the direct route scores higher. Same bootstrap resamples for both routes; "
              "p is the two-sided bootstrap p-value.", "",
              "| System | Test set | Direction | Δ BLEU [95% CI] | p | Δ chrF++ [95% CI] | p |", "|---|---|---|---|---|---|---|"]
    for s, by_ts in ordered(cfg, metrics):
        for testset, by_d in by_ts.items():
            for dkey, e in by_d.items():
                c = e["comparisons"].get("direct-pivot")
                if c:
                    b, ch = c["bleu"], c["chrf"]
                    lines.append(f"| {sys_label(cfg, s)} | {testset} | {arrow(cfg, dkey)} | {b['delta']:+.1f} "
                                 f"[{b['lo']:+.1f}, {b['hi']:+.1f}] | {pval(b['p_value'])} | {ch['delta']:+.1f} "
                                 f"[{ch['lo']:+.1f}, {ch['hi']:+.1f}] | {pval(ch['p_value'])} |")
    lines.append("")
    vs = metrics.get("_vs_baseline", {})
    if vs:
        lines += ["### Bonus model against the baseline (same items)", "",
                  "Δ = bonus model's direct route minus the baseline route; paired document-level bootstrap. "
                  "On the challenge set, Claude rows are inflated by references drafted with Claude's help.", "",
                  "| Model | Test set | Direction | Compared with | Δ BLEU [95% CI] | p | Δ chrF++ [95% CI] | p |",
                  "|---|---|---|---|---|---|---|---|"]
        for s, by_ts in vs.items():
            for testset, by_d in by_ts.items():
                for dkey, comps in by_d.items():
                    for name, c in comps.items():
                        b, ch = c["bleu"], c["chrf"]
                        other = "baseline " + ROUTE_LABEL.get(name.split(":")[-1], name).lower()
                        lines.append(f"| {sys_label(cfg, s)} | {testset} | {arrow(cfg, dkey)} | {other} | "
                                     f"{b['delta']:+.1f} [{b['lo']:+.1f}, {b['hi']:+.1f}] | {pval(b['p_value'])} | "
                                     f"{ch['delta']:+.1f} [{ch['lo']:+.1f}, {ch['hi']:+.1f}] | {pval(ch['p_value'])} |")
        lines.append("")


def section_steps(cfg, metrics, analysis, lines):
    """Which pivot step made the error, read from the saved English string."""
    lines += ["The pivot saves its English string. Step 1 is source → English, step 2 is English → target.", "",
              "| System | Direction | English (step 1) chrF++ vs NTREX English | Pivot − direct chrF++, by quality of the English |",
              "|---|---|---|---|"]
    for s, by_ts in ordered(cfg, metrics):
        for dkey, e in by_ts.get("ntrex", {}).items():
            r = e["routes"]
            if "pivot_en" not in r:
                continue
            b = analysis.get(s, {}).get("ntrex", {}).get(dkey, {}).get("leg1_buckets", [])
            buckets = "; ".join(f"English {x['leg1_chrf']}: {x['pivot_minus_direct']:+.1f} (n={x['n']})" for x in b)
            lines.append(f"| {sys_label(cfg, s)} | {arrow(cfg, dkey)} | {fmt_ci(r['pivot_en']['chrf'])} | {buckets or '–'} |")
    lines += ["", "Challenge items the pivot fails, by the step that made the error:", "",
              "| System | Direction | Pivot failures | Step 1 (already wrong in English) | Step 2 | Examples (step 1) |",
              "|---|---|---|---|---|---|"]
    for s, by_ts in ordered(cfg, analysis):
        for dkey, e in by_ts.get("challenge", {}).items():
            st = e.get("pivot_error_step")
            if not st:
                continue
            ex = "; ".join([f"{x['id']}: “{x['english']}” ({x['why']})" for x in st["items"] if x["step"] == 1][:3])
            lines.append(f"| {sys_label(cfg, s)} | {arrow(cfg, dkey)} | {st['failed']} | {st['step1']} | {st['step2']} | {ex or '–'} |")
    lines.append("")


def section_errors(cfg, analysis, lines):
    lines += ["| System | Direction | Route | Loops | Wrong language | Copied source | Too short | Too long | Numbers kept |",
              "|---|---|---|---|---|---|---|---|---|"]
    for s, by_ts in ordered(cfg, analysis):
        for dkey, e in by_ts.get("ntrex", {}).items():
            for route, v in e["routes"].items():
                lines.append(f"| {sys_label(cfg, s)} | {arrow(cfg, dkey)} | {ROUTE_LABEL[route]} | {pct(v['loop_rate'])} | "
                             f"{pct(v['wrong_language_rate'])} | {pct(v['copied_source_rate'])} | {pct(v['too_short_rate'])} | "
                             f"{pct(v['too_long_rate'])} | {pct(v['number_preservation'])} |")
    lines.append("")


def section_challenge(cfg, analysis, lines):
    for s, by_ts in ordered(cfg, analysis):
        for dkey, e in by_ts.get("challenge", {}).items():
            ch = e.get("challenge", {})
            if not ch:
                continue
            lines += [f"**{sys_label(cfg, s)}, {arrow(cfg, dkey)}**: " + ", ".join(
                f"{ROUTE_LABEL[r]} {v['passed']}/{v['checked']}" for r, v in ch.items()), ""]
            diff = e.get("challenge_diff", [])
            if diff:
                lines += ["| Item | Category | Direct | Pivot | What failed |", "|---|---|---|---|---|"]
                for d in diff:
                    why = "; ".join(d["direct_failures"] if not d["direct_passed"] else d["pivot_failures"])
                    mark = lambda ok: "✓" if ok else "✗"  # noqa: E731
                    lines.append(f"| {d['id']} | {d['category'].replace('_', ' ')} | {mark(d['direct_passed'])} "
                                 f"{d['direct']} | {mark(d['pivot_passed'])} {d['pivot']} | {why} |")
                lines.append("")


def section_judge(cfg, lines):
    summary = load("judge/summary.json")
    if not summary:
        lines += ["The judge has not run yet. Add the `ANTHROPIC_API_KEY` repository secret and run the "
                  "**judge** workflow, or run `python scripts/judge.py` locally.", ""]
        return None
    figure = None
    main_judge = cfg["judge"]["model"]
    runs = {p.stem: read_json(p) for p in sorted((R / "judge" / "runs").glob("*.json"))} if (R / "judge" / "runs").exists() else {}
    for judge, by_comp in summary.items():
        if judge.startswith("mock") or judge.startswith("council-"):
            continue
        if judge == main_judge:
            figure = fig_judge(cfg, by_comp, judge) or figure
        run = runs.get(judge, {})
        lines += [f"Judge: `{judge}`. Round 1: system names hidden, source shown, answer A, B, tie or review. "
                  "Round 2: a fresh request with A and B swapped. Round 3: the reference is shown. Final = round-1 "
                  "choice when round 2 keeps it, else review. The A/B mapping was written down and sealed "
                  f"(SHA-256 `{(run.get('mapping_sha256') or '')[:16]}…`) before the first judgment and unblinded only "
                  f"after all were recorded ({run.get('unblinded_utc', '–')}).", ""]
        comp_cfg = {c["name"]: c for c in cfg["judge"]["comparisons"]}
        order = [c for c in comp_cfg if c in by_comp] + [c for c in by_comp if c not in comp_cfg]
        for comp in order:
            by_ts = by_comp[comp]
            cc = comp_cfg.get(comp)
            what = ""
            if cc:
                (sa, ra), (sb, rb) = cc["a"], cc["b"]
                rname = {"direct": "direct route", "pivot": "English pivot"}
                what = (f" {cc['labels'][0]} = {sys_label(cfg, sa)}, {rname.get(ra, ra)}; "
                        f"{cc['labels'][1]} = {sys_label(cfg, sb)}, {rname.get(rb, rb)}.")
            crun = runs.get(judge if comp == "routes" else f"{judge}-{comp}", {})
            sealed = (f" Mapping for this comparison sealed (SHA-256 `{(crun.get('mapping_sha256') or '')[:16]}…`) at "
                      f"{crun.get('sealed_utc', '–')}, unblinded at {crun.get('unblinded_utc', '–')}; {crun.get('calls', '–')} "
                      "calls (identical outputs count as ties without a call).") if crun else ""
            lines += [f"**Comparison `{comp}`**.{what}{sealed}", "",
                      "| Test set | Direction | n | A wins | B wins | Tie | Review | Sign test p | Same choice after swap | "
                      "κ round 1 vs 2 | κ final vs round 3 | Flagged for bilingual review |",
                      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for testset, by_d in by_ts.items():
                for dkey, v in by_d.items():
                    if not v.get("n"):
                        continue
                    la, lb = v["labels"]
                    lines.append(
                        f"| {testset} | {arrow(cfg, dkey)} | {v['n']} | {la}: {fmt_ci(v[f'{la}_win_rate'], 2)} | "
                        f"{lb}: {fmt_ci(v[f'{lb}_win_rate'], 2)} | {v['ties']} | {v['review']} | {v['sign_test_p']:.3g} | "
                        f"{v['position_consistency']:.0%} | {v['kappa_round1_vs_round2']:.2f} | {v['kappa_final_vs_round3']:.2f} | "
                        f"{v['bilingual_review_queue']} |")
            lines.append("")
            amb = [(t, d, v) for t, bd in by_ts.items() for d, v in bd.items()
                   if v.get("review_recall_on_ambiguous") is not None and comp == "routes"]
            if amb:
                lines += ["On challenge items that cannot be decided without context, a good judge answers \"review\" "
                          "(lecture: the seal / mühür / fok example):", "",
                          "| Direction | Ambiguous items flagged | Clear items flagged |", "|---|---|---|"]
                for t, d, v in amb:
                    lines.append(f"| {arrow(cfg, d)} | {pct(v['review_recall_on_ambiguous'])} | {pct(v['review_rate_on_clear'])} |")
                lines.append("")
    agreement = load("judge/metric_agreement.json")
    if agreement:
        def share(c):
            a = c.get("agreement")
            return f"{a['value']:.0%} [{a['lo']:.0%}, {a['hi']:.0%}] of {c['both_decisive']}" if a else "n/a"
        lines += ["**Judge versus the reference metrics** on the same items: how often the judge picks the route "
                  "that sentence-level chrF++ or BLEU prefers, when both pick one. The sharpest disagreements are "
                  "in [JUDGE_VS_METRIC.md](JUDGE_VS_METRIC.md).", "",
                  "| Judge | System | Direction | Agrees with chrF++ | Agrees with BLEU |", "|---|---|---|---|---|"]
        for tag, by_sys in agreement.items():
            for s, by_d in by_sys.items():
                for dkey, v in by_d.items():
                    lines.append(f"| {tag} | {sys_label(cfg, s)} | {arrow(cfg, dkey)} | {share(v['chrf'])} | "
                                 f"{share(v['bleu'])} |")
        lines.append("")
    cal = load("judge/calibration.json")
    if cal and cal.get("directions"):
        lines += ["**Calibration against a human reviewer** (held-out items, blind labels; details and every "
                  "disagreement in `results/CALIBRATION.md`):", "",
                  "| Direction | n | Agreement | Cohen's κ [95% CI] | Median seconds per item |", "|---|---|---|---|---|"]
        for dkey, v in cal["directions"].items():
            k = v["kappa"]
            sec = (v.get("seconds") or {}).get("median")
            lines.append(f"| {arrow(cfg, dkey)} | {v['n']} | {v['percent_agreement']:.0%} | {k['value']:.2f} "
                         f"[{k['lo']:.2f}, {k['hi']:.2f}] | {f'{sec:.1f}' if sec is not None else '—'} |")
        lines.append("")
        chk = cal.get("label_check") or {}
        if chk.get("reading"):
            t = chk["reading"]
            lines += [f"Read before trusting it. The same reviewer's {len(cal.get('rounds') or [])} rounds on the same "
                      f"items agree with each other only at chance level (κ between rounds at most "
                      f"{chk['round_to_round_max_kappa']:.2f}). In the {t['read']} disagreements where both sides picked a "
                      f"translation, the judge's pick is the better one in {t['judge']}, the two are close in {t['close']} "
                      f"and the reviewer's pick holds up in {t['reviewer']}; in {t['clear_errors_in_reviewer_pick']} the "
                      "reviewer's pick has an obvious meaning error (such as 'home team' rendered as 'the domestic "
                      "employee'). "
                      + ("So this κ measures the labels, not the judge, and calibration against a reviewer who reads "
                         "both languages well is still open." if chk.get("labels_unreliable") else ""), ""]
    else:
        lines += ["**Calibration against the bilingual reviewer: pending.** There are no usable labels from a "
                  "reviewer who reads both languages yet. The 50 frozen calibration items per direction are on the "
                  "blind review desk (or `review/calibration_*.csv`); `python scripts/review_agreement.py` then "
                  "reports Cohen's κ against the judge and lists every disagreement in `results/CALIBRATION.md`.", ""]
    chk = load("judge/judge_vs_checks.json")
    if chk and chk.get("total", {}).get("items"):
        t = chk["total"]
        lines += [f"**Judge against rule-based fact checks** (needs no person): on the {t['items']} challenge probes "
                  f"where exactly one of the two judged translations keeps the checked fact, the judge picks it "
                  f"{t['agrees']} times, sends {t['review']} to review and disagrees {t['disagrees']} time(s). We read every "
                  "item where they differ; our notes are in `results/CALIBRATION.md`.", ""]
    council = load("judge/council.json")
    if council and council.get("directions"):
        lines += ["**Council of judges from different vendors** (bonus): " + ", ".join(
                  f"{m['spec']} ({m['vendor']})" for m in council["members"]) + ". Most common final choice wins; "
                  "ties between choices go to review.", "",
                  "| Direction | n | Fleiss' κ | Unanimous | Council majority | Redundant pairs (κ ≥ "
                  f"{council.get('redundant_kappa', 0.8):.2f}) |", "|---|---|---|---|---|---|"]
        order = ("direct", "pivot", "tie", "review")
        for dkey, v in council["directions"].items():
            maj = ", ".join(f"{k} {v['majority'][k]}" for k in order if v["majority"].get(k))
            lines.append(f"| {arrow(cfg, dkey)} | {v['n']} | {v['fleiss_kappa']:.2f} | {v['unanimous_share']:.0%} | "
                         f"{maj} | {', '.join(v.get('redundant', [])) or 'none'} |")
        if any(v.get("swap_test") for v in council["directions"].values()):
            lines += ["", "The swap test for each member: how often it keeps its choice when A and B are swapped, and how "
                      "often it simply picks the translation shown first when it picks one (50% = no position bias). A "
                      "member that always picks the first one fails round 2 on every item, so its verdicts go to review.", "",
                      "| Judge | Direction | Same choice after swap | Picks the first-shown translation | Decided (of n) | "
                      "Unusable replies | κ with the main judge |", "|---|---|---|---|---|---|---|"]
            for dkey, v in council["directions"].items():
                for m, x in v.get("swap_test", {}).items():
                    kk = v.get("kappa_vs_main_judge", {}).get(m)
                    lines.append(f"| {m} | {arrow(cfg, dkey)} | {pct(x['same_choice_after_swap'])} | "
                                 f"{pct(x['picks_first_shown'])} of {x['ab_answers']} | {x['decided']} of {v['n']} | "
                                 f"{x['unusable_replies']} | {'–' if kk is None else f'{kk:.2f}'} |")
        lines += ["", "Pairwise Cohen's κ between the judges:", ""]
        for dkey, v in council["directions"].items():
            lines += [f"*{arrow(cfg, dkey)}*", "", "| Pair | κ |", "|---|---|"]
            for pair, k in v["pairwise_cohen"].items():
                lines.append(f"| {pair} | {k:.2f} |")
            lines.append("")
    jev = load("judge/jev.json")
    if jev and jev.get("directions"):
        lines += ["**Jev (TypeSafe AI) next to the LLM judge** (bonus): same items and rounds; below the confidence "
                  f"threshold ({jev.get('threshold')}) Jev's answer counts as review.", "",
                  "| Direction | n | Jev final: direct / pivot / tie / review | κ Jev vs LLM judge | Mean confidence | Model |",
                  "|---|---|---|---|---|---|"]
        for dkey, v in jev["directions"].items():
            c = v["final_counts"]
            f2 = lambda x: "–" if x is None else f"{x:.2f}"  # noqa: E731
            lines.append(f"| {arrow(cfg, dkey)} | {v['n']} | {c.get('direct', 0)} / {c.get('pivot', 0)} / {c.get('tie', 0)} / "
                         f"{c.get('review', 0)} | {f2(v['kappa_vs_llm'])} | {f2(v['mean_confidence'])} | {v.get('model')} |")
        lines.append("")
    return figure


def truncation_line():
    """Token caps (lecture: "the token cap is a design choice; inspect truncation on long examples")."""
    path = results_dir() / "lengths.json"
    if not path.exists():
        return []
    d = read_json(path)
    src_max = max(e["source"]["max"] for e in d["sets"].values())
    at_cap = {k.split(":")[1]: [x for kk, v in e.items() if kk != "source" for x in v.get("at_cap", [])]
              for k, e in d["sets"].items() if k.startswith("ntrex:")}
    n = sum(len(v) for v in at_cap.values())
    loops = sum(x["repetition_loop"] for v in at_cap.values() for x in v)
    cfg = load_config()
    per = ", ".join(f"{len(v)} {arrow(cfg, k)}" for k, v in at_cap.items())
    return [f"**Truncation check** (`scripts/inspect_lengths.py`, `results/lengths.json`): no source was cut (the longest "
            f"has {src_max} tokens; the cap is {d['max_input_tokens']}). {n} outputs reached the {d['max_new_tokens']}-token "
            f"output cap ({per}), and " + (f"all {n} are" if loops == n else f"{loops} of them are")
            + " repetition loops, already counted under Loops below: a higher cap would only make a loop longer.", ""]


def main():
    cfg = load_config()
    metrics, analysis = load("metrics.json") or {}, load("analysis.json") or {}
    lines = [f"# Results: {cfg['project']['title']}", "",
             "Generated by `scripts/make_report.py` from `results/metrics.json`, `results/analysis.json` and "
             "`results/judge/`. Every interval is a 95% confidence interval.", "",
             "**Baseline method (as announced):** `facebook/nllb-200-distilled-600M` from Hugging Face; source "
             "code set on the tokenizer, target code forced as the first token (`forced_bos_token_id`); direct = one "
             "call, pivot = two calls through `eng_Latn` with the same checkpoint (English saved); beam search with "
             "4 beams on both routes; held-out items frozen first ([`data/frozen/MANIFEST.json`](../data/frozen/MANIFEST.json)); "
             "corpus BLEU as the floor. Every run's settings, seed and date: [RUN_RECORDS.md](RUN_RECORDS.md).", ""]
    figs = [fig_scores(cfg, metrics, "chrf", "chrF++"), fig_scores(cfg, metrics, "bleu", "BLEU")]
    lines += ["## 1. Reference-based scores", ""]
    for f in figs:
        if f:
            lines += [f"![{f.stem}](figures/{f.name})", ""]
    section_scores(cfg, metrics, lines)
    comet = load("comet/summary.json")
    if comet:
        lines += ["### COMET (wmt22-comet-da, a learned metric trained on human judgments)", "",
                  "Mean segment score with 95% bootstrap CI; Δ is the paired mean difference direct − pivot.", "",
                  "| System | Test set | Direction | Direct | Pivot | Δ direct − pivot | p | Direct better on |",
                  "|---|---|---|---|---|---|---|---|"]
        for s, by_ts in ordered(cfg, comet):
            for testset, by_d in by_ts.items():
                for dkey, e in by_d.items():
                    cell = lambda r: fmt_ci(e[r], 3) if r in e else "–"  # noqa: E731
                    c = e.get("direct-pivot")
                    delta = f"{c['delta']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}]" if c else "–"
                    lines.append(f"| {sys_label(cfg, s)} | {testset} | {arrow(cfg, dkey)} | {cell('direct')} | "
                                 f"{cell('pivot')} | {delta} | {pval(c['p_value']) if c else '–'} | "
                                 f"{pct(c['direct_better_share']) if c else '–'} of segments |")
        lines.append("")
        vsb = comet.get("_vs_baseline", {})
        if vsb:
            lines += ["Bonus model against the baseline (COMET, paired on the same segments):", "",
                      "| Model | Test set | Direction | Compared with | Δ COMET [95% CI] | p | Model better on |",
                      "|---|---|---|---|---|---|---|"]
            for s, by_ts in vsb.items():
                for testset, by_d in by_ts.items():
                    for dkey, comps in by_d.items():
                        for name, c in comps.items():
                            other = "baseline " + ROUTE_LABEL.get(name.split("_", 1)[-1], name).lower()
                            lines.append(f"| {sys_label(cfg, s)} | {testset} | {arrow(cfg, dkey)} | {other} | "
                                         f"{c['delta']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}] | {pval(c['p_value'])} | "
                                         f"{pct(c['better_share'])} of segments |")
            lines.append("")
    lines += ["### Which pivot step made the error", ""]
    section_steps(cfg, metrics, analysis, lines)
    lines += ["## 2. Automatic error analysis (NTREX)", ""]
    lines += truncation_line()
    section_errors(cfg, analysis, lines)
    lines += ["## 3. Challenge set: one fact to preserve per item", "",
              "Items where the direct and pivot outputs differ on the fact checks:", ""]
    for s in analysis:
        if not s.startswith("_"):
            f = fig_challenge(cfg, analysis, s)
            if f:
                lines += [f"![{f.stem}](figures/{f.name})", ""]
    section_challenge(cfg, analysis, lines)
    lines += ["## 4. LLM-as-judge", ""]
    jf = section_judge(cfg, lines)
    if jf:
        lines.insert(lines.index("## 4. LLM-as-judge") + 2, f"![judge outcomes](figures/{jf.name})\n")
    (R / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote results/REPORT.md")


if __name__ == "__main__":
    main()
