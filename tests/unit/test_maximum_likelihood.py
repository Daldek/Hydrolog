"""Maximum likelihood of the low-flow fit (the fix of 2026-11-18, Nogat CMP-9.2).

The Fisher-Tippett fit of annual minima (``fit_fisher_tippett_minima``, ``stats
low-flow``) searches the maximum of the likelihood of the negated minima with
Statystyk's ``fit_maximum_likelihood``: on the standardised sample from the L-moments'
estimate, over the shapes short of the limit where the density is infinite at a bound
(Smith 1985). Up to 0.8.1 it called scipy's ``fit``, which starts from the scale 1 and
stopped far from the maximum on the minima of small streams (a negative 10-year low
flow). The evidence (Nogat CMP-6): the research's case of the minima of a small stream
against R's evd and extRemes, SciPy's sign of the GEV shape (CMP-6.3), the
preconditions, and a seeded sample of 30 fits against an independent search (Powell's
method on the raw values). The search itself and its frozen R oracle of the annual
maxima are Statystyk's. Each tolerance gives its reason.
"""

import warnings
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy.optimize import minimize
from scipy.stats import genextreme, weibull_min
from statystyk.frequency import fit_l_moments

from hydrolog._warnings import NegativeQuantiles
from hydrolog.exceptions import InvalidParameterError
from hydrolog.statistics.low_flows import fit_fisher_tippett_minima
from hydrolog.tool import TOOL

# Annual minima [m3/s] of a small stream (case LOWFLOW-FT-ML-FAILURE-SMALL-STREAM of
# the research of 2026-11-18): 20 draws of Weibull (shape 1.5, loc 0, scale 0.05),
# numpy default_rng(2026), rounded to 0.1 l/s.
SMALL_STREAM = np.array(
    [0.0562, 0.0261, 0.0226, 0.0567, 0.0203, 0.0386, 0.0455, 0.0176, 0.06, 0.0429]
    + [0.049, 0.03, 0.0334, 0.0388, 0.0369, 0.0541, 0.0452, 0.0331, 0.0007, 0.0678]
)


def _log_likelihood(sample, shape, loc, scale) -> float:
    """The log-likelihood of scipy's GEV ``(shape, loc, scale)`` on ``sample``."""
    return float(np.sum(genextreme.logpdf(sample, shape, loc=loc, scale=scale)))


def _coles_gev_cdf(z, mu, sigma, xi):
    """Coles (2001, eq. 3.2): G(z) = exp{-[1 + xi (z - mu) / sigma]^(-1/xi)}, xi ≠ 0."""
    return np.exp(-np.power(1.0 + xi * (z - mu) / sigma, -1.0 / xi))


@pytest.mark.parametrize("xi", [-0.43, -0.05, 0.05, 0.43])
def test_scipy_gev_shape_is_minus_coles_xi(xi):
    """Scipy's ``genextreme`` with c = -xi is the GEV of Coles and of R (CMP-6.3).

    evd and extRemes give Coles' xi, Hydrolog's ``shape`` is scipy's c: the comparison
    with R below turns one into the other by this sign.
    """
    mu, sigma = 120.0, 26.7
    z = mu + sigma * np.linspace(-2.0, 2.0, 9)  # inside the support for |xi| < 0.5
    # one function written in two forms: equal to rounding
    np.testing.assert_allclose(
        genextreme.cdf(z, -xi, loc=mu, scale=sigma),
        _coles_gev_cdf(z, mu, sigma, xi),
        rtol=1e-12,
        atol=0.0,
    )


# --- the research's case ----------------------------------------------------------


def _zero_return_period(parameters: dict[str, float]) -> float:
    """1 / F(0) of the Fisher-Tippett distribution of minima, written out.

    F(x) = 1 - exp{-[1 + c (x - loc) / scale]^(1/c)} for c > 0 (lower bound
    loc - scale / c), the distribution of X when -X is scipy's GEV (c, -loc, scale).
    """
    c, loc, scale = parameters["shape"], parameters["loc"], parameters["scale"]
    return 1.0 / (1.0 - np.exp(-np.power(1.0 - c * loc / scale, 1.0 / c)))


