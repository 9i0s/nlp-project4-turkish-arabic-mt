---
base_model: facebook/nllb-200-distilled-600M
library_name: peft
tags:
- lora
- translation
- nllb
language:
- tr
- ar
---

# nllb600m-tr-ar-lora

A LoRA adapter for Turkish ↔ Modern Standard Arabic on a frozen `facebook/nllb-200-distilled-600M`
(revision `f8d333a098d19b4fd9a8b18f94170487ad3f821d`). It is the bonus "train your own tagged model, or a small
adapter on a frozen model (FARABI-style)" of NLP (COE025) Project 4, and is compared with the announced NLLB
baseline on the same frozen held-out items in [`results/REPORT.md`](../../results/REPORT.md).

| | |
|---|---|
| Base model | `facebook/nllb-200-distilled-600M`, frozen (615.1 M parameters) |
| Adapter | LoRA r = 16, alpha = 32, dropout 0.05 on `q_proj`, `k_proj`, `v_proj`, `out_proj`, `fc1`, `fc2` (8.65 M trainable parameters, 1.4% of 623.7 M in total) |
| Language tags | NLLB codes as in the baseline: `tokenizer.src_lang` = `tur_Latn` / `arb_Arab`, target code as the first label token; both directions in alternating batches |
| Data | TED2020 v1 Arabic–Turkish from OPUS: 370,936 pairs, 335,578 after filters (3–45 words per side, length ratio, script checks, deduplicated, no overlap with the frozen test items); 60,000 sampled |
| Training | AdamW, lr 2e-4, 50 warm-up steps, linear decay over 870 steps with a floor at 10% (reached at step 783), batch 16 pairs, gradient clipping 1.0, seed 13; 2,005 steps (32,080 pairs, about half of the sample) in 290 minutes on 4 CPU cores, float32 |
| Selection | best total chrF++ on 40 NTREX dev lines per direction (4 beams), which are not part of the frozen test set: step 1,950 |
| Dev chrF++ (40 lines) | Turkish → Arabic 33.5 → 34.5; Arabic → Turkish 38.9 → 40.6 (baseline → adapter) |

Full record: [`training_record.json`](training_record.json), [`training_log.jsonl`](training_log.jsonl) and
[`results/RUN_RECORDS.md`](../../results/RUN_RECORDS.md).

## Use

```python
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

base = "facebook/nllb-200-distilled-600M"
tok = AutoTokenizer.from_pretrained(base, src_lang="tur_Latn")
model = PeftModel.from_pretrained(AutoModelForSeq2SeqLM.from_pretrained(base), "adapters/nllb600m-tr-ar-lora")
model = model.merge_and_unload().eval()
enc = tok(["Müze, tabloyu belediyeye iki yıllığına ödünç verdi."], return_tensors="pt")
out = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids("arb_Arab"), num_beams=4, max_new_tokens=256)
print(tok.batch_decode(out, skip_special_tokens=True))
```

In this repository: `python scripts/translate.py --system nllb600m_adapter` (config `systems.nllb600m_adapter`).

## Licences and limits

The base model is CC BY-NC 4.0 and TED2020 is CC BY-NC-ND 4.0, so the adapter is for non-commercial research and
teaching only. It was trained briefly on talk transcripts, not news or public notices, so gains on other domains
are not guaranteed; see the report for the comparison on the frozen test sets.
