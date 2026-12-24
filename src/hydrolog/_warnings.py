"""Hydrolog's own warnings, with a stable code and structured details.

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
    "HydrologWarning",
    "IncompleteYears",
    "IntervalNotComputed",
    "IuhPeakUndefined",
    "NegativeQuantiles",
    "PositionsIgnored",
    "SmallSample",
    "UhDurationRaised",
    "UhModelMismatch",
    "UhSubsteps",
    "UhVolumeIncomplete",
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
    template_pl = (
        "Próba ma tylko {years} lat, mniej niż {minimum}: oszacowania częstości mogą "
        "być niewiarygodne."
    )
    keys = ("years", "minimum")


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
    template_pl = (
        "Dopasowany rozkład Fishera-Tippetta osiąga przepływ 0 raz na "
        "{zero_return_period:.4g} lat: kwantyle okresów powtarzalności "
        "{return_periods} byłyby ujemne i są puste (null)."
    )
    keys = ("return_periods", "zero_return_period")


class IntervalNotComputed(HydrologWarning):
    """An interval of an estimate, or one bound of it, is not computed (null).

    The entries of ``intervals`` (ECO-091) whose method, bounds and samples are null,
    or the bounds a discharge or a precipitation cannot take. Hydrolog's low-flow
    frequency analysis issues it for a fit whose likelihood is not regular; Statystyk
    issues the same code with the same wording for the other reasons (a bound of the
    low flows below 0 included). Details: the ``reason``, the ``confidence_levels`` it
    concerns, the ``distribution`` and ``fit_method`` of the fit (``None`` for the
    median annual flow-duration curve), the ``return_periods`` [years] whose bound is
    null (``below_physical_range`` only, else ``None``), and for
    ``too_few_complete_years`` the ``complete_years`` of the series and the
    ``required_years`` of each level (else ``None``). The reasons:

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
    template_pl = (
        "Przedziału na poziomach ufności {confidence_levels} nie obliczono (null): "
        "{reason}."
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

    _texts_pl: ClassVar[Mapping[str, str]] = {
        "fit_method": (
            "Rozkład {distribution} dopasowany metodą {fit_method} nie ma przedziału "
            "ufności (dopasowanie L-momentów ma bootstrap parametryczny, a największej "
            "wiarygodności metodę delta): jego przedziały na poziomach "
            "{confidence_levels} są puste (null)."
        ),
        "bootstrap_failures": (
            "Zbyt mało prób bootstrapowych rozkładu {distribution} dopasowanego metodą "
            "{fit_method} dało się dopasować ponownie: jego przedziałów na poziomach "
            "{confidence_levels} nie obliczono (null)."
        ),
        "nonregular_fit": (
            "Wiarygodność rozkładu {distribution} dopasowanego metodą {fit_method} nie "
            "jest regularna w punkcie oszacowania (kształt GEV xi najwyżej -0,5 albo "
            "informacja obserwowana nie jest dodatnio określona): jego przedziałów na "
            "poziomach {confidence_levels} nie obliczono (null)."
        ),
        "too_few_complete_years": (
            "Medianowa roczna krzywa czasu trwania ma {complete_years} pełnych lat "
            "hydrologicznych; jej przedział na poziomach {confidence_levels} wymaga "
            "{required_years}: nie obliczono go (null)."
        ),
        "below_physical_range": (
            "Granice rozkładu {distribution} dopasowanego metodą {fit_method} przy "
            "okresach powtarzalności {return_periods} i poziomach ufności "
            "{confidence_levels} leżą poniżej 0, czego przepływ ani opad nie osiąga: "
            "pominięto je (null)."
        ),
    }

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message worded for its ``reason``, else the template."""
        text = cls._texts.get(str(details["reason"]))
        return render(cls.template if text is None else text, details)

    @classmethod
    def message_pl_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message in Polish, worded for its ``reason``."""
        text = cls._texts_pl.get(str(details["reason"]))
        return render(cls.template_pl if text is None else text, details)


class IncompleteYears(HydrologWarning):
    """Hydrological years without annual values were left out.

    Details: ``skipped`` and ``total`` years, the ``years`` left out and, for each of
    them, ``days_with_data`` and ``days_in_year`` (lists in the order of ``years``).
    """

    template = (
        "Left out {skipped} of {total} hydrological year(s), which have too few days "
        "with a value or are cut by the ends of the record: {years}"
    )
    template_pl = (
        "Pominięto {skipped} z {total} lat hydrologicznych, które mają za mało dni z "
        "wartością albo są ucięte na końcach zapisu: {years}"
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
    template_pl = (
        "ReportConfig.hyetograph_type={hyetograph_type!r} nie jest jednym z {allowed}. "
        "Raport może mieć błędne nazwy rozkładu."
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
    template_pl = (
        "ReportConfig.uh_model={uh_model!r} to nie model hydrogramu jednostkowego "
        "wyniku ({result_uh_model!r}); raport opisuje {result_uh_model!r}."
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
    template_pl = (
        "Krok {timestep_min:g} min jest dłuższy niż {maximum_min:.4g} min, typowy "
        "zakres hydrogramu jednostkowego SCS: policzono go na {substeps} krokach "
        "pośrednich po {substep_min:.4g} min, z opadem każdego kroku rozłożonym równo, "
        "i odczytano w chwilach kroków, więc zachowuje objętość 1 mm."
    )
    keys = ("timestep_min", "maximum_min", "substeps", "substep_min")


class UhDurationRaised(HydrologWarning):
    """Clark's unit hydrograph of a rainfall shorter than the step is that of the step.

    The S-curve of the spec ``clark`` is resolved to one time step, so a unit rainfall
    of a shorter duration gives the ordinates of the duration of one step, and the
    result says that duration. Details: ``duration_min``, the one asked for, and
    ``timestep_min``, the one computed.
    """

    template = (
        "The unit rainfall of {duration_min:g} min is shorter than the time step: the "
        "unit hydrograph is that of a rainfall of {timestep_min:g} min, one step. Use "
        "a time step of at most {duration_min:g} min to resolve it."
    )
    template_pl = (
        "Opad jednostkowy {duration_min:g} min jest krótszy od kroku czasowego: "
        "hydrogram jednostkowy dotyczy opadu trwającego {timestep_min:g} min, jeden "
        "krok. Użyj kroku najwyżej {duration_min:g} min, by go odwzorować."
    )
    keys = ("duration_min", "timestep_min")


class UhVolumeIncomplete(HydrologWarning):
    """The ordinates of a unit hydrograph do not hold the whole 1 mm.

    Nash's unit hydrograph ends at a given time while its recession goes on: the
    volume after the last ordinate is lost, the more the fewer the reservoirs. A
    rainfall duration that is not a whole number of time steps is only sampled, which
    may lose or add volume too. Details: ``volume_mm`` of the ordinates,
    ``lost_volume_mm``, 1 mm less it (negative when they hold more), and ``end_min``,
    the time of the last ordinate.
    """

    level = "info"
    template = (
        "The ordinates, to {end_min:g} min, hold {volume_mm:.5g} mm of the 1 mm of the "
        "unit rainfall (lost: {lost_volume_mm:.2g} mm): the runoff after the last "
        "ordinate is not in them, and a rainfall duration that is not a whole number "
        "of time steps is only sampled. A longer total duration keeps more."
    )
    template_pl = (
        "Rzędne do {end_min:g} min zawierają {volume_mm:.5g} mm z 1 mm opadu "
        "jednostkowego (utracono {lost_volume_mm:.2g} mm): brakuje odpływu po "
        "ostatniej rzędnej, a czas trwania opadu, który nie jest wielokrotnością "
        "kroku, jest tylko próbkowany. Dłuższy hydrogram zawiera więcej."
    )
    keys = ("volume_mm", "lost_volume_mm", "end_min")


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
    template_pl = (
        "Chwilowy hydrogram jednostkowy Nasha dla n = {n:g} zbiorników (K = {k_min:g} "
        "min) maleje od chwili opadu: dla n <= 1 nie ma szczytu, więc jego czas i "
        "rzędna są nieokreślone (null)."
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
    template_pl = (
        "Pominięto położenia węzłów z powodu węzła {node_id!r} ({reason}): układ "
        "policzono"
    )
    keys = ("reason", "node_id")


LIBRARY_WARNINGS: Final[tuple[type[HydrologWarning], ...]] = (
    SmallSample,
    NegativeQuantiles,
    IntervalNotComputed,
    IncompleteYears,
    UnknownHyetographType,
    UhModelMismatch,
    UhSubsteps,
    UhDurationRaised,
    UhVolumeIncomplete,
    IuhPeakUndefined,
    PositionsIgnored,
)
"""Every warning class of Hydrolog's own, one per code (the framework has its own)."""
