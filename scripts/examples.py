"""Error-analysis tables of concrete examples (the professor: "you need to have tables like this, at
least in your repo"): NTREX items where the direct and pivot outputs differ most by sentence chrF++,
with the pivot's English intermediate, which shows where information was lost.

    python scripts/examples.py      # writes results/EXAMPLES.md
"""
import _bootstrap  # noqa: F401

from mt4.config import Direction, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_lines
from mt4.metrics import sentence_chrf

K = 6


def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def main():
    cfg = load_config()
    lines = ["# Examples: where the routes disagree most", "",
             "Sentence-level chrF++ against the NTREX reference. *English* is the pivot's machine-translated "
             "intermediate; when it is wrong or vague, the pivot cannot recover. Sentence scores are noisy: "
             "read these as illustrations, the corpus scores and the judge carry the conclusions.", ""]
    for system in cfg["systems"]:
        for d in cfg["directions"]:
            direction = Direction(d["src"], d["tgt"])
            folder = results_dir() / "translations" / system / "ntrex" / direction.key
            if not (folder / "pivot.txt").exists():
                continue
            ts = load_testset(cfg, "ntrex", direction)
            direct, pivot, eng = (read_lines(folder / f"{r}.txt") for r in ("direct", "pivot", "pivot_en"))
            n = min(len(direct), len(pivot), len(ts))
            cd, cp = sentence_chrf(direct[:n], ts.ref[:n]), sentence_chrf(pivot[:n], ts.ref[:n])
            gap = sorted(range(n), key=lambda i: cd[i] - cp[i])
            label = cfg["systems"][system]["label"]
            arrow = f"{cfg['languages'][direction.src]['name']} → {cfg['languages'][direction.tgt]['name']}"
            for title, idx in [("pivot better", gap[:K]), ("direct better", gap[::-1][:K])]:
                lines += [f"## {label}, {arrow}: {title}", "",
                          "| Item | Source | Reference | Direct (chrF++) | English intermediate | Pivot (chrF++) |",
                          "|---|---|---|---|---|---|"]
                for i in idx:
                    lines.append(f"| {ts.ids[i]} | {esc(ts.src[i])} | {esc(ts.ref[i])} | {esc(direct[i])} ({cd[i]:.0f}) | "
                                 f"{esc(eng[i])} | {esc(pivot[i])} ({cp[i]:.0f}) |")
                lines.append("")
    (results_dir() / "EXAMPLES.md").write_text("\n".join(lines), encoding="utf-8")
    print("wrote results/EXAMPLES.md")


if __name__ == "__main__":
    main()
