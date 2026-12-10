# Calibration: the judge against a human reviewer

Judge `claude-haiku-5-5`, baseline `nllb600m`, direct vs pivot on the held-out calibration items (50 frozen items per direction, listed in `data/frozen/MANIFEST.json`). The reviewer labels them blind, without the judge's answers, on the review desk or in `review/calibration_*.csv`.

**Reviewer:** a team member. Labels from the blind review desk (one item at a time, candidates A and B in the sealed random order of `review/calibration_key.json`), exported with `scripts/desk_labels_to_csv.py`.

## Read this before the kappa

Against this reviewer the judge reaches Turkish → Arabic κ = 0.01; Arabic → Turkish κ = 0.07. Two checks say whether that measures the judge or the labels.

**1. Are the labels consistent with themselves?** The same reviewer labelled the same items in 3 rounds, with A and B in the same places each time:

| Round | Time | Median seconds per item | κ vs judge |
|---|---|---|---|
| 1 | about 4 min for 100 items | not recorded | Turkish → Arabic 0.05, Arabic → Turkish 0.00 |
| 2 | about 6 min for 99 items | Turkish → Arabic 3.3, Arabic → Turkish 3.2 | Turkish → Arabic -0.09, Arabic → Turkish -0.13 |
| 3 (reported here) | about 11 min for 100 items | Turkish → Arabic 3.3, Arabic → Turkish 6.2 | Turkish → Arabic 0.01, Arabic → Turkish 0.07 |

Between rounds: Turkish → Arabic rounds 1 vs 3: 38% same choice, κ 0.04; Turkish → Arabic rounds 2 vs 3: 37% same choice, κ -0.06; Arabic → Turkish rounds 1 vs 3: 42% same choice, κ -0.01; Arabic → Turkish rounds 2 vs 3: 42% same choice, κ 0.00. Someone who reads each item mostly repeats their own choices; agreement at chance level means the choices were not made from the text.

**2. Who is right where they disagree?** We read all 28 disagreements in which the judge gave the same answer in every round and both sides picked a translation (`review/disagreement_reading.json`, and the tables below). The judge's pick is the better translation in 22, the two are close in 5, and the reviewer's pick holds up in 1. In 14 the reviewer's pick has an obvious meaning error, for example `ntrex-1742`: B turns 'ev sahibi takım' (home team) into الموظف المنزلي (the domestic employee).

**The judge per direction, in the lecture's format** (a judge "review" is an abstention; gold is the reviewer's A, B or tie):

| Direction | Agrees / decided | Coverage | Correct / all |
|---|---|---|---|
| Turkish → Arabic | 16/38 = 42% | 38/50 = 76% | 16/50 = 32% |
| Arabic → Turkish | 19/37 = 51% | 37/50 = 74% | 19/50 = 38% |

Against these labels the table inherits their problems; it is here so that the format is in place for a careful reviewer. The lecture also asks for two bilingual readers who settle their differences before seeing the judge, and for their disagreement with each other. We had one reviewer; the nearest measure we have is the same reviewer across rounds (above).

**Conclusion.** These labels cannot calibrate the judge: the low κ reflects the labels, not the judge. The κ alone would have said the judge is no better than chance; reading the disagreements shows the opposite, and it also found where the judge is debatable (`ntrex-1892`, in the table below). A κ we can trust still needs a reviewer who reads both languages well and reads every item; until then the judge's reliability rests on the checks at the end of this file.

## Turkish → Arabic

n = 50, agreement 32%, Cohen's κ = 0.01 [-0.15, 0.18] (slight).

Time: median 3.3 s per item; 42 of 50 items under 8 s.

Without the 6 items whose earlier labels we discussed in chat before rounds 2 and 3 (`ntrex-0332`, `ntrex-0655`, `ntrex-0707`, `ntrex-0763`, `ntrex-1742`, `ntrex-1963`): n = 44, κ = 0.04 [-0.12, 0.19].

