"""Run the whole study: python main.py"""

import sys

import numpy as np
import pandas as pd

from src import analyse, clean, export, figures, human_files
from src.classify import classify, load_mapping, rule_counts
from src.load import SourceError, load_raw, load_settings, resolve


def prepare(settings):
    options = settings["cleaning"]
    raw = load_raw(resolve(settings, "raw"), settings["source"]["columns"], settings["source"]["sha256"])
    incidents = clean.clean(raw, options["first_plausible_date"])

    candidates = clean.duplicate_candidates(
        incidents, options["duplicate_window_days"], options["duplicate_prefix_length"])
    candidates_path = resolve(settings, "duplicate_candidates")
    human_files.write_once(candidates_path, candidates.assign(decision="", source_url="", comment=""))
    kept = clean.apply_duplicate_decisions(incidents, human_files.read(candidates_path))

    clean.exclusion_steps(len(raw), incidents, kept).to_csv(
        resolve(settings, "exclusions"), index=False, lineterminator="\n")
    clean.quality_summary(kept, candidates).to_csv(
        resolve(settings, "data_quality"), index=False, lineterminator="\n")

    largest = kept.nlargest(options["manual_check_size"], "amount")
    checks = largest[["incident_id", "date", "name", "target_type", "amount", "returned"]].copy()
    checks.insert(0, "rank", range(1, len(checks) + 1))
    checks["date"] = checks["date"].dt.date
    blank = ["second_source_name", "second_source_url", "second_source_date",
             "second_source_amount", "amounts_agree", "comment"]
    human_files.write_once(resolve(settings, "manual_checks"), checks.assign(**dict.fromkeys(blank, "")))

    kept = kept[kept["date_valid"]].reset_index(drop=True)
    print(f"Cleaning: {len(raw)} rows read, {len(kept)} kept, {int(kept['amount'].notna().sum())} with an amount.")
    return kept


def apply_rules(settings, incidents):
    mapping = load_mapping(resolve(settings, "control_mapping"))
    classified = classify(incidents, mapping)
    classified.to_csv(resolve(settings, "clean"), index=False, lineterminator="\n")
    counts = rule_counts(classified, mapping)
    counts.to_csv(resolve(settings, "rule_counts"), index=False, lineterminator="\n")
    unmatched = counts.loc[counts["rule_id"] == "R99", "incidents"].sum()
    print(f"Classification: {len(classified)} incidents, {unmatched} matched by no specific rule.")
    return classified


def analyse_losses(settings, incidents):
    options, large = settings["analysis"], settings["thresholds"]["large_loss_usd"]
    folder = resolve(settings, "results")
    rng = np.random.default_rng(settings["seed"])

    def save(name, table):
        table.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")

    known = incidents[incidents["amount"].notna()]
    save("by_category", analyse.by_category(incidents, options["bootstrap_draws"], rng))
    overall, pairs = analyse.compare_categories(incidents)
    save("kruskal", pd.DataFrame([overall]))
    save("pairwise", pairs)
    without = known.loc[known["name"] != "LuBian", "amount"]
    save("concentration", pd.concat([
        analyse.concentration(known["amount"]).assign(sample="All"),
        analyse.concentration(without).assign(sample="Without LuBian")]))
    save("tail", analyse.tail(known["amount"], options["tail_quantiles"], options["tail_minimum_excesses"],
                              options["tail_bootstrap_draws"], rng))
    thresholds = sorted([large, *settings["thresholds"]["large_loss_sensitivity_usd"]])
    save("large_loss_odds", pd.DataFrame(
        [{"threshold": t, "model": "crude", **analyse.large_loss_odds(incidents, t)} for t in thresholds]
        + [{"threshold": t, "model": "within platform type", **analyse.odds_within_platform_type(incidents, t)}
           for t in thresholds]))
    save("access_by_platform", pd.DataFrame([
        {"labels": "main", **analyse.access_by_platform(incidents)},
        {"labels": "reversed", **analyse.access_by_platform(analyse.relabel(incidents, ["R09", "R10"]))}]))
    table, fit = analyse.regression(incidents)
    save("regression", table)
    save("regression_fit", pd.DataFrame([fit]))
    save("by_year", analyse.by_year(incidents))
    save("robustness", analyse.robustness(incidents, settings["supplementary_incidents"], large,
                                          settings["case_relabels"]))
    print(f"Analysis: tables written to {settings['paths']['results']}.")


def write_paper_inputs(settings, incidents):
    """Numbers, tables and figures used by paper/main.tex."""
    folder, drawings = resolve(settings, "results"), resolve(settings, "figures")
    drawings.mkdir(parents=True, exist_ok=True)
    mapping = load_mapping(resolve(settings, "control_mapping"))
    results = {p.stem: pd.read_csv(p) for p in folder.glob("*.csv")}
    duplicates = human_files.read(resolve(settings, "duplicate_candidates")).replace("", np.nan)
    values = export.numbers(results, settings, duplicates)
    export.write_numbers(values, folder / "numbers.tex")
    paper = folder.parent
    form = export.ssrn_form(values, (paper / "abstract.tex").read_text(encoding="utf-8"),
                            (paper / "main.tex").read_text(encoding="utf-8"))
    (paper / "ssrn_submission.md").write_text(form, encoding="utf-8", newline="\n")
    for name, text in export.tables(results, mapping).items():
        (folder / f"table_{name}.tex").write_text(text, encoding="utf-8", newline="\n")

    labels = {k: v["label"] for k, v in mapping["categories"].items()}
    known = incidents[incidents["amount"].notna()]
    figures.shares(results["by_category"], labels, drawings / "shares.pdf")
    figures.medians(results["by_category"], labels, drawings / "medians.pdf")
    figures.lorenz(known["amount"], known.loc[known["name"] != "LuBian", "amount"], drawings / "lorenz.pdf")
    figures.tail(known, results["tail"], drawings / "tail.pdf")
    figures.forest(results["robustness"], drawings / "robustness.pdf")
    figures.years(incidents, drawings / "years.pdf")
    print("Paper: numbers, tables and figures written.")


def main():
    settings = load_settings()
    incidents = prepare(settings)
    incidents = apply_rules(settings, incidents)
    analyse_losses(settings, incidents)
    write_paper_inputs(settings, incidents)


if __name__ == "__main__":
    try:
        main()
    except SourceError as error:
        sys.exit(str(error))
