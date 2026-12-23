# Revising Across Requests

## Contents

1. Why this guide exists
2. The Still-to-change list
3. Keep the version before the edit
4. Match the check to the request
5. Text that sounds like AI
6. Paraphrase
7. Before the full review
8. Hand the paper to someone else

## Why This Guide Exists

Authors rarely revise a paper in one pass. They agree on an outline, draft, polish the language, return to one section, rename a method, replace a number, and then ask for a review. Each request can be handled well while the paper drifts apart. This guide carries what one request leaves unfinished into the next.

Read the whole manuscript when it is available, even when only one part may be edited. Permission to edit stays with the requested part.

## The Still-to-Change List

End every edit that leaves text elsewhere out of date with a short list in the reply. For each item give the place, the present wording, the proposed wording, and the reason. Offer to apply all of them at once.

- At the next request, check the open items against the current file and repeat those still open, until the author applies or declines them. After the first full list, one line such as "6 items still open" plus the new or changed items is enough. Remember a declined item; do not raise it again unless a new edit changes its meaning.
- A proposed wording may use only confirmed facts. Where a fact is missing, write the question instead of a guess.
- If nothing is left, say in one line what was checked.
- Say so first when the paper contradicts itself until an item is applied.
- When a project record exists, keep the items under its `issues`, and only there. Otherwise the reply is enough within one session. If work will continue in another session, offer to save the open and declined items as `revision_notes.md` beside the manuscript.
- When a session starts on a paper that was edited before, look for that record or `revision_notes.md` first. Check each open item against the current file before relying on it.

| Place | Now | Proposed | Why |
|---|---|---|---|
| Abstract, last sentence | "in two drought years" | "in three drought years" | Results now include 2019 |

## Keep the Version Before the Edit

Before the first edit of a request, copy the file as it is, for example to `paper_before.docx`; for LaTeX copy the whole folder, because sections and tables are separate files. Editing in place without a copy makes the after-edit comparison impossible. Use the version control the author already has instead of a copy when there is one. Do not leave copies inside a submission folder.

## Match the Check to the Request

| Request | Inside the requested part | Then check elsewhere |
|---|---|---|
| Polish the language of the whole paper | Keep terms, numbers, citations, claim strength, and paragraph order | That each defined term still has one name, and that figure, section, and question labels still match |
| Revise one section | Read the outline and the neighboring sections first; use the paper's existing terms | Names, numbers, and claims this section shares with the Abstract, Methods, Discussion, and Conclusion |
| Rename something | Use the new name where asked, even if it differs from the rest. Check that the new name still explains itself, or define it at first use | List every other use, including captions, tables, headings, abbreviations, and labels inside figure images (open each figure; no script reads them), and ask one question: rename everywhere, or keep the old name? |
| Replace a number, year, group, or sample | Change it and every value in the part that depends on it | The same value elsewhere; counts written in words; rounded or derived values; claims based on the old value. Ask for values that were computed from the old data and not supplied. If units were added or removed, ask how they were assigned, whether every period covers the same units, and whether a result for the original sample exists; the comparison itself may no longer hold |
| Shorten, move, or remove a passage | Keep definitions and conditions that later text needs | Later text that points back to it. List each removed fact with the place where it now stands; "moved to Methods" is finished only when the fact is there |
| Correct a number the author confirms was wrong | Edit it directly and name the source of the new value. A delegated scoped pass protects the old number, so do not declare it "omitted" to make the pass succeed | Tables, figures, and every value derived from it |
| Translate a passage or the paper | Translate sentence by sentence first, then smooth. Keep terms, numbers, units, citations, certainty, and conditions | Compare the two texts by hand. The wording checks compare one language with itself and report false changes across languages |
| Send the paper to another journal or other readers | State the new readers as in [audience-contract.md](audience-contract.md), then rework the opening, background, order, and terms. Claims, numbers, and limits stay as they are | Title, Abstract, keywords, captions, and cover letter; definitions left out for the old readers that the new ones need; background the new readers do not need |
| Change the main claim or question | Return to the outline and agree on it again | The whole chain from title to Conclusion |

An author may prefer a new name in one section because it reads better. Follow the request, then explain that two names look like two things to a reader. The author decides.

