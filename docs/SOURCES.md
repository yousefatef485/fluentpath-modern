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
