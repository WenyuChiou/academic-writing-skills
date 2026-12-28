# Figures, Tables, Captions, and Supporting Material

## Contents

1. Reader function and final-size legibility
2. Captions and table notes
3. Synchronization and SM
4. Project formatting and notation
5. Worked ABM examples
6. Maps, borders, and grids

## Reader Function and Final-Size Legibility

Give each display a clear primary analytical purpose. Select a visual only when it makes the relationship easier to understand than prose. Check whether its title, evidence, panels, and surrounding text serve that purpose; use [results-and-explanation.md](results-and-explanation.md) for question alignment without a rigid one-to-one rule.

Choose a chart from the actual quantities, axes, and comparison, not a filename or attractive reference layout. For example, a hypothetical image called `time-series.png` with an outcome on the horizontal axis and industry-specific density curves shows distributions, not change over time. It may inform a distribution comparison, but cannot establish a temporal trend. Likewise, cumulative curves over longitude do not identify each location's value, and a two-dimensional color legend requires both mapped variables to be explained. Transfer an encoding only when its quantity and reader function fit; do not infer missing units, denominators, or data provenance from the screenshot.

Inspect the rendered display at its actual final display size, including its placement in the document. Verify readable labels, legend, axes, units, lines, markers, categories, annotations, and table entries. Check clipping, overlap, obstructed values, misleading color interpretation, and distinguishability under likely viewing conditions. A high-resolution source is not evidence that an undersized embedded figure is readable.

Reduce nonfunctional whitespace around the plot or between panels while retaining useful separation, scale, and breathing room. Do not fill every empty area, crowd the legend over evidence, stretch aspect ratios, alter comparison scales without justification, or crop needed annotations to make a figure look larger. Use verified venue specifications when they exist; do not invent a universal font-size or page-fill target.

Inspect legends and annotations together after resizing text. A larger legend must not cover a value or truncate a label. For maps, preserve meaningful geographic context, clear scale bars, category definitions, and readable place labels. An area percentage is not a population percentage. If actual layout cannot be inspected, report that limit instead of certifying the visual as readable.

## Captions and Table Notes

Use a concise descriptive caption title followed by information necessary to read the figure independently: groups, scenario or baseline, relevant period, panel assignments, colors or line types, units and normalization, summary statistic, sample/run count where needed, and uncertainty definition. Avoid narrating every result or duplicating the main text. A defined uncertainty convention in Methods can reduce repetition, but retain enough in the caption to prevent ambiguous bands or error bars.

Use a concise table title. Put compact reading information in a table note: baseline, units, denominator, statistic, uncertainty, signs, and design conditions needed to interpret entries. Keep the scientific reason for an experiment and its substantive interpretation in prose, not solely in a note. For sensitivity figures in SM, explain the changed factor and comparison design in the caption; for sensitivity tables, use notes for the corresponding entry-reading details without adding a redundant results essay.

Make a symbol's meaning clear before a reader must interpret it. A normal equation followed by a `where` clause can define its symbols; avoid earlier prose that depends on an undefined symbol. Explain the role of a specialized tool or institution, not only the acronym's expansion. Define abbreviations at independent reading boundaries as needed, not mechanically in every caption.

## Synchronization and SM

Develop SM alongside Methods and Results. Keep essential method logic and main-question evidence in the manuscript; place instruments, derivations, settings, and extended evidence in SM with a clear main-text pointer. Related main and supplementary tables need different reader functions, not duplicate complete entries.

### Purposeful supplementary references

At the first substantive use of a supplementary Text, Table, or Figure, make its function clear: definitions, criteria, selected items, detailed results, run summaries, or diagnostics. Check the actual item before describing what it provides; a nearby number is not evidence that it supports the claim. Once that function is established, a brief later pointer can suffice. In review-only tasks, leave a clear, correct pointer in place unless a concrete reader problem warrants a change.

Integrate the reference into the sentence when that improves flow. For example, `The selected questions are listed in Table S11` identifies the content, while a criterion statement can end with `as described in Text S4`. Prefer a natural sentence-end reference to an unnecessary insertion between the subject and verb. These are examples, not fixed wording or a universal ban on parenthetical callouts. Apply an author's preference against unexplained parenthetical references within that project's scope.

