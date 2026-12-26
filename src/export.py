"""Turn result tables into LaTeX numbers and tables, so that no figure is typed by hand."""

import re

import pandas as pd

SCENARIO_KEYS = {
    "Main result": "Main", "Without LuBian": "NoLubian", "Without the five largest losses": "NoTopFive",
    "Improper Access Control read the other way": "Reversed", "Every alternative label": "AllAlt",
    "LuBian read as a code failure": "LubianCode", "Bybit read as a supplier failure": "BybitSupplier",
    "Both cases relabelled": "BothCases", "With Binance (October 2026)": "Binance",
    "Custodial platforms only": "Custodial", "Other targets only (mostly DeFi)": "Defi",
    "Net of returned funds": "Net",
}
CATEGORY_KEYS = {
    "access_key_management": "Access", "code_change_management": "Code", "external_data": "Data",
    "third_party_bridge": "Third", "governance": "Gov", "internal_fraud": "Fraud", "unknown": "Unknown",
}
SHORT_LABELS = {
    "access_key_management": "Access and keys", "code_change_management": "Code and changes",
    "external_data": "External data", "third_party_bridge": "Third parties, bridges",
    "governance": "Governance", "internal_fraud": "Internal fraud",
}
THRESHOLD_KEYS = {20: "Twenty", 50: "Fifty", 100: "Hundred"}


def pct(value, digits=0):
    return f"{100 * value:.{digits}f}\\%"


def integer(value):
    return f"{int(value):,}"


def billions(value):
    return f"{value / 1e9:.1f}~billion"


def millions(value, digits=1):
    return f"{value / 1e6:,.{digits}f}"


def p_value(value):
    return "< 0.001" if value < 0.001 else f"{value:.3f}"


def escape(text):
    return re.sub(r"([&%$#_])", r"\\\1", str(text))


def interval(low, high, form):
    return f"{form(low)} to {form(high)}"


