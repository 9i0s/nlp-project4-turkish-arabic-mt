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


def read_first():
    """One success and one failure, with the original text, a short gloss and the error span (lecture,
    Week 12 study slide 43). Outputs are read from the saved challenge-set translations."""
    def out(dkey, item, route):
        ts = load_testset(load_config(), "challenge", Direction(*dkey.split("-")))
        i = ts.ids.index(item)
        path = results_dir() / "translations" / "nllb600m" / "challenge" / dkey / f"{route}.txt"
        return path.read_text(encoding="utf-8").split("\n")[i]
    tr, ar = "tur_Latn-arb_Arab", "arb_Arab-tur_Latn"
    return ["## Read first: one success and one failure, with glosses", "",
            "**Success: `tr-ar-01`, Turkish → Arabic, direct route.** Source: *Müze, tabloyu belediyeye iki yıllığına "
            "ödünç verdi.* (\"The museum lent the painting to the municipality for two years.\") Direct: "
            f"{out(tr, 'tr-ar-01', 'direct')} (\"The museum lent the painting to the municipality for two years.\") "
            "Lender, borrower and term are all kept.", "",
            "**Failure: the same item, pivot route.** The English step is right "
            f"(\"{out(tr, 'tr-ar-01', 'pivot_en')}\"), but step 2 writes {out(tr, 'tr-ar-01', 'pivot')} "
            "Error span: استعير المتحف, a passive (\"the museum was borrowed\") that loses the lender. Every entity "
            "word is present, so BLEU and our word checks pass it; only an event frame (who lent what to whom) "
            "catches it.", "",
            "**Failure on both routes: `ar-tr-03`, Arabic → Turkish.** Source: استعار الطالبان كتابين من المكتبة "
            "(\"The two students borrowed two books from the library.\") Direct and pivot: "
            f"*{out(ar, 'ar-tr-03', 'direct')}* (\"The Taliban borrowed two books from the library.\") Error span: "
            "*Taliban*, the Arabic dual الطالبان (\"the two students\") read as a name. The pivot's English already "
            f"has it (\"{out(ar, 'ar-tr-03', 'pivot_en')}\"), so a reviewer can see that step 1 made the error.", ""]


def main():
    cfg = load_config()
    lines = ["# Examples: where the routes disagree most", "",
             "Sentence-level chrF++ against the NTREX reference. *English* is the pivot's machine-translated "
             "intermediate; when it is wrong or vague, the pivot cannot recover. Sentence scores are noisy: "
             "read these as illustrations, the corpus scores and the judge carry the conclusions.", ""]
    lines += read_first()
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
