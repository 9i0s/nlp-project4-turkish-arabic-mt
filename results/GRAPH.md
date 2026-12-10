# Facts as a graph before translation (bonus)

Before translating, Claude Haiku 5.5 turns each source sentence into a small graph: entities (with a target-script spelling for personal names), relations (who does what to whom) and properties (numbers, dates, negation). The graph then guides two translators: NLLB (names swapped for placeholders, then put back as names) and Claude (told to keep every fact in the graph).

How to read the columns:

* **Challenge checks** and **name probes** are the independent test: each frozen challenge item names the fact to keep, and the check does not use the graph.
* **Graph spelling kept** counts how often the graph's own target-script spelling of a name appears in the output. It favours the graph routes by construction (they are told to use that spelling), so read it as a check that name protection worked, not as a fair comparison.
* **Numbers kept** counts the digit-written numbers of the source that reappear in the output (the same rule as the main analysis).
* chrF++ and BLEU use 60 NTREX sentences with professional references. The challenge-set references were drafted with Claude's help, so reference-based scores on the challenge set (in REPORT.md) favour Claude outputs; we do not use them here.

## Turkish → Arabic

| Route | Challenge checks passed | Name probes passed | Graph spelling kept (challenge) | Graph spelling kept (NTREX 60) | Numbers kept (NTREX 60) | chrF++ (NTREX 60) | BLEU (NTREX 60) |
|---|---|---|---|---|---|---|---|
| NLLB direct (baseline) | 24/43 | 0/6 | 11% | 74% | 100% | 37.1 | 8.5 |
| NLLB pivot (baseline) | 24/43 | 0/6 | 11% | 73% | 100% | 38.3 | 10.3 |
| NLLB direct + graph (names protected) | 27/43 | 4/6 | 89% | 87% | 100% | 36.6 | 8.0 |
| Claude, no graph | 39/43 | 4/6 | 22% | 77% | 100% | 40.4 | 9.6 |
| Claude + graph | 42/43 | 5/6 | 100% | 97% | 100% | 39.6 | 8.7 |

Name protection: 10 names swapped for placeholders, 1 placeholder(s) lost by NLLB on the challenge set.

## Arabic → Turkish

| Route | Challenge checks passed | Name probes passed | Graph spelling kept (challenge) | Graph spelling kept (NTREX 60) | Numbers kept (NTREX 60) | chrF++ (NTREX 60) | BLEU (NTREX 60) |
|---|---|---|---|---|---|---|---|
| NLLB direct (baseline) | 13/23 | 0/2 | 0% | 35% | 94% | 39.3 | 10.0 |
| NLLB pivot (baseline) | 14/23 | 0/2 | 0% | 42% | 100% | 40.7 | 11.0 |
| NLLB direct + graph (names protected) | 16/23 | 2/2 | 100% | 81% | 94% | 39.0 | 9.2 |
| Claude, no graph | 21/23 | 1/2 | 67% | 48% | 100% | 44.8 | 14.8 |
| Claude + graph | 22/23 | 2/2 | 100% | 88% | 100% | 42.5 | 9.8 |

Name protection: 4 names swapped for placeholders, 0 placeholder(s) lost by NLLB on the challenge set.

## Examples

### tr-ar-01 (tur_Latn-arb_Arab)

Source: Müze, tabloyu belediyeye iki yıllığına ödünç verdi.

