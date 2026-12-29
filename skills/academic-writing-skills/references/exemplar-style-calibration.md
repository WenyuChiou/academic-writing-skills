# Exemplar Style Calibration

Use 3–5 recent comparable papers to calibrate venue-appropriate structure, pacing, voice, and reader onboarding without copying prose, importing external facts, or overriding official journal rules.

## Purpose and Precedence

An exemplar style profile is a reusable, metadata-only structural reference saved beside a manuscript project at `.research/exemplar_style_profile.yml`. Never store project-specific profiles inside the reusable core skill.

Under the precedence hierarchy in [overlay-contract.md](overlay-contract.md), exemplar patterns are strictly subordinate advisory evidence:

| Priority | Source | Authority |
|---|---|---|
| 1–3 | Integrity/ethics, verified project facts, explicit user instructions | Binding; never altered by exemplars |
| 4 | Official venue guide and reporting standards | Overrides exemplars on format, length, sections, and references |
| 5 | Study-design checks | Determines required methods, validation, and uncertainty reporting |
| 6 | Domain conventions | Shared baseline norms ([field-writing-profiles.md](field-writing-profiles.md)) |
| 7 | Exemplar style profile (`exemplar_style_profile.yml`), alongside reviewer preferences | Advisory calibration for structure, rhythm, voice, and term onboarding |

When an exemplar paper contradicts the current official venue guide (for example, an older published layout or deprecated reference style), follow the official venue guide and record `overrides_exemplars: true` with the checked URL and date.

## Anti-Contamination Guardrails

Extract only **observable structural and rhetorical properties**: section order, heading style, Introduction move count, paragraph word-count band, sentence-length rhythm, citation-density notes, voice and hedging stance, figure/table caption norms, and assumed versus onboarded terms.

- **Never copy prose or distinctive phrasing:** record high-salience idioms, framing clauses, or signature wording from exemplars in `forbidden_copy_terms` so drafts do not echo them.
- **Never import exemplar facts:** do not carry over claims, datasets, sample sizes, thresholds, parameter values, performance numbers, or citations from exemplar papers unless independently verified for the current study.
- **Never store raw prose excerpts:** `exemplar_style_profile.yml` holds metadata and compact structural/numeric bands only—no copied paragraphs, abstracts, or full sentences.
- **Never overfit to statistical averages:** treat bands (such as `paragraph_words_range`) as diagnostic ranges, not hard targets that distort clarity, evidence order, or author voice.

## Two Input Paths

### Path 1: User-Supplied Exemplars

Ask for or accept 3–5 recent papers supplied by the user as PDF, DOCX, Markdown, or direct URLs (`discovery_mode: user_supplied`). Verify which parts are accessible before extracting style notes:

- Full text available: mark `access: user_supplied` (or `full_text_oa`).
- Partial text (for example, Introduction and Methods only): mark `access: partial` and note which sections were observed.
- Abstract only: mark `access: abstract_only`; **never** claim to have extracted section order, paragraph rhythm, voice, caption norms, or body term onboarding from an abstract alone.

If the user supplies 1–2 papers, keep them and offer to supplement up to 3–5 using Path 2 (`discovery_mode: mixed`).

### Path 2: Proactive Open-Access Discovery

When the user supplies no exemplars or fewer than 3, proactively search publicly available scholarly sources using whichever search tools or skills are available in the session—such as OpenAlex, arXiv, Europe PMC, PubMed, bioRxiv/medRxiv, Semantic Scholar, or general web search (`discovery_mode: proactive_oa_search`).

- **Access integrity:** never bypass paywalls, CAPTCHAs, login gates, or anti-bot protections. If a paper is closed-access and only its abstract is publicly readable, mark `access: abstract_only` honestly rather than inferring body style.
- **Selection preferences (in order):** (1) same `target_venue` and `article_type`, (2) published within the last 3–5 years, (3) matching study design, (4) full-text open access (`access: full_text_oa`).
- **Confirm before locking:** present 3–5 candidate papers with venue, year, access level, `venue_match`, and a one-line rationale so the user can confirm, drop, or swap candidates before setting `status: confirmed`. If the user explicitly asks to draft immediately without waiting, proceed with `status: inferred_unconfirmed` and label the profile provisional in notes outside the manuscript.
- **Honest fallback when exact venue OA papers are unavailable:** broaden to closely related open-access venues and mark `venue_match: adjacent` on those entries; pair them with the official venue guide (if accessible) and the matching section of [field-writing-profiles.md](field-writing-profiles.md). State clearly which venue norms remain unverified.

## Reusable Profile Schema

Save the project profile at `.research/exemplar_style_profile.yml` using metadata and compact structural/numeric bands only:

```yaml
schema_version: 1
target_venue: "Journal or Conference Name"
article_type: "Research Article"
venue_guide_checked:
  url: "https://example.org/author-guidelines"
  checked_date: "YYYY-MM-DD"
  overrides_exemplars: true
status: confirmed                  # confirmed | inferred_unconfirmed
discovery_mode: proactive_oa_search # user_supplied | proactive_oa_search | mixed
exemplars:
  - title: "Short verified article title"
    authors_short: "FirstAuthor et al."
    year: 2025
    venue: "Journal or Conference Name"
    doi_or_url: "https://doi.org/10.xxxx/xxxxx"
    access: full_text_oa           # full_text_oa | user_supplied | partial | abstract_only
    venue_match: exact             # exact | adjacent
    why_selected: "Same venue, article type, and study design"
style_bands:
  section_order: ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusions"]
  heading_style: "numbered sentence case"
  intro_move_count: "4 moves"
  paragraph_words_range: "120-210"
  sentence_rhythm: "mean 18-24w; varied short pivots"
  citation_style_notes: "parenthetical author-year; clustered after synthesis"
  voice_and_stance: "active first-person plural; hedged causal claims"
  figure_table_norms: "standalone captions with units and n"
  assumed_terms: []
  onboarded_terms: []
forbidden_copy_terms: []
```

Keep `style_bands` concise and free of raw prose excerpts. Use `forbidden_copy_terms` for distinctive exemplar phrases, titles, or framing formulas that must not reappear verbatim in the draft.

## Cross-Checking Audience and Envelope Wiring

- **Audience alignment:** cross-check `style_bands.assumed_terms` and `style_bands.onboarded_terms` against `knows` and `does_not_know` in [audience-contract.md](audience-contract.md). When an exemplar leaves a term undefined because its readers share a specialty, still explain that term if the current project's declared `does_not_know` list flags it—the author's audience record governs reader onboarding.
- **Project state reference:** record a relative POSIX path inside `manuscript_state.json` via `"exemplar_style_profile": ".research/exemplar_style_profile.yml"` (resolved safely relative to the state file's directory; symlinks, traversal, and absolute paths in state are rejected).
- **Scoped context envelope:** pass `--exemplar-profile <path>` (or rely on `state["exemplar_style_profile"]`) to `scripts/build_context_envelope.py`. The script validates the file safely without adding third-party dependencies and injects a compact `EXEMPLAR STYLE:` summary line (target venue, `status`, `venue_guide_checked`, compact `style_bands`, `abstract_only` warning count when applicable, and `forbidden_copy_terms` count only) plus an `audience.does_not_know` onboarding reminder into the envelope header and `envelope_inputs_sha256`.
- **Review handoff:** when a profile is supplied during `paper-review`, verify that the draft obeys official-venue-over-exemplar precedence, keeps `does_not_know` terms onboarded at first use, and avoids echoing exemplar phrasing.
