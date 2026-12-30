# Diagnostic Prose Patterns

Items below should be deleted, replaced, quantified, or justified. The active
project writing contract, protected terminology, and project-specific
`style_profile.discouraged_phrases` take precedence.

This file covers field-agnostic stock vocabulary and prose patterns. Treat every
match as a diagnostic finding that requires contextual judgment, not as proof of
AI authorship or an automatic deletion rule. For field-foreign jargon,
unnecessary compound labels, sentence structure, and citation-safe revisions,
also apply [prose-and-citation-editing.md](prose-and-citation-editing.md).

## 1. Single Words

### Verbs

| Avoid | Prefer |
|---|---|
| delve | examine, investigate |
| utilize | use |
| leverage | use, apply, draw on |
| harness | use |
| navigate | address, handle |
| foster | encourage, produce |
| showcase | show, present |
| underscore | show, emphasize sparingly |
| bolster | support, strengthen |
| garner | receive, gather |
| embark | begin |
| unpack | explain, examine |
| endeavor | aim, work |
| elucidate | show, explain |
| substantiate | support |
| facilitate | enable, allow, or rewrite |
| exemplify | show, illustrate |
| conflates | confuses, treats as the same |
| entails | carries, involves |
| attained | reached, results from |
| reproduces (an effect or inequity) | repeats, extends |
| misreads (a figure or number) | mistakes ... for |
| collapses (X to Y) | reduces (X to Y) |

### Adjectives

Delete or quantify: crucial, pivotal, intricate, meticulous, vibrant, robust,
nuanced, multifaceted, comprehensive, paramount, imperative, indispensable,
noteworthy, novel, innovative, holistic, seamless, substantial, substantive,
major, dramatic. Several of these are field-native in some disciplines (see
Field-Native Exemptions below).

### Field-Native Exemptions

This exemption governs BOTH the verb table and the adjective list above. Some
of these words are ordinary register in a given discipline and appear in a
large share of that field's published papers. In water
resources and hydrology, for example, the verb "facilitate" and the adjectives
"robust" (a robust optimization algorithm, a statistically robust test),
"comprehensive", and "substantial" are used routinely and legitimately. In such
a field, treat these as a density check (flag only when one word appears many
times in a single section) rather than a per-occurrence rule. Record the exempt
list in the active project writing contract or style profile. Review the
multi-word stock phrases in §2 and §2a for their function and local density.

