# Audience & Reading-Budget Contract

Define who reads the artifact before choosing framing, explanatory depth, terminology budget, or figure density. Keep one shared audience record across topic scoping, design, writing, figures, peer review, and talks.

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

- Skip on single-sentence or grammar-only edits.
- Infer from an existing Venue Profile when present and state the inferred reader in one line instead of asking.
- Ask one concise question only when two plausible readers would produce materially different structure or prose.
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

## Cross-Skill Handoff

- `gap-to-topic` records who must be convinced (`primary`, `decision`).
- `research-design-helper` records the evidence that reader requires.
- `academic-writing-skills` and `technical-visual-explainer` read `audience` without re-asking.
- `paper-review` outputs `READER:` in its memo header and calibrates critique accordingly.
- `research-talk-coach` adapts only when the talk audience differs from the manuscript audience.
