import numpy as np
import pandas as pd
import pytest
from scipy import stats

from src import analyse


def test_bootstrap_median_interval_by_hand():
    # Resamples of {0, 1} of size 1 are 0 or 1 with equal chance, so the interval is [0, 1].
    rng = np.random.default_rng(0)
    values = analyse.bootstrap([5, 5, 5], lambda x: np.median(x, axis=1), 200, rng)
    assert values.tolist() == [5, 5]
    draws = analyse.bootstrap([0, 1], lambda x: x[:, 0], 1000, rng)
    assert draws.tolist() == [0, 1]


def test_bootstrap_mean_matches_theory_and_seed():
    data = np.random.default_rng(1).normal(10, 2, 400)
    run = lambda: analyse.bootstrap(data, lambda x: x.mean(axis=1), 4000, np.random.default_rng(2))
    low, high = run()
    half = 1.96 * data.std() / 20
    assert (low, high) == pytest.approx((data.mean() - half, data.mean() + half), abs=0.03)
    assert run().tolist() == [low, high]


def test_cliffs_delta_by_hand():
    assert analyse.cliffs_delta([3, 4], [1, 2]) == 1
    assert analyse.cliffs_delta([1, 3], [2, 2]) == 0
    assert analyse.cliffs_delta([1, 2], [2, 3]) == pytest.approx(-0.75)  # 0 wins, 3 losses, 1 tie of 4


def test_top_share_by_hand():
    amounts = [50, 20, 10, 5, 5, 4, 3, 1, 1, 1]
    assert analyse.top_share(amounts, 0.10) == 0.5
    assert analyse.top_share(amounts, 0.15) == 0.7  # rounded up to two incidents


def test_gpd_fit_recovers_shape_and_agrees_with_scipy():
    sample = stats.genpareto.rvs(1.2, scale=3e6, size=3000, random_state=3)
    shape, scale = analyse.fit_gpd(sample)
    assert shape == pytest.approx(1.2, abs=0.1)
    reference = stats.genpareto.fit(sample / 3e6, floc=0)
    assert (shape, scale / 3e6) == pytest.approx((reference[0], reference[2]), rel=0.01)
    assert analyse.fit_gpd(np.random.default_rng(4).exponential(2, 5000))[0] == pytest.approx(0, abs=0.05)


def test_no_tail_estimate_when_sample_is_small():
    table = analyse.tail(np.arange(1, 101), [0.9], minimum=50, n=10, rng=np.random.default_rng(0))
    assert "shape" not in table.columns


def frame(rows):
    df = pd.DataFrame(rows, columns=["amount", "rule_category", "rule_weakness", "custodial"])
    df["rule_id"], df["rule_alternative"] = "R", "access_key_management"
    return df


def test_large_loss_odds_by_hand():
    # Large: 3 organisational, 1 technical. Other: 2 and 4. Odds ratio = (3 * 4) / (1 * 2) = 6.
    rows = ([(100, "a", "organisational", True)] * 3 + [(100, "b", "technical", True)]
            + [(1, "a", "organisational", False)] * 2 + [(1, "b", "technical", False)] * 4
            + [(100, "u", "unclear", True), (np.nan, "a", "organisational", True)])
    result = analyse.large_loss_odds(frame(rows), 50)
    assert (result["n"], result["odds_ratio"]) == (10, 6)
    assert result["organisational_share_large"] == 0.75


def test_relabel_changes_only_the_chosen_rules():
    df = frame([(1, "code_change_management", "technical", False)] * 2)
    df["rule_id"] = ["R10", "R16"]
    out = analyse.relabel(df, ["R10"])
    assert out["rule_category"].tolist() == ["access_key_management", "code_change_management"]
    assert out["rule_weakness"].tolist() == ["organisational", "technical"]
    assert df["rule_category"].nunique() == 1
