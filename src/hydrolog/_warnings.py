"""Hydrolog's own warnings, with a stable code and structured details (plan D16).

The library reports a non-fatal observation (a short sample, a skipped year...) with
``warnings.warn`` of a :class:`HydrologWarning`. Each observation has a subclass whose
name is its code in CamelCase (:class:`SmallSample` has the code ``small_sample``), and
an instance is made from its details, the values that its English message holds::

    warnings.warn(SmallSample(years=6, minimum=10), stacklevel=2)

``HydrologWarning`` is a :class:`~szkarpawa.SzkarpawaWarning`, the base of the warnings
of the framework Hydrolog is built on (Nogat ECO-106), and so a ``UserWarning``:
warning filters and ``pytest.warns(UserWarning)`` keep working. The warnings of
Nogat's computation standard are the framework's own
(:class:`szkarpawa.OutsideApplicability`, :class:`szkarpawa.OutsideUnverifiedRange`,
:class:`szkarpawa.UnreferencedFormula`) and so is :class:`szkarpawa.Deprecated`.
Inside an operation :func:`szkarpawa.capture_warnings` turns a captured warning of
either into a notice with its code, message and details; the registry
:data:`hydrolog.catalog.NOTICES` lists every code with its level, template and detail
keys.

The module is a leaf: the library imports it, and it imports nothing of Hydrolog.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Final

from szkarpawa import SzkarpawaWarning, render

__all__ = [
    "LIBRARY_WARNINGS",
    "DistributionLeftOut",
    "HydrologWarning",
    "IncompleteYears",
    "IntervalNotComputed",
    "IuhPeakUndefined",
    "KsTestApproximate",
    "NegativeQuantiles",
    "OutsideSupport",
    "PositionsIgnored",
    "ShortRecord",
    "SmallSample",
    "UhModelMismatch",
    "UhSubsteps",
    "UnknownHyetographType",
]


class HydrologWarning(SzkarpawaWarning):
    """A non-fatal observation of Hydrolog, with a stable code and its details.

    The base of one subclass per code of Hydrolog's own; a subclass sets the class
    attributes ``template`` and ``keys`` (and ``level`` when it is not ``"warning"``),
    as for every :class:`~szkarpawa.SzkarpawaWarning`: an instance is made from exactly
    the details named by ``keys``, as keyword arguments, or from its message alone (as
    ``warnings.warn(text, kind)`` makes it), and pickles and copies.

    Raises
    ------
    TypeError
        If the details are not exactly ``keys``, or the class is ``HydrologWarning``
        itself (it has no code).

    Examples
    --------
    >>> warning = SmallSample(years=6, minimum=10)
    >>> warning.code(), warning.details
    ('small_sample', {'years': 6, 'minimum': 10})
    >>> str(warning).split(":")[0]
    'Only 6 year(s) in the sample, fewer than 10'
    >>> again = SmallSample(str(warning))
    >>> str(again) == str(warning), again.details
    (True, {})
    """

    def __init__(self, *message: object, **details: Any) -> None:
        if type(self) is HydrologWarning:
            raise TypeError(
                "HydrologWarning has no code: warn with one of its subclasses"
            )
        super().__init__(*message, **details)


class SmallSample(HydrologWarning):
    """A frequency analysis sample has fewer years than its estimates need.

    Details: ``years`` in the sample and the ``minimum`` number of years.
    """

    template = (
        "Only {years} year(s) in the sample, fewer than {minimum}: the frequency "
        "estimates may be unreliable."
    )
    keys = ("years", "minimum")


class ShortRecord(HydrologWarning):
    """A flood frequency sample is shorter than KZGW (2017) requires.

    Details: ``years`` in the sample and the ``minimum`` number of years.
    """

    template = (
        "KZGW (2017) requires at least {minimum} years of data for flood frequency "
        "analysis; the sample has {years}."
    )
    keys = ("years", "minimum")


class KsTestApproximate(HydrologWarning):
    """The Kolmogorov-Smirnov test of a fitted distribution is approximate.

    The parameters are estimated from the same data, so the critical values do not
    apply. No details.
    """

    template = (
        "Kolmogorov-Smirnov test critical values are invalid when parameters are "
        "estimated from the same data. Use AIC, or A² against the critical values "
        "of its fit (L-moments fits only), for model selection."
    )
    keys = ()


class DistributionLeftOut(HydrologWarning):
    """A fit method gives no parameters of a distribution, which is left out.

    Details: the ``distribution``, the ``fit_method``, the ``reason`` (the
    ``details.reason`` of the fit's error) and the ``cause``, that error's message.
    """

    template = "{cause}; the distribution is left out."
    keys = ("distribution", "fit_method", "reason", "cause")


class OutsideSupport(HydrologWarning):
    """Annual maxima have no density under a fitted distribution.

    Details: the ``distribution``, the ``fit_method`` that fitted it and the annual
    maxima (``values``) outside its support; its log-likelihood is -inf, so its AIC is
    infinite (null in JSON).
    """

    template = (
        "The {distribution} distribution fitted by {fit_method} gives no density to "
        "the annual maxima {values}: its AIC is undefined (null) and it ranks last."
    )
    keys = ("distribution", "fit_method", "values")


class NegativeQuantiles(HydrologWarning):
    """Low-flow quantiles would be negative discharges and are left out (NaN).

    Details: the ``return_periods`` [years] of the quantiles left out and the
    ``zero_return_period`` [years] at which the fitted distribution of the annual
    minima reaches a discharge of 0 (one over its probability of 0 or less).
    """

    template = (
        "The fitted Fisher-Tippett distribution reaches a discharge of 0 once in "
        "{zero_return_period:.4g} years: the quantiles of the return periods "
        "{return_periods} would be negative and are left out (null)."
    )
    keys = ("return_periods", "zero_return_period")


class IntervalNotComputed(HydrologWarning):
    """An interval of an estimate, or one bound of it, is not computed (null).

    The entries of ``intervals`` (ECO-091) whose method, bounds and samples are null,
    or the bounds a discharge or a precipitation cannot take. Details: the ``reason``,
    the ``confidence_levels`` it concerns, the ``distribution`` and ``fit_method`` of
    the fit (``None`` for the median annual flow-duration curve), the
    ``return_periods`` [years] whose bound is null (``below_physical_range`` only, else
    ``None``), and for ``too_few_complete_years`` the ``complete_years`` of the series
    and the ``required_years`` of each level (else ``None``). The reasons:

    - ``fit_method``: the method of moments and least squares have no interval;
    - ``bootstrap_failures``: fewer bootstrap samples of an L-moments fit could be
      refitted than the spec ``quantile_interval_bootstrap`` needs;
    - ``nonregular_fit``: a maximum-likelihood GEV whose likelihood is not regular
      (spec ``quantile_interval_delta``);
    - ``too_few_complete_years``: the median annual flow-duration curve has fewer
      complete hydrological years than its order statistics need at the level;
    - ``below_physical_range``: a bound of a discharge or a precipitation below 0.
    """

    template = (
        "The interval at confidence level(s) {confidence_levels} is not computed "
        "(null): {reason}."
    )
    keys = (
        "reason",
        "confidence_levels",
        "distribution",
        "fit_method",
        "return_periods",
        "complete_years",
        "required_years",
    )
    _texts: ClassVar[Mapping[str, str]] = {
        "fit_method": (
            "The {distribution} distribution fitted by {fit_method} has no "
            "confidence interval (an L-moments fit has the parametric bootstrap, a "
            "maximum-likelihood fit the delta method): its intervals at confidence "
            "level(s) {confidence_levels} are null."
        ),
        "bootstrap_failures": (
            "Too few bootstrap samples of the {distribution} distribution fitted by "
            "{fit_method} could be refitted: its intervals at confidence level(s) "
            "{confidence_levels} are not computed (null)."
        ),
        "nonregular_fit": (
            "The likelihood of the {distribution} distribution fitted by {fit_method} "
            "is not regular at its estimate (a GEV shape xi of -0.5 or less, scipy's "
            "c of 0.5 or more, or an observed information that is not positive "
            "definite): its intervals at confidence level(s) {confidence_levels} are "
            "not computed (null)."
        ),
        "too_few_complete_years": (
            "The median annual flow-duration curve has {complete_years} complete "
            "hydrological year(s); its interval at confidence level(s) "
            "{confidence_levels} needs {required_years}: not computed (null)."
        ),
        "below_physical_range": (
            "Bounds of the {distribution} distribution fitted by {fit_method} at the "
            "return periods {return_periods} and confidence level(s) "
            "{confidence_levels} lie below 0, which a discharge or a precipitation "
            "never takes: they are left out (null)."
        ),
    }

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message worded for its ``reason``, else the template."""
        text = cls._texts.get(str(details["reason"]))
        return render(cls.template if text is None else text, details)


class IncompleteYears(HydrologWarning):
    """Hydrological years with a day without a value were skipped.

    Details: ``skipped`` and ``total`` years, the skipped ``years`` and, for each of
    them, ``days_with_data`` and ``days_in_year`` (lists in the order of ``years``).
    """

    template = (
        "Skipped {skipped} of {total} hydrological year(s) that are incomplete (a "
        "value is needed for every day of the year): {years}"
    )
    keys = ("skipped", "total", "years", "days_with_data", "days_in_year")


class UnknownHyetographType(HydrologWarning):
    """A report is configured with a hyetograph type that is not known.

    Details: ``hyetograph_type`` (the configured one) and the ``allowed`` types.
    """

    template = (
        "ReportConfig.hyetograph_type={hyetograph_type!r} is not one of {allowed}. "
        "Report may contain incorrect distribution labels."
    )
    keys = ("hyetograph_type", "allowed")


class UhModelMismatch(HydrologWarning):
    """A report is configured with another unit hydrograph model than the result's.

    Details: ``uh_model`` (the configured one) and ``result_uh_model`` (the model of
    the unit hydrograph of the result, which the report documents).
    """

    template = (
        "ReportConfig.uh_model={uh_model!r} is not the model of the unit hydrograph "
        "of the result ({result_uh_model!r}); the report documents "
        "{result_uh_model!r}."
    )
    keys = ("uh_model", "result_uh_model")


class UhSubsteps(HydrologWarning):
    """The SCS unit hydrograph of a long time step was computed on sub-steps.

    A step beyond its typical range (a share of the time to peak,
    ``hydrolog._ranges.TYPICAL_RANGES``) samples too few ordinates of the
    dimensionless unit hydrograph, which then loses volume (E5b-07). The step is
    divided into the fewest equal sub-steps inside the range, the rain of the step
    spread evenly over them, and the unit hydrograph is read at the step times.
    Details: ``timestep_min``, the longest step of the range ``maximum_min``, the
    number of ``substeps`` and their length ``substep_min``.
    """

    level = "info"
    template = (
        "The time step of {timestep_min:g} min is longer than {maximum_min:.4g} min, "
        "the typical range of the SCS unit hydrograph: it was computed on {substeps} "
        "sub-steps of {substep_min:.4g} min, the rain of each step spread evenly over "
        "them, and read at the step times, so it keeps its volume of 1 mm."
    )
    keys = ("timestep_min", "maximum_min", "substeps", "substep_min")


class IuhPeakUndefined(HydrologWarning):
    """Nash's IUH of n <= 1 reservoirs has no peak after the rainfall.

    Its density decreases from t = 0, where it is 1 / K for n = 1 and unbounded for
    n < 1: the time to peak and the peak ordinate of the spec ``nash_iuh_peak`` are
    undefined, and ``NashIUH`` gives them as None (null). Details: ``n`` and
    ``k_min``.
    """

    template = (
        "Nash's IUH of n = {n:g} reservoirs (K = {k_min:g} min) decreases from the "
        "instant of the rainfall: for n <= 1 it has no peak after it, so its time to "
        "peak and peak ordinate are undefined (null)."
    )
    keys = ("n", "k_min")


class PositionsIgnored(HydrologWarning):
    """The positions of a network's nodes cannot be drawn: its layout is computed.

    The schematic of a network is drawn at the positions of its nodes when every node
    has one and no two share a cell (ADR-0023); otherwise it is laid out as if none had
    one (ADR-0013). Details: the ``reason``, ``partial`` (``node_id`` has no position,
    while another node has one) or ``shared_cell`` (``node_id`` is on the cell of a
    node before it in the order of evaluation), and the ``node_id`` of the first node
    at fault.
    """

    template = (
        "Positions ignored at node {node_id!r} ({reason}): the layout is computed"
    )
    keys = ("reason", "node_id")


LIBRARY_WARNINGS: Final[tuple[type[HydrologWarning], ...]] = (
    SmallSample,
    ShortRecord,
    KsTestApproximate,
    DistributionLeftOut,
    OutsideSupport,
    NegativeQuantiles,
    IntervalNotComputed,
    IncompleteYears,
    UnknownHyetographType,
    UhModelMismatch,
    UhSubsteps,
    IuhPeakUndefined,
    PositionsIgnored,
)
"""Every warning class of Hydrolog's own, one per code (the framework's are
:data:`szkarpawa._warnings.FRAMEWORK_WARNINGS`)."""
