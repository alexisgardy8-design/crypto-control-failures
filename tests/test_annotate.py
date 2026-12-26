import math

import pandas as pd
import pytest

from src import annotate, human_files


def incidents():
    rows = [{"incident_id": f"INC-{i:03d}", "date": "2022-05-01", "name": f"Name & Co {i}",
             "chain": "Ethereum", "target_type": "CEX", "classification": "SECRET-LABEL",
             "technique": "SECRET-TECHNIQUE", "rule_category": "a" if i % 10 else "b",
             "amount": 1000.0 if i < 5 else 10.0} for i in range(100)]
    rows.append(rows[-1] | {"incident_id": "INC-999", "amount": float("nan")})
    return pd.DataFrame(rows)


def draw(seed=1):
    return annotate.draw_sample(incidents(), threshold=100, size=25, minimum=4, seed=seed)


def test_allocation_by_hand():
    # Minimum 2 each uses 6 of 10. The 4 left go to a and b (8 and 4 left): 2.67 and 1.33.
    assert annotate.allocate({"a": 10, "b": 6, "c": 2}, 10, 2).to_dict() == {"a": 5, "b": 3, "c": 2}


def test_sample_has_all_large_losses_and_correct_weights():
    sample = draw()
    assert len(sample) == 25 and sample["incident_id"].is_unique
    assert set(sample.loc[sample["large_loss"], "incident_id"]) == {f"INC-{i:03d}" for i in range(5)}
    assert "INC-999" not in set(sample["incident_id"])
    assert (1 / sample["inclusion_probability"]).sum() == pytest.approx(100)


def test_sample_is_reproducible():
    assert draw().equals(draw())
    assert not draw().equals(draw(seed=2))


def test_blind_file_reveals_no_label_rule_or_amount(tmp_path):
    path = tmp_path / "a.csv"
    human_files.write_once(path, annotate.blind_file(incidents(), draw(), seed=3))
    table = human_files.read(path)
    assert list(table.columns) == annotate.SHOWN + ["search_link"] + annotate.FILLED
    assert (table[annotate.FILLED] == "").all().all()
    assert "SECRET" not in path.read_text(encoding="utf-8-sig")
    assert annotate.progress(path) == (0, 25)


def test_unfinished_or_misspelt_annotations_are_refused(tmp_path):
    ids = ["x", "y"]
    good = pd.DataFrame({"incident_id": ids, "control_category": ["a", " B "], "weakness": ["technical", "unclear"]})
    human_files.write_once(tmp_path / "good.csv", good)
    assert annotate.load_annotations(tmp_path / "good.csv", ids, ["a", "b"])["control_category"].tolist() == ["a", "b"]
    for name, value in (("blank", ""), ("typo", "c")):
        human_files.write_once(tmp_path / f"{name}.csv", good.assign(control_category=["a", value]))
        with pytest.raises(ValueError):
            annotate.load_annotations(tmp_path / f"{name}.csv", ids, ["a", "b"])
    with pytest.raises(ValueError):
        annotate.load_annotations(tmp_path / "good.csv", ["x", "z"], ["a", "b"])


def test_kappa_by_hand():
    # 50 cases: 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no.
    # Observed 0.70. Expected 0.5 * 0.6 + 0.5 * 0.4 = 0.50. Kappa = 0.20 / 0.50 = 0.40.
    first = ["yes"] * 25 + ["no"] * 25
    second = ["yes"] * 20 + ["no"] * 5 + ["yes"] * 10 + ["no"] * 15
    assert annotate.cohen_kappa(first, second) == pytest.approx(0.4)


def test_kappa_limits():
    assert annotate.cohen_kappa(["a", "b"], ["a", "b"]) == 1
    assert annotate.cohen_kappa(["a", "b"], ["b", "a"]) == -1
    assert math.isnan(annotate.cohen_kappa(["a", "a"], ["a", "a"]))
    with pytest.raises(ValueError):
        annotate.cohen_kappa(["a"], ["a", "b"])


def test_precision_recall_by_hand():
    final = ["a", "a", "a", "b"]
    predicted = ["a", "a", "b", "b"]
    table = annotate.precision_recall(final, predicted, ["a", "b", "c"]).set_index("category")
    assert table.loc["a", ["precision", "recall"]].tolist() == pytest.approx([1, 2 / 3])
    assert table.loc["b", ["precision", "recall"]].tolist() == pytest.approx([1 / 2, 1])
    assert table.loc["c", ["precision", "recall"]].isna().all()
    # The missed case counts three times: recall of a = 2 / 5, precision of b = 1 / 4.
    weighted = annotate.precision_recall(final, predicted, ["a", "b"], [1, 1, 3, 1]).set_index("category")
    assert weighted.loc["a", "recall"] == pytest.approx(0.4)
    assert weighted.loc["b", "precision"] == pytest.approx(0.25)