Do not add a standalone navigation sentence for every result, mechanically list every related supplementary item, or repeat an item's full purpose at every mention. Place the pointer with the evidence it actually supports, keeping the main result and comparison prominent. Distinguish a displayed run from summaries across runs, and variation among respondents from variation among run-level statistics; a cross-run summary does not make a single-run significance test apply to every run.

Respect the active numbering convention and verify grouped references against their individual functions. If narrative order and required citation order conflict, flag the numbering dependency rather than attaching an unrelated table to a result merely to preserve numerical order.

For accepted/submitted revisions, retain functioning original SM wording and organization unless a changed result, promised addition, verified error, or necessary dependency requires repair. Move rather than silently discard displaced material when it is still needed. Do not add commentary merely to make an unchanged supplement appear revised.

After reordering, removing, combining, or splitting items, reconcile main-text callouts, panel letters, in-document captions, final figure/table lists, SM contents, notes, and response references. Inspect each old reference by its function; do not blindly replace an old item number that could now refer to something else. Align reported numbers with underlying outputs and saved final figure files. Preserve editable sources and direct reproducibility dependencies under the project's agreed storage convention.

Check clean and tracked versions using the effective revised text, excluding deleted or moved-from text. Check preserved comments, authors, fields, image placement, table breaks, and residual blank objects with the appropriate document skill. XML checks do not replace inspection of rendered layout.

## Project Formatting and Notation

Treat bold callouts, range connectors, title casing, caption ordering, and acronym preferences as project or venue conventions, not universal journal rules. Record and apply the active convention consistently across selected artifacts.

For example, a project can prefer **Figures S4** to **S6**, with the references bold and `to` plain, or **Figure 7** for a single figure. This is a reusable formatting example, not a mandate for every paper. Match singular/plural forms to the actual number of referenced items. Update title labels and final lists consistently rather than adding bold to the whole document.

Keep units, denominators, and quantity names consistent in captions, tables, equations, and prose. A normalized difference/GUL percentage and a normalized difference/income percentage are distinct metrics despite common percent units. Label an axis for the plotted quantity, not an annotation such as a margin between two curves. Use stable technical terms and clarify absolute differences, relative changes, and percentage-point differences where they matter.

## Worked ABM Examples

Use these author-requested examples to understand display functions, not to import this model's facts into another paper. The source is `ABM_manuscript_20260812_WC_clean_label.docx` (SHA-256 `5464b65aa813777fe00fe90bd41255b7be07b842487ee13db42bd4b9815c5176`). Its effective text has no tracked-change nodes. The original table and figure-caption text below are preserved; merged FI labels are repeated for Markdown. The figure is extracted without alteration. Teaching annotations are separate and do not modify the manuscript.

### Original Table 1

**Table 1.** Stochastic adoption threshold bounds by action, household group, and SFHA status.

| Action | Household group | Bounds [lₐ, hₐ] | Rationale | Sources |
|---|---|---|---|---|
| FI | Homeowner inside SFHA | [0.00, 0.10] | Homeowners inside the SFHA may face insurance purchase requirements linked to federally backed mortgages. | FEMA (2025b); Kousky (2018) |
| FI | Homeowner outside SFHA | [0.35, 0.55] | Homeowners outside the SFHA generally purchase FI voluntarily. | Browne & Hoyt (2000); Kousky (2018) |
| FI | Renter | [0.70, 0.90] | Renters generally have lower FI adoption and are not subject to mortgage-linked purchase requirements. | Koller (2025); Kousky (2018) |
| EH | Homeowner | [0.30, 0.60] | Elevating a house requires upfront cost and structural work. | Aerts et al. (2018); FEMA (2014) |
| BP | Homeowner | [0.25, 0.65] | Participation depends on available funding, eligibility, and government approval. | Curran-Groome et al. (2022); Greer & Brokopp Binder (2017) |
| RL | Renter | [0.30, 0.95] | Moving depends on costs, housing availability, employment, and social ties. | Bukvic & Owen (2017); Lee & Van Zandt (2019) |

### Teaching note (added here, not in the manuscript)

The source Table 1 has no separate note; its operational explanation is in Section 3.2.2. A note illustrating how to make this table independently readable is:

