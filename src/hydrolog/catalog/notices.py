"""The registry of Hydrolog's notice codes, :data:`NOTICES`.

Every notice that Hydrolog puts in a ``hydrolog-result/1`` envelope has a code listed
here with its level, its English template and the keys of its ``details``, so that a
client can word each notice by its code (the GUI in Polish) and fall back to the
English ``message``, which is :meth:`~szkarpawa.NoticeSpec.message` of the details.
:data:`NOTICES` is the framework's registry (:data:`szkarpawa.FRAMEWORK_NOTICES`: the
warnings of Nogat's computation standard, ``deprecated``, the notices of the REST
server and the warnings of other libraries) extended with Hydrolog's own codes, and it
is the ``notices`` of Hydrolog's :class:`~szkarpawa.Tool`:

* an operation builds its notices with :func:`notice`: the message is the template
  filled with the details (:func:`szkarpawa.render`), and the details are next to it
  in the envelope;
* a warning of the library (a :class:`hydrolog._warnings.HydrologWarning`, class
  ``SmallSample`` for ``small_sample``) caught by :func:`szkarpawa.capture_warnings`
  becomes a notice with the code, message and details of its class; the specs of
  those codes are made from the classes and word the details as the class does;
* an ``own_text`` code carries the English text of its emitter and no details: the
  notices of the routing models (``tail_extended``...; the routing code is not
  changed). Their template only says what such a notice means.

``route network`` starts the message of a node's notice with ``"<node id>: "`` and
gives it ``details.node_id``. A routing model or a library warning has no other
details there; ``junction_tail_held`` has its values too.
"""

from __future__ import annotations

from typing import Any, Final

from statystyk import NOTICES as STATYSTYK_NOTICES
from szkarpawa import (
    FRAMEWORK_NOTICES,
    Notice,
    NoticeRegistry,
    NoticeSpec,
    own_text_spec,
    warning_spec,
)

from hydrolog._warnings import (
    IncompleteYears,
    IntervalNotComputed,
    IuhPeakUndefined,
    NegativeQuantiles,
    PositionsIgnored,
    SmallSample,
    UhDurationRaised,
    UhModelMismatch,
    UhSubsteps,
    UhVolumeIncomplete,
    UnknownHyetographType,
)

__all__ = ["NOTICES", "notice"]

