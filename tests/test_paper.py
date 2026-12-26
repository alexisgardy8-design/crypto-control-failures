"""Checks on the paper. They read generated files, never the source data."""

import re

import pandas as pd
import pytest

from src import build_paper, export
from src.classify import load_mapping
from src.load import ROOT, load_settings

PAPER = ROOT / "paper"
GENERATED = PAPER / "generated"
MAIN = (PAPER / "main.tex").read_text(encoding="utf-8")
ABSTRACT = (PAPER / "abstract.tex").read_text(encoding="utf-8")
LAYOUT = (r"\\Needspace\{\d+\\baselineskip\}|\\setstretch\{1\}|\\interlinepenalty=\d+"
          r"|\\setlength\{\\LT\w+\}\{\d+pt\}|\\csname @@input\\endcsname \S+")  # spacing, not results
BODY = re.sub(LAYOUT, "", MAIN[MAIN.index(r"\section{Introduction}"):])
SETTINGS = load_settings()
RESULTS = {p.stem: pd.read_csv(p) for p in GENERATED.glob("*.csv")}
VALUES = export.numbers(RESULTS, SETTINGS)


def written_numbers():
    text = (GENERATED / "numbers.tex").read_text(encoding="utf-8")
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", text))


def test_numbers_and_tables_match_the_result_files():
    assert written_numbers() == VALUES
    mapping = load_mapping(ROOT / "config" / "control_mapping.yaml")
    for name, text in export.tables(RESULTS, mapping).items():
        assert (GENERATED / f"table_{name}.tex").read_text(encoding="utf-8") == text


def test_every_input_and_figure_exists():
    for name in re.findall(r"\\input\{(.*?)\}|@@input\\endcsname (\S+)\.tex", MAIN):
        name = "".join(name)
        assert (PAPER / f"{name}.tex").exists()
    for name in re.findall(r"\\includegraphics\[.*?\]\{(.*?)\}", MAIN):
        assert (PAPER / "figures" / f"{name}.pdf").exists()


def test_no_number_is_typed_in_the_text():
    text = BODY + ABSTRACT
    text = re.sub(r"\\(?:begin|end|label|ref|url|cite[tp]?|input|includegraphics|resizebox)(?:\[.*?\])?\{.*?\}(?:\{.*\})?",
                  "", text)
    text = re.sub(r"\d(?:\.\d+)?(?:cm|pt)|\d\.\d+\\linewidth|!\d+", "", text)
    text = re.sub(r"Articles? \d+(?:\(\w+\))*(?: and \(\w\))?|recital \d+|Annex \d+|\(EU\) \d{4}/\d+", "", text)
    text = re.sub(r"(?:largest|top) \d+\\%|95\\%|HC3|year 2021|Level [12]", "", text)  # definitions, not results
    assert re.findall(r".{0,30}\d.{0,20}", text) == []


def test_used_numbers_are_defined():
    names = set(re.findall(r"\\([A-Z]\w+)", BODY + ABSTRACT)) - {"LARGE", "Large"}
    assert names <= set(VALUES)


def test_abstract_length_and_ssrn_form():
    text = export.expand(ABSTRACT, VALUES)
    assert 150 <= len(text.split()) <= 200
    assert "\\" not in text
    assert text in export.ssrn_form(VALUES, ABSTRACT, MAIN)


def test_pdf_holds_no_local_path():
    pdf = (PAPER / "main.pdf").read_bytes()
    assert not re.search(rb"[A-Z]:[/\\]Users|OneDrive|PTEX\.FileName", pdf)


def test_references_are_complete():
    bibliography = (PAPER / "references.bib").read_text(encoding="utf-8")
    entries = {re.match(r"@\w+\{(\w+)", line).group(1): line
               for line in bibliography.splitlines() if line.startswith("@")}
    cited = {k for group in re.findall(r"\\cite[tp]\{(.*?)\}", MAIN) for k in group.split(",")}
    assert cited == set(entries)
    assert all("doi={" in line or "url={" in line for line in entries.values())


def test_final_build_refuses_review_marks(tmp_path, monkeypatch):
    (tmp_path / "main.tex").write_text(f"Text\n{build_paper.MARK} claim\n", encoding="utf-8")
    assert build_paper.review_marks(tmp_path) == ["main.tex:2"]
    monkeypatch.setattr(build_paper, "review_marks", lambda: ["main.tex:2"])
    with pytest.raises(SystemExit, match="refused"):
        build_paper.main(final=True)


def test_log_reader_finds_missing_references():
    log = "LaTeX Warning: Citation `x' on page 1 undefined on input line 3.\nLaTeX Warning: Reference `y' on page 2 undefined"
    assert len(build_paper.problems(log)) == 2
    assert build_paper.problems("Output written on main.pdf") == []


def test_sentences_agree_with_the_results():
    """Claims made in words, without a number, must also be true."""
    robust = RESULTS["robustness"].set_index("scenario")
    assert (robust["odds_ratio"] > 1).all()
    assert robust.index[robust["low"] <= 1].tolist() == ["Custodial platforms only"]
    both = robust.loc["Both cases relabelled"]
    assert abs(both["access_total_share"] - both["code_total_share"]) < 0.01
    assert robust.loc["Improper Access Control read the other way", "top_median_category"] == "governance"
    categories = RESULTS["by_category"].set_index("category")
    assert categories["incidents"].idxmax() == "code_change_management"
    assert categories.drop("unknown")["median"].idxmax() == "access_key_management"
    pairs = RESULTS["pairwise"].set_index(["first", "second"])["p_holm"]
    assert pairs["access_key_management", "governance"] > 0.05
    assert pairs["access_key_management", "internal_fraud"] > 0.05
    tail = RESULTS["tail"]
    assert ((tail["shape_low"] < 1) & (tail["shape_high"] > 1) & (tail["shape_low"] > 0)).all()
    assert tail["shape"].is_monotonic_decreasing
    odds = RESULTS["large_loss_odds"]
    assert (odds["low"] > 1).all()
    interval = categories[["median_low", "median_high"]]
    assert interval.loc["access_key_management", "median_low"] > interval.loc["code_change_management", "median_high"]
    assert (RESULTS["tail"]["shape_low"] > 0).all()


def test_readme_agrees_with_the_results():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    v = {name: value.replace("\\%", "%").replace("~", " ") for name, value in VALUES.items()}
    for key, category in export.CATEGORY_KEYS.items():
        if key != "unknown":
            label = load_mapping(ROOT / "config" / "control_mapping.yaml")["categories"][key]["label"]
            row = [v[category + part] for part in ("Incidents", "Loss", "Median")]
            assert f"| {label} | {' | '.join(row)} |" in readme
    for sentence in (
            f"{v['Incidents']} thefts from crypto platforms, recorded between {v['FirstYear']} and {v['LastYear']}",
            f"access and code failures both represent {v['RobBothCasesAccess']} of losses",
            f"{v['RuleCount']} explicit rules", f"{v['RobCount']} versions of the data",
            f"Above USD {v['LargeThreshold']}, {v['OrgLargeFifty']} of thefts",
            f"against {v['OrgOtherFifty']} of the others",
            f"odds ratio is {v['OddsFifty']} (95% interval: {v['OddsFiftyInterval']}), "
            f"and {v['OddsFiftyAdj']} ({v['OddsFiftyAdjInterval']})",
            f"represent {v['CustodialAccess']} of incidents", f"and {v['OtherAccess']} on the other targets",
            f"largest 5% of thefts account for {v['TopFive']}"):
        assert sentence in readme, sentence
