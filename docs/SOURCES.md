# Data sources and licensing

Keep every source in its own license-separated shard with source, license, and
attribution fields populated. Never merge share-alike/GPL data invisibly into a
proprietary corpus.

## Recommended

| Source | Use | License | Notes |
| --- | --- | --- | --- |
| United Nations Parallel Corpus (UNPC) via OPUS | Bulk authentic EN–AR sentences (~18.5M aligned lines) | Public domain with United Nations acknowledgement | Formal/legal domain; filter fragments, boilerplate, duplicates, length ratio. Download: https://object.pouta.csc.fi/OPUS-UNPC/v1.0/moses/ar-en.txt.zip (~2.0 GB) |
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

There is no legally clean open dataset with 1M distinct English words each
carrying a reliable Arabic translation. Combined open dictionaries plausibly
yield ~100k–150k headwords with Arabic equivalents. Beyond that, options are:

1. Machine-translate remaining lemmas and label them
   `machine_translated_unverified` with confidence scores.
2. Human-review in frequency order (most useful words first).
3. License a commercial dictionary.

The public counter must show these categories separately.
