"""Statistics on losses by failed control. Every function returns a table or a dict."""

from itertools import combinations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import optimize, stats
from statsmodels.stats.contingency_tables import StratifiedTable, Table2x2
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint

# Weakness implied by a category when the alternative label is used.
CATEGORY_WEAKNESS = {
    "access_key_management": "organisational", "governance": "organisational",
    "internal_fraud": "organisational", "code_change_management": "technical",
    "external_data": "technical", "unknown": "unclear",
}


def bootstrap(values, statistic, n, rng, chunk=500):
    """Percentile bootstrap. `statistic` works along axis 1."""
    values = np.asarray(values, dtype=float)
    draws = [statistic(values[rng.integers(0, len(values), (min(chunk, n - i), len(values)))])
             for i in range(0, n, chunk)]
    return np.percentile(np.concatenate(draws), [2.5, 97.5])


def by_category(df, n, rng):
    """Frequency, total and median loss for each category, with 95% intervals."""
    known = df[df["amount"].notna()]
    amounts, labels = known["amount"].to_numpy(), known["rule_category"].to_numpy()
    categories = sorted(df["rule_category"].unique())
    masks = np.array([labels == c for c in categories], dtype=float)
    totals = []
    for _ in range(n):  # resample incidents, so that counts vary too
        weights = np.bincount(rng.integers(0, len(amounts), len(amounts)), minlength=len(amounts))
        totals.append(masks @ (weights * amounts))
    totals = np.array(totals)
    shares = totals / totals.sum(axis=1, keepdims=True)
    rows = []
    for i, category in enumerate(categories):
        count = int((df["rule_category"] == category).sum())
        group = amounts[labels == category]
        low, high = proportion_confint(count, len(df), method="wilson")
        median_low, median_high = bootstrap(group, lambda x: np.median(x, axis=1), n, rng)
        rows.append({
            "category": category, "incidents": count, "incident_share": count / len(df),
            "incident_share_low": low, "incident_share_high": high, "with_amount": len(group),
            "total": group.sum(), "total_low": np.percentile(totals[:, i], 2.5),
            "total_high": np.percentile(totals[:, i], 97.5), "total_share": group.sum() / amounts.sum(),
            "total_share_low": np.percentile(shares[:, i], 2.5),
            "total_share_high": np.percentile(shares[:, i], 97.5),
            "median": np.median(group), "median_low": median_low, "median_high": median_high,
            "largest": group.max(),
        })
    return pd.DataFrame(rows).sort_values("total", ascending=False).reset_index(drop=True)


def cliffs_delta(first, second):
    """P(first > second) - P(first < second)."""
    first, second = np.asarray(first), np.asarray(second)
    u = stats.mannwhitneyu(first, second).statistic
    return float(2 * u / (len(first) * len(second)) - 1)


def compare_categories(df):
    """Kruskal-Wallis test, then pairwise tests with Holm correction. Unknown is left out."""
    known = df[df["amount"].notna() & (df["rule_category"] != "unknown")]
    groups = {k: g["amount"].to_numpy() for k, g in known.groupby("rule_category")}
    test = stats.kruskal(*groups.values())
    n, k = len(known), len(groups)
    overall = {"h": test.statistic, "df": k - 1, "p": test.pvalue, "n": n,
               "epsilon_squared": (test.statistic - k + 1) / (n - k)}
    rows = [{"first": a, "second": b, "cliffs_delta": cliffs_delta(groups[a], groups[b]),
             "p": stats.mannwhitneyu(groups[a], groups[b]).pvalue} for a, b in combinations(groups, 2)]
    pairs = pd.DataFrame(rows)
    pairs["p_holm"] = multipletests(pairs["p"], method="holm")[1]
    return overall, pairs


def top_share(amounts, fraction):
    ordered = np.sort(np.asarray(amounts, dtype=float))[::-1]
    return float(ordered[:int(np.ceil(len(ordered) * fraction))].sum() / ordered.sum())


def concentration(amounts, fractions=(0.01, 0.05, 0.10)):
    amounts = np.asarray(amounts, dtype=float)
    return pd.DataFrame([{"top_fraction": f, "incidents": int(np.ceil(len(amounts) * f)),
                          "share": top_share(amounts, f)} for f in fractions])


def fit_gpd(excess):
    """Maximum likelihood fit of a generalised Pareto distribution: (shape, scale).

    With t = shape / scale the likelihood depends on t only, so one variable is searched.
    """
    y = np.asarray(excess, dtype=float)
    scale_unit = y.mean()
    y = y / scale_unit
    floor = -1 / y.max()

    def negative_loglik(u):
        t = floor + np.exp(u)
        if abs(t) < 1e-9:
            return len(y) * (1 + np.log(y.mean()))
        shape = np.mean(np.log1p(t * y))
        if shape <= -0.5 or shape / t <= 0:
            return np.inf
        return len(y) * (np.log(shape / t) + shape + 1)

    grid = np.linspace(-12, 12, 97)
    best = int(np.argmin([negative_loglik(u) for u in grid]))
    bounds = grid[max(best - 1, 0)], grid[min(best + 1, len(grid) - 1)]
    u = optimize.minimize_scalar(negative_loglik, bounds=bounds, method="bounded").x
    t = floor + np.exp(u)
    shape = np.mean(np.log1p(t * y))
    return float(shape), float(shape / t * scale_unit)