> **Note.** FI, flood insurance; EH, house elevation; BP, buyout program; RL, relocation; SFHA, Special Flood Hazard Area. The bounds specify dimensionless intervals for uniformly drawn adoption thresholds, not empirically estimated confidence intervals or observed adoption rates. An action is adopted when its predicted probability exceeds the threshold. Lower thresholds therefore make adoption easier at the same predicted probability. The intervals are model assumptions informed by the listed rationales, not estimates from the survey regression. They do not measure household income or establish affordability.

Learn the separation of functions:

- **Title:** identifies what is tabulated and which group/status distinctions matter.
- **Columns:** keep the action, population, numerical setting, rationale, and cited background distinguishable rather than hiding them in one long caption.
- **Note:** explains how to read a value and prevents a threshold from being mistaken for a percentage, uncertainty interval, or measured rate.
- **Methods:** retains the consequential why, operational decision rule, and assumptions; a compact note does not replace that explanation.

The source citations reproduce contextual rationales; they do not substantiate these exact bounds. This worked example does not independently verify the cited papers. For a different study, distinguish evidence for a qualitative rationale from evidence estimating a numerical parameter, and include only the relevant columns and note details.

### Original Figure 6

![Original ABM Figure 6: six panels comparing homeowner and renter losses and financial outcomes.](../assets/examples/abm-figure-6.png)

> **Figure 6.** Flood losses and financial outcomes per household for homeowners (left) and renters (right) from 2011 to 2023. Panels (a) and (b) compare cumulative GUL (red) and actual loss (blue) under the adaptation scenario (solid) and the no-adaptation baseline (dashed). Under the adaptation scenario, panels (c) and (d) show annual premiums, OOP costs, and OOP rates, while panels (e) and (f) show annual insurance payouts and payout rates. Lines and bars show medians across 50 simulation runs, and black error bars indicate the IQR. Gray shading marks major flood years (2011 and 2021).

### Reading the figure-caption design

Here GUL means ground-up loss, OOP means out-of-pocket, and IQR means interquartile range. These explanations are teaching annotations; the manuscript defines its terms elsewhere.

- **Opening:** names the outcomes, unit of comparison, two groups, spatial arrangement, and period before describing individual panels.
- **Panel map:** separates the cumulative scenario comparison in (a)/(b) from annual financial components in (c)/(d) and (e)/(f), making the six-panel organization readable.
- **Encoding:** assigns color to the loss quantity and line type to the scenario. The adaptation-only scope of later panels is explicit.
- **Statistical reading:** identifies medians, the simulation-run count, and the IQR error bars instead of calling every display an average or every interval a confidence interval.
- **Main text:** explains the pathway contrast and its answer to the scientific question. The caption provides reading instructions, not a second Results paragraph.

Preserving this source is not a blanket layout or completeness certification. Inspect remaining filled regions and shaded bands against the actual plotting source, verify rate denominators, and check readability at the final embedded size before adapting a caption. Reading this PNG does not certify its placement in a Word document.

Do not copy the ABM's thresholds, six-panel layout, 50 runs, years, acronyms, or homeowner/renter comparisons into unrelated research. Reuse the decisions behind the examples: identify the display's purpose, keep data and rationale separate, explain encodings and numerical meaning, and retain evidence-supported interpretation in the relevant prose.

## Maps, Borders, and Grids

Apply the active [venue profile](overlay-contract.md) first. Do not infer a journal requirement from a familiar map style, a Markdown table, or a single published article.

### Map reading and spatial meaning

Identify whether a map supplies study context or answers an analytical question. Show the relevant location, basin/administrative boundaries, analysis domain, and sampling/model units distinctly. An inset is useful when readers need geographic orientation, not obligatory decoration. Keep the study region large enough to read without removing necessary context; inspect inset, labels, scale, legend, and main map together at final size.

Explain the mapped quantity, unit, denominator, reference period, and classification. Show class boundaries without overlaps or unexplained gaps; distinguish a valid zero from missing/no-data areas. Use a sequential scale for an ordered magnitude, and a justified diverging scale for changes around a meaningful reference. For bivariate maps, explain both dimensions and each color's interpretation. Neither darker color nor polygon size establishes a larger household count or causal effect.

Retain data source/version/date, coordinate reference system or projection where relevant to distances/areas, and basemap attribution/licensing in the appropriate caption, Methods, or SM. Verify these from editable GIS/source records; do not infer them from a screenshot. Scale bars and orientation aids must remain valid after resizing or reprojection; use a north arrow or coordinate labels when they help orientation, not as an automatic requirement. When comparing maps, reconcile extents, class breaks, normalization, and legend semantics or explain changes. A local color change need not overturn a whole-study conclusion, but its stated spatial interpretation must be updated.