Graph: `{"entities": [{"id": "e1", "text": "Müze", "type": "organization", "is_personal_name": false, "target_form": "المتحف"}, {"id": "e2", "text": "tablo", "type": "object", "is_personal_name": false, "target_form": "اللوحة"}, {"id": "e3", "text": "belediye", "type": "organization", "is_personal_name": false, "target_form": "البلدية"}, {"id": "e4", "text": "iki yıl", "type": "time", "is_personal_name": false, "target_form": "2 سنة"}], "relations": [{"subject": "e1", "predicate": "lent", "object": "e2"}, {"subject": "e1", "predicate": "lent to", "object": "e3"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | قام المتحف بإعارة اللوحة إلى البلدية لمدة عامين. |
| NLLB pivot (baseline) | استعير المتحف اللوحة إلى البلدية لمدة عامين. |
| NLLB direct + graph (names protected) | قام المتحف بإعارة اللوحة إلى البلدية لمدة عامين. |
| Claude, no graph | أعارت المتحف اللوحة للبلدية لمدة عامين. |
| Claude + graph | أعارت المتحف اللوحة إلى البلدية لمدة سنتين. |

### tr-ar-02 (tur_Latn-arb_Arab)

Source: Belediye, müzeden iki tablo ödünç aldı.

Graph: `{"entities": [{"id": "e1", "text": "Belediye", "type": "organization", "is_personal_name": false, "target_form": "البلدية"}, {"id": "e2", "text": "müze", "type": "place", "is_personal_name": false, "target_form": "المتحف"}, {"id": "e3", "text": "iki", "type": "number", "is_personal_name": false, "target_form": "2"}, {"id": "e4", "text": "tablo", "type": "object", "is_personal_name": false, "target_form": "لوحة"}], "relations": [{"subject": "e1", "predicate": "borrowed", "object": "e4"}, {"subject": "e1", "predicate": "borrowed from", "object": "e2"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | استعرت البلدية لوحين من المتحف |
| NLLB pivot (baseline) | استعرت المدينة رسمتين من المتحف. |
| NLLB direct + graph (names protected) | استعرت البلدية لوحين من المتحف |
| Claude, no graph | استعارت البلدية لوحتين من المتحف. |
| Claude + graph | استعارت البلدية لوحتين من المتحف. |

### tr-ar-03 (tur_Latn-arb_Arab)

Source: Kütüphane, okula elli kitap bağışladı.

Graph: `{"entities": [{"id": "e1", "text": "Kütüphane", "type": "organization", "is_personal_name": false, "target_form": "مكتبة"}, {"id": "e2", "text": "okul", "type": "place", "is_personal_name": false, "target_form": "مدرسة"}, {"id": "e3", "text": "elli", "type": "number", "is_personal_name": false, "target_form": "50"}, {"id": "e4", "text": "kitap", "type": "object", "is_personal_name": false, "target_form": "كتب"}], "relations": [{"subject": "e1", "predicate": "donated", "object": "e4"}, {"subject": "e1", "predicate": "donated_to", "object": "e2"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | المكتبة قدمت 50 كتابًا للمدرسة. |
| NLLB pivot (baseline) | أعطت المكتبة 50 كتاباً للمدرسة. |
| NLLB direct + graph (names protected) | المكتبة قدمت 50 كتابًا للمدرسة. |
| Claude, no graph | تبرعت المكتبة بخمسين كتابًا للمدرسة. |
| Claude + graph | تبرعت المكتبة للمدرسة بخمسين كتابًا. |

### tr-ar-04 (tur_Latn-arb_Arab)

Source: Ev sahibi daireyi bir üniversite öğrencisine kiraya verdi.

Graph: `{"entities": [{"id": "e1", "text": "Ev sahibi", "type": "person", "is_personal_name": false, "target_form": "مالك العقار"}, {"id": "e2", "text": "daire", "type": "object", "is_personal_name": false, "target_form": "شقة"}, {"id": "e3", "text": "üniversite öğrencisi", "type": "person", "is_personal_name": false, "target_form": "طالب جامعي"}], "relations": [{"subject": "e1", "predicate": "rented out", "object": "e2"}, {"subject": "e1", "predicate": "rented out to", "object": "e3"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | لقد استأجر المالك الشقة لطالب جامعي |
| NLLB pivot (baseline) | صاحب المنزل استأجر الشقة لطالب جامعي |
| NLLB direct + graph (names protected) | لقد استأجر المالك الشقة لطالب جامعي |
| Claude, no graph | أجّر المالك الشقة لطالب جامعي. |
| Claude + graph | أجّر مالك العقار الشقة لطالب جامعي. |

### tr-ar-05 (tur_Latn-arb_Arab)

Source: Hastane yeni ambulansları Kızılay'dan satın aldı.

Graph: `{"entities": [{"id": "e1", "text": "Hastane", "type": "organization", "is_personal_name": false, "target_form": "مستشفى"}, {"id": "e2", "text": "ambulans", "type": "object", "is_personal_name": false, "target_form": "سيارات إسعاف"}, {"id": "e3", "text": "Kızılay", "type": "place", "is_personal_name": false, "target_form": "كيزيلاي"}], "relations": [{"subject": "e1", "predicate": "bought", "object": "e2"}, {"subject": "e1", "predicate": "bought from", "object": "e3"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | لقد اشترت المستشفى سيارات الإسعاف الجديدة من (ريدلا). |
| NLLB pivot (baseline) | اشترى المستشفى سيارات الإسعاف الجديدة من (ريد). |
| NLLB direct + graph (names protected) | لقد اشترت المستشفى سيارات الإسعاف الجديدة من (ريدلا). |
| Claude, no graph | اشترى المستشفى سيارات إسعاف جديدة من الهلال الأحمر. |
| Claude + graph | اشترى المستشفى سيارات إسعاف جديدة من كيزيلاي. |

### tr-ar-06 (tur_Latn-arb_Arab)

Source: Valilik depremzedelere çadır dağıttı; çadırları AFAD sağladı.

Graph: `{"entities": [{"id": "e1", "text": "Valilik", "type": "organization", "is_personal_name": false, "target_form": "المحافظية"}, {"id": "e2", "text": "depremzede", "type": "person", "is_personal_name": false, "target_form": "المتضررون من الزلزال"}, {"id": "e3", "text": "çadır", "type": "object", "is_personal_name": false, "target_form": "خيام"}, {"id": "e4", "text": "AFAD", "type": "organization", "is_personal_name": false, "target_form": "هيئة الكوارث والطوارئ التركية (آفاد)"}], "relations": [{"subject": "e1", "predicate": "distributed", "object": "e3"}, {"subject": "e1", "predicate": "distributed to", "object": "e2"}, {"subject": "e4", "predicate": "provided", "object": "e3"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | الحاكم قام بتوزيع الخيام على المصابين بالزلازل |
| NLLB pivot (baseline) | قام الحاكم بتوزيع الخيام على ضحايا الزلازل، قام الفاد بتوزيع الخيام. |
| NLLB direct + graph (names protected) | الحاكم قام بتوزيع الخيام على المصابين بالزلازل |
| Claude, no graph | وزّعت الولاية الخيام على المتضررين من الزلزال؛ وقد وفّرت هيئة إدارة الكوارث والطوارئ (آفاد) الخيام. |
| Claude + graph | وزّعت المحافظية خياماً على المتضررين من الزلزال؛ وقد وفّرت هيئة الكوارث والطوارئ التركية (آفاد) الخيام. |

### tr-ar-20 (tur_Latn-arb_Arab)

Source: Yağmur Kaya'nın başvurusu bugün onaylandı.

Graph: `{"entities": [{"id": "e1", "text": "Yağmur Kaya", "type": "person", "is_personal_name": true, "target_form": "ياغمور كايا"}, {"id": "e2", "text": "başvuru", "type": "object", "is_personal_name": false, "target_form": "الطلب"}, {"id": "e3", "text": "bugün", "type": "time", "is_personal_name": false, "target_form": "اليوم"}], "relations": [{"subject": "e1", "predicate": "has application", "object": "e2"}, {"subject": "e2", "predicate": "approved on", "object": "e3"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | لقد تمت الموافقة على طلب "صخرة الأمطار" اليوم |
| NLLB pivot (baseline) | طلب (رين روك) تمت الموافقة عليه اليوم |
| NLLB direct + graph (names protected) | لقد تم تأكيد طلب ياغمور كايا اليوم |
| Claude, no graph | تمت الموافقة على طلب يağmur كaya اليوم. |
| Claude + graph | تمت الموافقة على طلب ياغمور كايا اليوم. |

### tr-ar-21 (tur_Latn-arb_Arab)

Source: Barış Doğan ihale sonuçlarını açıkladı.

Graph: `{"entities": [{"id": "e1", "text": "Barış Doğan", "type": "person", "is_personal_name": true, "target_form": "باريش دوغان"}, {"id": "e2", "text": "ihale sonuçları", "type": "object", "is_personal_name": false, "target_form": "نتائج المناقصة"}], "relations": [{"subject": "e1", "predicate": "announced", "object": "e2"}]}`

| Route | Output |
|---|---|
| NLLB direct (baseline) | أعلن "بيش دوغان" عن نتائج الاحتلال |
| NLLB pivot (baseline) | أعلن "بيس دوغان" عن عواقب الاعتقال. |
| NLLB direct + graph (names protected) | (باريش دوغان) أعلن عن النتائج |
| Claude, no graph | أعلن باريش دوغان نتائج المناقصة. |
| Claude + graph | أعلن باريش دوغان نتائج المناقصة. |

