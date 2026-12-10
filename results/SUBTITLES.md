# Subtitles without spoiling the reveal (bonus)

22 original Turkish scenes, reveal in the last cue; Arabic references keep it last (drafted by Claude; for bilingual review). Spoiled = a reveal form appears before the last cue. Because the references were drafted with Claude, chrF++ favours the two Claude strategies; compare the NLLB strategies with each other, and all strategies on the spoiler counts.

| Strategy | Scenes | Spoiled | Reveal kept for the last cue | Reveal lost | chrF++ | Scenes with a cue > 42 chars |
|---|---|---|---|---|---|---|
| NLLB, line by line | 22 | 0 | 18 | 4 | 47.4 | 0 |
| NLLB, whole sentence cut by length | 22 | 10 | 9 | 3 | 41.0 | 0 |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) | 22 | 4 | 15 | 3 | 43.5 | 1 |
| Claude Haiku 5.5, plain | 22 | 0 | 22 | 0 | 69.6 | 2 |
| Claude Haiku 5.5, told to keep the reveal last | 22 | 0 | 22 | 0 | 71.5 | 1 |

## Scenes

### sub-01: verb reveal: Arabic verb-first order puts 'died' at the start

| | Cues |
|---|---|
| Turkish | Bu sabah seni hastaneye getiren adam... / ...dün gece ölmüş. |
| Reference | الرجل الذي أحضرك إلى المستشفى هذا الصباح... / ...مات ليلة أمس. |
| NLLB, line by line (kept) | الرجل الذي أحضرك إلى المستشفى هذا الصباح / لقد ماتت الليلة الماضية |
| NLLB, whole sentence cut by length (kept) | الرجل الذي أحضرك إلى المستشفى / هذا الصباح مات ليلة أمس |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الرجل الذي أحضرك إلى المستشفى هذا الصباح / مات ليلة أمس |
| Claude Haiku 5.5, plain (kept) | الرجل الذي أحضرك إلى المستشفى هذا الصباح... / ...مات البارحة ليلاً. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الرجل الذي أحضرك إلى المستشفى هذا الصباح... / ...مات ليلة أمس. |

### sub-02: negation reveal: Arabic puts the negation first (لست أنت ...)

| | Cues |
|---|---|
| Turkish | Bu çocuğun gerçek babası... / ...sen değilsin. |
| Reference | الأب الحقيقي لهذا الطفل... / ...ليس أنت. |
| NLLB, line by line (kept) | والده الحقيقي لهذا الطفل... / ليس أنت. |
| NLLB, whole sentence cut by length (spoiled) | أنت لست والد هذا / الطفل الحقيقي |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | أنت / لست والد هذا الطفل الحقيقي |
| Claude Haiku 5.5, plain (kept) | هذا الطفل ليس ابنه الحقيقي... / ...ولستَ أنت. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | والدُ هذا الطفلِ الحقيقيُّ... / ...لستَ أنت. |

### sub-03: identity reveal; 'it turned out my mother...' fronts it

| | Cues |
|---|---|
| Turkish | Kasadaki bütün parayı alan kişi... / ...annemmiş. |
| Reference | الشخص الذي أخذ كل المال من الخزنة... / ...كانت أمي. |
| NLLB, line by line (kept) | الشخص الذي حصل على كل المال في الصندوق / إنها أمي |
| NLLB, whole sentence cut by length (spoiled) | أمي هي من حصلت على كل / المال في الصندوق |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (spoiled) | أمي هي من حصلت على كل / المال في الصندوق |
| Claude Haiku 5.5, plain (kept) | الشخص الذي أخذ كل النقود من الصندوق... / ...اتضح أنّها أمي. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشخص الذي أخذ كل المال من الصندوق... / ...كانت أمي. |

### sub-04: verb reveal

