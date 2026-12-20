# Quality report — learning database v3 (2026-12-20)

Overall quality («الجودة الشاملة») remains the priority: every v3 collection is
license-separated, tier-labeled, deduped against the existing 87,489
searchable words, and uncertain records are quarantined or excluded.

## Collections

| Collection | Count | Source / license | Tier / label |
| --- | ---: | --- | --- |
| Idioms, phrases, proverbs, phrasal verbs | 6,894 (idiom 2,617 · phrase 2,116 · phrasal verb 1,324 · proverb 837; B1 2,450 · B2 2,939 · C1 1,505) | Wiktionary via Kaikki/Wiktextract, CC BY-SA 4.0 | extended, dictionary-unreviewed; English gloss + example (4,153 with example); Arabic only where Wiktionary has it (13) — never invented |
| Formal/academic sentences | 20,000 (from 56,284 gated candidates) | UNPC via OPUS, public domain + UN acknowledgement | formal tier, B2 heuristic; UN register, not conversational core |
| Grammar reference | 17 lessons | Wikibooks "English Grammar", CC BY-SA 4.0 | reference, A2 |
| Graded reading | 60 fables (B1 1 · B2 59) | Aesop's Fables, Project Gutenberg #21, public domain | reading; level = sentence-length heuristic |
| WordNet examples | 9,893 examples for 6,841 v2 lemmas | Open English WordNet 2025, CC BY 4.0 | extended enrichment |

Mobile chunks (`data/processed/mobile-v3/`): 2,244,914 bytes total gzip
(idioms 531 KB, formal 626+733 KB, grammar 11 KB, reading 15 KB,
wordnet-examples 328 KB) — lazy-loadable and offline-cacheable.

## Gates applied

- Idioms: excluded form-of/alternative-form/initialism entries, vulgar/
  obsolete/archaic/slang tags, literal "used other than figuratively"
  glosses, phrasebook sentences, and duplicates vs v2 lemmas. Phrasal verbs
  require an NGSL head verb plus a real example (or Arabic translation).
  5,000 sampled quarantined records kept in
  `learning-idioms-quarantine-v3.jsonl.gz` with reasons.
- Formal sentences: 5–12 words, no digits, clean capitalization/punctuation,
  no Arabic tatweel, deduped vs Tatoeba v2 and internally, shortest first.
- WordNet examples: example must contain the lemma stem (synset examples
  sometimes illustrate a different member).
- Reading: 40–180 words per fable, exact contents-list titles.

## Sampled manual QA

- Idioms, first sample 20: ~5 weak (literal glosses, eggcorn, rare phrasal
  verbs) → gates tightened. Second sample 20: ~3 weak (alternative-form,
  phrasebook entries, one crude proverb) → gates tightened again. Residual
  risk: some rare/dialectal expressions remain; tier is labeled extended.
- Formal sentences, samples of 12 + 10: 2 with imperfect alignment (extra
  name/context in Arabic), 1 tatweel (now filtered). ≈5–10% imperfect
  alignment; acceptable for a labeled formal tier, not for core.
- Reading/grammar/WordNet samples: clean after stem filter.

## Rejected / not used, and why

- **Tatoeba**: exhausted — all 48,813 direct EN-AR pairs already in v2
  (main + quarantine). No remaining pairs to add.
- **Wikibooks "English in Use"**: archaic 19th-century grammar style;
  failed learner-quality gate. The modern "English Grammar" book was used.
- **Common Voice / LibriSpeech**: no verifiably accessible exact-text clips
  claimed; Common Voice bulk distribution remains gated (Mozilla Data
  Collective). Human audio stays Tatoeba-linked (online) + device TTS.
- **ConceptNet**: bulk assertions are noisy relation triples, CC BY-SA but
  low learner value per byte; skipped.
- **wordfreq / SCOWL**: frequency already covered by NGSL family; spelling
  variants add little for an Arabic-speaking learner; skipped.
- **WikiMatrix/CCMatrix/OpenSubtitles/QED/PanLex**: licensing/noise issues
  already documented in SOURCES.md; not used.
- **Proprietary sites/apps** (Duolingo, Babbel, Busuu, Memrise, BBC,
  Cambridge, Oxford, elkhawagaenglish): never scraped or copied; only
  general learning-design patterns and size benchmarks.

## Limitations

- Idiom Arabic meanings are almost entirely absent in Wiktionary (13/6,894);
  the collection teaches via English gloss + example + TTS until a reviewed
  Arabic gloss layer is added. Do not present it as Arabic-translated.
- Formal tier translations are UN-register and occasionally misaligned.
- Grammar reference is basic (parts of speech, phrases/clauses), not a full
  tense course; reading levels are heuristics, and Aesop's diction is
  somewhat old-fashioned.
- Levels in v3 are heuristics, not certified CEFR.
