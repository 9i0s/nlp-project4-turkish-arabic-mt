import json
from pathlib import Path

import numpy as np
import pytest
from sacrebleu.metrics import BLEU, CHRF

from mt4 import metrics
from mt4.analysis import check_item, contains, extract_numbers, has_loop, numbers_preserved
from mt4.config import Direction, load_config
from mt4.data import load_challenge_items
from mt4.judge import protocol
from mt4.judge.agreement import cohen_kappa, fleiss_kappa
from mt4.judge.backends import JudgeBackend, MockJudge
from mt4.stats import wilson

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT / "config.yaml")

HYPS = ["the cat sat on the mat", "a dog barked loudly", "it rains heavily today", "the museum lent a painting"]
REFS = ["the cat sat on a mat", "the dog barked loudly", "it is pouring today", "the museum lent the painting"]


# --------------------------------------------------------------------------- metrics and statistics

def test_corpus_scores_from_sufficient_stats_match_sacrebleu():
    assert metrics.corpus_score("bleu", HYPS, REFS) == pytest.approx(BLEU().corpus_score(HYPS, [REFS]).score)
    assert metrics.corpus_score("chrf", HYPS, REFS) == pytest.approx(CHRF(word_order=2).corpus_score(HYPS, [REFS]).score)


def test_bootstrap_ci_brackets_point_estimate():
    ci = metrics.score_with_ci("chrf", HYPS * 10, REFS * 10, n_samples=200)
    assert ci.lo <= ci.value <= ci.hi


def test_paired_bootstrap_identical_systems():
    res = metrics.compare("bleu", HYPS * 5, HYPS * 5, REFS * 5, n_samples=100)
    assert res["delta"] == 0 and res["p_value"] == 1.0


def test_document_level_bootstrap_runs():
    groups = ["d1", "d1", "d2", "d2"] * 5
    ci = metrics.score_with_ci("bleu", HYPS * 5, REFS * 5, n_samples=100, groups=groups)
    assert ci.lo <= ci.value <= ci.hi


def test_multi_reference_streams():
    refs = [[r, r.upper()] for r in REFS]
    assert metrics.corpus_score("chrf", HYPS, refs) >= metrics.corpus_score("chrf", HYPS, REFS) - 1e-9


def test_wilson_interval():
    iv = wilson(30, 100)
    assert iv.lo < 0.3 < iv.hi and iv.lo == pytest.approx(0.219, abs=0.002)


# --------------------------------------------------------------------------- agreement

def test_cohen_kappa_textbook():
    a = ["yes"] * 20 + ["no"] * 15 + ["yes"] * 5 + ["no"] * 10
    b = ["yes"] * 20 + ["no"] * 15 + ["no"] * 5 + ["yes"] * 10
    assert cohen_kappa(a, b) == pytest.approx(0.4, abs=1e-9)


def test_fleiss_kappa_wikipedia_example():
    table = [[0, 0, 0, 0, 14], [0, 2, 6, 4, 2], [0, 0, 3, 5, 6], [0, 3, 9, 2, 0], [2, 2, 8, 1, 1],
             [7, 7, 0, 0, 0], [3, 2, 6, 3, 0], [2, 5, 3, 2, 2], [6, 5, 2, 1, 0], [0, 2, 2, 3, 7]]
    ratings = [[c for c, k in enumerate(row) for _ in range(k)] for row in table]
    assert fleiss_kappa(ratings) == pytest.approx(0.210, abs=0.001)


# --------------------------------------------------------------------------- analysis

@pytest.mark.parametrize("src,hyp,found,expected", [
    ("Su faturası 1.250,50 TL olarak hesaplandı.", "حسبت فاتورة المياه بمبلغ 1250.50 ليرة.", 1, 1),
    ("Deprem saat 04.17'de oldu, büyüklüğü 7,8.", "وقع الزلزال الساعة 4:17 بقوة 7.8.", 2, 2),
    ("بلغت قيمة الفاتورة ١٬٢٥٠٫٥٠ ليرة.", "Faturanın tutarı 1.250,50 lira oldu.", 1, 1),
    ("3 saat sürecek ve 12 mahalleyi etkileyecek.", "سيستمر ثلاث ساعات ويشمل 12 حيا.", 2, 2),
    ("3 saat sürecek ve 12 mahalleyi etkileyecek.", "سيستمر ساعات ويشمل حيا.", 0, 2),
])
def test_numbers_preserved(src, hyp, found, expected):
    assert numbers_preserved(src, hyp) == (found, expected)