| | Cues |
|---|---|
| Turkish | Sana her gece mektup yazan kişi... / ...on yıl önce ölmüştü. |
| Reference | الشخص الذي كان يكتب لك رسالة كل ليلة... / ...كان قد مات قبل عشر سنوات. |
| NLLB, line by line (kept) | الرجل الذي يكتب لك رسالة كل ليلة / لقد مات منذ عشر سنوات |
| NLLB, whole sentence cut by length (kept) | الشخص الذي كتب لك رسالة كل / ليلة مات منذ عشر سنوات |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الشخص الذي كتب لك رسالة كل ليلة / مات منذ عشر سنوات |
| Claude Haiku 5.5, plain (kept) | الشخص الذي كان يكتب لك رسالة كل ليلة... / ...كان قد مات قبل عشر سنوات. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشخص الذي كان يكتب إليك رسالةً كل ليلة... / ...كان قد مات قبل عشر سنوات. |

### sub-05: predicate reveal

| | Cues |
|---|---|
| Turkish | Yarın evleneceğin adam... / ...evli ve üç çocuk babası. |
| Reference | الرجل الذي ستتزوجينه غدا... / ...متزوج وأب لثلاثة أطفال. |
| NLLB, line by line (kept) | الرجل الذي ستتزوج به غداً / متزوج ووالد لثلاثة أطفال |
| NLLB, whole sentence cut by length (kept) | الرجل الذي ستتزوج به غداً / متزوج ووالد لثلاثة أطفال |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الرجل الذي ستتزوج به غداً / متزوج ووالد لثلاثة أطفال |
| Claude Haiku 5.5, plain (kept) | الرجل الذي ستتزوجينه غدًا... / ...متزوج وأب لثلاثة أطفال. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الرجل الذي ستتزوجينه غدًا... / ...متزوج وأب لثلاثة أطفال. |

### sub-06: identity reveal; Arabic often fronts كان + subject

| | Cues |
|---|---|
| Turkish | Köprüyü havaya uçuran... / ...benim kardeşimdi. |
| Reference | من فجّر الجسر... / ...كان أخي. |
| NLLB, line by line (kept) | الذي يُفجّر الجسر / كان أخي |
| NLLB, whole sentence cut by length (spoiled) | كان أخي هو الذي / فجر الجسر |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | لقد كان / أخي الذي فجر الجسر |
| Claude Haiku 5.5, plain (kept) | الذي فجّر الجسر... / ...كان أخي. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الذي فجّر الجسر في الهواء... / ...كان أخي. |

### sub-07: predicate reveal

| | Cues |
|---|---|
| Turkish | Hepimizi kurtaran o kadın... / ...aslında bir hayaletti. |
| Reference | تلك المرأة التي أنقذتنا جميعا... / ...كانت في الحقيقة شبحا. |
| NLLB, line by line (kept) | تلك المرأة التي أنقذتنا جميعاً / لقد جعلها في الواقع شبحًا. |
| NLLB, whole sentence cut by length (kept) | تلك المرأة التي أنقذتنا جميعاً / كانت في الواقع شبح |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | تلك المرأة التي أنقذتنا جميعاً كانت في الواقع / شبح |
| Claude Haiku 5.5, plain (kept) | تلك المرأة التي أنقذتنا جميعاً... / ...كانت في الحقيقة شبحاً. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | تلك المرأة التي أنقذتنا جميعاً... / ...لقد كانت في الحقيقة شبحاً. |

### sub-08: pronoun reveal; Arabic may start with أنت

| | Cues |
|---|---|
| Turkish | Bütün bu planı kuran kişi... / ...sensin. |
| Reference | الشخص الذي وضع هذه الخطة كلها... / ...هو أنت. |
| NLLB, line by line (kept) | الشخص الذي وضع كل هذه الخطة / أنتِ |
| NLLB, whole sentence cut by length (spoiled) | أنت من وضع كل / هذه الخطة |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (spoiled) | أنت من وضع كل / هذه الخطة |
| Claude Haiku 5.5, plain (kept) | الشخص الذي خطط لكل هذا... / ...هو أنت. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشخص الذي دبّر هذه الخطة بأكملها... / ...أنتَ. |

### sub-09: negated existence reveal

