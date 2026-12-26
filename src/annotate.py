"""Draw the annotation sample, prepare blind files, and measure agreement."""

from urllib.parse import quote_plus

import numpy as np
import pandas as pd

from src import human_files

SHOWN = ["incident_id", "date", "name", "chain", "target_type"]
FILLED = ["control_category", "weakness", "confidence", "second_category", "evidence_url", "comment"]
REQUIRED = ["control_category", "weakness"]
WEAKNESSES = ["technical", "organisational", "unclear"]


def allocate(sizes, total, minimum):
    """Share `total` between strata: a minimum each, then in proportion to size."""
    sizes = pd.Series(sizes)
    total = min(total, int(sizes.sum()))
    base = sizes.clip(upper=minimum)
    if base.sum() > total:
        raise ValueError("The sample is too small for the minimum per stratum.")
    room = sizes - base
    share = room / room.sum() * (total - base.sum()) if room.sum() else room * 0.0
    result = base + np.floor(share).astype(int)
    for stratum in (share - np.floor(share)).sort_values(ascending=False, kind="stable").index:
        if result.sum() == total:
            break
        if result[stratum] < sizes[stratum]:
            result[stratum] += 1
    return result.astype(int)


def draw_sample(df, threshold, size, minimum, seed):
    """Take every large loss, then a random sample stratified by rule category."""
    known = df[df["amount"].notna()]
    large = known[known["amount"] > threshold]
    other = known[known["amount"] <= threshold]
    quota = allocate(other["rule_category"].value_counts().sort_index(), size - len(large), minimum)
    rng = np.random.default_rng(seed)
    parts = [large.assign(large_loss=True, inclusion_probability=1.0)]
    for stratum, count in quota.items():
        group = other[other["rule_category"] == stratum].sort_values("incident_id")
        chosen = group.iloc[rng.choice(len(group), size=count, replace=False)]
        parts.append(chosen.assign(large_loss=False, inclusion_probability=count / len(group)))
    columns = ["incident_id", "large_loss", "inclusion_probability"]
    return pd.concat(parts)[columns].sort_values("incident_id").reset_index(drop=True)


def blind_file(df, sample, seed):
    """One row per incident in random order, without label, technique or amount."""
    rows = df[df["incident_id"].isin(sample["incident_id"])][SHOWN].sort_values("incident_id")
    rows = rows.iloc[np.random.default_rng(seed).permutation(len(rows))].reset_index(drop=True)
    rows["date"] = pd.to_datetime(rows["date"]).dt.strftime("%Y-%m-%d")
    query = rows["name"] + " hack " + rows["date"].str[:7]
    rows["search_link"] = "https://duckduckgo.com/?q=" + query.map(quote_plus)
    return rows.assign(**dict.fromkeys(FILLED, ""))


def progress(path):
    """Number of rows with every required column filled, and number of rows."""
    table = human_files.read(path)
    done = table[REQUIRED].apply(lambda c: c.str.strip() != "").all(axis=1)
    return int(done.sum()), len(table)


def load_annotations(path, sample_ids, categories):
    """Read a finished file. Any gap or misspelt value is an error, never a guess."""
    table = human_files.read(path)
    if set(table["incident_id"]) != set(sample_ids) or table["incident_id"].duplicated().any():
        raise ValueError(f"{path}: the incidents are not those of the sample.")
    for column, allowed in (("control_category", categories), ("weakness", WEAKNESSES)):
        table[column] = table[column].str.strip().str.lower()
        wrong = table.loc[~table[column].isin(allowed), ["incident_id", column]]
        if len(wrong):
            raise ValueError(f"{path}: {len(wrong)} invalid values in {column}, "
                             f"starting with {wrong.iloc[0].tolist()}.")
    return table.set_index("incident_id").sort_index()


def cohen_kappa(first, second):
    """Agreement between two annotators, corrected for chance."""
    first, second = np.asarray(first), np.asarray(second)
    if len(first) != len(second) or len(first) == 0:
        raise ValueError("Both annotators must label the same incidents.")
    observed = np.mean(first == second)
    labels = np.union1d(first, second)
    expected = sum(np.mean(first == k) * np.mean(second == k) for k in labels)
    return float("nan") if expected == 1 else float((observed - expected) / (1 - expected))


def precision_recall(final, predicted, categories, weights=None):
    """Compare the rules with the final labels. Weights are 1 / inclusion probability."""
    final, predicted = np.asarray(final), np.asarray(predicted)
    weights = np.ones(len(final)) if weights is None else np.asarray(weights, dtype=float)
    rows = []
    for category in categories:
        is_final, is_predicted = final == category, predicted == category
        hits = weights[is_final & is_predicted].sum()
        rows.append({
            "category": category,
            "n_final": int(is_final.sum()),
            "n_predicted": int(is_predicted.sum()),
            "precision": hits / weights[is_predicted].sum() if is_predicted.any() else float("nan"),
            "recall": hits / weights[is_final].sum() if is_final.any() else float("nan"),
        })
    return pd.DataFrame(rows)