_SPECS: Final[tuple[NoticeSpec, ...]] = (
    NoticeSpec(
        "missing_values_removed",
        "warning",
        "{missing} of {total} values are missing (NaN) and were removed before the "
        "analysis",
        ("missing", "total", "first_date"),
        template_pl=(
            "Brakuje {missing} z {total} wartości (NaN); usunięto je przed analizą"
        ),
    ),
    NoticeSpec(
        "missing_pairs_removed",
        "warning",
        "{missing} of {total} measurement pairs have a missing value (NaN) and were "
        "removed before the fit",
        ("missing", "total"),
        template_pl=(
            "W {missing} z {total} par stan–przepływ brakuje wartości (NaN); usunięto "
            "je przed dopasowaniem"
        ),
    ),
    NoticeSpec(
        "unit_assumed",
        "warning",
        "The series declares no unit: its values were taken as {unit}, the unit of "
        "the command",
        ("unit", "column"),
        template_pl=(
            "Szereg nie podaje jednostki: jego wartości przyjęto w {unit}, jednostce "
            "komendy"
        ),
    ),
    NoticeSpec(
        "reference_level_not_computed",
        "warning",
        "The curve of period(s) {periods} gives no finite water level at the reference "
        "discharge of {reference_discharge_m3s:g} m³/s: their "
        "level_at_reference_discharge is null",
        ("periods", "reference_discharge_m3s"),
        template_pl=(
            "Krzywa okresów {periods} nie daje skończonego stanu wody przy przepływie "
            "odniesienia {reference_discharge_m3s:g} m³/s: ich "
            "level_at_reference_discharge jest puste (null)"
        ),
    ),
    NoticeSpec(
        "implausible_rating_curve",
        "warning",
        "Implausible rating curve(s), b outside 1 to 4 or H₀ below the lowest stage "
        "by more than the range of the stages: {curves} (b = {b}; H₀ = {h0}); the "
        "pairs may mix two stage–discharge relations",
        ("curves", "b", "h0"),
        template_pl=(
            "Mało wiarygodne krzywe przepływu, z b spoza przedziału od 1 do 4 albo z "
            "H₀ niżej od najniższego stanu o więcej niż rozstęp stanów: {curves} (b = "
            "{b}; H₀ = {h0}); pary łączą zapewne dwie zależności stan–przepływ"
        ),
    ),
    NoticeSpec(
        "condition_defaulted",
        "info",
        "No hydrologic condition given for {land_cover!r}: 'fair' was used.",
        ("land_cover",),
        template_pl=(
            "Nie podano stanu hydrologicznego dla {land_cover!r}: przyjęto 'fair'."
        ),
    ),
    NoticeSpec(
        "condition_ignored",
        "info",
        "{land_cover!r} has a single CN: condition {condition!r} was ignored.",
        ("land_cover", "condition"),
        template_pl="{land_cover!r} ma jedną wartość CN: pominięto stan {condition!r}.",
    ),
    NoticeSpec(
        "tc_not_used",
        "info",
        "tc = {tc_min:g} min is not used by the {uh_model} model.",
        ("tc_min", "uh_model"),
        template_pl=(
            "Model {uh_model} nie używa czasu koncentracji: tc = {tc_min:g} min "
            "pominięto."
        ),
    ),
    NoticeSpec(
        "slopes_from_relief",
        "info",
        "{option} = {given_m_per_m:g} m/m is not used here: the slope is computed "
        "from the relief, {computed_m_per_m:.4g} m/m. Of the given slopes, the time "
        "of concentration takes only the mean slope (NRCS).",
        ("option", "given_m_per_m", "computed_m_per_m"),
        template_pl=(
            "Pominięto {option} = {given_m_per_m:g} m/m: spadek policzono z rzeźby "
            "terenu, {computed_m_per_m:.4g} m/m. Z podanych spadków czas koncentracji "
            "bierze tylko spadek średni (NRCS)."
        ),
    ),
    NoticeSpec(
        "mean_elevation_approximated",
        "info",
        "elevation_mean_m is not given: the mean elevation is approximated by "
        "(elevation_min_m + elevation_max_m) / 2",
        template_pl=(
            "Nie podano elevation_mean_m: średnią wysokość przybliżono przez "
            "(elevation_min_m + elevation_max_m) / 2"
        ),
    ),
    NoticeSpec(
        "channel_length_defaulted",
        "info",
        "channel_length_km is not given: the channel slope is computed with the "
        "watershed length",
        template_pl=(
            "Nie podano channel_length_km: spadek koryta policzono z długości zlewni"
        ),
    ),
    NoticeSpec(
        "stations_without_polygon",
        "warning",
        "Gauges without a polygon area were not used: {stations}.",
        ("stations",),
        template_pl="Pominięto posterunki bez powierzchni wieloboku: {stations}.",
    ),
    NoticeSpec(
        "ia_coefficient_nonstandard",
        "info",
        "ia_coefficient = {ia_coefficient:g}: the standard CN tables (TR-55) are "
        "calibrated for 0.2; other ratios need recalibrated CN values.",
        ("ia_coefficient",),
        template_pl=(
            "ia_coefficient = {ia_coefficient:g}: tablice CN (TR-55) skalibrowano dla "
            "0,2; inne wartości wymagają przeliczonego CN."
        ),
    ),
    NoticeSpec(
        "empty_area",
        "warning",
        "bbox does not overlap the raster: all counts and areas are zero",
        template_pl=(
            "Prostokąt bbox nie zachodzi na raster: wszystkie liczby i powierzchnie są "
            "zerowe"
        ),
    ),
    NoticeSpec(
        "crs_assumed",
        "warning",
        "bbox came without crs and was read in the CRS of the raster; version "
        "{removed_in} needs crs with it",
        ("removed_in",),
        template_pl=(
            "Prostokąt bbox podano bez crs, więc odczytano go w układzie rastra; "
            "wersja {removed_in} będzie wymagać crs"
        ),
    ),
    warning_spec(IncompleteYears),
    NoticeSpec(
        "short_reference_period",
        "info",
        "The reference period {first_year}-{last_year} has {years} year(s) with "
        "values; at least {minimum} years are recommended",
        ("years", "first_year", "last_year", "minimum"),
        template_pl=(
            "Okres {first_year}–{last_year} ma wartości w tylu latach: {years}; zaleca "
            "się co najmniej {minimum}"
        ),
    ),
    NoticeSpec(
        "zero_flow_threshold",
        "warning",
        "The threshold from the series ({threshold_method}) is a discharge of 0: no "
        "day is below it, so no low-flow sequence is found; the river runs dry",
        ("threshold_method",),
        template_pl=(
            "Próg z szeregu ({threshold_method}) to przepływ 0: żaden dzień nie ma "
            "mniejszego, więc nie ma niżówek; rzeka wysycha"
        ),
    ),
    # Statystyk's rule of the years has Statystyk's words, one text in every tool.
    *(
        STATYSTYK_NOTICES[code]
        for code in (
            "record_cuts_years",
            "short_years_left_out",
            "years_with_one_half_left_out",
            "years_with_missing_days",
            "extreme_left_out",
        )
    ),
    NoticeSpec(
        "extremes_of_partial_years",
        "info",
        "{extremes} of the period lie in the hydrological year(s) {years}, of which "
        "the input has only a part: they are measured values and stay, but the means, "
        "medians and fits over the years do not include them",
        ("extremes", "years"),
        template_pl=(
            "{extremes} okresu przypada w latach hydrologicznych {years}, z których "
            "dane obejmują tylko część: to wartości zmierzone, więc zostają, ale "
            "średnie, mediany i dopasowania po latach ich nie obejmują"
        ),
    ),
    NoticeSpec(
        "large_result",
        "warning",
        "the result is {size_chars:,} characters, over the {page_chars:,} of a page "
        "that a client reads whole: give `nodes` to return fewer hydrographs, or "
        "`output_dir` to write one table per node",
        ("size_chars", "page_chars"),
        template_pl=(
            "Wynik ma {size_chars} znaków, więcej niż {page_chars} strony, którą "
            "klient czyta w całości: podaj `nodes`, by zwrócić mniej hydrogramów, albo "
            "`output_dir`, by zapisać tabelę każdego węzła"
        ),
    ),
    warning_spec(SmallSample),
    warning_spec(NegativeQuantiles),
    warning_spec(IntervalNotComputed),
    warning_spec(UnknownHyetographType),
    warning_spec(UhModelMismatch),
    warning_spec(UhSubsteps),
    warning_spec(UhDurationRaised),
    warning_spec(UhVolumeIncomplete),
    warning_spec(IuhPeakUndefined),
    warning_spec(PositionsIgnored),
    NoticeSpec(
        "junction_tail_held",
        "warning",
        "The hydrographs of {inflows} end above zero before the longest inflow of the "
        "junction and are held at their last ordinates: {added_volume_m3:.4g} m³ added "
        "({added_pct:.2g} % of the volume of the inflows)",
        ("inflows", "added_volume_m3", "added_pct"),
        template_pl=(
            "Hydrogramy {inflows} kończą się powyżej zera przed najdłuższym dopływem "
            "złącza i utrzymano ich ostatnie rzędne: dodało to {added_volume_m3:.4g} "
            "m³ ({added_pct:.2g} % objętości dopływów)"
        ),
    ),
    own_text_spec(
        "tail_extended",
        "info",
        "The time axis was extended after the last inflow ordinate for the outflow "
        "to settle.",
    ),
    own_text_spec(
        "lag_interpolated",
        "info",
        "The lag is not a whole number of time steps: the shifted ordinates are "
        "interpolated linearly, which flattens sharp peaks.",
    ),
    own_text_spec(
        "timestep_refined",
        "info",
        "Each time step was divided into sub-steps that the routing method needs; "
        "the volume balance has a sampling error.",
    ),
    own_text_spec(
        "substeps_added",
        "info",
        "No number of sub-reaches keeps the routing weights non-negative on this "
        "time step: each step was divided into sub-steps.",
    ),
    own_text_spec(
        "subreaches_adjusted",
        "info",
        "The number of distance steps of the NRCS rule was changed to keep the "
        "routing weights non-negative.",
    ),
    own_text_spec(
        "accuracy_limit",
        "info",
        "The grid of the NRCS rule is beyond the accuracy limit of NEH-630: the reach "
        "was routed on a grid inside the limit.",
    ),
    own_text_spec(
        "diffusion_dominated",
        "warning",
        "No Muskingum-Cunge grid keeps the weights non-negative on this time step: the "
        "reach was routed as linear reservoirs that keep the travel time and the "
        "spread of the diffusion wave, so its attenuation is approximate.",
    ),
    own_text_spec(
        "tail_truncated",
        "warning",
        "The outflow had not settled to within 0.1 % of the inflow peak at the end of "
        "the series.",
    ),
)