| | Cues |
|---|---|
| Turkish | Seni bu kadar seven adam... / ...hiç var olmadı. |
| Reference | الرجل الذي أحبك إلى هذا الحد... / ...لم يكن موجودا أصلا. |
| NLLB, line by line (lost) | الرجل الذي يحبك كثيراً / لم يكن هناك أي شيء |
| NLLB, whole sentence cut by length (lost) | لم يكن هناك رجل / يحبك كثيراً |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (lost) | لم يكن هناك رجل / يحبك كثيراً |
| Claude Haiku 5.5, plain (kept) | الرجل الذي أحبّك بهذا القدر... / ...لم يوجد قطّ. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الرجل الذي أحبّكِ إلى هذا الحد... / ...لم يكن موجودًا قطّ. |

### sub-10: verb reveal: VSO puts هرب first

| | Cues |
|---|---|
| Turkish | Şirketin bütün parasını çalan müdür... / ...dün gece ülkeden kaçtı. |
| Reference | المدير الذي سرق كل أموال الشركة... / ...هرب من البلاد ليلة أمس. |
| NLLB, line by line (kept) | المدير الذي سرق كل أموال الشركة / هرب من البلاد ليلة أمس |
| NLLB, whole sentence cut by length (kept) | المدير الذي سرق كل أموال الشركة / هرب من البلاد ليلة أمس |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | المدير الذي سرق كل أموال الشركة / هرب من البلاد ليلة أمس |
| Claude Haiku 5.5, plain (kept) | المدير الذي سرق كل أموال الشركة... / ...هرب من البلاد ليلة أمس. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | المدير الذي سرق كل أموال الشركة... / ...فرّ من البلاد البارحة ليلاً. |

### sub-11: identity reveal

| | Cues |
|---|---|
| Turkish | O gece kapıyı çalan kişi... / ...babamın kendisiydi. |
| Reference | الشخص الذي طرق الباب تلك الليلة... / ...كان أبي نفسه. |
| NLLB, line by line (kept) | الرجل الذي أغلقت الباب تلك الليلة... / كان والدي نفسه. |
| NLLB, whole sentence cut by length (spoiled) | لقد كان والدي هو من قام بتطرق / الباب في تلك الليلة |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | لقد كان / والدي هو من قام بتطرق الباب تلك الليلة |
| Claude Haiku 5.5, plain (kept) | تلك الليلة، الشخص الذي طرق الباب... / ...كان والدي نفسه. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشخص الذي طرق الباب تلك الليلة... / ...كان والدي نفسه. |

### sub-12: predicate reveal

| | Cues |
|---|---|
| Turkish | Annemin yıllardır sakladığı sır... / ...benim evlatlık olmamdı. |
| Reference | السر الذي أخفته أمي لسنوات... / ...هو أنني متبنى. |
| NLLB, line by line (lost) | السر الذي كانت أمّي تخفيه لسنوات... / أن أكون ولداً. |
| NLLB, whole sentence cut by length (lost) | السر الذي كانت أمي تخفيه / لسنوات كان أنني ولدت |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (lost) | السر الذي كانت أمي تخفيه / لسنوات كان أنني ولدت |
| Claude Haiku 5.5, plain (kept) | السر الذي أخفته أمي لسنوات... / ...هو أنني كنت ابنتها بالتبنّي. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | السرّ الذي أخفته أمي عنّي لسنوات... / ...أنني كنتُ متبنّى. |

### sub-13: identity reveal

| | Cues |
|---|---|
| Turkish | Bize yardım eden polis... / ...çetenin lideriymiş. |
| Reference | الشرطي الذي ساعدنا... / ...كان زعيم العصابة. |
| NLLB, line by line (kept) | الشرطي الذي ساعدنا / كان قائد الجيش |
| NLLB, whole sentence cut by length (spoiled) | لقد كان قائد عصابة الشرطة / التي ساعدتنا |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | لقد كان / قائد عصابة شرطة ساعدنا |
| Claude Haiku 5.5, plain (kept) | الشرطيّ الذي ساعدنا... / ...تبيّن أنه زعيم العصابة. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشرطيّ الذي ساعدنا... / ...تبيّن أنه زعيمُ العصابة. |

### sub-14: identity reveal