| Judge | n | Cohen's κ vs reviewer [95% CI] |
|---|---|---|
| claude-haiku-5-5 | 50 | 0.01 [-0.15, 0.18] |
| council-llama-3.1-8b-instruct | 50 | 0.02 [0.00, 0.05] |
| council-mistral-7b-instruct-v0.3 | 50 | 0.02 [-0.04, 0.07] |
| council-qwen2.5-7b-instruct | 50 | -0.01 [-0.09, 0.07] |
| jev | 50 | 0.04 [-0.00, 0.10] |
| council (final) | 50 | 0.04 [-0.01, 0.09] |
| jev (final) | 50 | 0.04 [-0.00, 0.10] |

Disagreements (read before trusting the judge's win rates). Our reading covers every one where both sides picked a translation; in the others one side said tie or review. Its letters are the desk's A and B, with the route of each in brackets; the letters in the judge's reasoning follow its own round-1 order, which may differ.

| Item | Reviewer | Judge | Our reading | Judge's reasoning (round 1) | Reviewer's note |
|---|---|---|---|---|---|
| ntrex-1289 | direct | review | — | Both convey the meaning, including the contrast and the obligation. A keeps closer to 'anlaşma' and adds nothing, though it repeats a phrase. B adds 'possible' and uses 'exploit', a slight drift. The difference is small. |  |
| ntrex-1409 | pivot | review | — | Both share the same meaning error, rendering Scottish Athletics as generic Scottish sport. B's board phrasing 'مجلس إدارة المجتمع' is more natural and idiomatic than A's 'مجلس الإدارة للمجتمع', so B is slightly better. |  |
| ntrex-1831 | pivot | direct | Judge's pick better [A = direct, B = pivot]: Both attach 'a very important member of our family' to Paddington's father instead of Paddington; B also turns the success achieved at the end of the book into 'the book's success'. | Both wrongly make the father the describer. Candidate B further misplaces the success onto the book, while Candidate A correctly keeps the success Paddington achieved at the end of the book. A is more faithful and more fluent. |  |
| ntrex-1742 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: B turns 'ev sahibi takım' (home team) into الموظف المنزلي (the domestic employee). | Candidate A mistranslates ev sahibi takım as a domestic employee, changing the subject entirely. Candidate B keeps the team as subject and conveys rallying and the equalizer, with only minor wording issues around goal versus result. |  |
| ntrex-1302 | pivot | direct | Close [A = direct, B = pivot]: Both are garbled: A says محاكمة (trial) and reverses who accused whom; B keeps the hearing and the judiciary committee but repeats a word and garbles the last clause. | Both have meaning errors. A duplicates a phrase, misplaces the hearing participants, and garbles the statement clause. B mistranslates hearing as trial and reverses the accusation direction, but keeps the core participants and event correct, so it conveys the source more clearly. |  |
| ntrex-0436 | pivot | tie | — | Both mistranslate yamaç paraşütü (paragliding) with nonsensical terms, losing the core subject. A is more garbled ('شاشي'); B reads more fluently but misplaces the missing people as team members and uses an odd verb. Dates, names and Asian Games context are correct in both, so neither is clearly better. |  |
| ntrex-1657 | tie | direct | — | Candidate A reverses the key political stance by making the Tories pro-Brexit, distorting who highlighted what. Candidate B keeps pro-remain stance, the march, and May's reconciliation problem correctly, with only a minor word-choice issue for 'divided'. |  |
| ntrex-1199 | tie | direct | — | Both keep names, numbers and negation. B mistranslates partnered matches as matches of partners and drops 'rival'. A has a gender slip and a number slip but keeps the meaning intact, so A is clearly better. |  |
| ntrex-0225 | tie | pivot | — | Both keep the date, region and above-average temperature claim. Candidate B preserves the key modality 'high probability' (yüksek ihtimal) as 'احتمالًا كبيرًا'. Candidate A omits the degree of likelihood, which is a meaning loss in a forecast statement. |  |
| ntrex-0756 | tie | review | — | Both keep structure, contrast, ongoing sanctions and first-person possessive. Candidate A's 'عدم الأمن' matches the source's insecurity. Candidate B's 'عدم الاطمئنان' conveys reassurance or peace of mind, a weaker match for güvensizlik in this context. |  |
| ntrex-0710 | tie | pivot | — | Both carry the core numbers and hedged claim. Candidate B misuses 'تقدير' for 'ahead', garbling the key starting-lead detail, and is clumsier. Candidate A is clearer and more accurate, with only a minor tense slip. |  |
| ntrex-0332 | tie | pivot | — | Both convey the core meaning, but B wrongly attributes the allies to Erdoğan ('حلفائه'), a meaning shift absent from the source. A keeps the NATO allies relationship accurately and reads naturally in MSA. |  |
| ntrex-1448 | tie | direct | — | Both mistranslate sponsors as nationals. A also renders konuşma as talks, a clear sense error. B uses the correct rhetoric sense and conveys the meaning better despite a gender agreement slip and a loose term for kaçak. |  |
| ntrex-1664 | direct | review | — | Both have errors. B has a correct opening but reverses the subject, so the wars rather than 'we' become slaves, distorting the core claim. A keeps 'we' as the actor and the purpose clause, though its opening phrase is garbled and its verb is off. A conveys the source's main claim better overall. |  |
| ntrex-0595 | pivot | review | — | Both convey the core facts: yellow card, Melrose's extra-man advantage, unconverted Colvine try. Each has word-sense and phrasing errors of similar severity: A's 'campaign' for press, B's 'transformed' for unconverted. Neither is clearly better. |  |
| ntrex-0333 | direct | pivot | Judge's pick better [A = direct, B = pivot]: A drops 'the two countries', so it no longer says who disagreed; B keeps them. | B keeps the key actors, the two countries, and the disagreement, with a minor case error. A drops the two-country subject, so it loses part of the meaning. B conveys the source more fully. |  |
| ntrex-1337 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A says property tax for stamp duty, drops 'higher' and says the UK for England; B keeps all three. | B keeps stamp duty, the comparative 'higher', England, and renders Tory as Conservative. A wrongly says property tax, drops 'higher', and broadens England to UK. Both shift 'acquire' to 'own', a minor flaw shared by both. |  |
| ntrex-1937 | pivot | review | — | Both candidates drop the central quoted claim about a nervous breakdown, so both are seriously flawed. B keeps the past-tense recollection ('عندما تذكرت') and the sense of a reaction toward her, while A uses a present tense that misrepresents the timing. B is modestly better. |  |
| ntrex-1758 | direct | review | — | Both convey the modality and reason accurately. A renders the spokesperson's name correctly, while B misspells the surname, a meaningful accuracy error in a public-service text. A's 'institute' and missing closing quote are minor by comparison. |  |
| ntrex-1989 | direct | review | — | Both calque red tide imperfectly and keep 'groups', which is odd for a bloom story. B renders the county name Pinellas more accurately as بينيلاس and reads more naturally. A's 'red water' is vague but arguably no worse than B's 'red waves'. The difference is slight. |  |
| ntrex-0621 | direct | pivot | Judge's pick better [A = direct, B = pivot]: A has the wrong verb person (ستجلسون, 'you will sit') and 'from now on' for 'after this'; B is correct. | B renders the timing 'after that' correctly and keeps the subject and verb agreement intact. A misuses the time phrase as 'from now on' and has a wrong verb person for the two countries, though its overall meaning is recognisable. |  |
| ntrex-0785 | direct | review | — | Both convey the core meaning. A keeps the noun phrase 'ثقافة الفخر' correctly, while B's 'ثقافة فخورة' misrenders the key idiom. A's repeated 'وأضاف' is a stylistic flaw but does not distort meaning. |  |
| ntrex-0826 | pivot | direct | Close [A = direct, B = pivot]: Same structure and the same voice error in both; only an article and a preposition differ. | Both candidates share the same structure and the same mild passive-voice shift. A uses the more natural preposition في for 'in many cancer cells', while B's للعديد suggests 'for'. The difference is small, so confidence is low. |  |
| ntrex-0655 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: B renders 'veliler' (parents) as المحافظين (governors). | Both keep the students count, SCIS, and service meaning. B's 'المحافظين' is a clear wrong sense for parents. A's 'الوصيان' is a nonstandard form but its meaning is closer to guardians, so A conveys the source better. |  |
| ntrex-1743 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A says الموسم (season) for the period of play and that they 'presented' a goal; B says period and scored. | Candidate B correctly renders 'period' as فترة, uses سجلوا for 'scored', and conveys Nielsen's first lead accurately. Candidate A mistranslates period as season and uses 'provided' for 'scored', changing the meaning of the final goal. |  |
| ntrex-0113 | pivot | review | — | Both miss the presidential reference. B adds an unsupported hedge and a counterfactual frame that shifts meaning. A keeps the numbers and the conditional comparison closer to the source, so A is somewhat more faithful. |  |
| ntrex-1037 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A renders 'girişimci' (entrepreneurs) as شركاء (partners). | B renders entrepreneurs correctly as رواد أعمال, uses correct nominative subject, and gives a natural 'provide workforce' rendering. A has a case error, a wrong sense (شركاء for entrepreneurs), and a weaker, awkward modal construction. Meaning of the source is preserved better in B. |  |
| ntrex-0404 | pivot | review | — | Both drop part of the bridge damage. A also misrenders the mosque's surroundings as the mosque itself, a meaning error. B renders the flooded area correctly and its fluency is comparable, so B conveys the source more accurately. |  |
| ntrex-0601 | pivot | direct | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: A turns 'ikili' (the duo) into الجماعة (the group); B keeps 'the two'. | Both render the season, finality, apparently, and names correctly. B's 'الجماعة' (group) misstates the duo as a collective, a wrong sense of a key participant. A keeps the two-person sense via 'الإثنان' and is otherwise faithful, so A is clearly better. |  |
| ntrex-1963 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: B replaces 'tacı' (the crown) with التجويب, which is not an Arabic word. | Candidate A mistranslates the key term 'crown' as a nonsense word, which damages the core meaning. Candidate B correctly renders the crown and the captain, with a grammatical slip and a minor omission. The meaning of B is clearer overall. |  |
| ntrex-1388 | tie | review | — | Both candidates convey that people seem to go out only to drink. A places 'فقط' at the end, B before the verb; both are accurate and fluent, and neither omits, adds, or misreads any element of the source. |  |
| ntrex-1568 | direct | tie | — | Both candidates convey the source accurately: an imperative to try to appoint an agent to manage the reader's money. A uses أيضاً and B uses بالإضافة إلى ذلك, both correct renderings of ayrıca. Neither has omissions, role swaps, or wrong senses, so they are equally good. |  |
| ntrex-1892 | pivot | direct | Reviewer's pick better [A = direct, B = pivot]: The judge's pick (A) calls the demilitarised zone المنطقة المسلحة (the armed zone); B keeps 'weapon-free zone' but garbles 'between the two Koreas'. We side with the reviewer. | Both omit the comparative. A loses the 'between the two Koreas' reference, changing the zone's location. B keeps that and 'protected', but 'armed' contradicts demilitarized. B conveys more of the source's meaning. |  |
| ntrex-0716 | pivot | direct | Judge's pick better [A = direct, B = pivot]: B leaves the name in Latin script and misspelt ('Speeth'); otherwise the two say the same. | Both convey the obligation and self-focus. Candidate A transliterates the name correctly and keeps the output in Arabic. Candidate B leaves a misspelled Latin-script name in the Arabic text and uses a stronger verb, so A is clearly better. |  |

## Arabic → Turkish

n = 50, agreement 38%, Cohen's κ = 0.07 [-0.10, 0.24] (slight).

Time: median 6.2 s per item; 32 of 50 items under 8 s.

Without the 5 items whose earlier labels we discussed in chat before rounds 2 and 3 (`ntrex-0625`, `ntrex-0911`, `ntrex-0961`, `ntrex-0981`, `ntrex-1311`): n = 45, κ = 0.07 [-0.09, 0.24].

| Judge | n | Cohen's κ vs reviewer [95% CI] |
|---|---|---|
| claude-haiku-5-5 | 50 | 0.07 [-0.10, 0.24] |
| council-llama-3.1-8b-instruct | 50 | 0.01 [-0.02, 0.05] |
| council-mistral-7b-instruct-v0.3 | 50 | -0.01 [-0.02, 0.00] |
| council-qwen2.5-7b-instruct | 50 | 0.00 [-0.04, 0.04] |
| jev | 50 | 0.00 [0.00, 0.00] |
| council (final) | 50 | 0.00 [0.00, 0.00] |
| jev (final) | 50 | 0.00 [0.00, 0.00] |

Disagreements (read before trusting the judge's win rates). Our reading covers every one where both sides picked a translation; in the others one side said tie or review. Its letters are the desk's A and B, with the route of each in brackets; the letters in the judge's reasoning follow its own round-1 order, which may differ.

| Item | Reviewer | Judge | Our reading | Judge's reasoning (round 1) | Reviewer's note |
|---|---|---|---|---|---|
| ntrex-1952 | direct | review | — | Both mistranslate the minister's name. B better conveys the ongoing, developing change in 'آخذة في التحسن' than A's completed-tense 'iyileştiğini'. Otherwise the meaning is comparable, so B is marginally better. |  |
| ntrex-1311 | pivot | direct | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: A drops the second quotation ('We have looked at these numbers') and writes 'Prezident'; B keeps both quotations. | Both drop the no-evidence clause, but Candidate B also omits the entire final quotation about the numbers, a major loss of content. Candidate A conveys the full second sentence and the core claim accurately, so it is clearly better. |  |
| ntrex-0981 | direct | pivot | Judge's pick better [A = pivot, B = direct]: B calls the body 'Yönetim Kurulu' (board of directors); A's 'Ajans' is closer to الهيئة. | Both candidates keep the figures, hedge, scope and direct effect. A mistranslates الهيئة as a company board, which changes who is making the estimate. B's 'Ajans' correctly names the body, so B conveys the source meaning more accurately. |  |
| ntrex-1431 | direct | tie | — | Both candidates share the same main flaw: a literal rendering of the idiom بعيد كل البعد as 'çok uzakta', which misses the intended 'far from it' meaning. A has a punctuation slip; B's 'duyuru' is slightly less natural than 'reklam'. Neither is clearly better, so the verdict is a tie. |  |
| ntrex-1510 | pivot | review | — | A keeps the roles intact: experts give the Democrats a simple advantage. B makes the Democrats the experts and leaves the recipient vague, a role error that changes the meaning. |  |
| ntrex-1872 | pivot | review | — | Both convey the core meaning and no details are lost. B renders 'ترك فجوة' as 'bıraktı', closer to the source verb, and 'ortak iyilik' is closer to 'الصالح العام' than A's 'genel bir çıkar'. A's 'yarattı' shifts the sense of leaving. B is modestly better. |  |
| ntrex-0747 | pivot | review | — | Both are readable, but B mistranslates the pledge as not using nuclear weapons instead of not spreading them, adds 'other' to the good-faith phrase, and misspells the name. A keeps the non-proliferation sense and the name form closer to the source. |  |
| ntrex-1178 | direct | review | — | Both drop the negated relative clause, the main meaning loss. A keeps 'may' and uses 'temsil edebilir', closer to يمثل, and its possessive 'kariyerinin' better reflects the implied 'his'. B's 'işaret edebilir' is a looser sense. The difference is small. |  |
| ntrex-0841 | direct | review | — | Both have serious errors. A keeps the correct actors and the uncertainty, but mistranslates the name West and omits the post. B swaps the target and the means, so it misstates who is mocked. A is closer in meaning, though still flawed. |  |
| ntrex-0859 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A turns the names into 'Snow Dog' and 'Snow Lion' and drops the change to a symbol; B keeps them (though 'ölümcül' for 'late' is wrong). | Candidate B keeps the rapper's correct names and the symbol change and sequence, with one wrong sense ('ölümcül' for 'late'). Candidate A mangles the rapper's name into 'Snow Dog', drops the symbol detail, and repeats phrases, so it conveys the meaning less clearly. |  |
| ntrex-1679 | pivot | direct | Close [A = pivot, B = direct]: A says 'zamanında' (on time) for 'appropriate'; B gets the systems right but ends in a fragment. | Both keep the core claims about Canada Plus, frictionless borders and Irish free trade. A mistranslates 'appropriate' as 'on time' and reads awkwardly. B gets the systems sense right, though 'gerginliksiz' is an imperfect rendering of friction and the ending is fragmentary. B is modestly more accurate. |  |
| ntrex-0961 | tie | direct | — | Candidate B's 'Şüphesiz' correctly conveys the certainty of بالتأكيد. Candidate A's 'Aslında' changes the sense to 'actually', which is a wrong word sense. Both omit 'I mean', so B is better overall. |  |
| ntrex-0216 | pivot | direct | Judge's pick better [A = pivot, B = direct]: A drops the whole second half (more widespread rain late Monday and Tuesday); B is garbled but keeps it. | Both candidates have flaws. B omits the entire widespread-rain phase and misrenders showers as storm waves. A keeps both phases and the Sunday/Monday timing, though its wording is awkward and it ends with a broken fragment. A conveys more of the source meaning. |  |
| ntrex-1203 | pivot | review | — | Both candidates miss the sports sense of الدفع and المتوسطة. A misreads the middle-table sense as position within matches. B keeps a mid-level idea but uses the wrong word for push. Without context on the sports usage, a responsible choice between them is not possible. |  |
| ntrex-1604 | pivot | review | — | Both candidates share the same meaning error: 'üretti' misrenders 'ونتج عنه' (resulted in), making Egypt the producer. The number is preserved in both, and the thousands-separator difference is a permissible variant. Neither is clearly better. |  |
| ntrex-1064 | direct | review | — | Both share a dissent-sense error. A adds a normative 'must' that changes the factual claim that media is controlled, and drops the 'may' modality. B keeps the factual assertion and modality, with lexical flaws like 'bozulmuş' and awkward phrasing that are less serious meaning distortions. |  |
| ntrex-1369 | direct | review | — | Both are fluent and keep negation, condition and hedging. A keeps the achieving nuance via 'başarmak' but wrongly pluralises 'yerlerine'. B drops the reaching nuance and turns 'its natural place' into an indefinite 'a normal place'. A is slightly closer overall. |  |
| ntrex-0614 | pivot | direct | Close [A = direct, B = pivot]: Both invent 'I vowed'; A's 'Ağustos'un sonlarında' and 'Pasifik Okyanusu' are only slightly closer. | Both share the invented first-person subject. Candidate B renders المحيط الهادئ fully as 'Pasifik Okyanusu' and keeps 'Ağustos'un sonlarında' closer to 'أواخر'. Candidate A is accurate but less precise on the ocean name, so B is slightly better. |  |
| ntrex-0199 | pivot | tie | — | Both correctly render hurricane name, remnant, rain and southwest US, and both drop 'widespread'. A uses 'bol miktarda' and locative 'in'; B uses 'şiddetli' and directional 'ne', arguably closer to 'heavy' and 'toward'. Neither clearly better. |  |
| ntrex-0707 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A opens with 'Üç tekerlekten sonra' (after three wheels) and reads ظهر (afternoon) as 'appeared'. | Both mistranslate 'singles' sessions, but Candidate A stays coherent and keeps the modality and Ryder Cup meaning. Candidate B's 'tekerlek' (wheel) produces a nonsensical opening clause, making it clearly weaker. |  |
| ntrex-1235 | direct | pivot | Judge's pick better [A = pivot, B = direct]: B leaves the English word 'bat' in the Turkish; A says 'yarasalar' and only drops 'doğa'. | Both render the name, NHS, habitats, and species correctly. A leaves the English word 'bat' in Turkish output, a clear term error. B's omission of 'doğa' is minor. B conveys the meaning more accurately. |  |
| ntrex-1964 | pivot | review | — | Both have name errors, but B gets the first name of a famous golfer wrong and misspells the opponent. A keeps the shot-to-hole and concession structure, though its 'jump' rendering and misspelling are flaws. A conveys the source meaning somewhat better. |  |
| ntrex-0604 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A drops the court and makes Bolivia reopen the path itself; B keeps 'adalet' as the one that reopens it. | Both mistranslate landlocked as imprisoned/detained. A drops the judiciary and makes Bolivia the agent of reopening, a role swap. B keeps 'adalet' as the agent, matching the source, and renders the slogan correctly. B conveys the meaning better. |  |
| ntrex-0130 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = direct, B = pivot]: A says 'bir eşleşme hedefi atıyor' (throws a matching target); B says he scored a goal against Chelsea. | Both omit the equalizer and the 'Watch' label. A is grammatical and clearly states Sturridge, a Liverpool player, scored against Chelsea. B contains nonsensical phrasing ('eşleşme hedefi') and mistranslates 'goal' as 'target', so A conveys the meaning better. |  |
| ntrex-0299 | pivot | direct | Close [A = pivot, B = direct]: A writes Londonderry as 'Laundry' but keeps 'repeatedly'; B writes 'Londre' and drops 'repeatedly'. | A keeps the repetition but mistranslates the place name as the ordinary word 'laundry', which misleads the reader about the location. B keeps the place name as a transliteration and the ages and arrest correct, but drops 'repeatedly'. The place-name error is more damaging to meaning than the omitted adverb, so B is better. |  |
| ntrex-1963 | direct | review | — | Both candidates convey the same core meaning: Europe regained the trophy after the Danish captain's team reached the 14.5 points needed to beat the US. Names and numbers are correct. B reads more naturally with 'puan' and 'elde ederek', but the difference is only fluency. |  |
| ntrex-1628 | pivot | direct | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: A drops the clause on casualties expected to rise in the coming days; B keeps it. | Candidate A keeps every element, including the forecast of rising casualties and the 'coming days' timing. Candidate B omits the entire casualty-expectation clause, a substantive loss of meaning. A's flaws are minor wording choices. |  |
| ntrex-1054 | pivot | tie | — | Both candidates convey the speaker's hope that the two people are safe and both drop the dual 'both'. B's 'olurlar' adds a minor future nuance, while A is more literal. Neither is clearly better in meaning. |  |
| ntrex-1291 | direct | pivot | Judge's pick better (obvious error in the reviewer's pick) [A = pivot, B = direct]: B says the costs will 'reduce the cost of jobs' (işlerin maliyetini düşürecek) where the source says they will cost jobs. | B, kaynağın anlamını doğru aktarıyor: işlere zarar verilmesi ve uyarı. A ise 'işlerin maliyetini düşürme' gibi ters ve yanlış bir anlam ekliyor; bu, işlerin tehlikeye girmesi mesajını bozuyor. |  |
| ntrex-0640 | direct | review | — | Both have flaws. A uses correct headpiece sense and links inspiration to the style, though with awkward grammar and 'sergi' for show. B's 'baş örtüsü' suggests headscarves, repeats 'koleksiyon', and misattaches the inspiration. A conveys the source more accurately overall. |  |
| ntrex-0935 | direct | pivot | Judge's pick better [A = pivot, B = direct]: B turns the role into a false comparison ('as exciting as she is lost') and says 'lider' for the commander. | B keeps the source structure: a very exciting role in which Vicky is a bit lost, and 'kaptan' suits 'قائدة'. A turns the clause into a false comparison and uses the weaker 'lider'. Both are fluent Turkish, so the difference is in meaning. |  |

