# Audience & Reading-Budget Contract

Define who reads the artifact before choosing framing, explanatory depth, terminology budget, or figure density. Keep one shared audience record across topic scoping, design, writing, figures, peer review, and talks.

## Choose the Readers Before Writing

What a study is about and who reads it are two separate choices. A study in one field may go to a journal in another field, to a journal that spans several fields, or to people who will act on it. The readers decide how it is written; the topic does not. This holds for every field and every kind of paper.

Before drafting or revising the content of any passage, even one paragraph, state the readers in one line:

> Readers: [who]. They know [what]. They do not know [what]. After reading they should be able to [understand, judge, use, or decide what].

Find this from the author first, then from the journal's aims and scope and two or three recent articles in it: how they open, which terms they define, and which they leave undefined. Mark a guess as a guess. When no journal has been chosen, write for an informed researcher outside the study's specialty, and say so. When the paper has two groups of readers, choose the one that decides whether it is accepted, then make sure the other can follow the title, Abstract, Introduction, and main result.

| The readers | Write it this way |
|---|---|
| Share the topic and the methods | Short background; go quickly to the difference from the closest work |
| Know the methods, not the topic | Give only the topic facts needed to follow the design and judge the result; say what this problem shows about the method |
| Know the topic, not the methods | Open with the topic's question; explain each method by what goes in, what it does, and what comes out; leave the rest to Methods or a supplement |
| Come from several fields | Open with a situation all of them recognize; let no necessary step depend on one field's training |
| Will act on the result | Lead with the decision; say for whom, under which conditions, and where the advice stops |

**Decide each unfamiliar term.** Keep it if these readers use it. Explain it in the same sentence at first use if they need it later. Replace it with plain words if it appears once. Cut it if nothing depends on it. Watch for words that these readers use in another sense, such as *model*, *control*, *bias*, *significant*, *sensitivity*, or *validation*; say which sense is meant. Explain by what the thing does, not by an analogy that changes its meaning.

**State the contribution to these readers honestly.** Say what they gain: a new idea, a harder test, a new kind of evidence, or a result they can use. If the study offers nothing to their field yet, tell the author; the journal may be the wrong one. Do not invent novelty to fit it. Check whether the result changes the choice these readers make. If the same option does better in every group, a smaller advantage in one group is not by itself a reason to choose differently there; say so.

**One finding, three groups of readers.** The study is invented. The facts are the same each time: 40 clinics volunteered to send reminders, missed appointments fell from 18% to 12%, and a missed slot stays empty.

| Readers | Text |
|---|---|
| Same field | "Missed appointments fell from 18% to 12% in the 40 clinics that sent reminders. Because the clinics volunteered, their own characteristics may explain part of the difference." |
| Know the methods, not the topic | "A missed appointment leaves a slot empty, so we use its rate as the outcome. The rate fell from 18% to 12% in 40 clinics that sent reminders. The clinics volunteered, and those that volunteer may differ from others, so the fall cannot be credited to the reminders alone." |
| Several fields | "When a patient misses an appointment, the slot stays empty. In 40 clinics that sent reminders, missed appointments fell from 18 to 12 in every 100. The clinics had volunteered, so we cannot tell how much of the fall the reminders caused." |

The order and the explanation change. The numbers and the limit do not.

**Explaining is not adding.** If the source only implies something, such as the direction of an effect or what the comparison group did, keep its wording in the text and ask the author beside it. Do not state the inference as a finding, even with a note.

**Check as that reader.** Read the title, Abstract, Introduction, and main display as someone from the chosen group, and list every term or step that needs knowledge they lack. Can they say what was studied, why it matters to them, what is new, and how far to trust it? This is a simulation; for a real answer, ask someone from that field.

## Canonical Record (Optional YAML / Frontmatter)

```yaml
audience:
  primary: desk_editor | specialist_reviewer | cross_field | grant_panel | thesis_committee | policy_practitioner
  secondary: null            # at most one
  decision: "what decision the reader makes after reading"
  budget: "90s | 10min | full read"
  knows: []
  does_not_know: []
  likely_misreading: ""
  source: user | venue_profile | inferred
```

## Zero-Ceremony Rules