### Original ABM Figure 1

![Original ABM Figure 1: Passaic River Basin locator and tract-area SFHA categories](../assets/examples/abm-figure-1.png)

> **Figure 1.** The study area of this paper: the Passaic River Basin and the flood modeling domain with percentages of each census tract’s area within the Special Flood Hazard Area (SFHA).

**Teaching annotation, not source-caption content:** the left panel locates the basin; the enlarged right panel distinguishes the dashed flood-model domain from tract polygons and the river. Four light-to-dark blue classes show tract area in SFHA: 0–1%, >1–10%, >10–30%, and >30%. This is not a household percentage or a direct observation of individual SFHA status. Table/model assignment rules require separate explanation. Scale bars and county labels are examples of geographic reading aids, not inherited requirements for every map.

The original extracted image and caption are preserved. This PNG cannot establish the coordinate reference system, source-layer vintage, classification calculation, or accuracy of the scale bars. Verify those from GIS records when adapting or certifying a map; the example is not a geographic or final-Word-layout audit.

### Verify Word data tables in Print Layout

**Scope and evidence.** Inventory each data table in the exact saved Word files in scope, including the main text and any appendix or supplement covered by the handoff. Include every continuation page, even when a continuation is a separate Word table object. Check formula or other layout-only tables separately for their actual function. For a wording-only edit, do not add a table audit unless table layout is affected or the user requested it.

**Inspect the pages.** Use Word Print Layout with nonprinting table gridlines hidden, or inspect pages obtained natively from Word for the exact saved version. Use normal reading size and enlarge ambiguous areas to distinguish a faint or missing line from thumbnail loss. OOXML, style names, gridlines, and an alternate renderer are not substitutes for the requested Word presentation. If it is unavailable, report the visual check as unverified; a structural diagnosis can still be useful.

**Check each table and continuation.** Confirm that intended or required printable rules are visible and that readers can distinguish headings, the data area, major groups, and table notes where present. Trace grouped, stacked, or merged headings to the columns and units they actually govern; do not guess intended data assignments. On each continuation page check the headings needed to read that page, row and group legibility, and the association of any notes with the correct table. Do not treat a passing first page or an OOXML repeat-header flag as proof for later pages.

**Separate readability and venue findings.** Record the file/version (e.g., SHA-256), table ID, physical page(s), Word view or native rendering procedure, observed outcome, and open or unverified items. Use the current official source for the journal, article type, manuscript stage, and artifact (main text versus appendix or supplement); record the source, scope, and date checked. If no applicable rule is verified, label suggestions as layout advice and venue compliance as unverified, even if the pages are readable.

