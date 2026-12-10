# Challenge sets

Source-original sentences written for this project (`tr-ar.jsonl`: 44 Turkish-original items,
`ar-tr.jsonl`: 24 Arabic-original items). Each item has acceptable references (`ref`, several when the
source is ambiguous), an English gloss (`en`), the **one fact to preserve** (`fact`), whether the item
cannot be decided without more context (`context_needed`), and automatic `checks`:

* `must_contain_any`: every group must be matched by one of its phrases (Arabic matching strips
  clitics such as و/ب/ال; a phrase starting with `-` matches inside a word, e.g. Turkish `-ebilir`);
* `must_not_contain`: literal or wrong renderings (a name translated as a word, an idiom word for word);
* `numbers`: values that must survive (Turkish `1.250,50` = 1250.5; Arabic-Indic digits are normalised).

The references were drafted by Claude and must be checked by the bilingual reviewer.

**Checker revision (v2, after inspecting the first outputs).** Valid renderings that v1 rejected were
added: المدينة for *belediye* (the lecture itself glossed it as "city"), plural طلاب, the
transliteration آيشي, feminine verb forms (لم تستمع), بطاقة شخصية for the ID card, and *yürüyerek* as a
literal rendering of على قدم وساق. Every change accepts a correct variant or rejects a literal one; none
was made to favour a route. `tests/test_core.py` checks that every reference passes its own checks.

## Which pivot step made the error (`step_keys.json`)

Written after the baseline run, as an evaluation aid only (not part of the frozen items): for every
probe, the English stems the pivot's saved English must contain for the fact to survive step 1
(source → English). `scripts/analyze.py` attributes each pivot failure to step 1 when the English
already lost the fact (a name read as a word, "Taliban" for the Arabic dual "two students", "tea" for
the stream), and to step 2 (English → target) otherwise.
