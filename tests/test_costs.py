import pytest

from alphalens.costs import Costs


@pytest.mark.parametrize("shares, price, fee", [  # Interactive Brokers' own published examples
    (100, 25, 1.00), (1000, 25, 5.00), (1000, 0.25, 2.50), (10, 0.20, 0.02)])
def test_commission_matches_the_brokers_examples(shares, price, fee):
    assert Costs.load().commission(shares, price) == pytest.approx(fee)


def test_sale_fees_match_the_brokers_current_rates():
    # IBKR's page on 22 Dec 2026: 0.0000206 x value and 0.000195 x shares
    assert Costs.load().sale_fees(1000, 25, "2026-05-01") == pytest.approx(0.0000206 * 25000 + 0.000195 * 1000)


@pytest.mark.parametrize("day, rate", [
    ("2010-01-29", 12.70), ("2010-03-31", 12.70), ("2010-04-01", 16.90), ("2012-02-20", 19.20),
    ("2012-02-21", 18.00), ("2021-02-24", 22.10), ("2021-02-25", 5.10), ("2025-05-13", 27.80), ("2025-05-14", 0.0)])
def test_sec_rate_changes_on_the_published_day(day, rate):
    assert Costs.load().rates(day)[0] * 1e6 == pytest.approx(rate)


def test_finra_fee_has_a_ceiling():
    assert Costs.load().sale_fees(10_000_000, 1e-9, "2011-07-01") == pytest.approx(4.50, abs=1e-6)


def test_no_rate_before_the_first_date():
    with pytest.raises(ValueError, match="no fee rate"):
        Costs.load().rates("2009-06-01")


def test_slippage_uses_the_larger_part_and_scales():
    assert Costs.load().slippage(5) == pytest.approx(0.01)
    assert Costs.load().slippage(60) == pytest.approx(0.06)
    assert Costs.load(3).slippage(60) == pytest.approx(0.18)
