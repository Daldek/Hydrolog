"""The texts of the refusals of the operations."""

import pytest
from szkarpawa import CalculationError, InvalidParameterError

from hydrolog.operations.hydrometrics import (
    hydrometrics_rating_curve,
    hydrometrics_water_level_zones,
)
from hydrolog.operations.stats import stats_characteristic

DATES = ["2020-01-01", "2020-01-02", "2020-01-03"]


@pytest.mark.parametrize(
    ("years", "text"), [("2030-", "from 2030"), ("-1950", "to 1950")]
)
def test_open_years_are_written_without_the_end_that_is_not_given(years, text):
    with pytest.raises(CalculationError, match=f"hydrological years {text}$"):
        stats_characteristic(values=[1.0, 2.0, 3.0], dates=DATES, years=years)
    with pytest.raises(CalculationError, match=f"No pair in .* {text}$"):
        hydrometrics_rating_curve(
            water_levels=[100, 150, 200],
            discharges_m3_per_s=[1, 3, 6],
            dates=DATES,
            years=years,
        )


def test_the_least_bin_width_of_a_refusal_is_accepted():
    with pytest.raises(InvalidParameterError) as refused:
        hydrometrics_water_level_zones(values=[0.0, 30.0], bin_width=0.0001)
    least = refused.value.details["minimum"]

    result = hydrometrics_water_level_zones(values=[0.0, 30.0], bin_width=least)

    assert result.result.bin_width == least