"novel" and "first" are permitted-but-hedged in BODY sections (Introduction,
Methods, Discussion, Conclusion) when they denote a genuine methodological or
model first, and only when fenced in the same or the next clause by a
knowledge-scope qualifier ("to the best of our knowledge, this is the first
study that ..."). An unfenced "novel"/"first" is still an overclaim. Results is
excluded from this list on purpose: a "novel"/"first" claim in a Results
paragraph is almost always a contribution claim rather than a finding, so move
it to the Introduction or Discussion. In the abstract, use a stricter but
venue-aware default: omit novelty or priority claims unless the claim is
necessary, scoped, and supported within the available space.

The fence is necessary, not sufficient: "to the best of our knowledge" lowers
the tone but does not establish the fact. Route every fenced novelty or
priority claim to the claim-evidence ledger and verify it against the relevant
literature; do not clear it on the qualifier string alone. A prior work existing
anywhere makes the claim false even when the qualifier precedes it.

"Significant" is allowed for statistical significance. It is not allowed as a
generic intensifier.

Avoid journalistic register (news-article diction): harder-hit, hidden cost,
staggering, eye-watering, a stark reminder. State the quantity or the mechanism
plainly instead (for example, *harder-hit* becomes *bears the larger loss*).

### Adverbs

Usually delete: undeniably, remarkably, notably, crucially, importantly,
ultimately, meticulously, markedly, substantially, considerably, obvious,
obviously.

Also delete when used as fillers (not when carrying technical content such as
*statistically significantly* or *spatially explicitly*): essentially,
fundamentally, inherently, particularly, specifically, effectively, largely,
broadly, generally, relatively (without a comparator), arguably.

### Redundant Qualifiers

Delete the qualifier — the noun already carries the meaning:

| Redundant | Use |
|---|---|
| completely unique | unique |
| absolutely essential | essential |
| totally novel | novel (and quantify why) |
| fully comprehensive | comprehensive (and quantify) |
| extremely critical | critical (and justify) |
| deeply concerning | concerning (and state the consequence) |
| highly significant | significant (with statistical evidence) |
| very important | (delete; if it matters, the sentence will show why) |

### Metaphorical Nouns

Avoid: tapestry, landscape as a metaphor, beacon, realm, interplay, synergy,
testament, paradigm, cornerstone.

## 2. Stock Phrases to Review

- "It is important to note that..."
- "It is worth noting that..."
- "In recent years..."
- "In today's world..."
- "plays a crucial role"
- "provides a comprehensive framework"
- "as mentioned above"
- "as established earlier"
- "beyond this"
- "in this regard"
- "with respect to this"
- "sheds light on"
- "a testament to"
- "the interplay between"
- "ever-evolving"
- "at the forefront"
- "moving forward"

## 2a. Content-Free Conclusions and Throat-Clearing Phrases

These phrases often add no information or repeat a function already performed
by the surrounding structure. Delete them or rewrite them as direct claims.

| Avoid | Prefer |
|---|---|
| in conclusion, / to conclude, | (delete — the sentence itself should be the conclusion) |
| in summary, / to summarise, | (delete or use a structured roadmap heading) |
| as discussed above / as we have seen / as established earlier | (delete; if needed, cite §X) |
| having explored / having considered | (delete or rewrite as a direct claim) |
| with that said / having said that / that being said | however, (or rewrite) |
| to that end / in light of this | (delete or name the specific reason) |
| the field of X has witnessed / has seen rapid growth | quantify: "publications grew from N to M, 20YY-20YY" |
| in the rapidly evolving landscape of X | (delete; usually meaningless) |
| paving the way for | "supports", "motivates", "suggests" |
| shedding light on | "shows", "indicates", "reveals" |
| this study aims to / sets out to / seeks to / endeavours to | "we test whether", "we estimate", "we show" |
| at the heart of / lies at the core of | "central to" (and only when justified) |

## 3. Weak Demonstratives

Flag subject-less openings such as:

- "This ensures..."
- "This enables..."
- "This allows..."

Replace "this" with the actual antecedent unless the previous sentence makes it
unmistakable.

## 4. Sentence Starters

Generally avoid:

- "Furthermore,"
- "Moreover,"
- "Additionally,"
- "Building on..."
- "Together,"
- "Taken together," / "These findings suggest/show..." / "These studies suggest/show..." (contextual synthesis-closer diagnostics via `PROSE012`; choose relation-matched wording instead of defaulting to one starter)
- repeated "By [verb]-ing, we..."

Style-dependent starters such as "Although", "Yet", "By contrast", "Therefore",
and "Thus" should follow journal and advisor preferences.

## 5. Structural Patterns

### Long Dash Overuse

Some journals allow long dashes and some advisors dislike them. The universal
rule is overuse: more than two long dashes in one paragraph usually signals
sloppy or stock prose. Follow the active project writing contract.

When the project provides a corpus-calibrated dash budget, use that baseline
rather than a whole-field mean. Prefer the target author's own first-author and
corresponding-author papers when deriving such a baseline.

### Adjective Stacks

Avoid noun piles such as "comprehensive robust multi-scale framework". Use one
adjective and a precise phrase.

### Colon Lists Inside Prose

Avoid "Three factors: (a)...". Integrate the list into the sentence or use a
proper list.

### Repetitive Openings

Three consecutive sentences beginning with "The" or "This" should be revised
unless the repetition is deliberate and clear.

### Participial Chains

Avoid paragraph openings such as "Building..., integrating..., and leveraging...".
Use direct claims.

### 5a. Second-Wave Syntactic and Rhetorical Patterns

Scientometric and stylometric audits (2024–2026) show that flagging single excess words ("delve", "tapestry", "pivotal", "meticulous") shifts models toward predictable syntactic skeletons. Review density of these shapes in context—never as proof of AI authorship:

- **Negative parallelism framing:** "It is not merely X; it is Y" or "not just A, but also B" used to manufacture depth without adding evidence. State the supported proposition directly unless refuting a documented misconception.
- **Dangling participial significance trailers:** ending a concrete factual sentence with ", highlighting the urgent need for ...", ", underscoring its pivotal role", or ", fostering deeper understanding". Delete the trailer or write a grounded finding/boundary clause.
- **Copula avoidance and symmetric tricolons:** replacing plain "is/has" with "serves as / stands as / boasts" alongside mechanical three-adjective pairs ("scalable, flexible, and robust") unsupported by distinct diagnostics.
- **Synonym cycling across locked constructs:** rotating "framework / architecture / system / tool" merely for surface variety confuses readers about whether different models or estimators are discussed; keep defined construct names stable.

### 5b. Cross-Disciplinary Ambiguous Everyday Modifiers

Everyday modifiers that evade acronym filters still confuse readers across fields. Clarify which sense applies at first use: `local` (locally hosted weights vs. county/basin scale), `conditioning` (prompt context vs. statistical conditional distribution), `calibration` (probability calibration vs. physical parameter calibration), and `agent` (LLM role persona vs. simulated decision entity).

### 5c. Chinese Academic Stock and Buzzword Diagnostics

For Traditional or Simplified Chinese manuscripts, flag and tighten high-frequency boilerplate: macro throat-clearing ("在當今快速…背景下" / "隨著…如火如荼"), hollow transition/closing fillers ("值得注意的是"、"綜上所述" / "總而言之"、"由此可見"、"提供了新的思路／視角"), rigid negative parallelism ("這不僅是…更是…"), business/internet buzzwords ("賦能／赋能"、"抓手"、"閉環／闭环"、"痛點／痛点"), and academic/grant clichés (zh-TW: "有鑑於此"、"日益受到重視"、"扮演關鍵角色"、"具重要學術價值與實務意涵"、"填補研究缺口"、"奠定堅實基礎"、"提供具體可行之建議"、"多面向"、"全方位"; zh-CN: "受到广泛关注"、"具有重要的理论意义和现实意义"、"填补了"、"奠定了坚实基础"、"提供理论依据和技术支撑"、"内在机理"、"多维度"、"助力"). Exempt fixed grant section headings (e.g. `## 研究意义`). Replace with specific comparisons, verified numbers, and domain-native verbs.

## 6. Overclaim Language

For inferred findings, avoid:

| Avoid | Prefer |
|---|---|
| confirms | is consistent with |
| proves | suggests |
| demonstrates | indicates |
| determines | shapes |
| controls | influences |
| ensures | tends to |
| eliminates | reduces |
| drives | contributes to |
| explains | may explain, is consistent with |

Use "significant" only with statistical evidence.

Reporting-frame exemption. "the results show/showed that ...", "the [model]
results showed that ...", and "results suggest/indicate that ..." are allowed
as neutral frames for introducing model or experiment output. The frame is not
the overclaim; the hedge belongs on the interpretation that follows the number.
Do not remap this frame automatically to "is consistent with." Apply the
claim-scope checks in [universal-integrity.md](universal-integrity.md).

## 7. Mechanistic Trigger Phrases

These phrases often invite reviewer pushback unless the method explicitly
supports them:

| Trigger phrase | Safer replacement |
|---|---|
| preferentially selected | more likely to |
| systematic bias | average difference of X |
| filter tightens | share changes from A to B |
| removed from the denominator | no longer included in the group |
| residual group | remaining group meeting criterion X |
| isolates the effect | focuses on, conditions on |
| hard-coded | specified in Methods |
| explains away | accounts for X of the gap |
| must, necessarily, invariably | tends to, on average, in N cases |

## 8. Detection Heuristic

For any suspicious sentence, ask:

1. Would a domain-expert PhD student write this?
2. Does removing the sentence lose information?
3. Are there too many adjectives before one noun?
4. Does the sentence use a metaphor where a technical term is needed?
5. Does every demonstrative have a clear antecedent?