NOTICES: Final[NoticeRegistry] = FRAMEWORK_NOTICES.extended(_SPECS)
"""Every notice code of Hydrolog and its :class:`~szkarpawa.NoticeSpec` (read-only).

The framework's codes come first (:data:`szkarpawa.FRAMEWORK_NOTICES`), then those of
Hydrolog's operations, its library warnings and the routing models.
"""


def notice(code: str, /, **details: Any) -> Notice:
    """Build a notice of a registered code from its details.

    Parameters
    ----------
    code : str
        A code of :data:`NOTICES` that is not ``own_text``.
    **details : Any
        Exactly the detail keys of the code (``NOTICES[code].details``); a value may
        be ``None``.

    Returns
    -------
    Notice
        The level of the code, its message (the template filled with the details) and
        the details in the order of the registry (``None`` when the code has none).

    Raises
    ------
    ValueError
        If the code is not in :data:`NOTICES`, carries the text of its emitter
        (``own_text``), or the details are not exactly its keys.

    Examples
    --------
    >>> item = notice("tc_not_used", tc_min=90.0, uh_model="nash")
    >>> item.message
    'tc = 90 min is not used by the nash model.'
    >>> item.to_dict()["details"]
    {'tc_min': 90.0, 'uh_model': 'nash'}
    """
    return NOTICES.notice(code, **details)