def test_extract_numbers_turkish_formats():
    assert 1250.5 in extract_numbers("1.250,50 TL") and 7.8 in extract_numbers("7,8") and 20 in extract_numbers("%20")


def test_arabic_clitic_aware_matching():
    assert contains("وتفقدت الفرق الجدول", "جدول", "arb_Arab")
    assert contains("وبالمدرسة", "مدرس", "arb_Arab")
    assert not contains("قدم الشاي", "قد", "arb_Arab")          # short words need an exact token
    assert contains("İki öğrenci geldi", "iki öğrenci", "tur_Latn")


def test_loop_detection():
    assert has_loop("Sus! Sus! Sus! Sus!") and has_loop("the water the water the water boils")
    assert not has_loop("Bu çok güzel bir gün.")


# --------------------------------------------------------------------------- challenge sets

@pytest.mark.parametrize("direction", [Direction(d["src"], d["tgt"]) for d in CFG["directions"]])
def test_challenge_sets_are_well_formed_and_references_pass_their_own_checks(direction):
    items = load_challenge_items(CFG, direction)
    assert len(items) >= 20
    assert len({it["id"] for it in items}) == len(items)
    for it in items:
        for key in ("id", "category", "src", "ref", "en", "fact", "context_needed"):
            assert key in it, (it["id"], key)
        if it["context_needed"]:
            assert len(it["ref"]) >= 2, f"{it['id']}: an ambiguous item lists every acceptable reading"
        for ref in it["ref"]:
            res = check_item(it, ref, direction.tgt)
            # an ambiguous item's alternative readings can legitimately miss each other's words
            if not it["context_needed"]:
                assert res["passed"], (it["id"], ref, res["failures"])


# --------------------------------------------------------------------------- judge protocol

def _pairs(n=6):
    ids = [f"x{i}" for i in range(n)]
    return protocol.make_pairs(ids, ["kaynak cümle"] * n, ["المرجع الصحيح"] * n, ["المرجع الصحيح"] * n,
                               ["شيء آخر تماما"] * n, "direct", "pivot", "ntrex", "tur_Latn-arb_Arab", "routes")


def _judge(pairs, backend, tmp_path, compact=False):
    sha = protocol.seal_mapping(pairs, tmp_path / "mapping.jsonl")
    recs = protocol.run(pairs, backend, "Turkish", "Arabic", tmp_path / "c.jsonl", workers=2, compact=compact)
    # judgment records carry no route names: the mapping stays sealed until unblinding
    assert not any(v in ("direct", "pivot") for r in recs.values() for v in r.values() if isinstance(v, str))
    return protocol.unblind(pairs, recs, protocol.read_mapping(tmp_path / "mapping.jsonl", sha), backend.name)


def test_protocol_with_mock_judge(tmp_path):
    pairs = _pairs()
    rows = _judge(pairs, MockJudge(), tmp_path)
    assert len(rows) == len(pairs)
    assert all(r["round3"] == "direct" for r in rows)            # round 3 sees the reference
    s = protocol.summarise(rows, "direct", "pivot")
    assert s["n"] == len(pairs) and 0 <= s["position_consistency"] <= 1


def test_compact_mode_for_local_judges(tmp_path):
    rows = _judge(_pairs(4), MockJudge(), tmp_path, compact=True)
    assert all(r["round3"] == "direct" for r in rows)


class AlwaysA(JudgeBackend):
    name = "always-a"

    def judge(self, system, user, with_reference, compact=False):
        return {"verdict": "A", "needs_more_context": False, "rationale": "", "_usage": {}}


