# Field Writing Profiles

## Contents

1. How to use a profile
2. The shared spine
3. Computer science and machine learning
4. Water resources and hydrology
5. Any other field: fill in a profile
6. Sources and limits

## How to Use a Profile

A profile says what readers in a field look for and in what order. Pick one by the paper's intended readers, not by its topic or its tools. The same study is written one way for its own field and another way for a journal in a different field. When a paper crosses fields, choose one main readership, use that profile's order, and explain the other field's terms at first use. How to choose the readers, and what to change for them, is in [audience-contract.md](audience-contract.md).

Venue instructions and the author's decisions override a profile. Items below are questions to ask, not findings to invent. When the study lacks something, say so or list it as a limitation; never write as if it existed.

## The Shared Spine

Every field needs these moves. Only their names and proportions differ.

1. A specific situation the reader recognizes.
2. A tension: something falls short, two aims conflict, or evidence contradicts a common assumption that is cited.
3. The response, stated in one or two sentences.
4. Evidence, with the comparison that makes it meaningful.
5. What it means, and where it stops being true.

A reader who sees only the title, Abstract, first figure, main result display, and their captions should be able to recover this spine.

## Computer Science and Machine Learning

### What the reader decides early

What is new, whether it works against fair baselines, and why it works. State the contribution explicitly in two or three sentences in the Abstract and Introduction. One new name is usually enough; every extra coined term is a cost to the reader.

A study that builds no system or algorithm, such as a study of people, records, or an existing tool, can still serve these readers. Open with a choice they make when they design or test a system, and state what the evidence tells them about it. Say plainly that no system was built. Write Methods, evidence, and displays from the matching design in [study-design-adapters.md](study-design-adapters.md): who or what was studied, how it was selected, and how it was measured and analyzed. The algorithm, baseline, and ablation items below do not apply. Tell the author to check that the venue accepts this kind of study.

### Section jobs

- **Introduction:** problem, tension, the idea, and the main evidence. Leave versions, tools, and hyperparameters to the method section.
- **Related work:** group by the question each line of work answers, and end each group with the difference that matters here. It can come before the conclusion when it would interrupt the path from motivation to method; bring it forward when readers need it to understand the problem.
- **Method:** lead with the study purpose or question served, then present the simplest complete version and variants. Give the input, operation, and output of each step. Add pseudocode when words are ambiguous.
- **Experiments:** setup, main comparison, then ablations. Each experiment opens with the question it answers. Most experiments should support the core claim.
- **Limitations:** show failure cases and the conditions under which the claim was not tested.

### Evidence questions

- Are baselines tuned with comparable effort, data, and compute?
- Is the split free of leakage, and was the test set used for any choice?
- Is variation across seeds or runs reported, and is a gain larger than that variation?
- Does an ablation isolate the component credited with the gain?
- Do claims about efficiency report hardware, batch size, and the measured quantity?
- For language models: exact model version, prompts, sampling settings, and possible training-data contamination?

### Displays

One simple figure for the core idea, one main results table, ablations grouped by question, and concrete examples of inputs and outputs, including failures.

### Common breaks after revision

A baseline is added to the table but not to the setup; the headline gain changes in the table but not in the Abstract; a component is renamed in the method but not in the ablation; a contribution bullet survives after its experiment moves to the appendix.

## Water Resources and Hydrology

### What the reader decides early

Which water question is addressed, where and at what scale, whether the data and model can support the answer, and what transfers beyond the case. "This basin has not been studied" is not a gap on its own; say what the case can reveal.

### Section jobs

- **Introduction:** the water problem, what current understanding or models cannot explain or decide, and the question. Introduce a method as the way to answer a water question, not as the reason for the paper.
- **Study area and data:** only the features that affect the design or interpretation: climate, regulation, land use, record length, gauge density, gaps, and data processing.
- **Methods:** lead with the water question each step serves before walking through forcing, structure, parameters, calibration, and evaluation in the order in which information moves. Keep conceptual assumptions apart from numerical choices.
- **Results:** agreement with observations first, then the behavior that answers the question, then sensitivity.
- **Discussion:** physical or behavioral explanation, alternatives, comparison with other basins, and the consequence for prediction or management.

### Evidence questions

- Is the evaluation period or basin independent of calibration, and does it include the wet, dry, or changed conditions the claim concerns?
- Are skill scores shown beside a meaningful benchmark, such as climatology, persistence, or an existing model? A score has no universal pass mark.
- Does one aggregate score hide poor low flows, peaks, or timing?
- Are uncertainties in forcing, observations, parameters, and structure kept distinct, and carried into the conclusion?
- Do units, time step, spatial support, and the sign of fluxes agree in text, equations, and displays? Does the water balance close, or is the residual reported?
- Are calibration, validation, scenario, and forecast used in their exact senses?
- For management claims: whose decision, under which constraint, and compared with what baseline?

### Displays

A map that shows only what the analysis uses, a framework figure, observed and simulated hydrographs with precipitation, an evaluation display beyond one score, and a result display tied to the question.

### Common breaks after revision

The study period changes in the data section but not in captions; a recalibrated score is updated in Results but not in the Abstract; a scenario is dropped but still discussed; "prediction" replaces "simulation" during language polishing and strengthens the claim.

## Any Other Field: Fill In a Profile

Ask the author, or infer from two or three papers they supply from the target venue, and mark inferred entries as unconfirmed. Save the result as a project overlay under [overlay-contract.md](overlay-contract.md) so that it stays separate from the shared rules. When neither is possible, use the shared spine and the readers table in [audience-contract.md](audience-contract.md), and tell the author that the format and conventions are unchecked.

```yaml
field:
main_readers:            # who decides whether the paper matters
early_decision:          # what they want to know in the first page
section_order:           # headings the venue actually uses, and the job of each
accepted_evidence:       # what counts as support here
usual_comparison:        # baseline, control, prior theory, counterexample
uncertainty_norm:        # intervals, seeds, saturation, proof assumptions
terms_to_explain:        # borrowed or ambiguous terms
must_have_displays:
common_overclaims:
source_of_each_entry:    # author, venue page, or named example paper
```

Humanities and qualitative work may order sections by argument rather than by method and result. Theory papers may have no data. Keep the shared spine and drop the parts that do not apply. Design-specific evidence checks are in [study-design-adapters.md](study-design-adapters.md).

## Sources and Limits

The computer science profile adapts points from Zhuang Liu's [Writing Guide](https://github.com/zlab-princeton-internal/writing-guide) (Zhuang Liu Lab, Princeton University), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The points were selected, reworded, and combined with this skill's evidence rules; the guide's author has not endorsed this version. His guide also recommends asking a model for suggestions rather than letting it edit the paper directly; offer that mode when the author prefers it.

The water profile is this project's own working checklist. Neither profile is a venue requirement or a promise of acceptance.
