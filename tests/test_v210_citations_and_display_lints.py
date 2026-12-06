"""Regression and unit tests for v2.1.0: audit_citations.py, FIG007, COMP010, and manuscript_check integration."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "academic-writing-skills" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_citations import audit_citations  # noqa: E402
from audit_companion_limits import check_table_notes  # noqa: E402
from audit_figure_style import lint_python_script  # noqa: E402
from manuscript_check import run_manuscript_check  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _make_docx(path: Path, body_xml: str, footnotes_xml: str | None = None) -> Path:
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{body_xml}</w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        zf.writestr("word/document.xml", doc_xml)
        if footnotes_xml is not None:
            zf.writestr(
                "word/footnotes.xml",
                f'<?xml version="1.0" encoding="UTF-8"?><w:footnotes xmlns:w="{W_NS}">{footnotes_xml}</w:footnotes>',
            )
    return path


def test_audit_citations_author_year_matches_complex_real_world_patterns(tmp_path: Path):
    md = tmp_path / "paper.md"
    md.write_text(
        "# 1. Introduction\n\n"
        "Household adaptation builds on foundational dynamics (Di Baldassarre et al., 2013; Mondino et al., 2020) "
        "as well as recent federal reviews (U.S. Government Accountability Office, 2026) and agency manuals "
        "(Intergovernmental Panel on Climate Change [IPCC], 2022; Federal Emergency Management Agency [FEMA], 2026a, b). "
        "Avila and Cangialosi (2011) and Darwin (1859) document the Hurricane Irene (2011) baseline, while Nikolic and Dam (2021) extend it; "
        "Avila and Cangialosi's (2011) chronology, Di Baldassarre et al.'s (2013) framework, O'Connor's (2020) note, and Jones’ (2022) appendix align as well; "
        "Results of García (2020), van Dijk (2020), May (2020), and Müller and Schäfer (2021) corroborate those slopes while Rogers (n.d.) provides theory "
        "(cf. Lin & Mitchell, 2020; Lin & Adams, 2020; Smith, n.d.); "
        "根據王小明（2022）的研究，中文研究亦指出相同方向。New Jersey data come from New Jersey Department of Community Affairs [NJDCA] (2023) "
        "and state blogs like Koller (2025) and Lloyd's (2020).\n\n"
        "# References\n\n"
        "- Avila, L. A., & Cangialosi, J. (2011). Tropical Cyclone Report: Hurricane Irene. https://doi.org/10.1000/irene\n"
        "- Darwin, C. (1859). On the origin of species. https://doi.org/10.1000/darwin\n"
        "- Di Baldassarre, G., Kooy, M., & Viglione, A. (2013). Socio-hydrology dynamics. Water Resour. Res. https://doi.org/10.1000/db\n"
        "- FEMA. (2026a). Historical claims. https://www.fema.gov/a\n"
        "- FEMA. (2026b). Redacted claims. https://www.fema.gov/b\n"
        "- García, M. (2020). Accented narrative citation check. https://doi.org/10.1000/garcia\n"
        "- IPCC. (2022). Climate Change 2022: Impacts, Adaptation, and Vulnerability. https://doi.org/10.1000/ipcc\n"
        "- Jones, L. (2022). Plural possessive apostrophe check. https://doi.org/10.1000/jones-poss\n"
        "- Koller, S. (2025, December 9). Renters vulnerable to climate disasters. https://example.org/koller\n"
        "- Lin, Y., & Adams, R. T. (2020). Two-author disambiguation two. https://doi.org/10.1000/lin-adams\n"
        "- Lin, Y., & Mitchell, K. E. (2020). Two-author disambiguation one. https://doi.org/10.1000/lin-mitchell\n"
        "- Lloyd's. (2020). Annual insurance report. https://doi.org/10.1000/lloyds\n"
        "- May, A. (2020). Month-homonym surname regression check. https://doi.org/10.1000/may\n"
        "- Mondino, E., Scolobig, A., Borga, M., & Di Baldassarre, G. (2020). Flood risk awareness. Water. https://doi.org/10.1000/mondino\n"
        "- Müller, H., & Schäfer, K. (2021). Dual accented narrative match. https://doi.org/10.1000/muller\n"
        "- New Jersey Department of Community Affairs [NJDCA]. (2023). Blue Acres Manual. https://example.org/njdca\n"
        "- Nikolić, I., & Dam, K. H. (2021). Agent adaptation models. https://doi.org/10.1000/nikolic\n"
        "- O'Connor, P. (2020). Internal apostrophe plus possessive check. https://doi.org/10.1000/oconnor\n"
        "- Rogers, R. W. (n.d.). Protection motivation draft. https://doi.org/10.1000/rogers-nd\n"
        "- Smith, A. (n.d.). Undated baseline note. https://doi.org/10.1000/smith-nd\n"
        "- U.S. Government Accountability Office. (2026). Flood risk mitigation. https://www.gao.gov/2026\n"
        "- van Dijk, T. A. (2020). Lowercase particle surname in narrative prose. https://doi.org/10.1000/vandijk\n"
        "- 王小明（2022）。台灣流域社區調適分析。水資源期刊。https://doi.org/10.1000/wang\n\n"
        "# Tables\n\n"
        "| Variable | Source |\n|---|---|\n| Claims | FEMA (2026a) |\n",
        encoding="utf-8",
    )
    report = audit_citations(md, check_doi=True)
    assert report["status"] == "PASS", report
    assert report["style"] == "author-year"
    assert report["references_count"] == 23
    assert report["blocking_count"] == 0
    assert report["diagnostic_count"] == 0

    # Long parenthetical citation group exceeding 260 characters reconciles completely
    long_authors = [f"Author{chr(65 + i)}longname" for i in range(22)]
    long_group = "; ".join(f"{name}, 2020" for name in long_authors)
    assert len(long_group) > 260
    long_refs = "\n".join(f"- {name}, A. (2020). Study {idx}." for idx, name in enumerate(long_authors, 1))
    long_md = tmp_path / "long_group.md"
    long_md.write_text(f"# 1. Intro\n\nEvidence spans ({long_group}).\n\n# References\n\n{long_refs}\n", encoding="utf-8")
    long_rep = audit_citations(long_md)
    assert long_rep["status"] == "PASS" and long_rep["references_count"] == 22, long_rep


def test_audit_citations_author_year_detects_missing_uncited_ambiguous_and_missing_doi(tmp_path: Path):
    md = tmp_path / "errors.md"
    md.write_text(
        "# 1. Results\n\n"
        "Claims depend on prior fits (Ghost, 2024; Wallace, 1858; FEMA, 2026; Chen, 2020; Avila & WrongCo, 2011; Avila & Cangialosi, 2012; Case, 2020; Page, 2020).\n\n"
        "# References\n\n"
        "- Avila, L. A., & Cangialosi, J. (2011). Hurricane report. https://doi.org/10.1000/irene\n"
        "- Chen, X. (2020). First 2020 paper. https://doi.org/10.1000/c1\n"
        "- Chen, X. (2020). Second 2020 paper without letter suffix.\n"
        "- FEMA. (2026a). First release. https://example.org/a\n"
        "- FEMA. (2026b). Second release. https://example.org/b\n"
        "- OrphanRef, Z. (2019). Never cited in prose. https://doi.org/10.1000/orphan\n",
        encoding="utf-8",
    )
    report = audit_citations(md, check_doi=True)
    assert report["status"] == "FINDINGS"
    by_code = {}
    for item in report["findings"]:
        by_code.setdefault(item["code"], []).append(item)

    cit001_keys = {f["key"] for f in by_code["CIT001"]}
    assert "ghost (2024)" in cit001_keys
    assert "wallace (1858)" in cit001_keys
    assert "avila (2011)" in cit001_keys  # explicit wrong coauthor rejected
    assert "avila (2012)" in cit001_keys
    assert "case (2020)" in cit001_keys and "page (2020)" in cit001_keys
    # Closest year hint when author exists in References
    avila_msg = next(f["message"] for f in by_code["CIT001"] if f["key"] == "avila (2012)")
    assert "2011" in avila_msg

    # Unbulleted plain-text consecutive reference lines without blank lines stay distinct
    # (including unparenthesized org entries), while wrapped title lines (including 'Data availability...')
    # stay part of one reference, and nested locator parens ('Fig. 2(a)') still reconcile cleanly
    unbulleted_txt = tmp_path / "plain_refs.txt"
    unbulleted_txt.write_text(
        "Discussion builds on (Smith, 2020, Fig. 2(a)), (The model (FEMA, 2020) agrees; WHO, 2021), and Jones (2021, Fig. 1(b)).\n\n"
        "References\n"
        "Smith, A. (2020).\n"
        "Data availability: Practices and challenges. Journal of Research.\n"
        "Jones, B. (2021). Second line reference without blank separator.\n"
        "FEMA. 2020. First report.\n"
        "WHO. 2021. Second report.\n",
        encoding="utf-8",
    )
    plain_rep = audit_citations(unbulleted_txt)
    assert plain_rep["status"] == "PASS" and plain_rep["references_count"] == 4, plain_rep

    # Coauthored narrative with missing lead author ('Brown and Smith (2020)') must NOT pass via suffix trim to Smith
    brown_smith = tmp_path / "brown_smith.md"
    brown_smith.write_text(
        "# 1. Intro\n\nBrown and Smith (2020) argue this point.\n\n# References\n\n- Smith, A. (2020). Valid ref.\n",
        encoding="utf-8",
    )
    bs_rep = audit_citations(brown_smith)
    assert bs_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" and f["key"] == "brown (2020)" for f in bs_rep["findings"]), bs_rep
    assert any(f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in bs_rep["findings"]), bs_rep

    # Ambiguous coauthor-omitted citation '(Smith, 2020)' must emit CIT003 instead of marking both distinct works cited
    ambig_co = tmp_path / "ambig_coauthor.md"
    ambig_co.write_text(
        "# 1. Intro\n\nPrior evidence supports this (Smith, 2020).\n\n"
        "# References\n\n"
        "- Smith, A., & Brown, C. (2020). First team paper.\n"
        "- Smith, A., & Jones, B. (2020). Second team paper.\n",
        encoding="utf-8",
    )
    ambig_rep = audit_citations(ambig_co)
    assert ambig_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT003" and f["key"] == "smith (2020)" for f in ambig_rep["findings"]), ambig_rep
    assert sum(1 for f in ambig_rep["findings"] if f["code"] == "CIT002") == 2, ambig_rep

    # Ambiguous coauthor match ('Smith and Jones') spanning two distinct 3-author teams also emits CIT003
    ambig_team = tmp_path / "ambig_team.md"
    ambig_team.write_text(
        "# 1. Intro\n\nBoth claims follow (Smith and Jones, 2020).\n\n"
        "# References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Team one.\n"
        "- Smith, A., Jones, B., & White, D. (2020). Team two.\n",
        encoding="utf-8",
    )
    ambig_team_rep = audit_citations(ambig_team)
    assert ambig_team_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT003" and f["key"] == "smith (2020)" for f in ambig_team_rep["findings"]), ambig_team_rep
    assert sum(1 for f in ambig_team_rep["findings"] if f["code"] == "CIT002") == 2, ambig_team_rep

    # Supplementary 'References' under Supporting Information (including nested ## Methods) must NOT replace main References
    si_refs_md = tmp_path / "si_refs.md"
    si_refs_md.write_text(
        "# 1. Intro\n\nMain finding builds on Smith (2020).\n\n"
        "# References\n\n"
        "- Smith, A. (2020). Main manuscript reference.\n\n"
        "# Supporting Information\n\n## Methods\n\nSupplement cites Jones (2021).\n\n"
        "## References\n\n"
        "- Jones, B. (2021). Supporting reference.\n",
        encoding="utf-8",
    )
    si_rep = audit_citations(si_refs_md)
    assert si_rep["status"] == "PASS" and si_rep["references_count"] == 1, si_rep

    # Colon-titled plain-text headings ('Appendix A: Additional methods') exit main References cleanly
    plain_app_txt = tmp_path / "plain_appendix.txt"
    plain_app_txt.write_text(
        "Main text cites Smith (2020).\n\n"
        "References\n"
        "Smith, A. (2020). Main ref.\n\n"
        "Appendix A: Additional methods\n\nAppendix text cites Jones (2021).\n\n"
        "References\n\nJones, B. (2021). Appendix ref.\n",
        encoding="utf-8",
    )
    plain_app_rep = audit_citations(plain_app_txt)
    assert plain_app_rep["status"] == "PASS" and plain_app_rep["references_count"] == 1, plain_app_rep

    # Explicit author initials (including comma-less refs) disambiguate same-surname entries,
    # and unparenthesized Harvard pub years beat parenthesized title years ('(2019)')
    init_ok_md = tmp_path / "init_ok.md"
    init_ok_md.write_text(
        "# 1. Intro\n\nEvidence follows (A. Smith, 2020; B. Smith, 2020; A. Jones, 2021; "
        "Brown, Jones and White, 2020; Ghost, 1990, as cited in Miller, 2020; A. Mixed, 2020; "
        "The Nature Conservancy, 2020).\n\n"
        "<!-- Commented draft prose (GhostComment, 2021) should be ignored. -->\n"
        "Horizon 2020 Consortium (2024) and Compact and Jones (2020) agree; "
        "According to The Nature Conservancy (2020), Brown et al. (2020), Jones (2021), Mixed (2020), "
        "Ghost (1990, as cited in Miller, 2020), and in 2020 Taylor (2020) note details.\n\n"
        "# References\n\n"
        "- Brown A., Jones B., & White C. (2020). Comma-less multi-author ref.\n"
        "- Compact A.B. and Jones C. (2020). Compact adjacent dotted initials ref.\n"
        "- Horizon 2020 Consortium. (2024). Group name containing earlier year.\n"
        "- Jones A B (2021). Spaced undotted comma-less initials ref.\n"
        "- Miller, A. (2020). Secondary-source review target.\n"
        "- Mixed A. B C (2020). Mixed dotted/undotted initials.\n"
        "- Smith, A. (2020). First Smith paper.\n"
        "- Smith, B. (2020). Second Smith paper.\n"
        "- Taylor, C. 2020. A review of the earlier survey (2019). Journal.\n"
        "- The Nature Conservancy. (2020). Organization starting with connector word.\n",
        encoding="utf-8",
    )
    init_ok_rep = audit_citations(init_ok_md)
    assert init_ok_rep["status"] == "PASS" and init_ok_rep["references_count"] == 10, init_ok_rep

    init_bad_md = tmp_path / "init_bad.md"
    init_bad_md.write_text(
        "# 1. Intro\n\nWrong initial cites (B. Smith, 2020).\n\n"
        "# References\n\n"
        "- Smith A. (2020). First Smith paper.\n",
        encoding="utf-8",
    )
    init_bad_rep = audit_citations(init_bad_md)
    assert init_bad_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in init_bad_rep["findings"]), init_bad_rep
    assert any(f["code"] == "CIT002" for f in init_bad_rep["findings"]), init_bad_rep

    # Comma-separated 3-author and CJK 3-author narrative citations validate ALL listed surnames and strip comparison clauses ('Unlike Smith, ...')
    three_auth_md = tmp_path / "three_authors.md"
    three_auth_md.write_text(
        "# 1. Intro\n\nEvidence aligns (Smith, Jones and Brown, 2020; Smith, Green and White, 2020); "
        "Smith, Jones, and Brown (2020) confirm it; May, Jones and Brown (2020) agree. "
        "王小明、李小華與陳大明（2020）指出相關機制。 "
        "Unlike Smith, Jones and Brown (2021) reach a nuanced result.\n\n"
        "# References\n\n"
        "- Jones, A., & Brown, B. (2021). Comparison clause target.\n"
        "- May, A., Jones, B., & Brown, C. (2020). Known month surname lead team.\n"
        "- Smith, A., Green, D., & White, E. (2020). Distinct three-author team two.\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Distinct three-author team one.\n"
        "- 王小明、李小華、陳大明（2020）。論文。\n",
        encoding="utf-8",
    )
    three_rep = audit_citations(three_auth_md)
    assert three_rep["status"] == "PASS" and three_rep["references_count"] == 5, three_rep

    # Coauthored citation must NOT match a solo reference
    solo_coauth_md = tmp_path / "solo_coauthor_mismatch.md"
    solo_coauth_md.write_text(
        "# 1. Intro\n\nEarlier work (Smith and Wrong, 2020) claimed this.\n\n"
        "# References\n\n"
        "- Smith, A. (2020). One solo author.\n",
        encoding="utf-8",
    )
    solo_coauth_rep = audit_citations(solo_coauth_md)
    assert solo_coauth_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in solo_coauth_rep["findings"]), solo_coauth_rep
    assert any(f["code"] == "CIT002" for f in solo_coauth_rep["findings"]), solo_coauth_rep

    # Organization/agency names containing 'and'/'&', commas, or [ACRONYM] stay single authors,
    # while personal authors whose surnames match org nouns ('Service') still parse as people
    org_and_md = tmp_path / "org_and_acronym.md"
    org_and_md.write_text(
        "# 1. Intro\n\nFederal guidance (Centers for Disease Control and Prevention [CDC], 2020), "
        "national reports (National Academies of Sciences, Engineering, and Medicine, 2020), "
        "wildlife data from USFWS (2020), academic pairs (Smith and Service, 2020), "
        "and global reports (Food and Agriculture Organization, 2020) agree.\n\n"
        "~~~\n"
        "Example code block (GhostTilde, 2021) should be ignored.\n"
        "~~~\n\n"
        "# References\n\n"
        "- CDC. (2020). Report.\n"
        "- Food and Agriculture Organization. (2020). Report.\n"
        "- National Academies of Sciences, Engineering, and Medicine. (2020). A report.\n"
        "- Smith A. and Service B. (2020). Study.\n"
        "- U.S. Fish and Wildlife Service. (2020). Report.\n",
        encoding="utf-8",
    )
    org_and_rep = audit_citations(org_and_md)
    assert org_and_rep["status"] == "PASS" and org_and_rep["references_count"] == 5, org_and_rep

    # Partially unparsed bibliographies must still emit CIT003 incomplete-audit finding
    partial_unparsed_md = tmp_path / "partial_unparsed.md"
    partial_unparsed_md.write_text(
        "# 1. Intro\n\nValid citation Smith (2020).\n\n"
        "# References\n\n"
        "- Smith, A. (2020). One.\n"
        "- Jones, B. (in press). Uncited work.\n",
        encoding="utf-8",
    )
    partial_rep = audit_citations(partial_unparsed_md)
    assert partial_rep["status"] == "FINDINGS" and partial_rep["unparsed_references_count"] == 1, partial_rep
    assert any(f["code"] == "CIT003" and f["key"] == "references" for f in partial_rep["findings"]), partial_rep

    # Setext heading underlines (--- / ===) under References must be consumed without CIT003
    setext_md = tmp_path / "setext_refs.md"
    setext_md.write_text(
        "Intro\n=====\n\nEvidence follows Smith (2020).\n\n"
        "References\n----------\n\n"
        "- Smith, A. (2020). One.\n",
        encoding="utf-8",
    )
    setext_rep = audit_citations(setext_md)
    assert setext_rep["status"] == "PASS" and setext_rep["references_count"] == 1, setext_rep

    # Hard-wrapped reference title containing (YEAR) must not split into a second fake reference
    wrapped_title_md = tmp_path / "wrapped_title_year.md"
    wrapped_title_md.write_text(
        "# 1. Intro\n\nEvidence follows Smith (2020).\n\n"
        "# References\n\n"
        "Smith, A. (2020).\n"
        "A review of the earlier survey (2019). Journal.\n",
        encoding="utf-8",
    )
    wrapped_rep = audit_citations(wrapped_title_md)
    assert wrapped_rep["status"] == "PASS" and wrapped_rep["references_count"] == 1, wrapped_rep

    title_case_wrapped_md = tmp_path / "title_case_wrapped_year.md"
    title_case_wrapped_md.write_text(
        "# 1. Intro\n\nEvidence follows Smith (2020).\n\n"
        "# References\n\n"
        "Smith, A. (2020).\n"
        "Climate Change (2019). Journal.\n",
        encoding="utf-8",
    )
    title_case_wrapped_rep = audit_citations(title_case_wrapped_md)
    assert title_case_wrapped_rep["status"] == "PASS" and title_case_wrapped_rep["references_count"] == 1, title_case_wrapped_rep

    # Markdown footnotes placed after References must be reconciled as live body text, not bibliography entries
    md_footnote_file = tmp_path / "trailing_footnotes.md"
    md_footnote_file.write_text(
        "# 1. Intro\n\nSmith (2020) supports this.[^1]\n\n"
        "# References\n\n"
        "- Jones, B. (2021). Footnote reference.\n"
        "- Smith, A. (2020). Body reference.\n\n"
        "[^1]: Jones (2021) supports the details.\n"
        "[^unused]: (GhostFn, 2022) unreferenced note.\n",
        encoding="utf-8",
    )
    md_fn_rep = audit_citations(md_footnote_file)
    assert md_fn_rep["status"] == "PASS" and md_fn_rep["references_count"] == 2, md_fn_rep

    # Inline emphasis, closing ATX hashes, lowercase surname particles, numbered/bare group refs, and 2-space indented adjacent footnotes
    md_edge_file = tmp_path / "md_emphasis_hashes_particle_fn.md"
    md_edge_file.write_text(
        "# 1. Intro #\n\nSmith *et al.* (2020), **dos Santos** (2021), IPCC Working Group 1 (2021), "
        "and (World Bank, 2021) agree.[^b]\n\n"
        "## References ##\n\n"
        "Smith, A., Jones, B., & Brown, C. (2020). First.\n"
        "dos Santos, B. (2021). Second.\n"
        "IPCC Working Group 1. (2021). Report.\n"
        "World Bank (2021). Report.\n"
        "Miller, C. (2022). Third.\n\n"
        "[^a]: First note.\n"
        "  [^b]: Miller (2022) confirms it.\n",
        encoding="utf-8",
    )
    md_edge_rep = audit_citations(md_edge_file)
    assert md_edge_rep["status"] == "PASS" and md_edge_rep["references_count"] == 5, md_edge_rep

    # Explicitly named coauthor sharing lead surname must NOT match solo ref, but DOES match two-Smith ref
    same_surname_solo = tmp_path / "same_surname_solo.md"
    same_surname_solo.write_text(
        "# 1. Intro\n\nSmith and Smith (2020) agree.\n\n"
        "# References\n\n"
        "- Smith, A. (2020). One.\n",
        encoding="utf-8",
    )
    same_solo_rep = audit_citations(same_surname_solo)
    assert same_solo_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in same_solo_rep["findings"]), same_solo_rep
    assert any(f["code"] == "CIT002" for f in same_solo_rep["findings"]), same_solo_rep

    same_surname_pair = tmp_path / "same_surname_pair.md"
    same_surname_pair.write_text(
        "# 1. Intro\n\nSmith and Smith (2020) agree.\n\n"
        "# References\n\n"
        "- Smith, A., & Smith, B. (2020). Two Smiths.\n",
        encoding="utf-8",
    )
    same_pair_rep = audit_citations(same_surname_pair)
    assert same_pair_rep["status"] == "PASS" and same_pair_rep["references_count"] == 1, same_pair_rep

    # Markdown links normalize to visible text (incl. relative paths, apostrophe URLs, multi-space keys),
    # and colon/bare numeric page locators are stripped after years
    links_and_locators_md = tmp_path / "md_links_and_locators.md"
    links_and_locators_md.write_text(
        "# 1. Intro\n\n"
        "[Smith](https://example.org/paper) (2020), [Smith][my paper] (2020: 12), "
        "(Smith, 2020: 12), (Smith, 2020, 12), and [Jones][o'connor] (2021) agree; "
        "see [note](https://example.org/(GhostUrl,2021)).\n\n"
        "[my  paper]: paper.html\n"
        "[o'connor]: https://en.wikipedia.org/wiki/O'Connor\n"
        "[paper]: https://doi.org/10.1000/study\n\n"
        "# References\n\n"
        "- Jones, B. (2021). [Study][paper].\n"
        "- Smith, A. (2020). [One](https://doi.org/10.1000/one).\n",
        encoding="utf-8",
    )
    links_loc_rep = audit_citations(links_and_locators_md, check_doi=True)
    assert links_loc_rep["status"] == "PASS" and links_loc_rep["references_count"] == 2, links_loc_rep

    # Coauthor initials distinguish 'B. Jones' from 'J. R. Jones' in both parenthetical and narrative citations
    coauth_init_ok = tmp_path / "coauthor_initials_ok.md"
    coauth_init_ok.write_text(
        "# 1. Intro\n\nStudies (Smith & J. R. Jones, 2020) and Smith and J. R. Jones (2020) agree.\n\n"
        "# References\n\n"
        "- Smith, A., & Jones, J. R. (2020). A study.\n",
        encoding="utf-8",
    )
    co_ok_rep = audit_citations(coauth_init_ok)
    assert co_ok_rep["status"] == "PASS" and co_ok_rep["references_count"] == 1, co_ok_rep

    coauth_init_bad = tmp_path / "coauthor_initials_bad.md"
    coauth_init_bad.write_text(
        "# 1. Intro\n\nCited (Smith & B. Jones, 2020).\n\n"
        "# References\n\n"
        "- Smith, A., & Jones, J. R. (2020). A study.\n",
        encoding="utf-8",
    )
    co_bad_rep = audit_citations(coauth_init_bad)
    assert co_bad_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in co_bad_rep["findings"]), co_bad_rep
    assert any(f["code"] == "CIT002" for f in co_bad_rep["findings"]), co_bad_rep

    # Multi-initial disambiguation keeps J. T. Smith distinct from J. R. Smith
    multi_init_ok = tmp_path / "multi_init_ok.md"
    multi_init_ok.write_text(
        "# 1. Intro\n\nDistinct authors agree (J. T. Smith, 2020; J. R. Smith, 2020).\n\n"
        "# References\n\n"
        "- Smith, J. R. (2020). First.\n"
        "- Smith, J. T. (2020). Second.\n",
        encoding="utf-8",
    )
    multi_ok_rep = audit_citations(multi_init_ok)
    assert multi_ok_rep["status"] == "PASS" and multi_ok_rep["references_count"] == 2, multi_ok_rep

    multi_init_bad = tmp_path / "multi_init_bad.md"
    multi_init_bad.write_text(
        "# 1. Intro\n\nCited (J. T. Smith, 2020).\n\n"
        "# References\n\n"
        "- Smith, J. R. (2020). A different author.\n",
        encoding="utf-8",
    )
    multi_bad_rep = audit_citations(multi_init_bad)
    assert multi_bad_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in multi_bad_rep["findings"]), multi_bad_rep
    assert any(f["code"] == "CIT002" for f in multi_bad_rep["findings"]), multi_bad_rep

    # 'et al.' citation must NOT match a solo reference even when only one reference shares author/year
    et_al_solo_md = tmp_path / "et_al_solo_mismatch.md"
    et_al_solo_md.write_text(
        "# 1. Intro\n\nSmith et al. (2020) agree.\n\n"
        "# References\n\n"
        "- Smith, A. (2020). One.\n",
        encoding="utf-8",
    )
    et_al_solo_rep = audit_citations(et_al_solo_md)
    assert et_al_solo_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" for f in et_al_solo_rep["findings"]), et_al_solo_rep
    assert any(f["code"] == "CIT002" for f in et_al_solo_rep["findings"]), et_al_solo_rep

    wrong_mid_md = tmp_path / "wrong_mid_author.md"
    wrong_mid_md.write_text(
        "# 1. Intro\n\nCited team (Smith, Wrong and Brown, 2020).\n\n"
        "# References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Three-author work.\n",
        encoding="utf-8",
    )
    wrong_mid_rep = audit_citations(wrong_mid_md)
    assert wrong_mid_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT001" and f["key"] == "smith (2020)" for f in wrong_mid_rep["findings"]), wrong_mid_rep
    assert any(f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in wrong_mid_rep["findings"]), wrong_mid_rep

    assert any(f["key"] == "orphanref (2019)" for f in by_code["CIT002"])
    cit003_keys = {f["key"] for f in by_code["CIT003"]}
    assert "chen (2020)" in cit003_keys
    assert "fema (2026)" in cit003_keys
    assert any(f["key"] == "chen (2020)" for f in by_code["CIT004"])


def test_audit_citations_docx_respects_deleted_text_fields_footnotes_and_post_ref_tables(tmp_path: Path):
    body_xml = (
        '<w:p><w:r><w:t>Adopted framing follows </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> ADDIN ZOTERO_ITEM {"citation":"(FakeField, 1999)"} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>(Smith, 2020)</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        '<w:del><w:r><w:delText> Deleted (GhostDel, 2021).</w:delText><w:footnoteReference w:id="2"/></w:r></w:del>'
        '<w:r><w:footnoteReference w:id="1"/></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Jones, K. (2022). Post-reference table citation. https://doi.org/10.1000/j</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Lin, Y. (2023). Footnote citation. https://doi.org/10.1000/l</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Field-code citation. https://doi.org/10.1000/s</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Tables</w:t></w:r></w:p>'
        '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Source: Jones (2022)</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    )
    fn_xml = (
        '<w:footnote w:id="-1" w:type="separator"><w:p><w:r><w:t>(SepGhost, 2020)</w:t></w:r></w:p></w:footnote>'
        '<w:footnote w:id="1"><w:p><w:r><w:t>See Lin (2023) for details.</w:t></w:r></w:p></w:footnote>'
        '<w:footnote w:id="2"><w:p><w:r><w:t>Deleted note (DeletedFnGhost, 2021).</w:t></w:r></w:p></w:footnote>'
    )
    docx = _make_docx(tmp_path / "track_test.docx", body_xml, footnotes_xml=fn_xml)

    report = audit_citations(docx)
    assert report["status"] == "PASS", report
    assert report["references_count"] == 3
    assert report["blocking_count"] == 0
    assert report["diagnostic_count"] == 0

    # When only a deleted footnote reference exists in document.xml, its orphaned footnote content is ignored
    del_only_fn_docx = _make_docx(
        tmp_path / "deleted_only_fn.docx",
        '<w:p><w:r><w:t>Body text cites Smith (2020).</w:t></w:r>'
        '<w:del><w:r><w:footnoteReference w:id="2"/></w:r></w:del></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Body ref only.</w:t></w:r></w:p>',
        footnotes_xml='<w:footnote w:id="2"><w:p><w:r><w:t>(DeletedFnGhost, 2021)</w:t></w:r></w:p></w:footnote>',
    )
    del_only_rep = audit_citations(del_only_fn_docx)
    assert del_only_rep["status"] == "PASS", del_only_rep

    # Even when References is the very last block in document.xml, footnote citations stay in body_paragraphs
    tail_ref_docx = _make_docx(
        tmp_path / "tail_refs_with_footnote.docx",
        '<w:p><w:r><w:t>Body text cites Smith (2020).</w:t></w:r>'
        '<w:r><w:footnoteReference w:id="1"/></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Lin, Y. (2023). Cited only in footnote.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Cited in body.</w:t></w:r></w:p>',
        footnotes_xml=fn_xml,
    )
    tail_rep = audit_citations(tail_ref_docx)
    assert tail_rep["status"] == "PASS" and tail_rep["references_count"] == 2, tail_rep

    # Word automatic numbered References via w:numPr + word/numbering.xml keep per-numId counters independent,
    # exclude deleted table rows, and merge deleted-paragraph-mark runs without duplicating entries
    numpr_docx = tmp_path / "numpr_refs.docx"
    numpr_doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
        '<w:r><w:t>Body item one cites [1, 2].</w:t></w:r></w:p>'
        '<w:tbl><w:tr><w:trPr><w:del/></w:trPr><w:tc><w:p><w:r><w:t>Deleted row cites [99].</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
        '<w:p><w:pPr><w:rPr><w:del/></w:rPr></w:pPr><w:r><w:t>Adopted framing </w:t></w:r></w:p>'
        '<w:p><w:r><w:t>follows [1].</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="5"/></w:numPr></w:pPr>'
        '<w:r><w:t>Alpha A. Auto-numbered first ref.</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="5"/></w:numPr></w:pPr>'
        '<w:r><w:t>Beta B. Auto-numbered second ref.</w:t></w:r></w:p>'
        '</w:body></w:document>'
    )
    numbering_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:numbering xmlns:w="{W_NS}">'
        '<w:abstractNum w:abstractNumId="10"><w:lvl w:ilvl="0">'
        '<w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="[%1]"/>'
        '</w:lvl></w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="10"/></w:num>'
        '<w:num w:numId="5"><w:abstractNumId w:val="10"/></w:num>'
        '</w:numbering>'
    )
    with zipfile.ZipFile(numpr_docx, "w") as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        zf.writestr("word/document.xml", numpr_doc_xml)
        zf.writestr("word/numbering.xml", numbering_xml)
    numpr_rep = audit_citations(numpr_docx)
    assert numpr_rep["status"] == "PASS" and numpr_rep["style"] == "numeric" and numpr_rep["references_count"] == 2, numpr_rep

    # Bare w:lvlText="%1" without trailing delimiter normalizes cleanly for numeric parsing
    numpr_bare_docx = tmp_path / "numpr_bare_refs.docx"
    with zipfile.ZipFile(numpr_bare_docx, "w") as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        zf.writestr("word/document.xml", numpr_doc_xml)
        zf.writestr("word/numbering.xml", numbering_xml.replace('w:lvlText w:val="[%1]"', 'w:lvlText w:val="%1"'))
    bare_rep = audit_citations(numpr_bare_docx)
    assert bare_rep["status"] == "PASS" and bare_rep["style"] == "numeric" and bare_rep["references_count"] == 2, bare_rep

    # Generated Word body-list [%1] labels must NOT satisfy uncited numbered references
    body_list_docx = tmp_path / "numpr_body_list_uncited.docx"
    body_list_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
        '<w:r><w:t>Unrelated body list item without any citation.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="5"/></w:numPr></w:pPr>'
        '<w:r><w:t>Alpha A. Uncited auto-numbered reference.</w:t></w:r></w:p>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(body_list_docx, "w") as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        zf.writestr("word/document.xml", body_list_xml)
        zf.writestr("word/numbering.xml", numbering_xml)
    body_list_rep = audit_citations(body_list_docx)
    assert body_list_rep["status"] == "PASS_WITH_DIAGNOSTICS" and body_list_rep["citations_extracted"] == 0 and body_list_rep["diagnostic_count"] == 1, body_list_rep

    # Split Word reference continuation paragraphs (e.g. DOI on next paragraph) merge cleanly for both styles
    split_ay_docx = _make_docx(
        tmp_path / "split_ref_ay.docx",
        '<w:p><w:r><w:t>Body text cites Smith (2020).</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Study.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>https://doi.org/10.1000/split</w:t></w:r></w:p>',
    )
    split_ay_rep = audit_citations(split_ay_docx, check_doi=True)
    assert split_ay_rep["status"] == "PASS" and split_ay_rep["references_count"] == 1 and split_ay_rep["unparsed_references_count"] == 0, split_ay_rep

    # Author-year Word split reference with journal name + (YEAR) + DOI on continuation paragraph merges cleanly
    split_ay_journal_docx = _make_docx(
        tmp_path / "split_ref_ay_journal.docx",
        '<w:p><w:r><w:t>Body text cites Smith (2020).</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Study.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Climatic Change (2019). https://doi.org/10.1000/test</w:t></w:r></w:p>',
    )
    split_ay_journal_rep = audit_citations(split_ay_journal_docx, check_doi=True)
    assert split_ay_journal_rep["status"] == "PASS" and split_ay_journal_rep["references_count"] == 1 and split_ay_journal_rep["unparsed_references_count"] == 0, split_ay_journal_rep

    split_num_docx = _make_docx(
        tmp_path / "split_ref_num.docx",
        '<w:p><w:r><w:t>Body text cites [1].</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>[1] Alpha A. Study.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>https://doi.org/10.1000/numsplit</w:t></w:r></w:p>',
    )
    split_num_rep = audit_citations(split_num_docx, check_doi=True)
    assert split_num_rep["status"] == "PASS" and split_num_rep["references_count"] == 1 and split_num_rep["unparsed_references_count"] == 0, split_num_rep

    # Separate unnumbered author-led entry after numeric [1] must NOT be absorbed into [1]
    unnum_after_num_docx = _make_docx(
        tmp_path / "unnum_after_num.docx",
        '<w:p><w:r><w:t>Body text cites [1].</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>[1] Alpha A. First study.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Beta B. Second study. 2021. https://example.org/b</w:t></w:r></w:p>',
    )
    unnum_rep = audit_citations(unnum_after_num_docx)
    assert unnum_rep["status"] == "FINDINGS" and unnum_rep["unparsed_references_count"] == 1, unnum_rep
    assert any(f["code"] == "CIT003" and f["key"] == "references" for f in unnum_rep["findings"]), unnum_rep

    # Numeric Word split reference with venue + year + pages + DOI on continuation paragraph merges cleanly
    split_venue_docx = _make_docx(
        tmp_path / "split_venue_num.docx",
        '<w:p><w:r><w:t>Body text cites [1].</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>[1] Smith A. Study.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Journal of Research 12 (2020): 1-10. https://doi.org/10.1000/test</w:t></w:r></w:p>',
    )
    split_venue_rep = audit_citations(split_venue_docx, check_doi=True)
    assert split_venue_rep["status"] == "PASS" and split_venue_rep["style"] == "numeric" and split_venue_rep["references_count"] == 1 and split_venue_rep["unparsed_references_count"] == 0, split_venue_rep

    # Orphaned footnote in footnotes.xml when document.xml has ZERO footnoteReference markers must be ignored
    orphan_no_marker_docx = _make_docx(
        tmp_path / "orphan_no_markers.docx",
        '<w:p><w:r><w:t>Body text with no citations at all.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Uncited reference.</w:t></w:r></w:p>',
        footnotes_xml='<w:footnote w:id="1"><w:p><w:r><w:t>Orphan note citing Smith (2020).</w:t></w:r></w:p></w:footnote>',
    )
    orphan_rep = audit_citations(orphan_no_marker_docx)
    assert orphan_rep["status"] == "PASS_WITH_DIAGNOSTICS" and orphan_rep["citations_extracted"] == 0, orphan_rep
    assert any(f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in orphan_rep["findings"]), orphan_rep
    assert any(f["code"] == "CIT002" and f["key"] == "[1]" for f in body_list_rep["findings"]), body_list_rep


def test_audit_citations_numeric_handles_ranges_decimals_gaps_and_duplicates(tmp_path: Path):
    clean_md = tmp_path / "num_clean.md"
    clean_md.write_text(
        "# 1. Methods\n\n"
        "We evaluated prior models [1, 3-5] alongside [2] with RMSEA 0.068 [0.061, 0.075].\n\n"
        "## References\n\n"
        "[1] Alpha A. One. 2020.\n"
        "[2] Beta B. Two. 2021.\n"
        "[3] Gamma C. Three. 2022.\n"
        "[4] Delta D. Four. 2023.\n"
        "[5] Epsilon E. Five. 2024.\n",
        encoding="utf-8",
    )
    clean_rep = audit_citations(clean_md)
    assert clean_rep["status"] == "PASS" and clean_rep["references_count"] == 5, clean_rep

    adj_md = tmp_path / "num_adjacent.md"
    adj_md.write_text(
        "# 1. Methods\n\nEvidence [1][2].\n\n"
        "## References\n\n"
        "[1] Alpha A. One. 2020.\n"
        "[2] Beta B. Two. 2021.\n",
        encoding="utf-8",
    )
    adj_rep = audit_citations(adj_md)
    assert adj_rep["status"] == "PASS" and adj_rep["references_count"] == 2, adj_rep
    bad_md = tmp_path / "num_bad.md"
    bad_md.write_text(
        "# 1. Methods\n\n"
        "Results follow [1, 2-3, 9] with RMSEA 0.068 [0.061, 0.075] and range [-40, 22] ignored.\n\n"
        "## References\n\n"
        "[1] One.\n"
        "[2] Two.\n"
        "[2] Duplicate two.\n"
        "[4] Uncited four with gap at 3.\n",
        encoding="utf-8",
    )
    rep = audit_citations(bad_md)
    assert rep["style"] == "numeric"
    assert rep["status"] == "FINDINGS"
    codes = {f["code"] for f in rep["findings"]}
    assert {"CIT001", "CIT002", "CIT003"} <= codes
    cit001_keys = {f["key"] for f in rep["findings"] if f["code"] == "CIT001"}
    assert "[3]" in cit001_keys and "[9]" in cit001_keys
    assert "[0.061]" not in cit001_keys and "[-40]" not in cit001_keys
    assert any(f["code"] == "CIT003" and f["key"] == "[2]" for f in rep["findings"])
    assert any(f["code"] == "CIT003" and f["key"] == "[3]" for f in rep["findings"])
    assert any(f["code"] == "CIT002" and f["key"] == "[4]" for f in rep["findings"])

    # Large numeric citation range exceeding 51 entries ([1-60]) reconciles cleanly against 60 refs
    large_refs = "\n".join(f"[{i}] Author {i}. Study {i}. 2020." for i in range(1, 61))
    large_num_md = tmp_path / "num_large_range.md"
    large_num_md.write_text(f"# 1. Survey\n\nComprehensive review covers [1-60].\n\n## References\n\n{large_refs}\n", encoding="utf-8")
    large_rep = audit_citations(large_num_md)
    assert large_rep["status"] == "PASS" and large_rep["references_count"] == 60 and large_rep["citations_extracted"] == 60, large_rep

    # Parenthesized-right numeric format (1) Author...) reconciles cleanly; unparseable bibliography emits CIT003 instead of PASS
    paren_num_md = tmp_path / "num_right_paren.md"
    paren_num_md.write_text(
        "# 1. Intro\n\nEvidence [1-3] agrees.\n\n## References\n\n"
        "1) Alpha A. Study one.\n2) Beta B. Study two.\n3) Gamma C. Study three.\n",
        encoding="utf-8",
    )
    paren_num_rep = audit_citations(paren_num_md)
    assert paren_num_rep["status"] == "PASS" and paren_num_rep["references_count"] == 3, paren_num_rep

    unparsed_md = tmp_path / "unparsed_refs.md"
    unparsed_md.write_text(
        "# 1. Intro\n\nSome text without standard citations.\n\n## References\n\n"
        "- Entry without year or numeric index\n- Second unsupported entry\n",
        encoding="utf-8",
    )
    unparsed_rep = audit_citations(unparsed_md)
    assert unparsed_rep["status"] == "FINDINGS" and unparsed_rep["unparsed_references_count"] == 2, unparsed_rep
    assert any(f["code"] == "CIT003" and f["key"] == "references" for f in unparsed_rep["findings"]), unparsed_rep


def test_audit_citations_skips_cleanly_without_references_and_cli_exit_codes(tmp_path: Path):
    no_ref = tmp_path / "paragraph_only.md"
    no_ref.write_text("Only a revised paragraph with (Smith, 2020) and no References heading.\n", encoding="utf-8")
    rep = audit_citations(no_ref)
    assert rep["status"] == "SKIPPED_NO_REFERENCES"

    proc_ok = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "audit_citations.py"), str(no_ref), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert proc_ok.returncode == 0

    proc_err = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "audit_citations.py"), str(tmp_path / "missing.docx"), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert proc_err.returncode == 2


def test_audit_figure_style_fig007_flags_infigure_notes_and_generic_panels_only(tmp_path: Path):
    bad_py = tmp_path / "bad_fig.py"
    bad_py.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.rcParams['axes.unicode_minus'] = False\n"
        "def plot_it():\n"
        "    fig, ax = plt.subplots()\n"
        "    ax.text(0.0, 1.05, 'Panel A')\n"
        "    ax.annotate('Panel 2', xy=(0.5, 0.5))\n"
        "    fig.text(0.02, 0.01, 'Note: Synthetic runs N=100')\n"
        "    ax.text(0.02, 0.02, '註：圖內說明文字不應出現')\n",
        encoding="utf-8",
    )
    findings = lint_python_script(bad_py)
    fig7 = [f for f in findings if f["code"] == "FIG007"]
    assert len(fig7) == 4, findings

    clean_py = tmp_path / "clean_fig.py"
    clean_py.write_text(
        "import matplotlib.pyplot as plt\n"
        "plt.rcParams['axes.unicode_minus'] = False\n"
        "fig, (ax1, ax2) = plt.subplots(1, 2)\n"
        "ax1.text(-0.12, 1.06, 'A', transform=ax1.transAxes, fontweight='bold')\n"
        "ax1.text(0.0, 1.06, 'Panel regression residuals', transform=ax1.transAxes)\n"
        "ax2.text(0.0, 1.06, 'Panel B', transform=ax2.transAxes)  # intentional-panel-label\n"
        "fig.text(\n"
        "    0.02, 0.01,\n"
        "    'Note: legacy archive'  # intentional-note\n"
        ")\n",
        encoding="utf-8",
    )
    assert not [f for f in lint_python_script(clean_py) if f["code"] == "FIG007"]


def test_audit_companion_limits_comp010_table_notes_across_md_tex_and_docx(tmp_path: Path):
    md_bad = tmp_path / "tbl_bad.md"
    md_bad.write_text(
        "Note: Regular body paragraph explaining methods.\n\n"
        "| Model | RMSEA |\n|---|---|\n| A | 0.068 |\n\n"
        "Note. Synthetic illustration (N = 1,200). RMSEA measures misfit across runs. "
        "Rows 1 to 3 use the 4-item primary construct. Row 4 isolates legacy items.\n",
        encoding="utf-8",
    )
    hits_md = check_table_notes(md_bad)
    assert len(hits_md) == 1 and hits_md[0]["code"] == "COMP010"
    assert hits_md[0]["severity"] == "diagnostic"
    assert hits_md[0]["sentences"] == 4

    md_ok = tmp_path / "tbl_ok.md"
    md_ok.write_text(
        "| 模型 | RMSEA [95% CI] |\n|---|---|\n| 模型 A | 0.068 [0.061, 0.075] |\n\n"
        "註：合成資料集（N = 1,200；重複 3 次）；括號為 95% CI。\n",
        encoding="utf-8",
    )
    assert check_table_notes(md_ok) == []

    tex_bad = tmp_path / "tbl_bad.tex"
    tex_bad.write_text(
        "\\begin{table}[htbp]\n\\begin{threeparttable}\n"
        "\\begin{tabular}{lc}\\toprule A & 1 \\\\\\bottomrule\\end{tabular}\n"
        "\\begin{tablenotes}[flushleft]\\small\n"
        "\\item Note. First sentence ($N = 100$). Second explanatory sentence about Fig. 1 et al. "
        "Third interpretative sentence expanding table contents unnecessarily.\n"
        "\\end{tablenotes}\n\\end{threeparttable}\\end{table}\n",
        encoding="utf-8",
    )
    assert [f["code"] for f in check_table_notes(tex_bad)] == ["COMP010"]

    docx_bad = _make_docx(
        tmp_path / "tbl_bad.docx",
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Header</w:t></w:r></w:p></w:tc></w:tr>"
        "<w:tr><w:tc><w:p><w:r><w:t>0.068</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
        "<w:p><w:r><w:t>Note. Sentence one explains N = 1,200. Sentence two discusses scale construction. "
        "Sentence three repeats results already stated in prose.</w:t></w:r></w:p>",
    )
    assert [f["code"] for f in check_table_notes(docx_bad)] == ["COMP010"]


def test_manuscript_check_integrates_citations_and_comp010_by_stage(tmp_path: Path):
    md = tmp_path / "manuscript.md"
    md.write_text(
        "# 1. Results\n\n"
        "Outcomes align with baseline calibration (Smith, 2020).\n\n"
        "| Model | RMSEA |\n|---|---|\n| A | 0.068 |\n\n"
        "Note. Sentence one. Sentence two. Sentence three explains interpretation instead of main text.\n\n"
        "# References\n\n"
        "- Smith, A. (2020). Validated paper. https://doi.org/10.1000/s\n"
        "- Uncited, B. (2019). Unused reference. https://doi.org/10.1000/u\n",
        encoding="utf-8",
    )
    draft_rep = run_manuscript_check(md, stage="draft")
    assert "citations" in draft_rep["checks_run"]
    assert draft_rep["status"] == "PASS_WITH_DIAGNOSTICS"
    assert draft_rep["blocking_count"] == 0
    diag_codes = {f["code"] for f in draft_rep["diagnostic_findings"]}
    assert {"CIT002", "COMP010"} <= diag_codes

    sub_rep = run_manuscript_check(md, stage="submission")
    assert sub_rep["status"] == "FINDINGS"
    assert any(f["code"] == "CIT002" for f in sub_rep["blocking_findings"])

    # CLI check exit 0 in draft with diagnostics, exit 1 in submission
    cli_draft = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "manuscript_check.py"), str(md), "--stage", "draft", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert cli_draft.returncode == 0
    cli_sub = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "manuscript_check.py"), str(md), "--stage", "submission", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert cli_sub.returncode == 1


def test_audit_citations_hyphenated_initials_ordered_coauthors_and_indented_md_code(tmp_path: Path):
    # 1. Hyphenated initials (J.-P.) in coauthor & lead positions, plus mismatch detection
    hyphen_ok = tmp_path / "hyphen_ok.md"
    hyphen_ok.write_text(
        "# 1. Intro\n\n"
        "Evidence appears in (Smith & J.-P. Jones, 2020) and (J.-P. Smith, 2020), "
        "and Smith and J.-P. Jones (2020) agree.\n\n"
        "## References\n\n"
        "- Smith, A., & Jones, J.-P. (2020). Study one.\n"
        "- Smith, J.-P. (2020). Solo study.\n",
        encoding="utf-8",
    )
    rep_hyphen_ok = audit_citations(hyphen_ok)
    assert rep_hyphen_ok["status"] == "PASS" and rep_hyphen_ok["references_count"] == 2 and not rep_hyphen_ok["findings"], rep_hyphen_ok

    hyphen_bad = tmp_path / "hyphen_bad.md"
    hyphen_bad.write_text(
        "# 1. Intro\n\nMismatched initials (Smith & J.-R. Jones, 2020).\n\n"
        "## References\n\n- Smith, A., & Jones, J.-P. (2020). Study one.\n",
        encoding="utf-8",
    )
    rep_hyphen_bad = audit_citations(hyphen_bad)
    assert rep_hyphen_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_hyphen_bad["findings"]), rep_hyphen_bad

    # 2. Preserve coauthor order in team identities & disambiguation (while flagging exact duplicates)
    ordered_md = tmp_path / "ordered_coauthors.md"
    ordered_md.write_text(
        "# 1. Results\n\n"
        "Compare teams (Smith, Jones and Brown, 2020; Smith, Brown and Jones, 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). One.\n"
        "- Smith, A., Brown, C., & Jones, B. (2020). Two.\n",
        encoding="utf-8",
    )
    rep_ordered = audit_citations(ordered_md)
    assert rep_ordered["status"] == "PASS" and rep_ordered["references_count"] == 2 and not rep_ordered["findings"], rep_ordered

    dup_team_md = tmp_path / "dup_team.md"
    dup_team_md.write_text(
        "# 1. Results\n\n(Smith et al., 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). One.\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Duplicate order.\n",
        encoding="utf-8",
    )
    rep_dup_team = audit_citations(dup_team_md)
    assert rep_dup_team["status"] == "FINDINGS" and any(f["code"] == "CIT003" for f in rep_dup_team["findings"]), rep_dup_team

    # 3. Indented CommonMark code blocks ignored while list continuations & hanging-indented References stay intact
    indented_md = tmp_path / "indented_code.md"
    indented_md.write_text(
        "# 1. Methods\n\n"
        "Validated claim (Smith, 2020).\n\n"
        "    print(\"(Ghost, 2021)\")\n\n"
        "    print(\"(Ghost2, 2022)\")\n\n"
        "- Bullet item\n"
        "    citing Jones (2021).\n"
        "- Loose item\n\n"
        "    citing Brown (2022).\n\n"
        "## References\n\n"
        "Smith, A. (2020). Real paper.\n"
        "    Journal of Testing, 1(1), 1-10.\n\n"
        "Jones, B. (2021). Second paper.\n\n"
        "Brown, C. (2022). Third paper.\n",
        encoding="utf-8",
    )
    rep_indented = audit_citations(indented_md)
    assert rep_indented["status"] == "PASS" and rep_indented["references_count"] == 3 and not rep_indented["findings"], rep_indented


def test_audit_citations_lazy_list_continuation_and_spelled_out_text_locators(tmp_path: Path):
    lazy_list_md = tmp_path / "lazy_list.md"
    lazy_list_md.write_text(
        "# 1. Methods\n\n"
        "- First line\n"
        "lazy continuation\n\n"
        "    Smith (2020) confirms this.\n\n"
        "Back to paragraph at column zero.\n\n"
        "    print(\"(Ghost, 2021)\")\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Validated finding.\n",
        encoding="utf-8",
    )
    rep_lazy = audit_citations(lazy_list_md)
    assert rep_lazy["status"] == "PASS" and rep_lazy["references_count"] == 1 and not rep_lazy["findings"], rep_lazy

    loc_md = tmp_path / "spelled_out_locators.md"
    loc_md.write_text(
        "# 1. Literature\n\n"
        "See (Smith, 2020, Chapter 2), Smith (2020, Appendix A), (Jones, 2021, Section 3.2), "
        "Brown (2022, paragraph 4), and (Lee, 2023, Table S1).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). A book.\n"
        "- Jones, B. (2021). Second work.\n"
        "- Brown, C. (2022). Third work.\n"
        "- Lee, D. (2023). Fourth work.\n",
        encoding="utf-8",
    )
    rep_loc = audit_citations(loc_md)
    assert rep_loc["status"] == "PASS" and rep_loc["references_count"] == 4 and not rep_loc["findings"], rep_loc
    sub_loc = run_manuscript_check(loc_md, stage="submission")
    assert sub_loc["status"] == "PASS" and not sub_loc["blocking_findings"], sub_loc


def test_audit_citations_shorthand_locators_surname_homonyms_and_org_acronym_gate(tmp_path: Path):
    # 1. Shorthand year lists followed by page/chapter locators
    shorthand_md = tmp_path / "shorthand_locator.md"
    shorthand_md.write_text(
        "# 1. Results\n\n"
        "Compare (Smith, 2020a, b, p. 4) and Smith (2020a, b, Chapter 2).\n\n"
        "## References\n\n"
        "- Smith, A. (2020a). First study.\n"
        "- Smith, A. (2020b). Second study.\n",
        encoding="utf-8",
    )
    rep_short = audit_citations(shorthand_md)
    assert rep_short["status"] == "PASS" and rep_short["references_count"] == 2 and not rep_short["findings"], rep_short

    # 2. Missing author whose surname overlaps NON_AUTHOR_WORDS must emit CIT001 while date '(May 2021)' stays ignored
    homonym_md = tmp_path / "surname_homonym.md"
    homonym_md.write_text(
        "# 1. Intro\n\n"
        "Smith (2020) agrees with (May, 2021), while the May 2021 flood event and (May 2021) notice are dates.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). A paper.\n",
        encoding="utf-8",
    )
    rep_homonym = audit_citations(homonym_md)
    cit1 = [f for f in rep_homonym["findings"] if f["code"] == "CIT001"]
    assert rep_homonym["status"] == "FINDINGS" and len(cit1) == 1 and cit1[0]["key"] == "may (2021)", rep_homonym
    sub_homonym = run_manuscript_check(homonym_md, stage="submission")
    assert sub_homonym["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in sub_homonym["blocking_findings"]), sub_homonym

    # 3. Organization acronym fallback gated strictly on organization authors
    personal_db_md = tmp_path / "personal_db.md"
    personal_db_md.write_text(
        "# 1. Intro\n\n"
        "Evidence follows (DB, 2020).\n\n"
        "## References\n\n"
        "- Di Baldassarre, G. (2020). A paper.\n",
        encoding="utf-8",
    )
    rep_db = audit_citations(personal_db_md)
    assert rep_db["status"] == "FINDINGS", rep_db
    assert any(f["code"] == "CIT001" and f["key"] == "db (2020)" for f in rep_db["findings"]), rep_db
    assert any(f["code"] == "CIT002" and f["key"] == "di baldassarre (2020)" for f in rep_db["findings"]), rep_db

    org_who_md = tmp_path / "org_who.md"
    org_who_md.write_text(
        "# 1. Intro\n\n"
        "Guidance follows (WHO, 2020).\n\n"
        "## References\n\n"
        "- World Health Organization. (2020). Technical report.\n",
        encoding="utf-8",
    )
    rep_who = audit_citations(org_who_md)
    assert rep_who["status"] == "PASS" and rep_who["references_count"] == 1 and not rep_who["findings"], rep_who


def test_audit_citations_group_acronyms_full_given_names_and_docx_si_footnotes(tmp_path: Path):
    # 1. Unlisted group acronym without listed org nouns matches cleanly (while personal surnames stay gated)
    hrw_md = tmp_path / "hrw_group.md"
    hrw_md.write_text(
        "# 1. Intro\n\n"
        "Documented in recent monitoring (HRW, 2020).\n\n"
        "## References\n\n"
        "- Human Rights Watch. (2020). Annual report.\n",
        encoding="utf-8",
    )
    rep_hrw = audit_citations(hrw_md)
    assert rep_hrw["status"] == "PASS" and rep_hrw["references_count"] == 1 and not rep_hrw["findings"], rep_hrw

    # 2. Spelled-out given names must not enter coauthor list
    solo_full_name_md = tmp_path / "solo_full_given.md"
    solo_full_name_md.write_text(
        "# 1. Intro\n\n"
        "Smith and Alice (2020) agree.\n\n"
        "## References\n\n"
        "- Smith, Alice (2020). A solo-authored paper.\n",
        encoding="utf-8",
    )
    rep_solo_bad = audit_citations(solo_full_name_md)
    assert rep_solo_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_solo_bad["findings"]), rep_solo_bad
    sub_solo_bad = run_manuscript_check(solo_full_name_md, stage="submission")
    assert sub_solo_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in sub_solo_bad["blocking_findings"]), sub_solo_bad

    joint_full_name_md = tmp_path / "joint_full_given.md"
    joint_full_name_md.write_text(
        "# 1. Intro\n\n"
        "Smith (2020) and Smith and Jones (2021) agree.\n\n"
        "## References\n\n"
        "- Smith, Alice (2020). Solo.\n"
        "- Smith, Alice, & Jones, Bob (2021). Joint.\n",
        encoding="utf-8",
    )
    rep_joint_ok = audit_citations(joint_full_name_md)
    assert rep_joint_ok["status"] == "PASS" and rep_joint_ok["references_count"] == 2 and not rep_joint_ok["findings"], rep_joint_ok

    # 3. Word SI-only footnotes must be excluded from main manuscript citation audit
    si_note_unsatisfied_docx = _make_docx(
        tmp_path / "si_note_unsatisfied.docx",
        '<w:p><w:r><w:t>Main body has no citations.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Main ref.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Supporting Information</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>SI discussion carries note.</w:t></w:r><w:r><w:footnoteReference w:id="1"/></w:r></w:p>'
        '<w:p><w:r><w:t>References from Supporting Information</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). SI copy.</w:t></w:r></w:p>',
        footnotes_xml='<w:footnote w:id="1"><w:p><w:r><w:t>SI footnote citing Smith (2020).</w:t></w:r></w:p></w:footnote>',
    )
    rep_si_uncited = audit_citations(si_note_unsatisfied_docx)
    assert rep_si_uncited["citations_extracted"] == 0 and any(
        f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in rep_si_uncited["findings"]
    ), rep_si_uncited

    si_note_isolated_docx = _make_docx(
        tmp_path / "si_note_isolated.docx",
        '<w:p><w:r><w:t>Main body cites Smith (2020).</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). Main ref.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Supporting Information</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>SI discussion carries isolated note.</w:t></w:r><w:r><w:footnoteReference w:id="2"/></w:r></w:p>'
        '<w:p><w:r><w:t>References from Supporting Information</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Jones, B. (2021). SI only.</w:t></w:r></w:p>',
        footnotes_xml='<w:footnote w:id="2"><w:p><w:r><w:t>SI footnote citing Jones (2021).</w:t></w:r></w:p></w:footnote>',
    )
    rep_si_isolated = audit_citations(si_note_isolated_docx)
    assert rep_si_isolated["status"] == "PASS" and not rep_si_isolated["findings"], rep_si_isolated


def test_audit_citations_etal_named_coauthor_single_ref_order_compound_surname_and_empty_note_para(tmp_path: Path):
    # 1. Explicitly named coauthor before 'et al.' must be validated against References
    etal_bad_md = tmp_path / "etal_wrong_coauthor.md"
    etal_bad_md.write_text(
        "# 1. Intro\n\n"
        "Claims differ (Smith, Wrong, et al., 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Paper.\n",
        encoding="utf-8",
    )
    rep_etal_bad = audit_citations(etal_bad_md)
    assert rep_etal_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_etal_bad["findings"]), rep_etal_bad
    assert run_manuscript_check(etal_bad_md, stage="submission")["status"] == "FINDINGS"

    etal_good_md = tmp_path / "etal_good_coauthor.md"
    etal_good_md.write_text(
        "# 1. Intro\n\n"
        "Claims align (Smith, Jones, et al., 2020) and Smith, Jones, et al. (2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Paper.\n",
        encoding="utf-8",
    )
    rep_etal_good = audit_citations(etal_good_md)
    assert rep_etal_good["status"] == "PASS" and not rep_etal_good["findings"], rep_etal_good

    # 2. Single-candidate match still enforces explicit coauthor sequence
    single_order_bad_md = tmp_path / "single_order_bad.md"
    single_order_bad_md.write_text(
        "# 1. Intro\n\n"
        "Swapped order (Smith, Brown and Jones, 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., & Brown, C. (2020). Paper.\n",
        encoding="utf-8",
    )
    rep_order_bad = audit_citations(single_order_bad_md)
    assert rep_order_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_order_bad["findings"]), rep_order_bad
    assert run_manuscript_check(single_order_bad_md, stage="submission")["status"] == "FINDINGS"

    # 3. Compound coauthor surname without internal comma stays intact
    compound_md = tmp_path / "compound_surname.md"
    compound_md.write_text(
        "# 1. Intro\n\n"
        "See (Smith & García Márquez, 2020).\n\n"
        "## References\n\n"
        "- Smith, A., & García Márquez (2020). Study.\n",
        encoding="utf-8",
    )
    rep_compound = audit_citations(compound_md)
    assert rep_compound["status"] == "PASS" and rep_compound["references_count"] == 1 and not rep_compound["findings"], rep_compound

    # 4. Textless Word paragraphs (e.g. drawing + footnote marker only) retain live footnotes
    empty_note_docx = _make_docx(
        tmp_path / "empty_para_footnote.docx",
        '<w:p><w:r><w:drawing/><w:footnoteReference w:id="1"/></w:r></w:p>'
        '<w:p><w:r><w:t>References</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Smith, A. (2020). First ref.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Jones, B. (2021). Second ref.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Figures</w:t></w:r></w:p>'
        '<w:p><w:r><w:drawing/><w:footnoteReference w:id="2"/></w:r></w:p>',
        footnotes_xml=(
            '<w:footnote w:id="1"><w:p><w:r><w:t>Figure note cites Smith (2020).</w:t></w:r></w:p></w:footnote>'
            '<w:footnote w:id="2"><w:p><w:r><w:t>Post-ref caption note cites Jones (2021).</w:t></w:r></w:p></w:footnote>'
        ),
    )
    rep_empty_note = audit_citations(empty_note_docx)
    assert rep_empty_note["status"] == "PASS" and rep_empty_note["references_count"] == 2 and not rep_empty_note["findings"], rep_empty_note


def test_audit_citations_non_etal_requires_complete_team_and_cjk_prefix_with_coauthors(tmp_path: Path):
    # 1. Explicit non-et-al team must match full reference team size (cannot silently drop extra authors)
    short_team_md = tmp_path / "short_team_non_etal.md"
    short_team_md.write_text(
        "# 1. Intro\n\n"
        "Claims differ (Smith and Jones, 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., Brown, C., & Green, D. (2020). Paper.\n",
        encoding="utf-8",
    )
    rep_short = audit_citations(short_team_md)
    assert rep_short["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_short["findings"]), rep_short
    assert run_manuscript_check(short_team_md, stage="submission")["status"] == "FINDINGS"

    etal_prefix_md = tmp_path / "etal_prefix_four.md"
    etal_prefix_md.write_text(
        "# 1. Intro\n\n"
        "Claims align (Smith, Jones, et al., 2020).\n\n"
        "## References\n\n"
        "- Smith, A., Jones, B., Brown, C., & Green, D. (2020). Paper.\n",
        encoding="utf-8",
    )
    rep_etal_prefix = audit_citations(etal_prefix_md)
    assert rep_etal_prefix["status"] == "PASS" and not rep_etal_prefix["findings"], rep_etal_prefix

    # 2. CJK prose prefix before named coauthor + 等 still strips cleanly
    cjk_prefix_md = tmp_path / "cjk_prefix_etal.md"
    cjk_prefix_md.write_text(
        "# 1. 前言\n\n"
        "根據王小明、李小華等（2020）的研究，結果一致。\n\n"
        "## 參考文獻\n\n"
        "- 王小明、李小華、陳大明（2020）。論文。\n",
        encoding="utf-8",
    )
    rep_cjk_ok = audit_citations(cjk_prefix_md)
    assert rep_cjk_ok["status"] == "PASS" and rep_cjk_ok["references_count"] == 1 and not rep_cjk_ok["findings"], rep_cjk_ok

    cjk_wrong_co_md = tmp_path / "cjk_wrong_coauthor.md"
    cjk_wrong_co_md.write_text(
        "# 1. 前言\n\n"
        "根據王小明、陳大明等（2020）的研究，結果一致。\n\n"
        "## 參考文獻\n\n"
        "- 王小明、李小華、陳大明（2020）。論文。\n",
        encoding="utf-8",
    )
    rep_cjk_bad = audit_citations(cjk_wrong_co_md)
    assert rep_cjk_bad["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_cjk_bad["findings"]), rep_cjk_bad


def test_audit_citations_markdown_shortcut_reference_links(tmp_path: Path):
    shortcut_md = tmp_path / "shortcut_links.md"
    shortcut_md.write_text(
        "# 1. Intro\n\n"
        "[Smith] (2020) agrees with ([Jones], 2021) while ([IPCC], 2022) keeps its bracket alias.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). [Paper].\n"
        "- Jones, B. (2021). Second. https://doi.org/10.1000/j\n"
        "- Intergovernmental Panel on Climate Change [IPCC]. (2022). Report. https://doi.org/10.1000/ipcc\n\n"
        "[Smith]: https://example.org/paper\n"
        "[Jones]: https://example.org/j\n"
        "[Paper]: https://doi.org/10.1000/s\n",
        encoding="utf-8",
    )
    rep_short = audit_citations(shortcut_md, check_doi=True)
    assert rep_short["status"] == "PASS" and rep_short["references_count"] == 3 and not rep_short["findings"], rep_short
    sub_short = run_manuscript_check(shortcut_md, stage="submission")
    assert sub_short["status"] == "PASS" and not sub_short["blocking_findings"], sub_short

    num_shortcut_md = tmp_path / "num_shortcut_links.md"
    num_shortcut_md.write_text(
        "# 1. Methods\n\n"
        "See prior model [1].\n\n"
        "## References\n\n"
        "[1] Alpha A. Study. 2020.\n\n"
        "[1]: https://example.org/one\n",
        encoding="utf-8",
    )
    rep_num = audit_citations(num_shortcut_md)
    assert rep_num["status"] == "PASS" and rep_num["style"] == "numeric" and rep_num["references_count"] == 1 and not rep_num["findings"], rep_num


def test_audit_citations_linked_agency_aliases_propagated_acronyms_and_contradictory_org_names(tmp_path: Path):
    # 1. Shortcut link definition with same acronym must NOT erase [CDC] alias in References
    linked_agency_md = tmp_path / "linked_agency.md"
    linked_agency_md.write_text(
        "# 1. Intro\n\n"
        "Guidance follows CDC (2020).\n\n"
        "## References\n\n"
        "- Centers for Disease Control and Prevention [CDC]. (2020). Report.\n\n"
        "[CDC]: https://example.org/cdc\n",
        encoding="utf-8",
    )
    rep_linked = audit_citations(linked_agency_md, check_doi=True)
    assert rep_linked["status"] == "PASS" and rep_linked["references_count"] == 1 and not rep_linked["findings"], rep_linked

    # 2. Body-declared organization alias propagates across citations when References lacks [CDC]
    prop_md = tmp_path / "propagated_org_alias.md"
    prop_md.write_text(
        "# 1. Intro\n\n"
        "Initial notice (Centers for Disease Control and Prevention [CDC], 2020) and later updates (CDC, 2020) agree.\n\n"
        "## References\n\n"
        "- Centers for Disease Control and Prevention. (2020). Report.\n",
        encoding="utf-8",
    )
    rep_prop = audit_citations(prop_md)
    assert rep_prop["status"] == "PASS" and rep_prop["references_count"] == 1 and not rep_prop["findings"], rep_prop
    assert run_manuscript_check(prop_md, stage="submission")["status"] == "PASS"

    # 3. Contradictory full org name must NOT match solely via acronym collision
    contradict_md = tmp_path / "contradict_org_alias.md"
    contradict_md.write_text(
        "# 1. Intro\n\n"
        "Mismatch claim (Other Organization [WHO], 2020).\n\n"
        "## References\n\n"
        "- World Health Organization. (2020). A report.\n",
        encoding="utf-8",
    )
    rep_contr = audit_citations(contradict_md)
    assert rep_contr["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_contr["findings"]), rep_contr
    assert any(f["code"] == "CIT002" for f in rep_contr["findings"]), rep_contr
    assert run_manuscript_check(contradict_md, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_narrative_paren_org_alias_and_org_name_variants(tmp_path: Path):
    # 1. APA 7th narrative parenthesized alias declaration propagates across subsequent mentions
    narr_alias_md = tmp_path / "narr_org_alias.md"
    narr_alias_md.write_text(
        "# 1. Intro\n\n"
        "Centers for Disease Control and Prevention (CDC, 2020) issued guidance, and CDC (2020) later updated it.\n\n"
        "## References\n\n"
        "- Centers for Disease Control and Prevention. (2020). Report.\n",
        encoding="utf-8",
    )
    rep_narr = audit_citations(narr_alias_md)
    assert rep_narr["status"] == "PASS" and rep_narr["references_count"] == 1 and not rep_narr["findings"], rep_narr
    assert run_manuscript_check(narr_alias_md, stage="submission")["status"] == "PASS"

    # 2. Geographic/spelling org name variants sharing an explicit acronym reconcile cleanly
    usgs_md = tmp_path / "usgs_variant.md"
    usgs_md.write_text(
        "# 1. Intro\n\n"
        "Survey data follow (U.S. Geological Survey [USGS], 2020) and USGS (2020).\n\n"
        "## References\n\n"
        "- United States Geological Survey [USGS]. (2020). Report.\n",
        encoding="utf-8",
    )
    rep_usgs = audit_citations(usgs_md)
    assert rep_usgs["status"] == "PASS" and rep_usgs["references_count"] == 1 and not rep_usgs["findings"], rep_usgs

    # 3. Ordinary prose before an acronym citation stays ignored
    prose_before_acr_md = tmp_path / "prose_before_acr.md"
    prose_before_acr_md.write_text(
        "# 1. Intro\n\n"
        "Flood maps in New York (FEMA, 2026a) show elevated risk.\n\n"
        "## References\n\n"
        "- FEMA. (2026a). Historical claims.\n",
        encoding="utf-8",
    )
    rep_prose = audit_citations(prose_before_acr_md)
    assert rep_prose["status"] == "PASS" and rep_prose["references_count"] == 1 and not rep_prose["findings"], rep_prose

    # 4. Contradictory full org name is rejected even when References explicitly declares [WHO]
    contradict_explicit_md = tmp_path / "contradict_explicit_who.md"
    contradict_explicit_md.write_text(
        "# 1. Intro\n\n"
        "Mismatch claim (Other Organization [WHO], 2020).\n\n"
        "## References\n\n"
        "- World Health Organization [WHO]. (2020). A report.\n",
        encoding="utf-8",
    )
    rep_contr_exp = audit_citations(contradict_explicit_md)
    assert rep_contr_exp["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_contr_exp["findings"]), rep_contr_exp
    assert any(f["code"] == "CIT002" for f in rep_contr_exp["findings"]), rep_contr_exp


def test_audit_citations_distinct_org_shared_acronym_and_markdown_auto_ordered_refs(tmp_path: Path):
    # 1. Different organizations sharing both an acronym and a token must stay distinct
    apa_md = tmp_path / "apa_conflict.md"
    apa_md.write_text(
        "# 1. Intro\n\n"
        "Guidance cited (American Psychological Association [APA], 2020).\n\n"
        "## References\n\n"
        "- American Psychiatric Association [APA]. (2020). Report.\n",
        encoding="utf-8",
    )
    rep_apa = audit_citations(apa_md)
    assert rep_apa["status"] == "FINDINGS" and any(f["code"] == "CIT001" for f in rep_apa["findings"]), rep_apa
    assert any(f["code"] == "CIT002" for f in rep_apa["findings"]), rep_apa
    assert run_manuscript_check(apa_md, stage="submission")["status"] == "FINDINGS"

    # 2. Markdown auto-numbered ordered-list bibliography renders sequentially (1., 2., ...)
    md_auto_ol = tmp_path / "md_auto_ordered_refs.md"
    md_auto_ol.write_text(
        "# 1. Intro\n\n"
        "Evidence [1, 2].\n\n"
        "## References\n\n"
        "1. Alpha A. One. 2020.\n"
        "1. Beta B. Two. 2021.\n",
        encoding="utf-8",
    )
    rep_ol = audit_citations(md_auto_ol)
    assert rep_ol["status"] == "PASS" and rep_ol["style"] == "numeric" and rep_ol["references_count"] == 2 and not rep_ol["findings"], rep_ol
    assert run_manuscript_check(md_auto_ol, stage="submission")["status"] == "PASS"

    # 3. Plain-text duplicate '1.' entries stay literal and emit CIT003
    txt_dup_num = tmp_path / "txt_dup_num.txt"
    txt_dup_num.write_text(
        "Evidence [1, 2].\n\n"
        "References\n\n"
        "1. Alpha A. One. 2020.\n"
        "1. Beta B. Two. 2021.\n",
        encoding="utf-8",
    )
    rep_txt_dup = audit_citations(txt_dup_num)
    assert rep_txt_dup["status"] == "FINDINGS" and any(f["code"] == "CIT003" for f in rep_txt_dup["findings"]), rep_txt_dup


def test_audit_citations_markdown_plus_bullets_and_html_entities(tmp_path: Path):
    plus_entities_md = tmp_path / "plus_and_entities.md"
    plus_entities_md.write_text(
        "# 1. Intro\n\n"
        "Smith &amp; Jones (2020) and O&#39;Connor (2021) agree on calibration.\n\n"
        "## References\n\n"
        "+ Smith, A., &amp; Jones, B. (2020). First study.\n"
        "+ O&rsquo;Connor, P. (2021). Second study.\n",
        encoding="utf-8",
    )
    rep_pe = audit_citations(plus_entities_md)
    assert rep_pe["status"] == "PASS" and rep_pe["references_count"] == 2 and not rep_pe["findings"], rep_pe
    assert run_manuscript_check(plus_entities_md, stage="submission")["status"] == "PASS"


def test_audit_citations_long_numeric_range_reports_missing_endpoints(tmp_path: Path):
    refs_59 = "\n".join(f"[{i}] Author {i}. Study {i}. 2020." for i in range(1, 60))
    cites_59 = ", ".join(str(i) for i in range(1, 60))
    range_over_md = tmp_path / "long_range_missing_60.md"
    range_over_md.write_text(
        f"# 1. Survey\n\nBaseline covers [{cites_59}] and extends to [1-60].\n\n## References\n\n{refs_59}\n",
        encoding="utf-8",
    )
    rep_60 = audit_citations(range_over_md)
    assert rep_60["status"] == "FINDINGS" and any(
        f["code"] == "CIT001" and f["key"] == "[60]" for f in rep_60["findings"]
    ), rep_60
    assert run_manuscript_check(range_over_md, stage="submission")["status"] == "FINDINGS"

    refs_5 = "\n".join(f"[{i}] Author {i}. Study {i}. 2020." for i in range(1, 6))
    huge_range_md = tmp_path / "huge_out_of_bounds_range.md"
    huge_range_md.write_text(
        f"# 1. Survey\n\nBounds [1-50000].\n\n## References\n\n{refs_5}\n",
        encoding="utf-8",
    )
    rep_huge = audit_citations(huge_range_md)
    assert rep_huge["status"] == "FINDINGS", rep_huge
    cit001 = {f["key"] for f in rep_huge["findings"] if f["code"] == "CIT001"}
    assert {"[6]", "[50000]"} <= cit001, rep_huge


def test_audit_citations_markdown_multitick_code_spans_and_backslash_escapes(tmp_path: Path) -> None:
    md_path = tmp_path / "md_ticks_escapes.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "We ignore ``Example with `backtick and (Ghost, 2021)`` in prose while citing Smith \\& Jones (2020) "
        "and O\\'Connor (2021).\n\n"
        "## References\n\n"
        "- Smith, A., \\& Jones, B. (2020). Paper. *Journal*, 1(2), 3-4.\n"
        "- O\\'Connor, P. (2021). Second. *Review*, 5(1), 10-20.\n",
        encoding="utf-8",
    )

    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep

    chk = run_manuscript_check(md_path, stage="submission")
    assert chk["status"] == "PASS", chk


def test_audit_citations_markdown_html_comment_backtick_and_code_span_comment(tmp_path: Path) -> None:
    md_path = tmp_path / "md_comment_backtick.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "<!-- draft ` marker -->\n"
        "Smith (2020) confirms this with `code`, and use `<!--` before Jones (2021) and `-->` after.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Comment isolation. *Journal*, 1(1), 1-5.\n"
        "- Jones, B. (2021). Code span isolation. *Review*, 2(1), 6-10.\n",
        encoding="utf-8",
    )

    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep

    chk = run_manuscript_check(md_path, stage="submission")
    assert chk["status"] == "PASS", chk


def test_audit_citations_undated_disambiguation_suffixes(tmp_path: Path) -> None:
    refs_block = (
        "## References\n\n"
        "- Smith, A. (n.d.-a). First undated report. https://doi.org/10.1000/nd-a\n"
        "- Smith, A. (n.d.-b). Second undated report. https://doi.org/10.1000/nd-b\n"
        "- Smith, A. (2020). Dated study. https://doi.org/10.1000/2020\n"
    )
    ok_md = tmp_path / "nd_suffix_ok.md"
    ok_md.write_text(
        "# Manuscript\n\n"
        "Prior evidence (Smith, n.d.-a, n.d.-b) and Smith (n.d.-a, -b) align with (Smith, 2020, n.d.-a, n. 4).\n\n"
        f"{refs_block}",
        encoding="utf-8",
    )
    rep_ok = audit_citations(ok_md)
    assert rep_ok["status"] == "PASS" and rep_ok["references_count"] == 3 and not rep_ok["findings"], rep_ok
    assert run_manuscript_check(ok_md, stage="submission")["status"] == "PASS"

    ambig_md = tmp_path / "nd_bare_ambig.md"
    ambig_md.write_text(
        "# Manuscript\n\n"
        "Bare undated cite (Smith, n.d.) with dated (Smith, 2020).\n\n"
        f"{refs_block}",
        encoding="utf-8",
    )
    rep_ambig = audit_citations(ambig_md)
    assert rep_ambig["status"] == "FINDINGS" and any(
        f["code"] == "CIT003" and f["key"] == "smith (n.d.)" for f in rep_ambig["findings"]
    ), rep_ambig

    missing_md = tmp_path / "nd_suffix_missing.md"
    missing_md.write_text(
        "# Manuscript\n\n"
        "See (Smith, n.d.-a, n.d.-b, n.d.-c) and (Smith, 2020).\n\n"
        f"{refs_block}",
        encoding="utf-8",
    )
    rep_missing = audit_citations(missing_md)
    assert rep_missing["status"] == "FINDINGS" and any(
        f["code"] == "CIT001" and f["key"] == "smith (n.d.-c)" for f in rep_missing["findings"]
    ), rep_missing


def test_audit_citations_numeric_large_numbering_gap_reports_capped_and_summary(tmp_path: Path) -> None:
    gap_md = tmp_path / "numeric_large_gap.md"
    gap_md.write_text(
        "# Manuscript\n\n"
        "Evidence [1, 28].\n\n"
        "## References\n\n"
        "[1] Alpha A. First study. 2020.\n"
        "[28] Omega Z. Last study. 2024.\n",
        encoding="utf-8",
    )
    rep = audit_citations(gap_md)
    assert rep["status"] == "FINDINGS", rep
    cit003 = [f for f in rep["findings"] if f["code"] == "CIT003"]
    assert {f["key"] for f in cit003} == {f"[{i}]" for i in range(2, 27)} | {"[1-28]"}, cit003
    summary = next(f for f in cit003 if f["key"] == "[1-28]")
    assert "1 additional missing" in summary["message"] and "26 total missing" in summary["message"], summary

    chk = run_manuscript_check(gap_md, stage="submission")
    assert chk["status"] == "FINDINGS", chk


def test_audit_citations_markdown_wrapped_title_not_split_as_reference(tmp_path: Path) -> None:
    for prefix in ("- ", ""):
        md_path = tmp_path / f"wrapped_title_{'bullet' if prefix else 'plain'}.md"
        md_path.write_text(
            "# Manuscript\n\n"
            "Smith (2020) establishes the baseline.\n\n"
            "## References\n\n"
            f"{prefix}Smith, A. (2020).\n"
            "Impacts of climate change (2019). Journal.\n",
            encoding="utf-8",
        )
        rep = audit_citations(md_path)
        assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
        assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_footnote_excludes_indented_and_fenced_code(tmp_path: Path) -> None:
    md_path = tmp_path / "md_footnote_code.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees.[^n]\n\n"
        "[^n]: An example:\n\n"
        '        print("(Ghost, 2021)")\n\n'
        "    ```python\n"
        '    print("(Phantom, 2022)")\n'
        "    ```\n\n"
        "    And Jones (2021) concurs.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Main result. *Journal*, 1(1), 1-4.\n"
        "- Jones, B. (2021). Footnote corroboration. *Review*, 2(1), 5-9.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_inline_html_formatting_and_code_tags(tmp_path: Path) -> None:
    md_path = tmp_path / "md_inline_html.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "<em>Smith</em> (2020), <strong>Jones</strong> (2021), and "
        '<a href="https://example.org/paper">Lee</a> (2022) report results '
        "while <code>(Ghost, 2023)</code> is literal code.\n\n"
        "## References\n\n"
        '- <em>Smith</em>, A. (2020). Emphasized ref. https://doi.org/10.1000/smith\n'
        "- Jones, B. (2021). Plain ref. https://doi.org/10.1000/jones\n"
        '- Lee, C. (2022). <a href="https://doi.org/10.1000/lee">Paper</a>.\n',
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=True)
    assert rep["status"] == "PASS" and rep["references_count"] == 3 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_footnote_first_line_list_continuation(tmp_path: Path) -> None:
    md_path = tmp_path / "md_footnote_first_line_list.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "See details.[^n]\n\n"
        "[^n]: - A list item\n\n"
        "        Smith (2020) confirms this.\n\n"
        '          print("(Ghost, 2021)")\n\n'
        "## References\n\n"
        "- Smith, A. (2020). Confirmed list continuation. *Journal*, 1(1), 1-4.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_blockquoted_fenced_code_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_blockquoted_fences.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) establishes the result.\n\n"
        "> ~~~python\n"
        '> print("(Ghost, 2021)")\n'
        "> ~~~\n\n"
        "> > ```python\n"
        '> > print("(Phantom, 2022)")\n\n'
        "Jones (2021) follows outside the unclosed blockquoted fence.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First result. *Journal*, 1(1), 1-3.\n"
        "- Jones, B. (2021). Second result. *Review*, 2(1), 4-7.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_unterminated_html_comment_strips_to_eof(tmp_path: Path) -> None:
    md_path = tmp_path / "md_unterminated_comment.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Body prose makes no citation claims.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Hidden by comment. *Journal*, 1(1), 1-3.\n\n"
        "## Tables\n\n"
        "<!--\n"
        "Smith (2020)\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS_WITH_DIAGNOSTICS" and rep["citations_extracted"] == 0 and any(
        f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_html_comment_with_unmatched_fence_preserves_references(tmp_path: Path) -> None:
    md_path = tmp_path / "md_comment_unmatched_fence.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees with (Ghost, 2021).\n\n"
        "<!--\n"
        "~~~python\n"
        "-->\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and rep["references_count"] == 1 and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"

    ok_md = tmp_path / "md_inline_comment_unmatched_fence.md"
    ok_md.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees <!-- draft\n"
        "~~~python\n"
        "-->\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_ok = audit_citations(ok_md)
    assert rep_ok["status"] == "PASS" and rep_ok["references_count"] == 1 and not rep_ok["findings"], rep_ok
    assert run_manuscript_check(ok_md, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_list_nested_fenced_code_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_list_nested_fences.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees.\n\n"
        "1. Example:\n\n"
        "    ~~~python\n"
        '    print("(Ghost, 2021)")\n'
        "    ~~~\n\n"
        "- Bullet example:\n\n"
        "  ```python\n"
        '  print("(Phantom, 2022)")\n'
        "  ```\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_multiline_code_span_with_html_comment_preserves_references(tmp_path: Path) -> None:
    md_path = tmp_path / "md_multiline_tick_comment.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "We show `multiline\n"
        "<!--\n"
        "example` and Smith (2020) disagrees with (Ghost, 2021).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and rep["references_count"] == 1 and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_formatted_references_heading_preserves_indented_doi(tmp_path: Path) -> None:
    md_path = tmp_path / "md_formatted_refs_indented_doi.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) establishes the result.\n\n"
        "**References**\n\n"
        "Smith, A. (2020). Study.\n\n"
        "    https://doi.org/10.1000/smith\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=True)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_accented_given_name_initial_normalization(tmp_path: Path) -> None:
    refs = "## References\n\n- Smith, Émile (2020). Paper. *Journal*, 1(1), 1-4.\n"
    ok_md = tmp_path / "accent_initial_ok.md"
    ok_md.write_text(
        f"# Manuscript\n\nBoth E. Smith (2020) and É. Smith (2020) refer to the same work.\n\n{refs}",
        encoding="utf-8",
    )
    rep_ok = audit_citations(ok_md)
    assert rep_ok["status"] == "PASS" and rep_ok["references_count"] == 1 and not rep_ok["findings"], rep_ok
    assert run_manuscript_check(ok_md, stage="submission")["status"] == "PASS"

    bad_md = tmp_path / "accent_initial_mismatch.md"
    bad_md.write_text(
        f"# Manuscript\n\nM. Smith (2020) is a different author.\n\n{refs}",
        encoding="utf-8",
    )
    rep_bad = audit_citations(bad_md)
    assert rep_bad["status"] == "FINDINGS" and any(
        f["code"] == "CIT001" for f in rep_bad["findings"]
    ) and any(
        f["code"] == "CIT002" for f in rep_bad["findings"]
    ), rep_bad
    assert run_manuscript_check(bad_md, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_script_and_style_blocks_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_script_style.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Visible body prose cites nothing.\n\n"
        "<script>\n"
        'const cite = "Smith (2020)";\n'
        "</script>\n\n"
        "<style>\n"
        "/* Jones (2021) */\n"
        "</style>\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Script exclusion. *Journal*, 1(1), 1-3.\n"
        "- Jones, B. (2021). Style exclusion. *Review*, 2(1), 4-7.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS_WITH_DIAGNOSTICS" and rep["citations_extracted"] == 0, rep
    cit002 = {f["key"] for f in rep["findings"] if f["code"] == "CIT002"}
    assert {"smith (2020)", "jones (2021)"} <= cit002, rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_blockquoted_script_and_comment_end_with_quote(tmp_path: Path) -> None:
    md_path = tmp_path / "md_blockquoted_html_end.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "> <script>\n"
        '> const x = "Ignored (2021)";\n\n'
        "> <!--\n"
        "> unclosed quote comment\n\n"
        "Smith (2020) disagrees with (Ghost, 2021).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and rep["references_count"] == 1 and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_code_span_stops_at_list_item_boundary(tmp_path: Path) -> None:
    md_path = tmp_path / "md_list_literal_backticks.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) notes:\n\n"
        "- A literal backtick: `\n"
        "- (Ghost, 2021)\n"
        "- Another literal backtick: `\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_solo_citation_does_not_match_coauthored_reference(tmp_path: Path) -> None:
    md_path = tmp_path / "solo_on_coauthored_ref.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) reported the finding.\n\n"
        "## References\n\n"
        "- Smith, A., & Jones, B. (2020). A coauthored paper. *Journal*, 1(1), 1-5.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS", rep
    assert any(f["code"] == "CIT001" and f["key"] == "smith (2020)" for f in rep["findings"]), rep
    assert any(f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in rep["findings"]), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_multiline_code_span_numbered_continuation(tmp_path: Path) -> None:
    md_path = tmp_path / "md_code_span_2_example.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "We show `<!--\n"
        "2. example`.\n\n"
        "Smith (2020) disagrees with (Ghost, 2021).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and rep["references_count"] == 1 and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_lazy_quoted_inline_html_comment_stays_hidden(tmp_path: Path) -> None:
    md_path = tmp_path / "md_lazy_quote_comment.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "> Text <!-- draft\n"
        "Smith (2020)\n"
        "-->\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Hidden by lazy quote comment.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS_WITH_DIAGNOSTICS" and rep["citations_extracted"] == 0 and any(
        f["code"] == "CIT002" and f["key"] == "smith (2020)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_inline_link_all_title_delimiters(tmp_path: Path) -> None:
    md_path = tmp_path / "md_link_title_delimiters.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "[Smith](https://example.org/paper 'Paper') (2020), "
        "[Jones](https://example.org/p2 (Second)) (2021), and "
        '[Lee](<https://example.org/p 3> "Third") (2022) agree.\n\n'
        "## References\n\n"
        "- Smith, A. (2020). One. https://doi.org/10.1000/smith\n"
        "- Jones, B. (2021). Two. https://doi.org/10.1000/jones\n"
        "- Lee, C. (2022). [Three](<https://doi.org/10.1000/lee> 'DOI').\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=True)
    assert rep["status"] == "PASS" and rep["references_count"] == 3 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_list_continuation_backtick_does_not_swallow_next_item(tmp_path: Path) -> None:
    md_path = tmp_path / "md_list_cont_backtick.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) notes:\n\n"
        "1. First item\n"
        "   A literal backtick: `\n"
        "2. (Ghost, 2021)\n"
        "3. Another literal backtick: `\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "FINDINGS" and any(
        f["code"] == "CIT001" and f["key"] == "ghost (2021)" for f in rep["findings"]
    ), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"


def test_audit_citations_markdown_first_line_list_item_fenced_code_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_first_line_list_fence.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees.\n\n"
        "- ~~~python\n"
        '  print("(Ghost, 2021)")\n'
        "  ~~~\n\n"
        "1. ```python\n"
        '   print("(Phantom, 2022)")\n'
        "   ```\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_non_interrupting_numbered_line_does_not_open_list(tmp_path: Path) -> None:
    md_path = tmp_path / "md_non_interrupting_2_code_span.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees.\n"
        "2. This continues the paragraph.\n"
        "A code sample: `(Ghost, 2021)\n"
        "3. example`.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_list_item_prose_after_first_line_fence_preserved(tmp_path: Path) -> None:
    md_path = tmp_path / "md_list_first_fence_then_prose.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "- ~~~python\n"
        "  print(1)\n"
        "  ~~~\n\n"
        "    Smith (2020) confirms this.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_original_and_republication_year_pair_reconciles_as_one_source(tmp_path: Path) -> None:
    md_path = tmp_path / "republication_years.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "(Smith, 1900/2020) and Jones (1859/2003a, b) confirm this.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Reprinted paper. (Original work published 1900)\n"
        "- Jones, B. (1859/2003a). First edition.\n"
        "- Jones, B. (2003b). Companion.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path)
    assert rep["status"] == "PASS" and rep["references_count"] == 3 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_multiline_wrapped_link_title_unwrapped(tmp_path: Path) -> None:
    md_path = tmp_path / "md_wrapped_link_title.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "[Smith](https://example.org/paper\n"
        " 'Title') (2020) and [Jones\n"
        "](https://example.org/j\n"
        " (Subtitle)) (2021) agree.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Paper. [DOI](https://doi.org/10.1000/smith\n"
        " 'Link')\n"
        "- Jones, B. (2021). Second. https://doi.org/10.1000/jones\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=True)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_soft_wrapped_emphasis_unwrapped(tmp_path: Path) -> None:
    md_path = tmp_path / "md_soft_wrapped_emphasis.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "*Smith\n"
        "and Jones* (2020) and **Alpha\n"
        "and Beta** (2021) as well as \\*Literal\n"
        "Asterisks\\* agree.\n\n"
        "## References\n\n"
        "- Smith, A., & Jones, B. (2020). First study.\n"
        "- Alpha, C., & Beta, D. (2021). Second study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_indented_code_directly_below_heading_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_heading_then_indented_code.md"
    md_path.write_text(
        "# Example\n"
        "    (Ghost, 2021)\n\n"
        "Smith (2020) reports real results.\n\n"
        "---\n"
        "    (Phantom, 2022)\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_nested_heading_inside_list_preserves_list_context(tmp_path: Path) -> None:
    md_path = tmp_path / "md_nested_heading_in_list.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "1. First item\n"
        "   ## Subheading\n\n"
        "       (Ghost, 2021)\n\n"
        "   Continuing list item citing Smith (2020).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_standalone_dashes_and_equals_not_breaks(tmp_path: Path) -> None:
    md_path = tmp_path / "md_dashes_equals.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "--\n"
        "    Smith (2020) agrees.\n\n"
        "===\n"
        "    Jones (2021) concurs.\n\n"
        "Section\n"
        "==\n"
        "    (Ghost1, 2020)\n\n"
        "- - -\n"
        "    (Ghost2, 2021)\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First study.\n"
        "- Jones, B. (2021). Second study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_setext_heading_inside_list_and_blockquote(tmp_path: Path) -> None:
    md_path = tmp_path / "md_setext_in_container.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "- Example\n"
        "  ===\n"
        "      (Ghost1, 2021)\n\n"
        "> Example\n"
        "> ===\n"
        ">     (Ghost2, 2022)\n\n"
        "- Intro\n\n"
        "  --\n"
        "      Smith (2020) agrees.\n\n"
        "- Lazy\n"
        "===\n"
        "    Jones (2021) concurs.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First study.\n"
        "- Jones, B. (2021). Second study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_pre_block_with_fence_opener_preserves_references(tmp_path: Path) -> None:
    md_fail = tmp_path / "md_pre_fence_fail.md"
    md_fail.write_text(
        "Smith (2020) agrees with (Ghost, 2021).\n\n"
        "<pre>\n"
        "~~~python\n"
        "</pre>\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_fail = audit_citations(md_fail, check_doi=False)
    assert rep_fail["status"] == "FINDINGS" and rep_fail["references_count"] == 1, rep_fail
    assert any(f.get("code") == "CIT001" and "ghost" in str(f).lower() for f in rep_fail["findings"]), rep_fail
    assert run_manuscript_check(md_fail, stage="submission")["status"] == "FINDINGS"

    md_pass = tmp_path / "md_pre_fence_pass.md"
    md_pass.write_text(
        "Smith (2020) reports clean results.\n\n"
        "<pre>\n"
        "~~~python\n"
        "(Phantom, 2022)\n"
        "</pre>\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_pass = audit_citations(md_pass, check_doi=False)
    assert rep_pass["status"] == "PASS" and rep_pass["references_count"] == 1 and not rep_pass["findings"], rep_pass
    assert run_manuscript_check(md_pass, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_raw_html_attributes_excluded(tmp_path: Path) -> None:
    md_fail = tmp_path / "md_html_attr_fail.md"
    md_fail.write_text(
        '<div data-source="Smith (2020)">Ordinary text.</div>\n\n'
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_fail = audit_citations(md_fail, check_doi=False)
    assert rep_fail["status"] == "PASS_WITH_DIAGNOSTICS" and rep_fail["citations_extracted"] == 0, rep_fail
    assert any(f.get("code") == "CIT002" and "smith" in str(f).lower() for f in rep_fail["findings"]), rep_fail
    assert run_manuscript_check(md_fail, stage="submission")["status"] == "FINDINGS"

    md_pass = tmp_path / "md_html_attr_pass.md"
    md_pass.write_text(
        '<div title="a > b (Ghost, 2021)">Smith (2020) and Jones (2021) report p < 0.05 results.</div>\n'
        '<img alt="Phantom (2022)" src="f.png" />\n\n'
        "## References\n\n"
        '- Smith, A. (2020). Study. <a href="https://doi.org/10.1000/smith" title="a > b">DOI</a>\n'
        "- Jones, B. (2021). Second. <https://doi.org/10.1000/jones>\n",
        encoding="utf-8",
    )
    rep_pass = audit_citations(md_pass, check_doi=True)
    assert rep_pass["status"] == "PASS" and rep_pass["references_count"] == 2 and not rep_pass["findings"], rep_pass
    assert run_manuscript_check(md_pass, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_self_closing_slash_on_code_tag_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_code_self_closing_slash.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Use <code />(Ghost, 2021)</code> or <pre/>(Phantom, 2022)</pre> as examples; "
        "<em />Smith</em> (2020) reports clean results.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_personal_communications_exempted(tmp_path: Path) -> None:
    md_path = tmp_path / "md_personal_comm.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Follow-up clarification (A. Smith, personal communication, June 1, 2020) and "
        "B. Lee (personal communication, May 3, 2021) alongside multi-source note "
        "(C. Chen, pers. comm., 2022; Jones, 2020) and (王小明，私人通訊，2021).\n\n"
        "## References\n\n"
        "- Jones, B. (2020). Published baseline.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_comp010_table_note_leading_dot_decimals_masked(tmp_path: Path) -> None:
    md_path = tmp_path / "md_table_note_leading_dot.md"
    md_path.write_text(
        "# Results\n\n"
        "| Variable | Beta |\n"
        "| --- | --- |\n"
        "| Age | 0.42 |\n\n"
        "Note. *p < .05. **p < .01.\n\n"
        "| Metric | Value |\n"
        "| --- | --- |\n"
        "| Fit | 0.91 |\n\n"
        "Note: r = -.34, p = .002; *p<.05. **p<.01.\n",
        encoding="utf-8",
    )
    findings = check_table_notes(md_path)
    assert not any(f.get("code") == "COMP010" for f in findings), findings
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_locator_mentioning_personal_communication_preserved(tmp_path: Path) -> None:
    md_path = tmp_path / "md_locator_personal_comm.md"
    md_path.write_text(
        "# Manuscript\n\n"
        'Earlier findings (Smith, 2020, section "Personal communication") support this point, '
        "whereas (Jones, personal communication, June 1, 2020) is unpublished.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Published study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_contrastive_but_see_prefix_reconciled(tmp_path: Path) -> None:
    md_fail = tmp_path / "md_but_see_fail.md"
    md_fail.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees (but see Ghost, 2021).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_fail = audit_citations(md_fail, check_doi=False)
    assert rep_fail["status"] == "FINDINGS", rep_fail
    assert any(f.get("code") == "CIT001" and "ghost" in str(f).lower() for f in rep_fail["findings"]), rep_fail
    assert run_manuscript_check(md_fail, stage="submission")["status"] == "FINDINGS"

    md_pass = tmp_path / "md_but_see_pass.md"
    md_pass.write_text(
        "# Manuscript\n\n"
        "Smith (2020) agrees (but see Ghost, 2021).\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First study.\n"
        "- Ghost, B. (2021). Second study.\n",
        encoding="utf-8",
    )
    rep_pass = audit_citations(md_pass, check_doi=False)
    assert rep_pass["status"] == "PASS" and rep_pass["references_count"] == 2 and not rep_pass["findings"], rep_pass
    assert run_manuscript_check(md_pass, stage="submission")["status"] == "PASS"


def test_audit_citations_huge_malformed_numeric_range_bounded_memory(tmp_path: Path) -> None:
    md_path = tmp_path / "md_huge_malformed_range.md"
    md_path.write_text(
        "# 1. Survey\n\n"
        "See [1-1000000000].\n\n"
        "## References\n\n"
        "[1] Author One. Study One. 2020.\n"
        "[1000000000] Author Two. Study Two. 2021.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "FINDINGS", rep
    assert any(f.get("code") == "CIT001" and f.get("key") == "[2]" for f in rep["findings"]), rep
    assert any(f.get("code") == "CIT003" for f in rep["findings"]), rep
    assert not any(f.get("code") == "CIT002" for f in rep["findings"]), rep


def test_audit_citations_markdown_footnote_first_line_fence_excluded(tmp_path: Path) -> None:
    md_path = tmp_path / "md_fn_first_line_fence.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) reports clean findings.[^1][^2]\n\n"
        "[^1]: ~~~python\n"
        '    print("(Ghost, 2021)")\n'
        "    ~~~\n\n"
        "[^2]: ```python\n"
        '    x = "(Phantom, 2022)"\n'
        "    ```\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Clean study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_nested_balanced_parens_link_dest(tmp_path: Path) -> None:
    md_path = tmp_path / "md_nested_link_parens.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "[Smith](https://example.org/a_(b_(c))) (2020) and "
        "[Jones](https://example.org/x_(y_(z)) 'Title') (2021) agree. "
        "![alt](https://example.org/img_(a_(b)).png)\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First. [DOI](https://doi.org/10.1000/a_(b_(c)))\n"
        "- Jones, B. (2021). Second. https://doi.org/10.1000/jones\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=True)
    assert rep["status"] == "PASS" and rep["references_count"] == 2 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_footnote_list_fence_closes_at_list_indent(tmp_path: Path) -> None:
    md_path = tmp_path / "md_fn_list_fence_close.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Discussion note.[^1]\n\n"
        "[^1]: 10. ~~~python\n"
        "        (Ghost, 2021)\n"
        "        ~~~\n\n"
        "        Smith (2020) agrees.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). Clean study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "PASS" and rep["references_count"] == 1 and not rep["findings"], rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "PASS"


def test_audit_citations_markdown_comment_opener_inside_html_attribute_ignored(tmp_path: Path) -> None:
    md_fail = tmp_path / "md_attr_comment_fail.md"
    md_fail.write_text(
        "Smith (2020) agrees with (Ghost, 2021).\n\n"
        '<span title="<!--">Ordinary text.</span>\n\n'
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_fail = audit_citations(md_fail, check_doi=False)
    assert rep_fail["status"] == "FINDINGS" and rep_fail["references_count"] == 1, rep_fail
    assert any(f.get("code") == "CIT001" and "ghost" in str(f).lower() for f in rep_fail["findings"]), rep_fail
    assert run_manuscript_check(md_fail, stage="submission")["status"] == "FINDINGS"

    md_pass = tmp_path / "md_attr_comment_pass.md"
    md_pass.write_text(
        '<span title="<!--">Smith (2020) reports clean results.</span>\n\n'
        "## References\n\n"
        "- Smith, A. (2020). Study.\n",
        encoding="utf-8",
    )
    rep_pass = audit_citations(md_pass, check_doi=False)
    assert rep_pass["status"] == "PASS" and rep_pass["references_count"] == 1 and not rep_pass["findings"], rep_pass
    assert run_manuscript_check(md_pass, stage="submission")["status"] == "PASS"


def test_audit_citations_partially_suffixed_same_author_year_group_flagged(tmp_path: Path) -> None:
    md_path = tmp_path / "md_partial_suffix_disambig.md"
    md_path.write_text(
        "# Manuscript\n\n"
        "Smith (2020) and Smith (2020a) examine distinct questions.\n\n"
        "## References\n\n"
        "- Smith, A. (2020). First study.\n"
        "- Smith, A. (2020a). Second study.\n",
        encoding="utf-8",
    )
    rep = audit_citations(md_path, check_doi=False)
    assert rep["status"] == "FINDINGS", rep
    assert any(f.get("code") == "CIT003" and "smith (2020)" in str(f).lower() for f in rep["findings"]), rep
    assert run_manuscript_check(md_path, stage="submission")["status"] == "FINDINGS"
