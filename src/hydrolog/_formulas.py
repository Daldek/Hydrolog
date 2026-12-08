"""Hydrolog's formulas under Nogat's computation standard: modules and delegations.

Every Tier A formula of Hydrolog is declared once, by a ``FormulaSpec`` of Nogat's
reference module :mod:`szkarpawa.nogat_formulas` next to its function (Nogat CMP-2.1),
and leaves its checks to that module (CMP-3.5) through the two calls of the framework
(:func:`szkarpawa.checked_inputs`, :func:`szkarpawa.checked_outputs`)::

    x = checked_inputs(KIRPICH, length_km=length_km, slope_m_per_m=slope_m_per_m)
    tc = ...  # the equation, with the constants of the spec
    return checked_outputs(KIRPICH, {"tc_min": tc}).real("tc_min")

A refusal is an :class:`~hydrolog.exceptions.InvalidParameterError` (code
``validation_error``, ``details.reason`` of the standard, ``details.option`` the input
it names; for a precondition, the input its module declares with
:func:`szkarpawa.constraint_option`), a notice ``outside_applicability`` (CMP-3.3) the
warning :class:`szkarpawa.OutsideApplicability` whose ``method`` is the name of the
spec, an ``unreferenced`` formula gives the notice ``unreferenced_formula`` (CMP-5.1),
and a result a formula must not return a
:class:`~hydrolog.exceptions.CalculationError` (CMP-3.4); the spec's
``formula_version`` is recorded for the envelope (CMP-2.8).

The formula modules are the ``formula_modules`` of Hydrolog's :class:`~szkarpawa.Tool`
(:data:`hydrolog.tool.TOOL`, which keeps them apart from this module so that loading
the catalog imports no NumPy): each lists its specs in ``SPECS`` and its Tier B
formulas in ``TIER_B``, from which ``scripts/generate_formulas.py`` writes
``docs/FORMULAS.md``, the cards ``formulas/<name>.toml`` and
:mod:`hydrolog._applicability` (CMP-2.6). :data:`DELEGATED` lists the computations
delegated to third-party libraries (CMP-1.2).
"""

from __future__ import annotations

from typing import Final

from szkarpawa.nogat_formulas import Delegated

__all__ = ["DELEGATED"]

DELEGATED: Final[tuple[Delegated, ...]] = (
    Delegated(
        name="regularised_incomplete_beta",
        library="scipy.special.betainc (the block integrals of beta_hyetograph)",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="I_x(2, 5) at x = 1/4 is 1 - (3/4)^6 - 6 (1/4) (3/4)^5 = 1909/4096 "
        "within an ulp (spec beta_hyetograph)",
        test="tests/unit/test_formulas_hyetographs.py::"
        "test_the_delegated_incomplete_beta_is_the_closed_form",
    ),
    Delegated(
        name="incomplete_gamma",
        library="scipy.special.gammainc and gammaincc (the S-curve of nash_iuh)",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="P(1, x) = 1 - e^-x, Q(1, x) = e^-x and P(1/2, x) = erf(sqrt(x)) at "
        "x = 0.25, 1 and 7.5, and P(2, 1) = 1 - 2/e, within 1e-15 relative (spec "
        "nash_iuh)",
        test="tests/unit/test_formulas_unit_hydrographs.py::"
        "test_the_delegated_incomplete_gamma_is_the_closed_form",
    ),
    Delegated(
        name="nash_shape_root",
        library="scipy.optimize.brentq",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="the root N of f(N) = (N-1)^N e^-(N-1) / Gamma(N) = f(2.55) on "
        "[1.1, 20] with xtol 1e-6 is 2.55 within 1e-6 (spec lutz)",
        test="tests/unit/test_formulas_lutz.py::"
        "test_the_delegated_root_finder_finds_a_known_root",
    ),
    Delegated(
        name="manning_normal_depth",
        library="scipy.optimize.brentq",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="the root ln y = 0 of ln K(e^u) - ln K(1) for Manning's conveyance "
        "A R^(2/3) of a rectangle 2 m wide on [-1, 1] with xtol 1e-15 is 0 within "
        "1e-14 (spec manning_normal_flow)",
        test="tests/unit/test_formulas_muskingum_cunge.py::"
        "test_the_delegated_root_finder_finds_a_known_root",
    ),
    Delegated(
        name="kolmogorov_smirnov_test",
        library="scipy.stats.kstest (the K-S statistic and p-value of the low-flow "
        "frequency analysis)",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="three values 0.05, 0.1 and 0.2 against the uniform distribution "
        "on [0, 1]: D = 0.8, the largest of i / n - u_i and u_i - (i - 1) / n, and "
        "the exact p = 2 (1 - D)^3 = 0.016 of D >= 2/3",
        test="tests/unit/test_formulas_low_flows.py::"
        "test_the_delegated_ks_test_gives_the_exact_statistic_and_p",
    ),
    Delegated(
        name="distribution_functions",
        library="scipy.stats genextreme: cdf (the K-S statistic of the low-flow "
        "frequency analysis)",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="F(1) of the GEV of c = 0.5, loc 0 and scale 1: exp(-1/4)",
        test="tests/unit/test_formulas_low_flows.py::"
        "test_the_delegated_distribution_function_is_the_closed_form",
    ),
    Delegated(
        name="lyne_hollick_recursion",
        library="scipy.signal.lfilter",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="lfilter([(1 + a) / 2], [1, -a], diff(Q), zi=[a Q_1]) gives the "
        "quickflow q_t = a q_(t-1) + (1 + a)/2 (Q_t - Q_(t-1)) from q_1 = Q_1 of the "
        "first pass of Ladson et al. (2013), Table 4 (Bass River, a = 0.98): 155.46 "
        "after 96 and 158 (spec lyne_hollick)",
        test="tests/unit/test_formulas_baseflow.py::"
        "test_the_delegated_recursion_is_the_first_pass_of_table_4",
    ),
    Delegated(
        name="rating_curve_least_squares",
        library="scipy.optimize.minimize_scalar (bounded: Brent's method) and "
        "scipy.optimize.curve_fit (bounds: least_squares, trust region reflective)",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="eight noise-free pairs of Q = 0.012 (H - 32)^1.62 at H = 40 to "
        "270 cm give back a = 0.012, b = 1.62 and H0 = 32 cm within 1e-6 relative "
        "(spec rating_curve_fit)",
        test="tests/unit/test_formulas_hydrometrics.py::"
        "test_the_delegated_least_squares_recover_a_noise_free_curve",
    ),
)
"""Computations delegated to third-party libraries (CMP-1.2)."""
