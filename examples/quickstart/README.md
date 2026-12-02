# 3-Minute Quickstart Sandbox

Try `academic-writing-skills` and `paper-review` on a synthetic coastal-sensor draft (`sample_draft.md`) and reviewer note (`sample_reviewer_comment.md`) without risking any of your own manuscript files.

## 1. Run the one-command manuscript check

```bash
python skills/academic-writing-skills/scripts/manuscript_check.py examples/quickstart/sample_draft.md --stage draft
```

Expected: flags AI hype phrasing (`PROSE003`) and inline numeric overload linked to Table 1 (`PROSE018`) as blocking findings, plus formulaic connective framing (`PROSE012`) as a contextual diagnostic signal.

## 2. Ask your AI coding agent or web chat to revise (prompt only)

Attach `examples/quickstart/sample_draft.md` and `examples/quickstart/sample_reviewer_comment.md`, then paste:

```text
Use the academic-writing-skills skill to address R1-C1 and R1-C2 in examples/quickstart/sample_draft.md.
Preserve the verified numbers (48 nodes, 38.4 min lead time, 11.8% Ward C false-alarm rate, 0.21 m RMSE), orient general readers before metrics, and reconcile the Abstract nonclaim boundary.
```

## 3. Try review-only mode (prompt only)

```text
Use the paper-review skill to inspect my revised draft against examples/quickstart/sample_reviewer_comment.md without editing files. Report located findings and whether R1-C1 and R1-C2 are resolved.
```