def numbers(results, settings, duplicates):
    """All the numbers quoted in the text, as {macro name: value}."""
    out = {}
    quality = results["data_quality"].set_index("measure")["value"]
    two = "{:.1f}".format
    out |= {
        "Incidents": integer(quality["incidents"]),
        "IncidentsKnown": integer(quality["incidents_with_amount"]),
        "IncidentsMissing": integer(quality["incidents_missing_amount"]),
        "FirstDate": f"{pd.Timestamp(quality['first_date']):%d %B %Y}".lstrip("0"),
        "LastDate": f"{pd.Timestamp(quality['last_date']):%d %B %Y}".lstrip("0"),
        "FirstYear": str(pd.Timestamp(quality["first_date"]).year),
        "LastYear": str(pd.Timestamp(quality["last_date"]).year),
        "TotalLoss": billions(float(quality["total_gross_loss_usd"])),
        "NetLoss": billions(float(quality["total_net_loss_usd"])),
        "ReturnedCount": integer(quality["incidents_with_returned_funds"]),
        "MultiChain": integer(quality["incidents_on_several_chains"]),
        "BridgeCount": integer(quality["bridge_incidents"]),
        "DuplicatePairs": integer(quality["duplicate_pairs_to_review"]),
        "DuplicateShare": pct(duplicates[["first_amount", "second_amount"]].astype(float).min(axis=1).sum()
                              / float(quality["total_gross_loss_usd"]), 1),
    }
    for _, r in results["by_category"].iterrows():
        k = CATEGORY_KEYS[r["category"]]
        out |= {f"{k}Count": integer(r["incidents"]), f"{k}Incidents": pct(r["incident_share"]),
                f"{k}Loss": pct(r["total_share"]),
                f"{k}LossInterval": interval(r["total_share_low"], r["total_share_high"], pct),
                f"{k}Median": millions(r["median"])}
    test = results["kruskal"].iloc[0]
    pairs = results["pairwise"].set_index(["first", "second"])
    out |= {"KruskalH": f"{test['h']:.0f}", "KruskalDf": integer(test["df"]), "KruskalP": p_value(test["p"]),
            "KruskalEffect": f"{test['epsilon_squared']:.2f}",
            "DeltaAccessCode": f"{pairs.loc[('access_key_management', 'code_change_management'), 'cliffs_delta']:.2f}",
            "PairCount": integer(len(pairs)), "PairsSignificant": integer((pairs["p_holm"] < 0.05).sum())}
    delta = pairs.loc[("access_key_management", "code_change_management"), "cliffs_delta"]
    out["WinAccessCode"] = pct((delta + 1) / 2)
    shares = results["concentration"].set_index(["sample", "top_fraction"])
    for sample, key in (("All", ""), ("Without LuBian", "NoLubian")):
        for fraction, name in ((0.01, "One"), (0.05, "Five"), (0.1, "Ten")):
            out[f"Top{name}{key}"] = pct(shares.loc[(sample, fraction), "share"])
    out["TopFiveCount"] = integer(shares.loc[("All", 0.05), "incidents"])
    tail = results["tail"].dropna()
    out |= {"ShapeMin": f"{tail['shape'].min():.2f}", "ShapeMax": f"{tail['shape'].max():.2f}",
            "TailMinimum": integer(settings["analysis"]["tail_minimum_excesses"])}
    for _, r in results["large_loss_odds"].iterrows():
        k = THRESHOLD_KEYS[round(r["threshold"] / 1e6)] + ("Adj" if r["model"] != "crude" else "")
        out |= {f"Odds{k}": two(r["odds_ratio"]), f"Odds{k}Interval": interval(r["low"], r["high"], two)}
        if r["model"] == "crude":
            out |= {f"LargeCount{k}": integer(r["exposed_yes"] + r["exposed_no"]),
                    f"OrgLarge{k}": pct(r["organisational_share_large"]),
                    f"OrgOther{k}": pct(r["organisational_share_other"])}
    platform = results["access_by_platform"].set_index("labels")
    for label, key in (("main", ""), ("reversed", "Reversed")):
        r = platform.loc[label]
        out |= {f"CustodialAccess{key}": pct(r["share_custodial"]), f"OtherAccess{key}": pct(r["share_other"]),
                f"PlatformGap{key}": f"{100 * r['difference']:.0f}",
                f"PlatformGap{key}Interval": f"{100 * r['difference_low']:.0f} to {100 * r['difference_high']:.0f}"}
    terms = results["regression"].set_index("term")
    for term, key in (("rule_category: access_key_management", "Access"), ("rule_category: internal_fraud", "Fraud"),
                      ("rule_category: governance", "Gov"), ("target: CEX", "Cex")):
        r = terms.loc[term]
        out |= {f"Ratio{key}": two(r["ratio"]), f"Ratio{key}Interval": interval(r["ratio_low"], r["ratio_high"], two)}
    out["RegressionFit"] = pct(results["regression_fit"].iloc[0]["r_squared"])
    robust = results["robustness"].set_index("scenario")
    for scenario, key in SCENARIO_KEYS.items():
        r = robust.loc[scenario]
        out |= {f"Rob{key}Odds": two(r["odds_ratio"]), f"Rob{key}OddsInterval": interval(r["low"], r["high"], two),
                f"Rob{key}Access": pct(r["access_total_share"]), f"Rob{key}Code": pct(r["code_total_share"]),
                f"Rob{key}Org": pct(r["organisational_loss_share"])}
    out["CustodialTechnical"] = integer(robust.loc["Custodial platforms only", ["exposed_no", "other_no"]].sum())
    out |= {"RobMinOdds": two(robust["odds_ratio"].min()), "RobMaxOdds": two(robust["odds_ratio"].max()),
            "RobCount": integer(len(robust))}
    rules = results["rule_category_counts"]
    out |= {"RuleCount": integer((rules["incidents"] > 0).sum()),
            "LowConfidence": integer(rules.loc[rules["confidence"] == "low", "incidents"].sum()),
            "ImproperCode": integer(rules.set_index("rule_id").loc["R10", "incidents"])}
    year = results["by_year"].set_index("year")
    last = year.index.max()
    out |= {"LastYearIncidents": integer(year.loc[last, "incidents"]),
            "PriorYearIncidents": integer(year.loc[last - 1, "incidents"]), "PriorYear": str(last - 1),
            "LastYearMedian": millions(year.loc[last, "median"]),
            "PriorYearMedian": millions(year.loc[last - 1, "median"])}
    out |= {"LargeThreshold": f"{settings['thresholds']['large_loss_usd'] / 1e6:.0f}~million",
            "BootstrapDraws": integer(settings["analysis"]["bootstrap_draws"]),
            "PaperDate": settings["paper"]["date"]}
    out |= {name: str(entry["value"]) for name, entry in settings["cited_figures"].items()}
    return out