The [ASCE Author Center, Tables](https://ascelibrary.org/author-center/preparing-manuscript) is a venue-specific example for an ASCE journal manuscript such as JWRPM: its table-format guidance uses horizontal rules for headings, major sections, and footnotes rather than vertical rules. Verify its current applicability and any separate companion-file instructions before applying it. Do not treat it as a WRR rule or impose a universal number or weight of lines.

### Table rules versus plot grids

Choose table borders from the active venue/template and the structure readers need. Distinguish actual printable borders from nonprinting Word gridlines. A minimal top/header/bottom pattern often suffices for a simple table; grouping rules or other accessible layouts may be justified. Avoid unnecessary cell boxing, but do not remove required boundaries or force the same style on every venue and complex table.

**Observed ABM Table 1 formatting:** direct Word OOXML specifies top and bottom horizontal rules of **1 pt**, a **0.5 pt** rule below the header, and no left/right, internal vertical, or internal row rules. All interior rows were checked for cell-border overrides. This is a source-format example, not a universal three-line-table requirement or prescribed line weight. The Markdown reproduction above conveys entries, not Word borders; inspecting OOXML is not equivalent to inspecting the rendered table, its page breaks, or repeated headers.

The [AGU LaTeX submission guide dated January 2023](https://www.agu.org/-/media/Files/Publications/Latex_submission_guidelines_Jan162023.pdf) discourages vertical table lines. That is a venue/template-specific source, not proof that all journals require these ABM line weights; refresh applicability through the venue profile. Do not transfer an older template's other rules without checking current instructions.

For plots, distinguish axis spines, reference lines, and reading grids from table borders. Retain lines that support scale-reading or a meaningful baseline; mute unnecessary grids that compete with data. Decide top/right spines and tick density from the plot's function and venue, not a blanket aesthetic ban. Recheck the data, labels, uncertainty, and final-size legibility after changing any of these elements.

## Default Scientific Figure, Table, and Diagram Boundaries

When the user asks for scientific data figures, data tables, or manuscript illustrations without specifying a conflicting journal rule, follow these defaults across English, Traditional Chinese, and Simplified Chinese deliverables:

### Start From a Field Template

Copy the closest file in `assets/figure_specs/` (`general.json`, `cs.json`, or `water.json`), then change labels, data, and captions. No plotting code is needed:

```bash
python assets/figure_kit.py assets/figure_specs/water.json --out figures
```

Available kinds: `diagram`, `lines`, `intervals`, `scatter`, `hydrograph`, `heatmap`, and `table` (LaTeX and Markdown). Combine plots under `panels`. Any list can come from a CSV column. For a new field, start from `general.json` and keep only the displays its readers expect in [field-writing-profiles.md](field-writing-profiles.md).

- **The example numbers are invented.** Replace every value from verified output before changing `data_status` to `real`. Never fill a gap with a template value.
- **Draw at the printed width.** Set `width` to the column width in the venue template, use 8 pt text, and place the file without scaling. Text should look about as large as the caption. For a figure drawn on a larger canvas, printed size equals canvas font size times placed width divided by canvas width; check a PDF with `scripts/audit_figure_style.py --placed-width-in 3.35`. Always pass that width for figures drawn at printed size; without it, 8 pt text is measured against the 11 pt rule for enlarged canvases and reported by mistake.
- **One diagram, one idea.** Show the key steps, fill only the step that is new, and put the previous approach above it when the contrast is the point. Put the complete pipeline in a later figure or the supplement.
- **Diagram style:** black sans-serif text, thin black borders, short straight arrows, no shadows, no all-capital labels, and no bold body text.
- The template refuses mismatched lists, reversed intervals, points outside the axis, and labels wider than their box. It cannot tell whether the display is the right one or the values are correct.

Some of these display rules adapt Zhuang Liu's [Figure & Table Guide](https://github.com/zlab-princeton-internal/figure-guide), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), reworded and combined with this skill's own rules. All template code and example images are original to this project.

### Exclude Flowcharts and Route Complex Domain Displays (`technical-visual-explainer` + `diagram-design`)

Keep diagrams out of data-plotting scripts. Use the field template for a simple left-to-right flow or a previous-versus-new comparison, and route anything with branches, nested parts, or many components:

- **Custom plots (`academic-writing-skills`):** use built-in `assets/publication_clean.mplstyle` and `assets/publication_figure_template.py` for clean 1–2 panel quantitative charts with `(a)` / `(b)` panel defaults, and run `scripts/audit_figure_style.py` (`FIG001`–`FIG010`, including `/Type3` PDF bitmap font detection).
- **Complex multi-domain figures, publication tables, 4-step hybrid diagrams, and progressive talk visuals:** route to [technical-visual-explainer](https://github.com/WenyuChiou/technical-visual-explainer) (and pair with `diagram-design` for editable HTML/SVG schematics). Keep dataset/split integrity auditing with `research-analysis-verifier`.
- **Manuscript audit lock:** within `academic-writing-skills`, always verify **text–display consistency**—identical construct names, arrow/stage direction, condition labels, and sample/step counts across prose, caption, and figure/table.

### Default Quantitative Data Figure Standard

Unless an active [venue profile](overlay-contract.md) requires otherwise, use our built-in clean-room MIT stylesheet `assets/publication_clean.mplstyle` (`pdf.fonttype: 42`, `ps.fonttype: 42`, `svg.fonttype: path`) and helper module `assets/publication_figure_template.py` (modeled after clean display craft in [PaperDraw](https://github.com/xzx34/PaperDraw), [figures4papers](https://github.com/ChenLiu-1996/figures4papers), and [SciencePlots](https://github.com/garrettj403/SciencePlots)); copy both files beside your plotting script or add `skills/academic-writing-skills/assets` to `sys.path`:

| Domain Profile | Representative Venues | Panel Tag Default | Frame & Table Convention |
|---|---|---|---|
| `earth-hydro-engineering` | AGU *WRR*, Elsevier *JoH*, IEEE | **`(a)`**, **`(b)`**, **`(c)`** + facet label | Open L-axes (`Variable (SI unit)`), 95% CI bands, `booktabs` + `siunitx` |
| `cs-ai-ml` | NeurIPS, ICML, ICLR, ACL, CVPR | **`(a)`**, **`(b)`** (conferences); `a`, `b` (*Nature MI*) | Printed slot sizing, Pareto (`↑`/`↓`), Banded main tables |
| `nature` / `science-cell` | *Nature*, *Science*, *Cell*, *PNAS* | *Nature* (`nature`): **`a`**, **`b`**; *Science/Cell* (`science-cell`): **`A`**, **`B`** | Strict Open L-axes (`89 mm` / `183 mm`), 3-rule borderless tables |
| `social-psychometrics-apa` | Survey, SEM, Behavioral, APA 7 | **`(a)`**, **`(b)`** + group label | Split-violins, 1:1 `β` path scatters, APA 7 (`Note.` General -> `^a` -> `*p`) |

1. **Zero baked-in titles or subtitles inside the figure image (and zero in-figure `Note:` lines):** omit main figure titles (e.g., `Model ...`) and explanatory `Note:` text from the plotted image so the canvas maximizes data legibility; place titles, data notes, and interpretive takeaways in the manuscript caption and main text.
2. **Parenthesized lowercase `(a)`, `(b)`, `(c)` panel tags by default + concise group or facet labels:** place bold `(a)`, `(b)`, `(c)` consistently above-left outside each plotting frame—never generic `Panel A` / `Panel B` headers, switching to unparenthesized `a` / `b` (*Nature*) or `A` / `B` (*Science/Cell/PNAS*) only when required by the active venue—and pair each tag with a concise group, region, or outcome label (e.g., `(a) North District` / `(b) South District` or `(a) Adoption Trajectory` / `(b) Wave 6 Outcome`).
3. **Minimalist Open L-axes, generous typography, Type 42 PDF fonts, and zero micro-text (`< 11 pt`):** drop unnecessary top/right box spines and busy background gridlines (`top=False`, `right=False`, `grid=False`) with crisp outward ticks, enforce `14–16 pt` axis labels and `13–15 pt` tick/legend text at standard two-panel figure width with wide inter-panel gaps (`wspace >= 0.35`), verify `FIG008` (`>= 11 pt` on that enlarged canvas, about 7 pt once printed) and `FIG010` (`pdf.fonttype = 42` so PDF exports embed TrueType rather than `/Type3` bitmap fonts).
4. **External non-overlapping legends:** place shared multi-panel legends outside the axes (centered above or below with `frameon=False`), never inside the plotting box covering bars, curves, or error bars.
5. **No `.bar_label()` clutter on bars/points and no floating threshold text inside axes:** avoid bar-top numeric clutter checked by `FIG009` and keep exact numbers in companion three-line tables or captions. Represent evaluation cutoffs with a dashed reference line, a **dedicated cutoff tick** on the axis (omitting colliding neighbor ticks such as `0.10` beside `0.08`), and an axis-label parenthetical such as `RMSEA (threshold <= 0.08)`.
6. **Many-category layout conditioned on compatible source data:** when `>10` scenarios, runs, or items share compatible underlying observations and an explicit grouping rationale, group them and report item-level numbers in a companion table: show every point with a median mark when a group has fewer than about 10 observations, and add horizontal boxplots only for larger groups; when each category has only a single distinct point estimate without a justified pooling structure, preserve individual category identities with a dot plot, small multiples, or a table rather than pooling unrelated constructs.
7. **Accessible palette, translucent uncertainty bands, white-haloed markers, currency signs, test–summary clarity, and trilingual fonts:** use a high-contrast colorblind-safe palette (`#333333` / `#2D3136` observed/human benchmark, `#0072B2` blue, `#D55E00` vermilion), soft uncertainty ribbons with white-haloed markers so curves stay distinct, place the minus sign before currency symbols (`-$40K`, never `$-40K`), ensure significance markers (`*`) reflect what the statistical test actually compares and state both the plotted summary and the test target in the caption whenever they differ, and configure safe font stacks (`Arial` for English, `Microsoft JhengHei` with math `$\leq$` for Traditional Chinese, `Microsoft YaHei` or `SimHei` for Simplified Chinese, plus `axes.unicode_minus = False`).

### Default Three-Line Data Table Standard

Use horizontal top rule (`1 pt`), header-bottom rule (`0.5 pt`), and bottom rule (`1 pt`) with **no vertical rules**, enable `tblHeader=1` on continuation pages, prevent single-row orphan table starts at page bottoms, align decimal columns, keep table notes concise by default—stating only essential data metadata (`N`, data source, units, `95% CI` / abbreviation key, or brief scope marker not already clear from headers)—and explain patterns, construct contrasts, and metric interpretations in the **main text** rather than writing verbose multi-sentence prose in a table note.

```python
import sys
from pathlib import Path
import matplotlib.pyplot as plt

# Copy publication_clean.mplstyle + publication_figure_template.py beside your script,
# or point ASSETS_DIR at skills/academic-writing-skills/assets:
ASSETS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ASSETS_DIR))
from publication_figure_template import (
    PALETTE, add_panel_label, apply_publication_style,
    export_publication_figure, plot_trajectory_with_band, style_open_axes,
)

apply_publication_style("en")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.7))
fig.subplots_adjust(wspace=0.35, top=0.80, bottom=0.16)
style_open_axes(ax1)
style_open_axes(ax2)
add_panel_label(ax1, "a", "Adoption Trajectory")
add_panel_label(ax2, "b", "Wave 6 Outcome")
plot_trajectory_with_band(ax1, waves, current_mean, ci_low=ci_lo, ci_high=ci_hi, color=PALETTE["blue"], label="Current")
ax2.axhline(0.08, color=PALETTE["charcoal"], linestyle="--", linewidth=1.5)
ax2.set_yticks([0.00, 0.04, 0.08, 0.12])  # omit 0.10 so 0.08 never collides
ax2.set_ylabel(r"RMSEA (threshold $\leq$ 0.08)")
fig.legend(loc="upper center", bbox_to_anchor=(0.5, 0.98), ncol=3, frameon=False)
export_publication_figure(fig, "figure_out.png")
```

### Deliverable Formats: LaTeX, Word, and Markdown

Deliver manuscript text, tables, and displays cleanly in whichever submission format the author selects without changing scientific meaning:

- **LaTeX (`.tex` and `.bib`):** Export quantitative figures as vector `.pdf` alongside `300 DPI` `.png` previews, embed via `\includegraphics` with caption-only titles (`\caption` and `\label`), format three-line tables with `booktabs` and `threeparttable` (`\toprule`, `\midrule`, `\bottomrule`, zero vertical `|` or `\vline` borders, and concise `tablenotes` for essential data metadata such as `N` and `95% CI` while keeping analytical discussion in the main text), format negative currency and threshold inequalities with `-\$40\text{K}` and `\leq`, reconcile `\cite` keys against `.bib` entries in both directions, and use `xelatex` or `lualatex` with `ctex` for Chinese LaTeX manuscripts.
- **Word (`.docx`):** Use native Word paragraph styles and OMML equations, insert high-resolution figures (`300–600 DPI` `.png` or `.svg`) paired with native Word captions instead of baked-in titles, construct three-line OOXML / `python-docx` or Node `docx` tables (`1 pt` top and bottom rules, `0.5 pt` header-bottom rule, `insideV=none`, `w:tblHeader` repeated headers on continuation pages, and `w:keepNext` to prevent orphan rows), and inspect accepted text plus Print Layout pagination.
- **Markdown (`.md`):** Keep pipe tables aligned with verified source numbers, attach only a brief `Note.` line beneath a table when essential data metadata are not already in the header/caption (leaving prose interpretation in the main text), and preserve `-$40K` and bracket spacing (`0.068 [0.061, 0.075]`) prior to Pandoc or Quarto conversion.

#### Default Word (`.docx`) Manuscript Formatting Profile (Author Baseline)

Under [overlay-contract.md](overlay-contract.md), this profile is an **author default preference**—not a universal journal rule. Any verified target venue guide overrides it. It consolidates read-only OOXML measurements from six local reference `.docx` files outside this repository (filenames are provenance labels only, not bundled artifacts or official journal specifications: `LLM-survey-Manuscript_v5_Submission_Clean.docx`, `MANUSCRIPT_FULL_flow_tracked_v6.docx`, `HydroReOpLLM_Technical_Note.docx`, `Manuscript_Psychological_Methods.docx`, `ABM_02-last_04_Manuscript_Clean.docx`, and standalone table file `TABLE_2_DAILY_KGE_RMSE.docx`):

| Element | Default `.docx` setting | Observed venue / draft variant |
|---|---|---|
| Page & margins | US Letter (`8.50 × 11.00 in`), `1.00 in` margins (`0.50 in` header/footer, `0.00 in` gutter) | Consistent across all six inspected files (`0.98 in` left margin in `ABM_02-last`) |
| Line numbers & footer | Continuous line numbers (`countBy=1`, `restart=continuous`) for submission copies; blank header; centered `PAGE` field (`10 pt`) in footer | Omit line numbers in working drafts / technical notes unless required |
| Body font & size | `Times New Roman`, `12 pt`, `#000000` (add `微軟正黑體` East Asian fallback for mixed CJK drafts) | `MANUSCRIPT_FULL_flow_tracked_v6.docx` inherits `11 pt` from `docDefaults`; set explicit `12 pt` on `Normal` for final submissions |
| Line spacing & indent | `1.5×` (`line=360`) submission / `2.0×` (`line=480`) working draft; justified (`both`), `0.25–0.33 in` first-line indent (`360–480` twips), `before=0–10 pt`, `after=3–6 pt` | `1.5×` observed in two submission-stage drafts (`LLM-survey_v5`, `ABM_02-last`; not verified as an official venue requirement); `2.0×` in working / APA drafts |
| Title & headings | Title `14 pt` bold (not Word's `26 pt` blue default); H1 `12–13 pt` bold black (`before=10–12 pt`, `after=3–6 pt`, `firstLine=0`); H2 `12 pt` bold black (`before=4–12 pt`, `after=3–4 pt`); H3 `11.5–12 pt` bold black (`before=8 pt`, `after=4 pt`) | Centered Title/H1 in APA-style drafts (`Manuscript_Psychological_Methods.docx`); left/justified numbered headings otherwise |
| Figures & captions | Full-width inline figures (`6.50 in` on `1 in` margins); plain black `Fig. 1.` / `Figure 1.` / `Table 1.` captions (`10–12 pt`, `firstLine=0`, `after=6–8 pt`; never Word's `9 pt` `#4F81BD` default); table caption above, figure caption below | Keep bold prefix consistent within one manuscript (`Figure 1.` bold in `ABM_02-last` and `HydroReOpLLM_Technical_Note`; plain in `LLM-survey_v5`) |
| Data tables | Three-line OOXML: `top`/`bottom` `1 pt` (`sz=8`, `#000000`), header-bottom `0.5 pt` (`sz=4`, `#000000`), no vertical/left/right/interior borders (`nil`/`none`), padding `2.9–4.0 pt` top/bottom and `4.0 pt` left/right, `9.5–10.5 pt` cell text, `w:tblHeader` repeat header, `w:keepNext` to prevent orphan rows | Avoid cell-level full-grid borders and per-row border overrides seen in older SM drafts; inspect rendered Print Layout |
| References | `Times New Roman` `12 pt`, hanging indent `0.50 in` (`left=720`, `hanging=720` twips), matching body spacing with `after=4–6 pt` | `0.25 in` (`360` twips) compact hanging indent in `MANUSCRIPT_FULL_flow_tracked_v6` / `HydroReOpLLM_Technical_Note` |

```latex
\begin{table}[htbp]
  \centering
  \begin{threeparttable}
    \caption{Error and fit summary across synthetic runs ($N = 1,200$).}
    \label{tab:synthetic-summary}
    \begin{tabular}{llccc}
      \toprule
      Model & Condition & Net Bias (\$K) & RMSEA [95\% CI] & Scale Scope \\
      \midrule
      Model A & Current & $-\$40\text{K}$ & 0.068 [0.061, 0.075] & 4-item primary \\
      Model B & Legacy check & $+\$22\text{K}$ & 0.106 [0.097, 0.115] & 3-item legacy \\
      \bottomrule
    \end{tabular}
    \begin{tablenotes}[flushleft]
      \small
      \item Note. Synthetic dataset ($N = 1,200$; 3 runs); brackets show 95\% CI.
    \end{tablenotes}
  \end{threeparttable}
\end{table}
```