| | Cues |
|---|---|
| Turkish | Kazadan sağ kurtulan tek kişi... / ...şoförün kendisiydi. |
| Reference | الشخص الوحيد الذي نجا من الحادث... / ...كان السائق نفسه. |
| NLLB, line by line (kept) | الشخص الوحيد الذي نجى من الحادث / كان السائق نفسه |
| NLLB, whole sentence cut by length (spoiled) | السائق هو الوحيد الذي / نجى من الحادث |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الناجين الوحيدين من الحادث كان / السائق نفسه |
| Claude Haiku 5.5, plain (kept) | الناجي الوحيد من الحادث... / ...كان السائق نفسه. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الناجي الوحيد من الحادث... / ...هو السائق نفسه. |

### sub-15: identity reveal

| | Cues |
|---|---|
| Turkish | Bu evi sana bırakan kadın... / ...senin gerçek annendi. |
| Reference | المرأة التي تركت لك هذا البيت... / ...كانت أمك الحقيقية. |
| NLLB, line by line (kept) | المرأة التي تركت لك هذا المنزل / كانت أمك الحقيقية |
| NLLB, whole sentence cut by length (kept) | المرأة التي تركت لك هذا المنزل / كانت أمك الحقيقية |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | المرأة التي تركت لك هذا المنزل كانت / أمك الحقيقية |
| Claude Haiku 5.5, plain (kept) | الْمَرْأَةُ الَّتِي تَرَكَتْ لَكَ هَذَا الْبَيْتَ... / ...كَانَتْ أُمَّكَ الْحَقِيقِيَّةَ. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | المرأة التي تركت لك هذا البيت... / ...هي أمّك الحقيقية. |

### sub-16: identity reveal

| | Cues |
|---|---|
| Turkish | Yangını çıkaran... / ...itfaiyecinin ta kendisiydi. |
| Reference | من أشعل الحريق... / ...كان رجل الإطفاء نفسه. |
| NLLB, line by line (lost) | الذي أطلق النار... / لقد كان المطفو نفسه |
| NLLB, whole sentence cut by length (lost) | لقد كان المطفو نفسه / الذي أطلق النار |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (lost) | لقد كان المطفو نفسه / الذي أطلق النار |
| Claude Haiku 5.5, plain (kept) | الذي أشعل الحريق... / ...كان رجل الإطفاء نفسه. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | مَن أشعل الحريق... / ...كان رجل الإطفاء نفسه. |

### sub-17: pronoun reveal

| | Cues |
|---|---|
| Turkish | Sana yalan söyleyen tek kişi... / ...benim. |
| Reference | الشخص الوحيد الذي كذب عليك... / ...هو أنا. |
| NLLB, line by line (kept) | الشخص الوحيد الذي كذب عليك / أنا. |
| NLLB, whole sentence cut by length (spoiled) | أنا الشخص الوحيد / الذي كذب عليك |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (spoiled) | أنا الشخص الوحيد / الذي كذب عليك |
| Claude Haiku 5.5, plain (kept) | الشخص الوحيد الذي كذب عليك... / ...هو أنا. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الشخص الوحيد الذي كذب عليك... / ...أنا. |

### sub-18: verb reveal

| | Cues |
|---|---|
| Turkish | Seçimi kazanan aday... / ...oylamadan bir gün önce hayatını kaybetmişti. |
| Reference | المرشح الذي فاز في الانتخابات... / ...كان قد توفي قبل التصويت بيوم. |
| NLLB, line by line (lost) | المرشح الفائز بالانتخابات / فقدت حياتها قبل يوم من الإنتهاء |
| NLLB, whole sentence cut by length (kept) | المرشح الفائز بالانتخابات / مات قبل يوم من التصويت |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | المرشح الذي فاز في الانتخابات / مات قبل يوم من التصويت |
| Claude Haiku 5.5, plain (kept) | الفائز في الانتخابات... / ...كان قد توفي قبل يوم واحد من التصويت. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | المرشح الذي فاز بالانتخابات... / ...كان قد توفي قبل يوم واحد من التصويت. |

### sub-19: verb reveal