def test_position_bias_is_caught_by_the_swap_round(tmp_path):
    rows = _judge(_pairs(), AlwaysA(), tmp_path)
    assert all(not r["consistent"] and r["final"] == "review" and r["bilingual_review"] for r in rows)
    assert protocol.summarise(rows, "direct", "pivot")["position_consistency"] == 0


def test_sealed_mapping_detects_tampering(tmp_path):
    pairs = _pairs(3)
    sha = protocol.seal_mapping(pairs, tmp_path / "mapping.jsonl")
    (tmp_path / "mapping.jsonl").write_text((tmp_path / "mapping.jsonl").read_text().replace('"A": "direct"', '"A": "pivot"'))
    with pytest.raises(SystemExit):
        protocol.read_mapping(tmp_path / "mapping.jsonl", sha)


def test_unusable_replies_become_review_not_crashes():
    from mt4.judge.backends import _failed
    out = _failed("reply cut at 1200 tokens", {"input_tokens": 1, "output_tokens": 2})
    assert out["verdict"] == "review" and out["_error"]


def test_cache_resumes_without_new_calls(tmp_path):
    pairs = _pairs(3)
    cache = tmp_path / "c.jsonl"
    protocol.run(pairs, MockJudge(), "Turkish", "Arabic", cache, workers=1)
    lines = cache.read_text().count("\n")
    protocol.run(pairs, MockJudge(), "Turkish", "Arabic", cache, workers=1)
    assert cache.read_text().count("\n") == lines


def test_prompt_schema_is_strict():
    from mt4.judge import prompts
    for with_ref in (False, True):
        sch = prompts.schema(with_ref)
        assert sch["additionalProperties"] is False and set(sch["required"]) == set(sch["properties"])
    system, user = prompts.build("Turkish", "Arabic", "src", "a", "b", reference="ref")
    assert "<reference>" in user and "participants" in user
    json.dumps(prompts.schema(True))


# --------------------------------------------------------------------------- API request shapes

def test_anthropic_requests_match_installed_sdk_signature(monkeypatch):
    """Every keyword we send must exist on the installed SDK's messages.create (SDK 2.x dropped
    sampling parameters such as temperature)."""
    import inspect

    anthropic = pytest.importorskip("anthropic")
    from mt4.judge import prompts
    from mt4.judge.backends import AnthropicJudge
    from mt4.translate import ClaudeTranslator

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    allowed = set(inspect.signature(anthropic.resources.messages.Messages.create).parameters)
    judge_kwargs = AnthropicJudge("claude-haiku-5-5").request("sys", "user", True)
    assert set(AnthropicJudge("claude-haiku-5-5").request("sys", "user", False, compact=True)) <= allowed
    assert set(judge_kwargs) <= allowed, set(judge_kwargs) - allowed
    tr_kwargs = ClaudeTranslator("claude-haiku-5-5").request("prompt", {"type": "object"})
    assert set(tr_kwargs) <= allowed, set(tr_kwargs) - allowed
    assert judge_kwargs["output_config"]["format"]["schema"] == prompts.schema(True)


def test_judge_vs_metric_compare():
    import importlib.util
    spec = importlib.util.spec_from_file_location("jvm", Path(__file__).resolve().parents[1] / "scripts" / "judge_vs_metric.py")
    jvm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jvm)
    assert jvm.preference(2.0, 1.0) == "direct" and jvm.preference(-2.0, 1.0) == "pivot" and jvm.preference(0.5, 1.0) == "tie"
    rows = [{"item_id": "a", "final": "direct"}, {"item_id": "b", "final": "pivot"},
            {"item_id": "c", "final": "pivot"}, {"item_id": "d", "final": "review"}]
    scores = {"a": (50.0, 40.0), "b": (40.0, 50.0), "c": (55.0, 45.0), "d": (40.0, 41.0)}
    out = jvm.compare(rows, scores, 1.0)
    assert out["both_decisive"] == 3 and out["agree"] == 2
    assert out["judge_says"] == {"direct": 1, "pivot": 2, "tie": 0, "review": 1}
    assert jvm.cell("a|b\nc") == "a\\|b c"