- Skip on grammar-only edits, and on single-sentence edits that change no term or explanation.
- Otherwise state the readers in one line, even for one paragraph. State them once per project, and again only when the journal or readership changes.
- Infer from an existing Venue Profile when present and state the inferred reader in one line instead of asking.
- Ask one concise question only when two plausible readers would produce materially different structure or prose. If the author wants the text without questions, use the likelier readers and mark the guess in the notes beside the text, not in the paper.
- Persist to state only when the project already maintains `.research/` or `manuscript_state.json`.
- **Hard invariant:** audience changes ordering, explanation depth, and numeric salience—never facts, numbers, citation support, causal strength, or stated limitations.

## Six Reader Archetypes (Defaults — Venue Instructions Take Precedence)

| Archetype | Opening Hook | Term Budget | Numeric Salience & Display Split | Figure / Caption | Claims & Limitations |
|---|---|---|---|---|---|
| `desk_editor` | First 2 sentences state the problem and what understanding shifts | Abstract: `<= 2` new terms and `<= 2` acronyms | 1–2 decisive numbers in prose; rest in table/SM | Fig. 1 stands alone for the main conclusion | 1-sentence claim + scope boundary; keep core limit visible |
| `specialist_reviewer` | Name closest prior work and exact boundary difference | Precise field terminology permitted | Effect sizes, intervals, `n`, and comparators complete; full matrices in tables/SM | Show `n`, error-bar definition, and statistical test | Confront strongest alternative explanation and exclusion evidence |
| `cross_field` | Concrete phenomenon or decision before method labels | `<= 1` new concept per paragraph; disambiguate everyday terms (`local`, `agent`, `calibration`) | Pair every headline number with a comparator | Explain encoding and what "higher" means | Distinguish modeled output from observed reality |
| `grant_panel` | Page-1 opening covers problem, gap, testable aim, and why now *(NSTC / NSFC / NSF / NIH)* | Accessible to non-specialist panel members | Highlight feasibility numbers: pilot data, sample, timeline | One overview diagram linking aim → method → output | Frame claims as falsifiable aims; pair risks with fallbacks |
| `thesis_committee` | State research question and chapter-to-chapter link | Full formal definitions retained | Keep derivation and full sensitivity detail | Complete captions linked to text/appendices | Answer every question explicitly with boundary conditions |
| `policy_practitioner` | Lead with the concrete decision and actionable tradeoff | Everyday language + compact glossary | Translate metrics into counts, costs, or frequency | Annotate decision thresholds directly | Name settings where guidance does **not** apply |

## Funder Profile Note (Lightweight Grant Mapping)

For grant proposals (`grant_panel`), reuse `audience-contract.md` alongside a brief funder mapping (section page limits, significance vs. feasibility weighting, preliminary-data expectation) for NSTC, NSFC, NSF, or NIH. Do not fabricate agency rules or budget forms; verify live RFP requirements directly.

## Active Reader Guidance Across Sections

Keep the declared `audience` active after planning, not as a static header line:

- **Prerequisite onboarding check:** confirm every term in `does_not_know` (and any borrowed guest term) is explained at or before its first use in the body, and re-onboarded at standalone entry boundaries (Abstract, figure/table captions, and Supplementary Material) where a reader may start cold.
- **Mid-paper audience drift check:** compare the Abstract, Results, and Discussion against the declared `primary` archetype's term budget, numeric salience, and framing. Flag silent shifts into specialist shorthand or overloaded parenthetical numbers that break the reading budget.
- **Exemplar cross-check:** when calibrating style from comparable articles via [exemplar-style-calibration.md](exemplar-style-calibration.md), cross-check `style_bands.assumed_terms` and `style_bands.onboarded_terms` against `knows` and `does_not_know`. Never drop an explanation required by `does_not_know` merely because a specialist exemplar leaves that term undefined, and never let exemplars alter facts or official venue rules.

## Cross-Skill Handoff

- `gap-to-topic` records who must be convinced (`primary`, `decision`).
- `research-design-helper` records the evidence that reader requires.
- `academic-writing-skills` and `technical-visual-explainer` read `audience` without re-asking.
- `paper-review` outputs `READER:` in its memo header and calibrates critique accordingly.
- `research-talk-coach` adapts only when the talk audience differs from the manuscript audience.
