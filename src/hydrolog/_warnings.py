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

The routing models put their observations into the result instead of warning: a
:class:`~hydrolog.routing.RoutingNotice` is made from an instance of its class here
(``RoutingNotice.of``), so their codes are worded in the same place.

The module is a leaf: the library imports it, and it imports nothing of Hydrolog.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Final

from szkarpawa import SzkarpawaWarning, render

__all__ = [
    "LIBRARY_WARNINGS",
    "AccuracyLimit",
    "DiffusionDominated",
    "HydrologWarning",
    "IncompleteYears",
    "IntervalNotComputed",
    "IuhPeakUndefined",
    "JunctionTailHeld",
    "LagInterpolated",
    "NegativeQuantiles",
    "PositionsIgnored",
    "SmallSample",
    "SubreachesAdjusted",
    "SubstepsAdded",
    "TailExtended",
    "TailTruncated",
    "TimestepRefined",
    "UhDurationRaised",
    "UhModelMismatch",
    "UhSubsteps",
    "UhVolumeIncomplete",
    "UnitNotRead",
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

    @classmethod
    def message_pl_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message in Polish.

        A notice of a node of a network has the ``node_id`` beside the details of the
        class; its message starts with it, as the English one does.
        """
        wording = cls._wording_pl(details)
        if "node_id" in details and "node_id" not in cls.keys:
            return f"{details['node_id']}: {wording}"
        return wording

    @classmethod
    def _wording_pl(cls, details: Mapping[str, Any]) -> str:
        """Return the Polish template filled with the details."""
        return render(cls.template_pl, details)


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
    def _wording_pl(cls, details: Mapping[str, Any]) -> str:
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


class UnitNotRead(HydrologWarning):
    """A column says in square brackets what no unit of Nogat's table is.

    ``stage_m [m a.s.l.]`` may be metres of a system of heights, so the values are read
    as they are; the notice shows a unit that was not converted. Details: the ``path``
    of the file, the ``column``, the ``declared`` text and the ``unit`` the values were
    taken in.
    """

    template = (
        "{path}: the column {column!r} declares {declared!r}, which is no known unit: "
        "its values were taken in {unit}."
    )
    template_pl = (
        "{path}: kolumna {column!r} podaje {declared!r}, a to nie jest znana "
        "jednostka: jej wartości przyjęto w {unit}."
    )
    keys = ("path", "column", "declared", "unit")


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


class JunctionTailHeld(HydrologWarning):
    """A junction holds hydrographs that end above zero before its longest inflow.

    Details: the ids of the held ``inflows``, the ``added_volume_m3`` and its share
    ``added_percent`` [%] of the volume of the inflows.
    """

    template = (
        "The hydrographs of {inflows} end above zero before the longest inflow of the "
        "junction and are held at their last ordinates: {added_volume_m3:.4g} m³ added "
        "({added_percent:.2g} % of the volume of the inflows)"
    )
    template_pl = (
        "Hydrogramy {inflows} kończą się powyżej zera przed najdłuższym dopływem "
        "złącza i utrzymano ich ostatnie rzędne: dodało to {added_volume_m3:.4g} "
        "m³ ({added_percent:.2g} % objętości dopływów)"
    )
    keys = ("inflows", "added_volume_m3", "added_percent")


class TailExtended(HydrologWarning):
    """The time axis was extended for the outflow to settle.

    Details: ``extension_min``, the time added after the last inflow ordinate [min].
    """

    level = "info"
    template = (
        "The time axis was extended by {extension_min:g} min after the last inflow "
        "ordinate, which is held, for the outflow to settle."
    )
    template_pl = (
        "Oś czasu wydłużono o {extension_min:g} min po ostatniej rzędnej dopływu, "
        "którą utrzymano, aby odpływ się ustalił."
    )
    keys = ("extension_min",)


class TailTruncated(HydrologWarning):
    """The outflow had not settled when the series ended.

    Details: ``duration_min``, the length of the series [min].
    """

    template = (
        "The outflow had not settled to within 0.1 % of the inflow peak at the end of "
        "the series ({duration_min:g} min)."
    )
    template_pl = (
        "Na końcu szeregu ({duration_min:g} min) odpływ nie ustalił się jeszcze z "
        "dokładnością do 0,1 % szczytu dopływu."
    )
    keys = ("duration_min",)


class LagInterpolated(HydrologWarning):
    """The lag is not a whole number of time steps.

    Details: ``lag_min`` [min], ``lag_steps`` (the lag in time steps) and
    ``timestep_min`` [min].
    """

    level = "info"
    template = (
        "The lag of {lag_min:g} min is {lag_steps:g} time steps of {timestep_min:g} "
        "min, not a whole number: the shifted ordinates are interpolated linearly, "
        "which flattens sharp peaks."
    )
    template_pl = (
        "Opóźnienie {lag_min:g} min to {lag_steps:g} kroków czasowych po "
        "{timestep_min:g} min, a nie liczba całkowita: przesunięte rzędne "
        "interpolowano liniowo, co spłaszcza ostre szczyty."
    )
    keys = ("lag_min", "lag_steps", "timestep_min")


_SAMPLED: Final = (
    "(the inflow is interpolated linearly, the outflow is read at the original "
    "ordinates, so the volume balance has a sampling error)."
)
_SAMPLED_PL: Final = (
    "(dopływ interpolowano liniowo, a odpływ odczytano w pierwotnych rzędnych, więc "
    "bilans objętości ma błąd próbkowania)."
)


class TimestepRefined(HydrologWarning):
    """Each time step was divided into the sub-steps the method needs.

    Details: ``timestep_min`` [min], the number of ``substeps`` and ``substep_min``
    [min], with the cause: a steep inflow in ``route muskingum-cunge`` (``rise_steps``,
    its time steps from 5 % of the peak to the peak, and the
    ``minimum_rise_steps`` NRCS asks for) or a short storage constant in ``route
    level-pool`` (``storage_constant_min`` [min] of each of ``subreaches``, the
    ``maximum_timestep_min`` it allows [min] and the flows ``minimum_flow_m3_per_s``
    and ``maximum_flow_m3_per_s`` of the run). The details of the other cause are
    ``None``.
    """

    level = "info"
    template = (
        "The storage constant dS/dO of each of {subreaches} sub-reach(es) is as short "
        "as {storage_constant_min:g} min for flows from {minimum_flow_m3_per_s:g} to "
        "{maximum_flow_m3_per_s:g} m3/s, so a time step above "
        "{maximum_timestep_min:g} min makes the working curve S/dt + O/2 lie left of "
        "the line of equal values (NEH-630 chapter 17: negative or overshooting "
        "outflows). Each {timestep_min:g} min step was divided into {substeps} "
        "sub-steps of {substep_min:g} min " + _SAMPLED
    )
    template_pl = (
        "Stała retencji dS/dO każdego z odcinków obliczeniowych ({subreaches}) spada "
        "do {storage_constant_min:g} min przy przepływach od "
        "{minimum_flow_m3_per_s:g} do {maximum_flow_m3_per_s:g} m3/s, więc krok "
        "czasowy powyżej {maximum_timestep_min:g} min przesuwa krzywą roboczą "
        "S/dt + O/2 na lewo od prostej równych wartości (NEH-630, rozdział 17: "
        "odpływy ujemne albo przestrzelone). Każdy krok {timestep_min:g} min "
        "podzielono na podkroki ({substeps}) po {substep_min:g} min " + _SAMPLED_PL
    )
    _steep = (
        "The inflow rises from 5 % of its peak to the peak in {rise_steps} time "
        "step(s), NRCS asks for at least {minimum_rise_steps}: each {timestep_min:g} "
        "min step was divided into {substeps} sub-steps of {substep_min:g} min "
        + _SAMPLED
    )
    _steep_pl = (
        "Dopływ rośnie od 5 % szczytu do szczytu w {rise_steps} krokach czasowych, a "
        "NRCS wymaga co najmniej {minimum_rise_steps}: każdy krok {timestep_min:g} "
        "min podzielono na podkroki ({substeps}) po {substep_min:g} min " + _SAMPLED_PL
    )
    keys = (
        "timestep_min",
        "substeps",
        "substep_min",
        "rise_steps",
        "minimum_rise_steps",
        "subreaches",
        "storage_constant_min",
        "maximum_timestep_min",
        "minimum_flow_m3_per_s",
        "maximum_flow_m3_per_s",
    )

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message worded for its cause."""
        steep = details["rise_steps"] is not None
        return render(cls._steep if steep else cls.template, details)

    @classmethod
    def _wording_pl(cls, details: Mapping[str, Any]) -> str:
        steep = details["rise_steps"] is not None
        return render(cls._steep_pl if steep else cls.template_pl, details)


class SubstepsAdded(HydrologWarning):
    """No division of the reach alone keeps the weights non-negative.

    Details: ``timestep_min`` [min], the number of ``substeps`` and ``substep_min``
    [min]; for ``route muskingum`` also ``k_min`` [min], ``muskingum_x`` and the
    ``subreaches`` used, ``None`` for ``route muskingum-cunge``.
    """

    level = "info"
    template = (
        "No whole number of sub-reaches keeps the weights of K = {k_min:g} min and "
        "X = {muskingum_x:g} non-negative on a {timestep_min:g} min step. Each step "
        "was divided into {substeps} sub-steps of {substep_min:g} min, with "
        "{subreaches} sub-reach(es) of K / N " + _SAMPLED
    )
    template_pl = (
        "Żadna całkowita liczba odcinków obliczeniowych nie utrzymuje nieujemnych wag "
        "dla K = {k_min:g} min i X = {muskingum_x:g} przy kroku {timestep_min:g} min. "
        "Każdy krok podzielono na podkroki ({substeps}) po {substep_min:g} min, z "
        "odcinkami ({subreaches}) o K / N " + _SAMPLED_PL
    )
    _grid = (
        "No number of distance steps keeps the weights non-negative on a "
        "{timestep_min:g} min step for this reach: each step was divided into "
        "{substeps} sub-steps of {substep_min:g} min " + _SAMPLED
    )
    _grid_pl = (
        "Żadna liczba kroków odległości nie utrzymuje w tym odcinku nieujemnych wag "
        "przy kroku {timestep_min:g} min: każdy krok podzielono na podkroki "
        "({substeps}) po {substep_min:g} min " + _SAMPLED_PL
    )
    keys = (
        "timestep_min",
        "substeps",
        "substep_min",
        "k_min",
        "muskingum_x",
        "subreaches",
    )

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message worded for the method."""
        return render(cls._grid if details["k_min"] is None else cls.template, details)

    @classmethod
    def _wording_pl(cls, details: Mapping[str, Any]) -> str:
        grid = details["k_min"] is None
        return render(cls._grid_pl if grid else cls.template_pl, details)


class SubreachesAdjusted(HydrologWarning):
    """The number of distance steps of the NRCS rule was changed.

    Details: ``length_m`` of the reach, the ``preferred_step_m`` of the rule and its
    ``preferred_subreaches``, and the ``subreaches`` used with their ``step_m``.
    """

    level = "info"
    template = (
        "The NRCS distance step of {preferred_step_m:g} m gives "
        "{preferred_subreaches} step(s) for the {length_m:g} m reach; {subreaches} "
        "(of {step_m:g} m) keep the weights non-negative."
    )
    template_pl = (
        "Krok odległości NRCS {preferred_step_m:g} m daje dla odcinka {length_m:g} m "
        "liczbę kroków {preferred_subreaches}; nieujemne wagi utrzymuje "
        "{subreaches} (po {step_m:g} m)."
    )
    keys = (
        "length_m",
        "preferred_step_m",
        "preferred_subreaches",
        "subreaches",
        "step_m",
    )


class AccuracyLimit(HydrologWarning):
    """The grid of the NRCS rule is beyond the accuracy limit of NEH-630.

    Details: ``step_m`` of that grid, its ``grid_reynolds_number``, the ``limit`` of it
    and the ``courant_number``.
    """

    level = "info"
    template = (
        "On the NRCS grid ({step_m:g} m steps) the grid Reynolds number "
        "{grid_reynolds_number:g} is above exp(2.3 Cg) = {limit:g} for the Courant "
        "number Cg = {courant_number:g}: NEH-630 warns that such a routing may be "
        "inaccurate (a long, flat reach). The reach was routed on a grid inside the "
        "limit."
    )
    template_pl = (
        "Na siatce NRCS (kroki {step_m:g} m) siatkowa liczba Reynoldsa "
        "{grid_reynolds_number:g} przekracza exp(2,3 Cg) = {limit:g} dla liczby "
        "Couranta Cg = {courant_number:g}: NEH-630 ostrzega, że taka transformacja "
        "może być niedokładna (długi, płaski odcinek). Odcinek policzono na siatce w "
        "granicach tego warunku."
    )
    keys = ("step_m", "grid_reynolds_number", "limit", "courant_number")


class DiffusionDominated(HydrologWarning):
    """No Muskingum-Cunge grid fits: the reach was routed as linear reservoirs.

    Details: ``length_m`` of the reach, ``timestep_min`` [min], the
    ``maximum_substeps``, ``celerity_m_per_s``, ``diffusion_length_m``, the weight
    ``muskingum_x`` of the undivided reach (``None`` unless it would be negative) and
    the ``reservoirs`` used with their ``k_min`` [min].
    """

    template = (
        "No division of the {length_m:g} m reach or of the {timestep_min:g} min step "
        "(into at most {maximum_substeps} parts) keeps the Muskingum-Cunge weights "
        "non-negative (celerity {celerity_m_per_s:.3g} m/s, diffusion length D = "
        "{diffusion_length_m:.4g} m). The reach was routed as {reservoirs} "
        "linear reservoir(s) of K = L / (n c) = {k_min:.4g} min (Muskingum with X = 0, "
        "n = L / D rounded), which keep the travel time of the diffusion wave and, as "
        "nearly as a whole n can, its spread: the attenuation is approximate."
    )
    template_pl = (
        "Żaden podział odcinka {length_m:g} m ani kroku {timestep_min:g} min (na "
        "najwyżej {maximum_substeps} części) nie utrzymuje nieujemnych wag "
        "Muskingum-Cunge (prędkość fali {celerity_m_per_s:.3g} m/s, długość dyfuzji "
        "D = {diffusion_length_m:.4g} m). Odcinek policzono jako zbiorniki "
        "liniowe ({reservoirs}) o K = L / (n c) = {k_min:.4g} min (Muskingum z X = 0, "
        "n = L / D zaokrąglone), które zachowują czas przejścia fali dyfuzyjnej i, na "
        "ile pozwala całkowite n, jej rozpłaszczenie: tłumienie jest przybliżone."
    )
    # Said after the diffusion length where it is longer than the reach.
    _longer = (
        ", longer than the reach: X = (1 - D / L) / 2 = {muskingum_x:.3g} would be "
        "negative"
    )
    _longer_pl = (
        ", większa niż odcinek: X = (1 - D / L) / 2 = {muskingum_x:.3g} byłoby ujemne"
    )
    keys = (
        "length_m",
        "timestep_min",
        "maximum_substeps",
        "celerity_m_per_s",
        "diffusion_length_m",
        "muskingum_x",
        "reservoirs",
        "k_min",
    )

    @classmethod
    def _worded(cls, text: str, longer: str, details: Mapping[str, Any]) -> str:
        if details["muskingum_x"] is not None:
            length = "{diffusion_length_m:.4g} m"
            text = text.replace(length, length + longer)
        return render(text, details)

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message, with the weight of the reach when it is negative."""
        return cls._worded(cls.template, cls._longer, details)

    @classmethod
    def _wording_pl(cls, details: Mapping[str, Any]) -> str:
        return cls._worded(cls.template_pl, cls._longer_pl, details)


LIBRARY_WARNINGS: Final[tuple[type[HydrologWarning], ...]] = (
    SmallSample,
    NegativeQuantiles,
    IntervalNotComputed,
    IncompleteYears,
    UnitNotRead,
    UnknownHyetographType,
    UhModelMismatch,
    UhSubsteps,
    UhDurationRaised,
    UhVolumeIncomplete,
    IuhPeakUndefined,
    PositionsIgnored,
    JunctionTailHeld,
    TailExtended,
    TailTruncated,
    LagInterpolated,
    TimestepRefined,
    SubstepsAdded,
    SubreachesAdjusted,
    AccuracyLimit,
    DiffusionDominated,
)
"""Every warning class of Hydrolog's own, one per code (the framework has its own)."""
