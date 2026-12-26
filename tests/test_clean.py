import pandas as pd
import pytest

from src import clean, human_files
from src.load import SourceError, load_raw


def raw(rows):
    columns = ["date", "name", "classification", "technique", "amount", "chain",
               "bridgeHack", "targetType", "returnedFunds"]
    base = ["2022-01-01", "Alpha", "Reentrancy", "Reentrancy", 100.0, "Ethereum", False, "DeFi Protocol", 0.0]
    return pd.DataFrame([dict(zip(columns, base)) | r for r in rows], columns=columns)


def cleaned(rows):
    return clean.clean(raw(rows), "2009-01-03", "2026-12-31")


def test_zero_amount_becomes_missing_and_row_is_kept():
    df = cleaned([{"amount": 0.0}, {"name": "Beta"}])
    assert len(df) == 2
    assert df.set_index("name")["amount"].isna().to_dict() == {"Alpha": True, "Beta": False}
    assert df["amount"].sum() == 100


def test_net_loss_handles_unknown_and_excess_returns():
    df = cleaned([{"name": "A"}, {"name": "B", "returnedFunds": 40.0}, {"name": "C", "returnedFunds": 150.0}])
    df = df.set_index("name")
    assert df["net_amount"].to_dict() == {"A": 100, "B": 60, "C": 0}
    assert pd.isna(df.loc["A", "returned"])
    assert df["return_exceeds_loss"].to_dict() == {"A": False, "B": False, "C": True}


def test_invalid_dates_are_flagged():
    df = cleaned([{"date": "not a date"}, {"date": "2001-01-01"}, {"date": "2030-01-01"}, {"name": "ok"}])
    assert df["date_valid"].sum() == 1


def test_chain_names_are_merged_and_one_row_stays_one_incident():
    df = cleaned([{"chain": "Ethereum, Binance Smart Chain, BSC"}])
    assert df.loc[0, "chain"] == "Ethereum, BSC"
    assert (len(df), df.loc[0, "n_chains"]) == (1, 2)


def test_duplicate_candidates_by_name_or_amount_within_window():
    df = cleaned([
        {"date": "2022-01-01", "name": "Alpha Finance", "amount": 10.0},
        {"date": "2022-01-05", "name": "Alpha-Finance V2", "amount": 20.0},   # same name prefix
        {"date": "2022-01-06", "name": "Zeta", "amount": 20.0},               # same amount
        {"date": "2022-03-01", "name": "Alpha Finance", "amount": 10.0},      # too late
    ])
    pairs = clean.duplicate_candidates(df, 10, 5)
    found = set(zip(pairs["first_name"], pairs["second_name"]))
    assert found == {("Alpha Finance", "Alpha-Finance V2"), ("Alpha-Finance V2", "Zeta")}


def test_two_missing_amounts_are_not_the_same_amount():
    df = cleaned([{"name": "Alpha", "amount": 0.0}, {"name": "Zeta", "amount": 0.0}])
    assert clean.duplicate_candidates(df, 10, 5).empty


def test_only_human_decisions_remove_rows():
    df = cleaned([{"name": "A"}, {"name": "B"}, {"name": "C"}]).set_index("name", drop=False)
    a, b, c = (df.loc[n, "incident_id"] for n in "ABC")
    pairs = pd.DataFrame({"first_id": [a, b], "second_id": [b, c], "decision": ["", "drop_second"]})
    assert list(clean.apply_duplicate_decisions(df, pairs)["name"].sort_values()) == ["A", "B"]
    with pytest.raises(ValueError):
        clean.apply_duplicate_decisions(df, pairs.assign(decision="maybe"))


def test_exclusion_steps_add_up():
    df = cleaned([{"name": "A"}, {"name": "B", "amount": 0.0}, {"name": "C", "date": "2001-01-01"}])
    steps = clean.exclusion_steps(3, df, df)
    assert steps["rows"].tolist() == [3, 3, 2, 1]
    assert steps["excluded"].sum() == 2


def test_human_files_are_never_overwritten_and_survive_excel(tmp_path):
    path = tmp_path / "f.csv"
    assert human_files.write_once(path, pd.DataFrame({"id": ["x"], "name": ["Café"], "note": [""]}))
    assert not human_files.write_once(path, pd.DataFrame({"id": ["other"]}))
    assert human_files.read(path).loc[0, "name"] == "Café"
    path.write_bytes("id,name,note\nx,Café,done\n".encode("cp1252"))
    assert human_files.read(path).loc[0].tolist() == ["x", "Café", "done"]


def test_source_file_errors(tmp_path):
    with pytest.raises(SourceError):
        load_raw(tmp_path / "absent.csv", ["date"])
    path = tmp_path / "hacks.csv"
    path.write_text("date,name\n2022-01-01,A\n", encoding="utf-8")
    with pytest.raises(SourceError):
        load_raw(path, ["date"], expected_sha256="0" * 64)
    with pytest.raises(SourceError):
        load_raw(path, ["date", "amount"])
