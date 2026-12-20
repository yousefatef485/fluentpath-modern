# Data sources and licensing

Keep every source in its own license-separated shard with source, license, and
attribution fields populated. Never merge share-alike/GPL data invisibly into a
proprietary corpus.

## Recommended

| Source | Use | License | Notes |
| --- | --- | --- | --- |
| NGSL 1.2 | Frequency spine for core vocabulary (2,809 lemmas, SFI rank) | CC BY-SA 4.0 | Used in v1. Cite Browne, Culligan & Phillips; share adaptations alike. |
| CEFR-J Vocabulary Profile 1.5 | A1–B2 level + POS | Free research/commercial use with proper citation | Used in v1. Copyright Tono Laboratory, TUFS; cite Yukio Tono / CEFR-J. |
| Octanove Vocabulary Profile C1/C2 1.0 | C1–C2 level + POS | CC BY-SA 4.0 | Used in v1 for the advanced tail. |
| United Nations Parallel Corpus (UNPC) via OPUS | Formal EN–AR reference sentences | Public domain with United Nations acknowledgement | Excluded from v1 core examples: formal/legal domain is a poor first teacher. |
| Tatoeba | Learner-quality EN–AR pairs (tens of thousands) | CC BY 2.0 FR (subset CC0) | Preserve attribution. https://tatoeba.org/en/downloads |
| FreeDict eng-ara | 87,424 EN→AR headwords | GPL-2.0-or-later | Old Arabeyes-derived dictionary; quality varies. TEI: https://raw.githubusercontent.com/freedict/fd-dictionaries/master/eng-ara/eng-ara.tei |
| Wiktionary via Kaikki/Wiktextract | Definitions, IPA, forms, some Arabic translations | CC BY-SA 4.0 | >1M English records but only a minority have Arabic translations. Count only lemmas with non-empty Arabic. |
| Arabic WordNet via Open Multilingual WordNet | ~9,916 synsets, sense-linked Arabic | CC BY-SA 3.0 | High value, small. https://omwn.org/omw1.html |
| Princeton WordNet | English senses/synonyms/definitions | Permissive WordNet license | No Arabic by itself. |
| WikiMatrix (optional) | Mined EN–AR pairs (~1M before filtering) | CC BY-SA 4.0 | Automatically mined, noisy; separate share-alike shard, label unverified. |

## Excluded from redistributed data

- **OpenSubtitles**: no clear redistribution license; fan subtitles of
  copyrighted dialogue.
- **CCMatrix/CCAligned**: no stated text license; noisy web-mined pairs.
- **QED**: research purposes only.
- **Tanzil**: verbatim-only Arabic text; translations non-commercial.
- **PanLex**: current license page says CC BY-NC-SA 4.0 despite older CC0
  claims; needs written clarification before commercial use.
- **Legacy FluentPath-data**: provenance unverified. Template sentences are
  presumably the user's own generated material; "Authentic" sentences are
  likely Tatoeba-derived and need attribution confirmation.

## Vocabulary reality check

Raw headword count is not the goal. A smaller NGSL/CEFR-ordered core with
reviewed Arabic senses, examples, collocations, audio, and review scheduling
helps learning more than a huge unreviewed dictionary. Expand in frequency
order, label machine/dictionary meanings, and human-review the words learners
meet first. Public counters must keep curated, dictionary, profile, authentic,
template, and audio categories separate.


## Evaluated for learning v1

