# From Outline to Paragraph

## Contents

1. Work in four layers
2. Choose a paragraph pattern
3. Connect the sentences
4. Write one finding
5. Worked example
6. Check each layer

## Work in Four Layers

State the readers in one line first; see [audience-contract.md](audience-contract.md). They decide where the paper opens and what needs explaining. Then settle one layer before expanding the next. A fault found in a lower layer is repaired in the layer where it began.

| Layer | What to write | Settled when |
|---|---|---|
| 1. Paper | The question, the answer or expected evidence, and what each section contributes | Each question has a section that answers it |
| 2. Section | One line per paragraph: the point that paragraph makes | The lines alone read as an argument |
| 3. Paragraph | The pattern and a short note for each sentence: its job and its evidence | Every note has a job, and evidence where it makes a claim |
| 4. Sentence | The prose | Each sentence takes up something the reader already has |

For a new section, show layers 1 and 2 and wait for the author's agreement, as the Pre-Draft Alignment Blueprint requires. If the author has already agreed to the outline, or asked for full prose at once, do not stop again. Then expand one paragraph at a time through layers 3 and 4. Show layer 3 to the author only when they ask for it or when the order is a real choice. For one existing paragraph, recover its layer 3 notes and repair that paragraph; do not rebuild the section.

Write an outline line as a claim or question, not a topic. "Data" says nothing; "Two gauges cover the dry years that the question concerns" can be checked. When a result is not yet available, write the question and mark the evidence as needed.

## Choose a Paragraph Pattern

Choose the pattern from the job of the paragraph. These are starting orders, not templates; combine or shorten them when the content calls for it, and vary them across neighboring paragraphs.

| Job | Order inside the paragraph | Common failure |
|---|---|---|
| Lead from importance to a gap | Why the problem matters → what is known about this part → what is still missing → what that prevents | The first sentence is so broad that the gap appears from nowhere |
| Review several kinds of work | Name the kinds and the basis for grouping → take each in the same order: what it shows, where it stops → what question they leave open together, even when their limits differ | A list of papers; a kind that is announced but never discussed |
| State the gap and the response | What earlier work established → the exact missing comparison, setting, or mechanism → why it matters → what this study does about it | "No study has" without a search that supports it |
| Explain a concept or method | Its purpose → the basic idea → the parts or steps in order → the condition under which it holds | Details arrive before the purpose |
| Introduce a dataset, model, or tool | Role in the study (which question or step needs it) → scope and fit here → provenance or specs affecting interpretation | Opens with dataset history or tool specs before saying why the study uses it |
| Justify a choice | The need → the options → the choice and its reason → its cost or limit | The choice is stated, but not the reason |
| Report a finding | See [Write One Finding](#write-one-finding) | Numbers arrive before the reader knows the comparison |
| Interpret a finding | The finding in brief → the explanation and its support → another explanation → what follows and where it stops | The result is repeated in new words |
| State a limitation | The specific limit → which conclusion it affects, and in which direction if known → what still holds | A general apology |

One paragraph carries one main point. Most start with it; a paragraph that builds from a problem to a gap may reach it at the end. Either way, the opening tells the reader what the paragraph is about.

## Connect the Sentences

- **Link each sentence to the one before.** It can narrow, give an example, contrast, explain, or draw a consequence. Name the relation to yourself; add a connective only when the reader would miss it.
- **Move in one direction.** Go from broad to narrow, from kinds to cases, from the known to the unknown, or from pattern to number to meaning. Do not return to a broad statement after the numbers without a reason.
- **Let the end answer the beginning.** The last sentence completes what the first one opened: it gives the answer, the consequence, or the gap. It does not repeat the first sentence, and it does not state more than the evidence in between.
- **Hand over to the next paragraph.** The next opening takes up the term, limit, or question left at the end. A link through content is enough; a preview sentence is not required.

## Write One Finding

This is the short form of the five-step arc in [results-and-explanation.md](results-and-explanation.md); its evidence limits apply. Step 4 follows its rules on which numbers to quote.

1. **Purpose:** what this comparison is meant to find out.
2. **How to read the display:** what is shown, what is compared, and which direction is better. **Only at the first encounter**, or when the quantity, group, or encoding changes.
3. **Main finding:** the pattern in one sentence.
4. **Evidence:** the few numbers or metrics that show its size and uncertainty, with the display cited, and any important exception.
5. **Meaning:** what this pattern shows that the numbers alone do not say.
6. **Return to the question:** which part of the question or gap this settles, and what stays open.

Steps 5 and 6 can share one sentence. When several paragraphs answer one question together, end each with its own meaning and return to the question once, after the last of them. A null or mixed result follows the same order.

| Situation | Steps |
|---|---|
| First use of a display or metric | 1 → 2 → 3 → 4 → 5 → 6 |
| Same display, new comparison | 1 → 3 → 4 → 5, and 6 when the question closes |
| New display, same way of reading it | 1, then only what differs → 3 → 4 → 5, and 6 when the question closes |

## Worked Example

All facts and numbers below are invented.

**Layer 2 lines:** (a) The forecast helps in wet months. (b) The help disappears in dry months. (c) Together they limit where the forecast can be used.

**Layer 3 notes for (a), first use of the figure:** purpose: does the forecast beat the average-flow baseline → reading: Figure 4, error by month, lower is better → finding: lower error in wet months → evidence: 12 against 19 cubic meters per second → meaning: rain already in the basin carries usable information.

**Paragraph (a):** To test whether the forecast adds information beyond average flow, we compared the two by month. Figure 4 shows the error of each; lower values mean a closer match to observed flow. The forecast was more accurate in every wet month. Its mean error was 12 cubic meters per second, against 19 for average flow. In these months, then, recent rainfall is informative enough to improve on the seasonal average.

**Paragraph (b), same figure:** That advantage did not extend to dry months. The two errors were nearly equal (6 and 6.2 cubic meters per second), and the forecast was worse in two of the five months. With little recent rain, the forecast had no clear gain over the seasonal average. The answer to our first question is therefore conditional: the forecast supports wet-season decisions at this site, while its value in dry months is not established.

Paragraph (b) does not explain Figure 4 again. Its first sentence takes up the end of (a), and its last sentence closes the question for both. Whether rainfall causes the difference would need its own test.

## Check Each Layer

- **Paper and section:** read only the outline lines. Does each follow from the last, and is every announced kind, question, or contribution developed?
- **Paragraph:** read the first and last sentences together. Does the last complete the first? Can you name the job of every sentence between them?
- **Finding:** cover the numbers. Can a reader still say what was compared, what was found, and what it means? Is any display explained twice, or never?
- **After a change:** if a paragraph's point changed, return to layer 2 and reread its neighbors with [structure-and-flow-review.md](structure-and-flow-review.md).
