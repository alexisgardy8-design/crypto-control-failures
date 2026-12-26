"""Assign each incident to the control that failed, with explicit rules."""

from pathlib import Path

import pandas as pd
import yaml

FIELDS = ("classification", "technique", "target_type")
WEAKNESSES = {"technical", "organisational", "unclear"}


def load_mapping(path):
    mapping = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    ids = [rule["id"] for rule in mapping["rules"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Two rules share the same id.")
    for rule in mapping["rules"]:
        if set(rule["when"]) - set(FIELDS):
            raise ValueError(f"{rule['id']}: unknown field in 'when'.")
        for category in filter(None, (rule["category"], rule.get("alternative"))):
            if category not in mapping["categories"]:
                raise ValueError(f"{rule['id']}: unknown category {category}.")
        if rule["weakness"] not in WEAKNESSES:
            raise ValueError(f"{rule['id']}: unknown weakness {rule['weakness']}.")
    if mapping["rules"][-1]["when"]:
        raise ValueError("The last rule must match every incident.")
    return mapping


def _matches(incident, conditions, custodial):
    for field, allowed in conditions.items():
        if allowed == "custodial":
            allowed = custodial
        if incident[field] not in allowed:
            return False
    return True


def find_rule(incident, mapping):
    custodial = mapping["custodial_targets"]
    return next(r for r in mapping["rules"] if _matches(incident, r["when"], custodial))


def classify(df, mapping):
    rules = [find_rule(incident, mapping) for incident in df.to_dict("records")]
    out = df.copy()
    out["rule_id"] = [r["id"] for r in rules]
    out["rule_category"] = [r["category"] for r in rules]
    out["rule_alternative"] = [r.get("alternative") or r["category"] for r in rules]
    out["rule_weakness"] = [r["weakness"] for r in rules]
    out["rule_confidence"] = [r["confidence"] for r in rules]
    out["custodial"] = out["target_type"].isin(mapping["custodial_targets"])
    return out


def rule_counts(df, mapping):
    """Number of incidents per rule. Losses are left out on purpose at this stage."""
    counts = df["rule_id"].value_counts()
    return pd.DataFrame([
        {"rule_id": r["id"], "category": r["category"], "weakness": r["weakness"],
         "confidence": r["confidence"], "incidents": int(counts.get(r["id"], 0))}
        for r in mapping["rules"]
    ])
