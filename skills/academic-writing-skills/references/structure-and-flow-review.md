# Structure, Flow, and After-Edit Review

## Contents

1. Choose the part that applies
2. After-edit ripple check
3. Deep structure review
4. Flow in English, Chinese, and other languages
5. Report

## Choose the Part That Applies

- **Any edit that changes content, order, or a connective**, even inside one paragraph: run the after-edit ripple check.
- **A section, a full draft, or a request about logic, structure, or flow:** run the deep structure review, then the ripple check on whatever is changed.
- **A pure grammar or punctuation fix:** neither. Keep the local check.

Reading scope is wider than editing scope. Read whatever the check needs; change only what the author asked for, and report the rest.

## After-Edit Ripple Check

A revised paragraph can be better on its own and still break the paper, because other text depended on the old wording. Work in this order.

### Before editing: record what the passage carries

Write four short notes for yourself, using the full manuscript when it is available:

1. **Receives:** what the reader has just been told and is expecting here.
2. **Delivers:** the claim, definition, number, distinction, or question that later text uses.
3. **Pointed at by:** later phrases that refer back here, such as "these two constraints", "the former", "as noted above", a section number, or a research question label.
4. **Relation:** how each sentence leads to the next: contrast, result, example, condition, or sequence.

### After editing: follow the four notes

1. Read the previous paragraph, the edited paragraph, and the next paragraph as one passage. The next paragraph's opening must still have something to refer to.
2. For every connective kept or added, say the two statements and the relation in plain words. If "therefore" no longer follows from the sentence before it, restore the missing premise or change the relation. Never repair a gap by adding a connective.
3. Search the manuscript for each item under **Delivers**. A changed number, term, group name, definition, or claim strength must agree in the Abstract, Introduction, Results, captions, and Conclusion.
4. Check announced counts and order. "Three contributions" needs three; a roadmap must match the actual sections.
5. Check that the edit did not add a sentence the paper already contains elsewhere.
6. Read the final version once from the preceding heading to the next heading, at normal speed. Repair the smallest obstruction, then repeat this step for the changed place only.

