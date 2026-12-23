# v2.7.0 structure, after-edit, and figure checks (2026-12-23)

The held-out material and answer key are invented and were written by an agent that had not seen the repository. The published papers are public arXiv and PubMed Central texts; none is stored here.

## What was tested

| Test | Material | Result |
|---|---|---|
| Pattern cues, first version | 12 broken and 8 sound before/after pairs, held out (English, Traditional and Simplified Chinese) | A cue on 1 of 12 broken pairs and on 2 of 8 sound pairs |
| Reread list, added because of that result | 4 held-out manuscripts of 28-33 sentences with 11 known dependents outside the edited paragraph; the list was not adjusted on these | 8 of 11 dependents listed (at most 10 sentences per edited paragraph) |
| Skill v2.6.0 against v2.7.0 | 6 local-edit tasks (4 with dependents, 2 without), two runs per version, same model | No difference: every run reported 11 of 11 dependents and raised no false problem on the 2 controls |

## Published papers

Text was extracted from PDFs (BERT, ConvNeXt, EA-LSTM) and from PMC XML (Global prediction of extreme floods in ungauged watersheds). Figures and equations were not checked.

| Check | v2.6.0 | v2.7.0 |
|---|---|---|
| False "citation has no reference" blockers, BERT (ACL style) | 43 | 1, caused by a damaged accent in the PDF text |
| Same, EA-LSTM (Copernicus style) | 9 | 2, both from words read as part of the author name |
| Same, ConvNeXt (numeric style) | 0 | 0 |

Comparing arXiv v1 with v2 of the EA-LSTM paper (1907.08456): the authors changed "three clear clusters" to "four clear clusters", and "the three UMAP clusters" remained in the same paragraph. The first v2.7.0 script did not flag it; a reviewing agent did. The count check was then added and now locates it, so this case is a fix, not a held-out success. Of the other four cues on that pair, the reviewer judged one worth reading and three noise from PDF sentence splits. Nine of the first ten reread entries were noise. The reread list suits a local edit better than a whole-paper revision.

One agent per paper used the structure review. Each reported four problems with quotations. The quotations used in public summaries were checked against the text; the judgments were not reviewed by the papers' authors or a human expert. The ConvNeXt review is weak independent evidence because the computer science profile adapts a guide by that paper's first author.

An independent audit agent reported 14 defects in the existing tools. The fixes and their tests are in `tests/test_v270_audit_fixes.py`.

## Outline-to-paragraph guide

Two agents, one in English and one in Traditional Chinese, wrote an Introduction paragraph and a Results section from the same invented brief. Both listed one line per paragraph, grouped earlier work by kind, explained Figure 3 only once, stated only the difference when Figure 4 appeared, and closed on the question. Both reported that the older worked example in the Results guide was too dense and that the guide did not say what to do when an outline was already agreed; both points were fixed afterward. There was no comparison with the previous version and no human rating.

## Whole revision journey

One agent played a researcher from outline to review on an invented English paper: draft, language polish, a rename in Results only, a paraphrase, replaced data, then a review. Old years, values, and a model name stayed in other sections until the review, because nothing carried unfinished items between requests. The revision guide and the extra script cues were written from this run.

A second agent repeated the journey with a new invented paper in Traditional Chinese. By its own search, it listed 6 of 6 leftover names after the rename and 12 of 13 stale places after the data change, and no old name or value remained once the list was applied. The review still found faults the earlier steps should have caught: one proposed wording assumed that new schools were randomized, and the new group name was not explained at first use. The guide now covers both; that revised wording was not tested again. The counts are the agent's self-check, and the two runs differ in paper and language, so they are not a controlled comparison.

## What this means

- The self-written cases in `evals/revision_coherence_cases.json` all pass, but they were written alongside the patterns. They do not indicate recall on real edits; the first row does.
- The reread list missed one changed ordinal reference and two statements whose link needed arithmetic or background knowledge (a sixteen-year record split into eight and eight; a drought before the new start date). A reviewer still has to read the manuscript.
- The version comparison used short manuscripts and a strong model. It shows no measured gain in editing quality. Longer manuscripts and other models were not compared.
- Not tested: whether papers written with the field profiles are better, acceptance outcomes, native-speaker review of the Simplified Chinese text, or publisher acceptance of figures.