def tail(amounts, quantiles, minimum, n, rng):
    """GPD shape at several thresholds. No estimate below the minimum number of excesses."""
    amounts, rows = np.asarray(amounts, dtype=float), []
    for q in quantiles:
        threshold = np.quantile(amounts, q)
        excess = amounts[amounts > threshold] - threshold
        row = {"quantile": q, "threshold": threshold, "excesses": len(excess)}
        if len(excess) >= minimum:
            row["shape"], row["scale"] = fit_gpd(excess)
            draws = [fit_gpd(rng.choice(excess, len(excess)))[0] for _ in range(n)]
            row["shape_low"], row["shape_high"] = np.percentile(draws, [2.5, 97.5])
        rows.append(row)
    return pd.DataFrame(rows)


def odds(df, outcome, exposure):
    """Odds ratio of `outcome` for `exposure`, both boolean columns."""
    table = np.array([[(df[exposure] & df[outcome]).sum(), (df[exposure] & ~df[outcome]).sum()],
                      [(~df[exposure] & df[outcome]).sum(), (~df[exposure] & ~df[outcome]).sum()]])
    result = {"n": int(table.sum()), "exposed_yes": int(table[0, 0]), "exposed_no": int(table[0, 1]),
              "other_yes": int(table[1, 0]), "other_no": int(table[1, 1]),
              "p_fisher": stats.fisher_exact(table).pvalue}
    if (table > 0).all():
        fitted = Table2x2(table)
        low, high = fitted.oddsratio_confint()
        result |= {"odds_ratio": fitted.oddsratio, "low": low, "high": high}
    return result


def weakness_frame(df, threshold, column="amount"):
    """Incidents with a known loss and a clear type of weakness."""
    known = df[df[column].notna() & (df["rule_weakness"] != "unclear")]
    return known.assign(large=known[column] > threshold,
                        organisational=known["rule_weakness"] == "organisational")


def large_loss_odds(df, threshold, column="amount"):
    """H1: are organisational weaknesses over-represented among large losses?"""
    data = weakness_frame(df, threshold, column)
    result = odds(data, "organisational", "large")
    result["organisational_share_large"] = data.loc[data["large"], "organisational"].mean()
    result["organisational_share_other"] = data.loc[~data["large"], "organisational"].mean()
    result["organisational_loss_share"] = (
        data.loc[data["organisational"], column].sum() / data[column].sum())
    return result


def odds_within_platform_type(df, threshold):
    """H1 with the type of platform held constant (Mantel-Haenszel)."""
    data = weakness_frame(df, threshold)
    tables = [pd.crosstab(~g["large"], ~g["organisational"]).reindex(
        index=[False, True], columns=[False, True], fill_value=0).to_numpy()
        for _, g in data.groupby("custodial")]
    fitted = StratifiedTable(tables)
    low, high = fitted.oddsratio_pooled_confint()
    return {"n": len(data), "odds_ratio": fitted.oddsratio_pooled, "low": low, "high": high}


def access_by_platform(df):
    """H3: share of access failures on custodial platforms and elsewhere."""
    data = df[df["rule_category"] != "unknown"]
    data = data.assign(access=data["rule_category"] == "access_key_management")
    result = odds(data, "access", "custodial")
    a, b = result["exposed_yes"], result["exposed_yes"] + result["exposed_no"]
    c, d = result["other_yes"], result["other_yes"] + result["other_no"]
    (l1, u1), (l2, u2) = proportion_confint(a, b, method="wilson"), proportion_confint(c, d, method="wilson")
    p1, p2 = a / b, c / d
    # Newcombe interval for a difference between two shares.
    return result | {"share_custodial": p1, "share_other": p2, "difference": p1 - p2,
                     "difference_low": p1 - p2 - np.hypot(p1 - l1, u2 - p2),
                     "difference_high": p1 - p2 + np.hypot(u1 - p1, p2 - l2)}