Save a copy before editing (see [revising-across-requests.md](revising-across-requests.md#keep-the-version-before-the-edit)); without it there is nothing to compare. Then locate candidates:

```bash
python scripts/audit_revision_coherence.py compare before.docx after.docx
```

It reads `.docx`, `.tex`, `.md`, and `.txt`. Pass whole manuscripts, not only the edited paragraph; a stale number elsewhere is invisible otherwise. For LaTeX give the main file; included files are read with it. Table cells, captions, displayed equations, and references are compared too, but figure images are not. The output has two parts. The **reread list** names unchanged sentences most likely to depend on each edited paragraph: read every one against the edit and decide whether it still agrees. The `COHER` cues recognize only a few patterns and miss most changes of meaning, such as a dropped condition or a stronger claim. `REREAD_REQUIRED` means that no pattern matched, not that the edit is safe, and the list is ranked by shared words, so a dependency phrased differently can still be missing. The script never replaces steps 1–6.

### When a dependency lies outside the permitted edit

Do not edit it silently and do not leave it unmentioned. Report the location, the sentence, why it no longer agrees, and a proposed replacement. If the local edit would leave the paper contradictory until that sentence changes, say so before delivering.

### Example

**Before:** "Gauges in the upper basin are sparse, and most records stop in 2010. // These two constraints motivate a transfer-learning approach."

**Local edit:** the first paragraph is shortened to "Gauges in the upper basin are sparse."

**What breaks:** the next paragraph still says "These two constraints". The second constraint was also the only reason given for not training on local records.

**Repair:** keep the second constraint, or, if the author really wants it removed, change the next opening to "This sparsity motivates" and check whether the Methods still rely on the short record. Adding "Therefore" would hide the gap.

## Deep Structure Review

Finish these readings before polishing sentences. Fluent sentences in the wrong order cost the author more time than rough sentences in the right one.

Get the skeleton, or build it by hand when scripts are unavailable:

```bash
python scripts/audit_revision_coherence.py outline manuscript.docx
```

### Reading 1: The spine

State the paper in five sentences, using only what the manuscript says:

1. What was the situation, and why does it matter to this readership?
2. What tension or unanswered question makes the current situation unsatisfactory?
3. What did the authors do about it?
4. What did they find, at the strength the evidence allows?
5. What can the reader now do or believe that they could not before?

If one cannot be written, that is the main structural problem; report it before anything else. If two different answers appear in different sections, the paper changes its question midway. A real tension comes from evidence or cited work. Do not manufacture one.

### Reading 2: Promise and delivery

Make one row per contribution, question, or hypothesis:

| Promised in the Introduction | Method that can answer it | Where the result is | Answer in one sentence | Same answer in the Conclusion and Abstract? |
|---|---|---|---|---|

An empty cell is a missing link. A result with no promise is either an unannounced contribution or a side analysis that belongs in the supplement. Most of the main-text evidence should serve the core claims.

### Reading 3: Paragraph outline

Write one short sentence for what each paragraph does, not what it is about. Then read only that list.

- Cannot summarize it in one sentence: it does two jobs; split it, or move one job.
- Two paragraphs with the same sentence: merge them, or state the difference.
- Swapping two neighbors changes nothing: the order has no logic yet; find the principle that orders them.
- The opening sentence differs from your summary: the main point is buried.
- A paragraph uses something the reader meets only later: move the definition or the paragraph.
- Narrative subject drifts from the study to a dataset or tool encyclopedia, or Methods/Data gives background specs before stating the component's role: restore the study's question or decision as the subject and move role ahead of provenance.

### Reading 4: Seams

At each paragraph and section boundary, ask what question the reader has at the end of the first part, and whether the next part takes it up. Test one level at a time: sentence to sentence, paragraph to paragraph, section to section. A boundary that needs a long transition sentence usually has a wrong order or a missing step.

### Reading 5: Proportion and depth

Compare the length of each section with its importance. The core contribution should not be shorter than the background. Look for method detail in the Introduction, first-time definitions in Results, interpretation that never returns to the opening problem, and a Conclusion that only repeats the Abstract instead of adding what the findings mean and where they stop. Compare each sentence that points to an appendix or supplement with what that part actually says: "consistent results are in the appendix" must not hide an exception. Check every cross-reference the same way: the target must exist and must support the sentence that cites it.

### Decide the order of repair

Repair in this order: spine, promise and delivery, paragraph order, seams, sentences. State each structural finding as location, what the reader experiences, why, and the smallest change that fixes it. Reordering or cutting sections is the author's decision; propose it with a revised outline first.

## Flow in English, Chinese, and Other Languages

Review the text in its own language. Do not translate it into English to judge its flow.

**Ten principles that hold in any language.** Use them as questions, not as rules to enforce on wording.

1. One paragraph does one job, and its opening tells the reader which.
2. Start from what the reader already knows; add the new point after it.
3. Every connective names a relation you can state in plain words. If you cannot, the gap is in the argument.
4. A claim is no stronger than its evidence, and its conditions travel with it into the Abstract and Conclusion.
5. One concept, one term. Variation for style reads as a second concept.
6. Explain a term, symbol, or abbreviation where it is first needed.
7. A number needs a unit, a comparison, and a range or sample.
8. Deliver exactly what was promised: the same number of contributions, questions, and steps, in the same order.
9. After changing one place, reread what depended on it.
10. A figure or table can be understood from its caption, and the text says what to notice in it.

**Points to check by language.** Starting questions only; a fluent reader decides.

| Language | Check |
|---|---|
| Japanese | One sentence-ending style throughout; the omitted subject is recoverable; は and が mark topic and new information as intended; stacked modifiers before a noun; chains of 「と考えられる」 that hide who claims what |
| Korean | One ending style; omitted subjects; double passives such as 「되어지다」; long modifier clauses before the noun |
| German | The verb does not arrive too late; nominal style that hides the actor; the same compound for the same concept; decimal comma or point as the venue requires |
| French | Logical connectives that name a real relation; consistent « nous », « on », or impersonal voice; spacing before « : ; ? ! »; decimal comma or point |
| Spanish, Portuguese | Long chains of subordinate clauses; omitted subjects with two possible referents; a gerund used for a result; decimal comma or point |
| Arabic, Hebrew, and other right-to-left text | Direction of figures, axes, and arrows; mixed-direction citations, numbers, and equations |

- **English:** put known information at the start of the sentence and the new point at the end. Keep subject and verb close. A chain of "-ing" clauses often hides which statement is the claim.
- **Chinese:** relations are often carried by order rather than connectives, so check that order first. Watch for a topic that changes silently between clauses, long modifiers before the noun, comma chains that contain several complete claims, and 「此」「其」「該」 with more than one possible referent. Adding 「因此」 or 「此外」 to every sentence is not flow. For Simplified Chinese the same checks apply with the reader's local terms.
- **Other languages:** apply the same five readings and the ripple check. Follow that language's own conventions for connectives, paragraph length, and sentence order, and tell the author which language-specific points need a fluent reader. The script runs only language-neutral checks there.
- **Parallel versions:** after a change in one language, compare claims, numbers, conditions, and negation in the other. Do not force the same sentence breaks.

## Report

Lead with the one or two problems that matter most. For each: location, what breaks for the reader, why, and the proposed repair. Then state what was read (whole manuscript, section, or paragraph with neighbors), which dependencies outside the permitted edit still need a change, and what was not checked. Do not report a clean script run as proof of good structure.