## Other checks on the judge that need no person

* **Position bias (round 1 vs round 2, A and B swapped):** Turkish → Arabic κ = 0.64 (78% same choice); Arabic → Turkish κ = 0.61 (76% same choice).

* **Judge vs rule-based fact checks:** on the 12 challenge probes where exactly one of the two translations keeps the checked fact (all judged comparisons, both directions), the judge picks that translation 10 times, sends 1 to review and disagrees 1 time(s). Reading the items where they differ:

  * `tr-ar-02` (adapter, Turkish → Arabic): check prefers adapter, judge review. A fair call: both say the municipality borrowed two paintings. The baseline uses the Arabic dual (لوحين, with a gender slip), which our number check does not count as 2; the judge said tie in round 1, changed its choice after the swap, so the item went to review.
  * `tr-ar-34` (adapter, Turkish → Arabic): check prefers adapter, judge baseline. The judge is right and the check is wrong. The adapter keeps 1,250.50 but turns Turkish lira into US dollars (دولار أمريكي), which a number-only check cannot see. The baseline keeps the amount and the lira but writes 1،250.50 with an Arabic comma, which our number parser does not read (the same gap fails tr-ar-34 on both baseline routes equally).

* **Other judges:** Jev and the council of four vendors, with their kappa against Claude, are in `results/REPORT.md` (section 4).