def test_small_stream_low_flows_are_the_maximum_and_never_negative():
    """The case LOWFLOW-FT-ML-FAILURE-SMALL-STREAM: 20 annual minima of a small stream.

    Up to 0.8.1 the fit stopped at c = -0.718 with the log-likelihood 48.41 and gave
    Q10 = -0.0470 and Q100 = -0.586 m³/s. R's evd and extRemes on the negated minima:
    xi -0.1766 (c 0.1766), log-likelihood 54.537, Q10 0.017422, Q100 -0.001879 m³/s.
    The fit reaches below zero flow once in 77 years, so Q100 is left out (null) with
    the warning ``negative_quantiles``; for a variable without that limit (a stage) it
    stays. Tolerances: 1 % of the shape and of Q10, as evd and extRemes agree (case);
    5e-4 of log-likelihood, half a unit of R's print; Q100 within 1e-4 m³/s, the
    rounding of the minima (relative to its own size it is 5 %).
    """
    periods = np.array([10.0, 100.0])
    with pytest.warns(NegativeQuantiles) as caught:
        result = fit_fisher_tippett_minima(SMALL_STREAM, periods)

    parameters = result.parameters
    log_likelihood = _log_likelihood(
        -SMALL_STREAM,
        parameters["shape"],
        -parameters["loc"],
        parameters["scale"],
    )
    assert log_likelihood == pytest.approx(54.537, abs=5e-4)
    assert parameters["shape"] == pytest.approx(0.1766, rel=1e-2)
    assert result.quantiles[0] == pytest.approx(0.017422, rel=1e-2)
    assert np.isnan(result.quantiles[1])
    [warning] = [w.message for w in caught if isinstance(w.message, NegativeQuantiles)]
    assert warning.details["return_periods"] == [100.0]
    # between the periods of the positive and of the negative quantile; to rounding
    assert 10.0 < warning.details["zero_return_period"] < 100.0
    assert warning.details["zero_return_period"] == pytest.approx(
        _zero_return_period(parameters), rel=1e-12
    )

    stage = fit_fisher_tippett_minima(SMALL_STREAM, periods, discharge=False)
    assert stage.parameters == parameters
    assert stage.quantiles[0] == result.quantiles[0]
    assert stage.quantiles[1] == pytest.approx(-0.001879, abs=1e-4)


def _half_year_file(path: Path, minima: NDArray[np.float64]) -> Path:
    """A half-year file whose summer minima of Q and of H are ``minima``, from 2001."""
    rows = ["year,period,Q_min,Q_mean,Q_max,H_min,H_mean,H_max"]
    for year, low in enumerate(minima.tolist(), start=2001):
        winter = f"{low + 0.1:.4f},{low + 1:.4f},{low + 5:.4f}"
        summer = f"{low:.4f},{low + 1:.4f},{low + 5:.4f}"
        rows += [f"{year},winter,{winter},{winter}", f"{year},summer,{summer},{summer}"]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_stats_low_flow_leaves_out_negative_discharges_not_stages(tmp_path):
    """``stats low-flow`` nulls the negative quantiles of Q only.

    The same minima as Q give the null and the notice, as H (a stage, whose zero is the
    gauge's) the negative quantile itself, each as the library gives it (to 1e-12, the
    rounding of the JSON round trip).
    """
    path = _half_year_file(tmp_path / "half_years.csv", SMALL_STREAM)
    periods = np.array([10.0, 100.0])
    outputs = {
        parameter: TOOL.run_command(
            "stats low-flow",
            {
                "half_year_file": str(path),
                "parameter": parameter,
                "return_periods": [10, 100],
            },
        ).to_dict()
        for parameter in ("Q", "H")
    }
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # negative_quantiles of the call for Q
        library = {
            "Q": fit_fisher_tippett_minima(SMALL_STREAM, periods),
            "H": fit_fisher_tippett_minima(SMALL_STREAM, periods, discharge=False),
        }

    discharge = outputs["Q"]["result"]["fisher_tippett"]["quantiles"]
    assert discharge == [pytest.approx(library["Q"].quantiles[0], rel=1e-12), None]
    # the intervals of the quantiles add their own notice (interval_not_computed)
    [notice] = [n for n in outputs["Q"]["notices"] if n["code"] == "negative_quantiles"]
    assert (notice["code"], notice["level"]) == ("negative_quantiles", "warning")
    assert notice["details"]["return_periods"] == [100.0]
    stage = outputs["H"]["result"]["fisher_tippett"]["quantiles"]
    assert "negative_quantiles" not in [n["code"] for n in outputs["H"]["notices"]]
    assert stage == pytest.approx(library["H"].quantiles.tolist(), rel=1e-12)
    assert stage[1] < 0.0