| | Cues |
|---|---|
| Turkish | Herkesin kahraman sandığı asker... / ...savaştan kaçmış. |
| Reference | الجندي الذي ظنه الجميع بطلا... / ...كان قد هرب من الحرب. |
| NLLB, line by line (kept) | الجندي الذي يعتقد الجميع أنه بطل / هرب من الحرب |
| NLLB, whole sentence cut by length (kept) | الجميع يعتقد أن الجنود / هربوا من الحرب |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الجميع يعتقد أن الجنود / هربوا من الحرب |
| Claude Haiku 5.5, plain (kept) | الجندي الذي ظن الجميع أنه بطل... / ...قد فرّ من الحرب. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الجندي الذي ظنّ الجميع أنه بطل... / ...لقد فرّ من الحرب. |

### sub-20: predicate reveal

| | Cues |
|---|---|
| Turkish | Bütün köyün korktuğu canavar... / ...küçük bir kediymiş. |
| Reference | الوحش الذي كانت القرية كلها تخافه... / ...كان قطة صغيرة. |
| NLLB, line by line (kept) | الوحش الذي يخشيه القرية بأكملها / كانت قطة صغيرة |
| NLLB, whole sentence cut by length (kept) | الوحش الذي يخيف كل القرية / هو قطة صغيرة |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | الوحش الذي كان يخيف كل القرية كان / قطة صغيرة |
| Claude Haiku 5.5, plain (kept) | الوحش الذي خاف منه القرية بأكملها... / ...كان مجرد قطة صغيرة. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الوحش الذي خافت منه القرية كلها... / ...تبيّن أنه قطة صغيرة. |

### sub-21: three cues: Arabic puts 'owner of the café' before the relative clause

| | Cues |
|---|---|
| Turkish | Yirmi yıldır aradığım kardeşim... / ...her sabah kahve aldığım / ...kafenin sahibiymiş. |
| Reference | أخي الذي أبحث عنه منذ عشرين عاما... / ...المقهى الذي أشتري منه القهوة كل صباح... / ...هو صاحبه. |
| NLLB, line by line (kept) | أخي الذي كنت أبحث عنه منذ عشرين عاماً / كل صباح أحصل على القهوة / إنه مالك القهوة |
| NLLB, whole sentence cut by length (spoiled) | أخي الذي اتصلت به منذ عشرين / عاماً هو صاحب القهوة / التي أحصل عليها كل صباح |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (kept) | أخي الذي كنت أبحث عنه / منذ عشرين عاماً هو / صاحب القهوة التي أحصل عليها كل صباح |
| Claude Haiku 5.5, plain (kept) | أخي الذي بحثت عنه عشرين عامًا... / ...ذاك الذي كنت أشتري منه القهوة كل صباح / ...كان صاحب المقهى. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | أخي الذي بحثت عنه طوال عشرين عامًا... / ...الذي كنت أشتري منه القهوة كل صباح / ...كان صاحب هذا المقهى! |

### sub-22: three cues: Arabic fronts 'the neighbours who came...'

| | Cues |
|---|---|
| Turkish | Kızımı kaçıranlar... / ...her gün bana / ...yardıma gelen komşularmış. |
| Reference | من خطفوا ابنتي... / ...هم الذين كانوا يأتون كل يوم لمساعدتي... / ...الجيران. |
| NLLB, line by line (kept) | الذين اختطفوا ابنتي / كل يوم / الجيران الذين ساعدوني |
| NLLB, whole sentence cut by length (spoiled) | الجيران الذين اختطفوا / ابنتي كانوا / يساعدونني كل يوم |
| NLLB, reveal-aware (latest reveal among 4 beams, cut before it) (spoiled) | الجيران الذين اختطفوا / ابنتي كانوا / يساعدونني كل يوم |
| Claude Haiku 5.5, plain (kept) | الذين خطفوا ابنتي... / ...كل يوم يتّصلون بي / ...كانوا جيراناً جاؤوا لمساعدتي. |
| Claude Haiku 5.5, told to keep the reveal last (kept) | الذين خطفوا ابنتي... / ...يتصلون بي كل يوم / ...هم جيراننا الذين جاؤوا يعرضون المساعدة. |