| Source / approach | Decision | Reason |
| --- | --- | --- |
| NGSL / NAWL | NGSL used now; NAWL later for academic deck | Corpus frequency is the right prioritization spine; NAWL is a second-stage academic layer. Both CC BY-SA 4.0. |
| CEFR-J + Octanove | Used now | Open, reproducible level/POS profiles. Cambridge English Vocabulary Profile was **not** bulk-copied: no sanctioned open bulk export for this use. |
| Open English WordNet | Next enrichment | CC BY 4.0 senses/synonyms/relations; no Arabic meanings by itself. |
| Wiktionary via Kaikki | Next enrichment, license-separated | CC BY-SA 4.0 POS/forms/IPA/senses/translations; share-alike shard, human review needed. |
| Tatoeba | Next sentence source | CC BY 2.0 FR (some CC0), learner-quality pairs with attribution; replaces unverified legacy provenance. |
| Mozilla Common Voice | Preferred human audio lookup | CC0 clips; exact-text matching and accent/quality filtering required. |
| LibriSpeech | Listening reference only | CC BY 4.0 audiobook speech; too long/formal for word pronunciation cards. |
| FSRS | SRS state design | Open spaced-repetition approach; records are FSRS-compatible without copying Anki deck content. |
| Duolingo/Babbel/Busuu/Memrise/Anki decks | Rejected as content sources | Proprietary or user-deck content; only general learning-design patterns (frequency order, context, retrieval, spacing, shadowing) were adopted. |


## Used in v2 (2026-12-20)

| Source | Use | License / attribution |
| --- | --- | --- |
| NGSL 1.2, NAWL 1.2, BSL 1.20, TSL 1.2, FEL 1.2, NDL 1.1, SUP | Frequency/academic/business/work/fitness/children spine + teaching forms | CC BY-SA 4.0, Browne/Culligan/Phillips, NGSL Project (newgeneralservicelist.com); verify FEL/NDL attribution on reuse |
| CEFR-J 1.5 + Octanove C1/C2 | Level/POS A1-C2 | CEFR-J citation required (Tono Laboratory, TUFS); Octanove CC BY-SA 4.0 |
| Tatoeba direct EN-AR pairs | 43,694 sentence cards; per-record owners/URLs | CC BY 2.0 FR (some CC0, treated conservatively as CC BY) |
| Tatoeba audio metadata | 13,419 clips on 13,390 sentences | Per-clip license preserved; clips without explicit license excluded |
| FreeDict eng-ara | Arabic glosses | GPL-2.0-or-later, Arabeyes.org; dictionary-unreviewed, license-separated |
| Arabic WordNet v2 via OMW | Sense-linked Arabic lemmas | CC BY-SA 3.0 |
| Open English WordNet 2025 | Definitions, synonyms, antonyms, derivations, hypernyms, pronunciation | CC BY 4.0; Princeton WordNet attribution also required |
| CMU Pronouncing Dictionary | US IPA | BSD-style, Carnegie Mellon University |
| Mozilla Common Voice | Not matched in v2 | CC0 dataset, but bulk distribution moved to Mozilla Data Collective 2025-10-31; no clips claimed |

Benchmark note: elkhawagaenglish.com counters (+1,250 words with pronunciation
on 2026-12-20) were used only as a size benchmark. No vocabulary, questions or
content were copied or scraped.

## Used in v3 (2026-12-20)

| Source | Use | License / attribution |
| --- | --- | --- |
| Wiktionary via Kaikki/Wiktextract (per-POS JSONL: phrase, proverb, prep_phrase, verb) | 6,894 idioms/phrases/proverbs/phrasal verbs with English gloss, example, IPA; Arabic where present (13) | CC BY-SA 4.0; Wiktionary contributors, kaikki.org. Share-alike shard, dictionary-unreviewed |
| UNPC via OPUS (local shard) | 20,000 short formal/academic EN-AR sentences, gated from 56,284 candidates | Public domain with United Nations acknowledgement (Ziemski et al., LREC 2016) |
| Wikibooks "English Grammar" | 17 grammar reference lessons | CC BY-SA 4.0; Wikibooks contributors. "English in Use" rejected: archaic style |
| Aesop's Fables, Project Gutenberg #21 (Townsend translation) | 60 short graded-reading fables | Public domain |
| Open English WordNet 2025 (synset examples) | 9,893 examples for 6,841 v2 lemmas, stem-verified | CC BY 4.0 + Princeton WordNet attribution |
| Tatoeba | No new pairs: all 48,813 direct EN-AR pairs already used in v2 | CC BY 2.0 FR |
| Common Voice / LibriSpeech | No clips claimed; exact-text matching unverified / long-form only | CC0 / CC BY 4.0 |
| ConceptNet, wordfreq, SCOWL | Evaluated, skipped: noisy triples / NGSL already covers frequency / low learner value | — |