# --- preconditions ------------------------------------------------------------------


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_a_value_that_is_not_finite_is_refused(bad):
    """Infinity gave a NaN L-skewness or a raw scipy error up to 0.8.1."""
    values = np.array([95.0, 102.0, bad, 118.0, 125.0])

    with pytest.raises(InvalidParameterError) as low:
        fit_fisher_tippett_minima(values)

    assert low.value.details == {"option": "minima", "reason": "not_finite"}


def test_low_flow_minima_all_equal_are_refused():
    """A stream dry every year: its minima are all 0, with no distribution to fit.

    Up to 0.8.1 scipy's ``fit`` returned a scale of 5e-23 and quantiles of -2e-21.
    """
    with pytest.raises(InvalidParameterError) as caught:
        fit_fisher_tippett_minima(np.zeros(12))

    assert caught.value.details["reason"] == "precondition_failed"
    assert caught.value.details["constraint"] == "values_not_all_equal"


# --- seeded samples against an independent search -----------------------------------

# Powell's method on the raw values: another algorithm, another parametrisation and
# another start than Statystyk's Nelder-Mead on the standardised sample.
_POWELL = {"xtol": 1e-8, "ftol": 1e-10, "maxiter": 50_000, "maxfev": 100_000}


def _powell_gev(sample: NDArray[np.float64]) -> tuple[float, float]:
    """``(c, log-likelihood)`` of the GEV's maximum likelihood by Powell's method.

    From the L-moments' estimate with its shape held below 0.9 and its location moved
    so that the sample lies 5 % of its standard deviation inside the bound; the shape
    stays below 1, beyond which the likelihood is unbounded.
    """
    c, loc, scale = fit_l_moments(sample, "gev")
    c = min(c, 0.9)
    margin = 0.05 * float(np.std(sample))
    if c > 0.0:  # upper bound loc + scale / c
        loc = max(loc, float(sample.max()) + margin - scale / c)
    elif c < 0.0:  # lower bound loc + scale / c
        loc = min(loc, float(sample.min()) - margin - scale / c)

    def minus_log_likelihood(point: NDArray[np.float64]) -> float:
        if point[0] >= 1.0:
            return 1e300
        with np.errstate(all="ignore"):
            value = -_log_likelihood(sample, point[0], point[1], np.exp(point[2]))
        return value if np.isfinite(value) else 1e300

    found = minimize(
        minus_log_likelihood,
        np.array([c, loc, np.log(scale)]),
        method="Powell",
        options=_POWELL,
    )
    return float(found.x[0]), -float(found.fun)


@pytest.mark.slow
def test_seeded_low_flow_samples_reach_the_maximum_or_refuse_the_limit():
    """30 samples of 20 minima of a small stream (Weibull 1.5, loc 0, scale 0.05 m³/s).

    A fit is at least as likely as Powell's maximum of the negated minima (1e-6 of
    log-likelihood); a refusal (``unbounded_likelihood``: six of the 30) is where
    Powell's search, too, runs to the limit c = 1 (within the search's 1e-3 of it).
    """
    rng = np.random.default_rng(20261118)
    short = []
    inconsistent = []
    refused = 0
    for draw in range(30):
        minima = weibull_min.rvs(1.5, loc=0.0, scale=0.05, size=20, random_state=rng)
        c, powell = _powell_gev(-minima)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # negative_quantiles
            try:
                result = fit_fisher_tippett_minima(minima)
            except InvalidParameterError as exc:
                assert exc.details["constraint"] == "likelihood_has_a_maximum"
                refused += 1
                if c < 1.0 - 1e-3:
                    inconsistent.append((draw, c))
                continue
        parameters = result.parameters
        log_likelihood = _log_likelihood(
            -minima, parameters["shape"], -parameters["loc"], parameters["scale"]
        )
        if log_likelihood < powell - 1e-6:
            short.append((draw, powell - log_likelihood))
    assert (short, inconsistent) == ([], [])
    assert 0 < refused < 30