After any of these, use the after-edit check in [structure-and-flow-review.md](structure-and-flow-review.md). When both versions exist as files, `scripts/audit_revision_coherence.py` lists old years, values, counts, and names that remain, and names changed table cells, captions, displayed equations, and references. It finds candidates only; the reading decides.

## Text That Sounds Like AI

Repair the thinking that the wording hides, in this order. Do not claim to know who wrote the text.

1. **Empty endings.** Delete a last sentence that only praises the finding or repeats the opening. Replace it with the meaning or limit if one is missing.
2. **Repeated shapes.** Look for paragraphs with the same opening, length, or order, and for lists that always have three items. Let the content set the shape.
3. **Vague subjects.** Replace "this framework" or "these dynamics" with the actual model, group, or measurement.
4. **Announcements.** Replace "it is important to note that" and "this section discusses" with the point.
5. **Stacked connectives and inflated words.** Keep a connective only where the relation is needed; prefer the plain word.
6. **False balance.** Remove "not only … but also", and a contrast with something nobody claimed.

Do not swap words from a list without reading the sentence. "Demonstrates" to "indicates", or "explains" to "may explain", changes the claim. Do not add errors, slang, or personal feelings to make the text seem human, and do not promise a result from an AI detector. Preserve technical repetition and clear sentences that already work.

In Chinese, check 「值得注意的是」, 「總的來說」, 「進行……的分析」, 「具有重要意義」, and a 「首先、其次、最後」 frame around points that are not a sequence. Details and exemptions are in [banned_words.md](banned_words.md); the voice rules are in [prose-and-citation-editing.md](prose-and-citation-editing.md).

## Paraphrase

First establish what is being paraphrased.

| Source | What to do |
|---|---|
| Another author's text | Restate the idea and cite it. A paraphrase still needs the citation. Quote when the exact words matter |
| The author's earlier paper | Ask for the earlier passage if it is not supplied. A draft may be offered in the same reply, marked as not compared. Rewrite it, cite the earlier paper where its ideas or data are reused, and tell the author to check the journal's rule on reused text |
| The author's own sentence in this paper | Reword it for clarity; no citation is needed |

Work from meaning, not from the sentence:

1. List the facts, the relation between them, their conditions, and their citations.
2. Decide what this paper needs from them. Leave out the rest without changing what the source says.
3. Put the source aside and write from the list, starting from the point this paragraph makes. Order and sentence structure should follow from that point.
4. Compare with the source. Replacing words while keeping its sentence frame is still too close. Shared technical terms, names, and standard method phrases are fine.
5. Check that numbers, direction, certainty, conditions, and citations are unchanged, and that the paragraph still connects to its neighbors.

**Invented example.** Source: "Low reservoir levels in summer increase water temperature downstream, particularly in years with little snow."

- **Too close:** "Low reservoir levels during summer raise downstream water temperature, especially in years with limited snow."
- **Rebuilt:** "Snow-poor years matter for our site because downstream warming is then strongest when summer storage is low [CITE]."
- **Wrong:** "Low snowfall causes downstream warming [CITE]." The source describes a relation with reservoir level, not this cause.

If the source is not available, say that closeness was not checked. Do not promise a similarity score, and do not help hide copied work.

## Before the Full Review

Before calling the draft ready or starting a reviewer-style review, make one pass across the paper for consistency only:

- one name for each model, group, variable, and dataset;
- the same years, sample, counts, units, and headline numbers in the Abstract, text, displays, and Conclusion;
- each question answered, with no answer stronger than its Results;
- every open item applied, declined, or reported;
- the requested length, and whether caveats added one by one now crowd the Abstract or a Methods paragraph; keep each limit once, where it matters most.

Then read the paper from start to finish as in the deep structure review, and use the paper-review skill for scientific criticism. A review by the assistant that wrote the text is a self-check, not an independent review; say so. Write the review in the author's language, in plain words, unless the author asks for the coded template.

## Hand the Paper to Someone Else

When a coauthor or student takes over, offer one page, in the author's language, that they can act on without this conversation:

- what the paper asks and answers now, and which decisions are settled;
- what changed since the version they last saw, with references added and removed and why;
- what nobody has verified yet: for each item, the exact sentence, the question, and the file or person that can answer it;
- open and declined items from the *Still to change* list, and the name of the current file.

Do not write that something is confirmed unless the author said so or you checked the source.