def write_numbers(values, path):
    lines = ["% Written by src/export.py. Do not edit."]
    for name, value in values.items():
        if not name.isalpha():
            raise ValueError(f"{name} is not a valid LaTeX name.")
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def tabular(header, rows, columns, midrules=()):
    lines = [f"\\begin{{tabular*}}{{\\linewidth}}{{@{{\\extracolsep{{\\fill}}}}{columns}@{{}}}}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for i, row in enumerate(rows):
        if i in midrules:
            lines.append("\\midrule")
        lines.append(" & ".join(map(str, row)) + " \\\\")
    return "\n".join(lines + ["\\bottomrule", "\\end{tabular*}"]) + "\n"


def tables(results, mapping):
    """LaTeX source of every table of results, as {file name: text}."""
    label = {k: escape(v["label"]) for k, v in mapping["categories"].items()}
    out = {}
    out["exclusions"] = tabular(["Step", "Incidents", "Removed"], [
        [escape(r["step"]), integer(r["rows"]), integer(r["excluded"])]
        for _, r in results["exclusions"].iterrows()], "lrr")
    out["categories"] = tabular(
        ["Control that failed", "Incidents", "Share", "Loss", "Share of loss", "Median loss"],
        [[label[r["category"]], integer(r["incidents"]), pct(r["incident_share"], 1), millions(r["total"], 0),
          f"{pct(r['total_share'], 1)} [{100 * r['total_share_low']:.1f}, {100 * r['total_share_high']:.1f}]",
          f"{millions(r['median'], 2)} [{millions(r['median_low'], 2)}, {millions(r['median_high'], 2)}]"]
         for _, r in results["by_category"].iterrows()], "lrrrrr")
    crude = results["large_loss_odds"].query("model == 'crude'").set_index("threshold")
    adjusted = results["large_loss_odds"].query("model != 'crude'").set_index("threshold")
    cell = lambda r: f"{r['odds_ratio']:.1f} [{r['low']:.1f}, {r['high']:.1f}]"
    out["large_losses"] = tabular(
        ["Large loss: above", "Large losses", "Share, large", "Share, other", "Odds ratio", "Same platform type"],
        [[f"USD {t / 1e6:.0f} million", integer(r["exposed_yes"] + r["exposed_no"]),
          pct(r["organisational_share_large"]), pct(r["organisational_share_other"]), cell(r), cell(adjusted.loc[t])]
         for t, r in crude.iterrows()], "lrrrrr")
    out["robustness"] = tabular(
        ["Version of the data", "Access", "Code", "Highest median", "Odds ratio"],
        [[escape(r["scenario"]), pct(r["access_total_share"]), pct(r["code_total_share"]),
          SHORT_LABELS[r["top_median_category"]], cell(r)] for _, r in results["robustness"].iterrows()], "lrrlr", (1,))
    rows = []
    for rule in mapping["rules"]:
        when = "; ".join(escape("custodial platforms" if v == "custodial" else ", ".join(v))
                         for v in rule["when"].values()) or "Anything else"
        rows.append([rule["id"], when, label[rule["category"]], rule["weakness"][:4] + ".", rule["confidence"],
                     label[rule["alternative"]] if rule.get("alternative") else "--"])
    out["rules"] = "\n".join(" & ".join(r) + " \\\\" for r in rows) + "\n"
    out["basel"] = "\n".join(
        " & ".join([label[k], escape(c["basel_level_1"]), escape(c["basel_level_2"]), c["fit"], escape(c["note"])])
        + " \\\\[3pt]" for k, c in mapping["categories"].items() if c["basel_level_1"]) + "\n"
    out["pairwise"] = tabular(
        ["First control", "Second control", "Cliff's delta", "$p$ (Holm)"],
        [[SHORT_LABELS[r["first"]], SHORT_LABELS[r["second"]], f"${r['cliffs_delta']:.2f}$", f"${p_value(r['p_holm'])}$"]
         for _, r in results["pairwise"].iterrows()], "llrr")
    names = {"rule_category": "Control", "target": "Target", "period": "Year"}
    rows = []
    for _, r in results["regression"].iterrows():
        if r["term"] == "Intercept":
            continue
        kind, value = r["term"].split(": ")
        rows.append([f"{names[kind]}: {label.get(value, escape(value))}", f"${r['coefficient']:.2f}$",
                     f"{r['std_error']:.2f}", f"{r['ratio']:.2f} [{r['ratio_low']:.2f}, {r['ratio_high']:.2f}]",
                     f"${p_value(r['p'])}$"])
    out["regression"] = tabular(["Term", "Coefficient", "Std. error", "Ratio of losses", "$p$"], rows, "lrrrr")
    out["years"] = tabular(["Year", "Incidents", "Loss (USD m)", "Median (USD m)", "Organisational"], [
        [int(r["year"]), integer(r["incidents"]), millions(r["total"]), millions(r["median"], 2),
         pct(r["organisational_share"])] for _, r in results["by_year"].iterrows()], "lrrrr")
    return out


def expand(text, values):
    """Replace the LaTeX macros of a short text by plain characters."""
    text = re.sub(r"\\([A-Za-z]+)(?:\{\})?", lambda m: values[m.group(1)], text.replace("\\%", "%"))
    return text.replace("\\%", "%").replace("~", " ").strip()


def ssrn_form(values, abstract, main):
    """Text to copy into the SSRN submission form."""
    title = re.search(r"pdftitle=\{(.*?)\}", main).group(1)
    keywords = re.search(r"Keywords:\} (.*)", main).group(1).replace("; ", ", ")
    codes = re.search(r"JEL codes:\} (.*)", main).group(1)
    ai = re.search(r"Use of AI\.\} (.*)", main).group(1)
    return f"""# SSRN submission form

Written by `src/export.py` from the paper. Do not edit by hand.

**Title**

{title}

**Date written**

{values["PaperDate"]}

**Abstract**

{expand(abstract, values)}

**Keywords**

{keywords}

**JEL codes**

{codes}

**Author and affiliation**

Alexis Gardy, ESILV, Paris (alexis.gardy@edu.devinci.fr)

**AI statement** (to include with the abstract)

{ai}

**Before submitting**

- No review mark is left: `python -m src.build_paper --final` succeeds.
- DefiLlama has given written permission to use the data.
- Upload `paper/main.pdf`.
"""