def regression(df):
    """OLS of log loss on category, target type and year, with HC3 errors."""
    data = df[df["amount"].notna()].copy()
    data["log_amount"] = np.log(data["amount"])
    common = data["target_type"].value_counts()
    keep = common[common >= 20].index
    data["target"] = data["target_type"].where(data["target_type"].isin(keep) & (data["target_type"] != "Other"),
                                               "Other targets")
    data["period"] = np.where(data["year"] <= 2019, "2011-2019", data["year"].astype(str))
    model = smf.ols("log_amount ~ C(rule_category, Treatment('code_change_management'))"
                    " + C(target, Treatment('DeFi Protocol')) + C(period, Treatment('2021'))",
                    data=data).fit(cov_type="HC3")
    interval = model.conf_int()
    table = pd.DataFrame({"term": model.params.index, "coefficient": model.params.values,
                          "std_error": model.bse.values, "p": model.pvalues.values,
                          "ratio": np.exp(model.params.values), "ratio_low": np.exp(interval[0].values),
                          "ratio_high": np.exp(interval[1].values)})
    table["term"] = table["term"].str.replace(r"C\((\w+), .*?\)\[T\.(.*)\]", r"\1: \2", regex=True)
    return table, {"n": int(model.nobs), "r_squared": model.rsquared}


def by_year(df):
    rows = []
    for year, group in df.groupby("year"):
        clear = group[group["rule_weakness"] != "unclear"]
        rows.append({"year": year, "incidents": len(group), "with_amount": int(group["amount"].notna().sum()),
                     "total": group["amount"].sum(), "median": group["amount"].median(),
                     "organisational_share": (clear["rule_weakness"] == "organisational").mean()})
    return pd.DataFrame(rows)


def relabel(df, rule_ids):
    """Use the alternative label for the given rules."""
    out, chosen = df.copy(), df["rule_id"].isin(rule_ids)
    out.loc[chosen, "rule_category"] = df.loc[chosen, "rule_alternative"]
    out.loc[chosen, "rule_weakness"] = df.loc[chosen, "rule_alternative"].map(CATEGORY_WEAKNESS)
    return out


def relabel_cases(df, cases):
    """Change the label of single incidents, found by their name in the source."""
    out = df.copy()
    for case in cases:
        row = out["name"] == case["name"]
        if row.sum() != 1:
            raise ValueError(f"{case['name']}: {row.sum()} incidents found, 1 expected.")
        out.loc[row, ["rule_category", "rule_weakness"]] = [case["category"], case["weakness"]]
    return out


def scenarios(df, supplementary, cases=()):
    """Versions of the data decided in docs/hypotheses.md or docs/deviations.md."""
    extra = pd.DataFrame([{
        "incident_id": "SUPPLEMENTARY-" + s["name"], "name": s["name"], "amount": float(s["amount"]),
        "net_amount": float(s["amount"]), "target_type": s["target_type"], "custodial": True,
        "year": pd.Timestamp(s["date"]).year, "rule_id": "SUPPLEMENTARY",
        "rule_category": s["category"], "rule_alternative": s["category"], "rule_weakness": s["weakness"],
    } for s in supplementary])
    with_alternative = df.loc[df["rule_alternative"] != df["rule_category"], "rule_id"].unique()
    single = {f"{c['name']} {c['reading']}": relabel_cases(df, [c]) for c in cases}
    if len(cases) > 1:
        single["Both cases relabelled"] = relabel_cases(df, cases)
    return {
        "Main result": df,
        "Without LuBian": df[df["name"] != "LuBian"],
        "Without the five largest losses": df.drop(df["amount"].nlargest(5).index),
        "Improper Access Control read the other way": relabel(df, ["R09", "R10"]),
        "Unknown technique read as code": relabel(df, ["R01"]),
        "Every alternative label": relabel(df, with_alternative),
        **single,
        "Without low-confidence rules": df[df["rule_confidence"] != "low"],
        "With Binance (October 2026)": pd.concat([df, extra], ignore_index=True),
        "Custodial platforms only": df[df["custodial"]],
        "Other targets only (mostly DeFi)": df[~df["custodial"]],
    }


def robustness(df, supplementary, threshold, cases=()):
    rows = []
    for name, data in scenarios(df, supplementary, cases).items():
        known = data[data["amount"].notna()]
        totals = known.groupby("rule_category")["amount"].sum()
        medians = known[known["rule_category"] != "unknown"].groupby("rule_category")["amount"].median()
        rows.append({"scenario": name, "top_total_category": totals.idxmax(),
                     "top_total_share": totals.max() / totals.sum(),
                     "access_total_share": totals.get("access_key_management", 0) / totals.sum(),
                     "code_total_share": totals.get("code_change_management", 0) / totals.sum(),
                     "top_median_category": medians.idxmax(), **large_loss_odds(data, threshold)})
    net = df[df["net_amount"].notna()]
    totals = net.groupby("rule_category")["net_amount"].sum()
    medians = net[net["rule_category"] != "unknown"].groupby("rule_category")["net_amount"].median()
    rows.append({"scenario": "Net of returned funds", "top_total_category": totals.idxmax(),
                 "top_total_share": totals.max() / totals.sum(),
                 "access_total_share": totals["access_key_management"] / totals.sum(),
                 "code_total_share": totals["code_change_management"] / totals.sum(),
                 "top_median_category": medians.idxmax(), **large_loss_odds(df, threshold, "net_amount")})
    return pd.DataFrame(rows)
