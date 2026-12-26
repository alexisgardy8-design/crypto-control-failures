"""Run the whole study: python main.py"""

import sys

from src import clean, human_files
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


def main():
    settings = load_settings()
    incidents = prepare(settings)
    apply_rules(settings, incidents)


if __name__ == "__main__":
    try:
        main()
    except SourceError as error:
        sys.exit(str(error))
