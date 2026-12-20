# Fluentpath learning database v2 — quality report

Overall quality is the priority: core records must pass explicit gates; uncertain records are quarantined.

## Benchmark (honest comparison)

- elkhawagaenglish.com displayed **+1,250 words with pronunciation** on 2026-12-20 (also +5,500 questions/exercises, 75 listening dialogues, 50 reading episodes, +100 grammar rules).
- Fluentpath v1: **2,600** words/phrases. V2 core: **4230**; v2 main (core+extended): **9618**. No benchmark content was copied or scraped.

## Counts

- Words: core 4230, extended 5388, quarantine 695
- Sentences: core 24167, extended 19527, quarantine 310, legacy unmatched quarantine 8
- Words with examples: 4891; with IPA: 9404; synonyms: 7912; antonyms: 1942; collocations: 1761
- Sentences with licensed human audio: 13390 (13419 clips); other audio is on-demand TTS metadata only.

## Coverage matrix

| Level | Words | Core words | Example % | IPA % | Sentences | Core sentences |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 1026 | 944 | 93.76 | 99.81 | 19379 | 11606 |
| A2 | 1193 | 937 | 80.47 | 99.92 | 17426 | 9573 |
| B1 | 2775 | 1346 | 52.9 | 99.64 | 4871 | 2517 |
| B2 | 2968 | 969 | 42.69 | 97.88 | 2018 | 471 |
| C1 | 866 | 27 | 18.36 | 94.0 | 0 | 0 |
| C2 | 790 | 7 | 9.49 | 89.11 | 0 | 0 |

## Quality gates

- **core_word**: Core spine (curated/NGSL/CEFR A1-B2/top academic-business-work) + Arabic gloss quality >=70 + linked natural example + POS + IPA (or phrase/curated).
- **extended_word**: Useful profile/list/corpus vocabulary with readable Arabic gloss >=55; may lack example/IPA and is not presented as core.
- **quarantine**: Missing/ambiguous Arabic gloss, weak provenance, or failed sentence gate; separate shards, review_status set.
- **core_sentence**: Direct Tatoeba EN-AR pair, <=12 words, quality >=78, Arabic script present, no URL/long-number/repetitive filler.
- **extended_sentence**: Direct Tatoeba pair up to 20 words passing minimum gate.

## Sampled QA

Deterministic stratified sample by level is stored in `data/manifests/quality-v2.json`.
Manual review findings and error rate are recorded below after inspection; heuristic flags alone are not treated as proof.

### Manual QA (to be completed after build inspection)

- Status: pending manual inspection of the stratified sample.

## Known gaps

- Arabic glosses are curated only for a small core; FreeDict/AWN senses remain unreviewed and can choose a non-primary sense.
- Sentence levels/topics and some word levels are heuristic estimates, not certified CEFR.
- Tatoeba is community-contributed; direct pairs and quality gates reduce but do not eliminate translation errors.
- Human audio exists only where Tatoeba metadata gives an explicit reusable license; all other audio is on-demand TTS cache metadata, not stored clips.
- Legacy unmatched sentences remain provenance-unverified and publishable=false.
