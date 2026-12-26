"""Tests of the hydrological years of a series that have annual values."""

from __future__ import annotations

import numpy as np
import pytest

from hydrolog.exceptions import CalculationError
from hydrolog.statistics._hydrological_year import days_of_usable_years


def _days(first: str, last: str) -> np.ndarray:
    """Every day from ``first`` to ``last`` inclusive (ISO dates)."""
    return np.arange(
        np.datetime64(first), np.datetime64(last) + 1, dtype="datetime64[D]"
    )


class TestDaysOfUsableYears:
    """The rule is Statystyk's (its own tests hold it); here, how Hydrolog refuses."""

    def test_the_years_with_enough_days_that_the_record_does_not_cut(self):
        days = _days("2016-11-01", "2020-12-31")
        keep = np.ones(days.size, dtype=bool)
        keep[:66] = False  # the record begins inside 2017
        for first, length in (("2018-06-01", 65), ("2019-06-01", 66)):
            start = np.flatnonzero(days == np.datetime64(first))[0]
            keep[start : start + length] = False
        counted = days_of_usable_years(days[keep])
        assert counted.years.tolist() == [2017, 2018, 2019, 2020, 2021]
        assert counted.days_with_data.tolist() == [299, 300, 299, 366, 61]
        assert counted.used.tolist() == [False, True, False, True, False]
        assert counted.cut.tolist() == [True, False, False, False, True]

    def test_a_series_without_a_year_that_counts_is_refused(self):
        days = _days("2016-11-01", "2018-10-31")
        with pytest.raises(CalculationError) as caught:
            days_of_usable_years(days[::2])
        assert caught.value.details == {
            "reason": "no_whole_year",
            "min_year_days": 300,
            "cut_years": [2018],
            "short_years": [2017],
            "first_date": "2016-11-01",
            "last_date": "2018-10-30",
        }
        assert days_of_usable_years(days[::2], min_year_days=180).used.any()
