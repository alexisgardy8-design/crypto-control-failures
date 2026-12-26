"""Clean incidents and record what is excluded at each step."""

import hashlib
import re

import pandas as pd

CHAIN_ALIASES = {
    "Binance": "BSC",
    "Binance Smart Chain": "BSC",
    "BNB": "BSC",
    "BNB Chain": "BSC",
    "Ripple": "XRP",
    "TRON": "Tron",
    "Multi-Chain": "Multiple",
}

RENAMES = {"bridgeHack": "is_bridge", "targetType": "target_type", "returnedFunds": "returned"}


def incident_id(row):
    key = "|".join(str(row[c]) for c in ("date", "name", "amount", "chain", "technique"))
    return "INC-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]


def normalise_chains(value):
    chains = [CHAIN_ALIASES.get(c.strip(), c.strip()) for c in str(value).split(",")]
    return ", ".join(dict.fromkeys(chains))


def clean(raw, first_date, last_date=None):
    """Return the cleaned table. No row is dropped here, only flagged."""
    df = raw.copy()
    df.insert(0, "incident_id", df.apply(incident_id, axis=1))
    if df["incident_id"].duplicated().any():
        raise ValueError("Two rows are identical on every identifying column.")
    df = df.rename(columns=RENAMES)
    df["date"] = pd.to_datetime(df["date"], format="ISO8601", errors="coerce")
    last_date = pd.Timestamp(last_date) if last_date else pd.Timestamp.today()
    df["date_valid"] = df["date"].between(pd.Timestamp(first_date), last_date)
    df["year"] = df["date"].dt.year

    for column in ("name", "classification", "technique", "target_type"):
        df[column] = df[column].str.strip()
    df["chain"] = df["chain"].map(normalise_chains)
    df["n_chains"] = df["chain"].str.split(", ").str.len()

    # An amount of 0 (or less) carries no information on the loss: it is missing.
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["amount"] = df["amount"].where(df["amount"] > 0)
    # A return of 0 cannot be told apart from "not recorded".
    df["returned"] = pd.to_numeric(df["returned"], errors="coerce")
    df["returned"] = df["returned"].where(df["returned"] > 0)
    df["return_exceeds_loss"] = df["returned"] > df["amount"]
    # Net loss: unknown returns count as 0, and a net loss is never negative.
    df["net_amount"] = (df["amount"] - df["returned"].fillna(0)).clip(lower=0)
    return df.sort_values(["date", "incident_id"]).reset_index(drop=True)


def _key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def duplicate_candidates(df, window_days, prefix_length):
    """List pairs close in time that share a name prefix or an exact amount."""
    rows = df.sort_values(["date", "incident_id"]).to_dict("records")
    pairs = []
    for i, first in enumerate(rows):
        for second in rows[i + 1:]:
            gap = (second["date"] - first["date"]).days
            if gap > window_days:
                break
            same_name = _key(first["name"])[:prefix_length] == _key(second["name"])[:prefix_length]
            same_amount = first["amount"] == second["amount"]  # False when either is missing
            if same_name or same_amount:
                pairs.append({
                    "first_id": first["incident_id"], "second_id": second["incident_id"],
                    "first_date": first["date"].date(), "second_date": second["date"].date(),
                    "first_name": first["name"], "second_name": second["name"],
                    "first_amount": first["amount"], "second_amount": second["amount"],
                    "first_chain": first["chain"], "second_chain": second["chain"],
                    "same_name": same_name, "same_amount": same_amount,
                })
    return pd.DataFrame(pairs)


def apply_duplicate_decisions(df, decisions):
    """Drop the rows that a person marked as duplicates."""
    allowed = {"", "keep_both", "drop_first", "drop_second"}
    values = decisions["decision"].fillna("").astype(str).str.strip()
    unknown = set(values) - allowed
    if unknown:
        raise ValueError(f"Unknown duplicate decisions: {sorted(unknown)}")
    dropped = set(decisions.loc[values == "drop_first", "first_id"])
    dropped |= set(decisions.loc[values == "drop_second", "second_id"])
    return df[~df["incident_id"].isin(dropped)].reset_index(drop=True)


def exclusion_steps(raw_count, df, deduplicated):
    """Count the rows left after each step, for the paper."""
    dated = deduplicated[deduplicated["date_valid"]]
    with_amount = dated[dated["amount"].notna()]
    steps = [
        ("Rows in the source file", raw_count),
        ("After removing confirmed duplicates", len(deduplicated)),
        ("After removing invalid dates", len(dated)),
        ("After removing missing amounts", len(with_amount)),
    ]
    table = pd.DataFrame(steps, columns=["step", "rows"])
    table["excluded"] = (-table["rows"].diff()).fillna(0).astype(int)
    return table


def quality_summary(df, candidates):
    known = df["amount"].notna()
    return pd.DataFrame([
        ("first_date", df["date"].min().date()),
        ("last_date", df["date"].max().date()),
        ("incidents", len(df)),
        ("incidents_with_amount", int(known.sum())),
        ("incidents_missing_amount", int((~known).sum())),
        ("incidents_on_several_chains", int((df["n_chains"] > 1).sum())),
        ("bridge_incidents", int(df["is_bridge"].sum())),
        ("incidents_with_returned_funds", int(df["returned"].notna().sum())),
        ("returns_above_loss", int(df["return_exceeds_loss"].sum())),
        ("duplicate_pairs_to_review", len(candidates)),
        ("duplicate_smaller_losses_usd", round(candidates[["first_amount", "second_amount"]].min(axis=1).sum(), 2)),
        ("total_gross_loss_usd", round(df["amount"].sum(), 2)),
        ("total_net_loss_usd", round(df["net_amount"].sum(), 2)),
    ], columns=["measure", "value"])
