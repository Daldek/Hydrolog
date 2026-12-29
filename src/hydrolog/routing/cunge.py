"""Muskingum-Cunge routing with constant coefficients (the NRCS form).

Cunge (1969) chose the parameters of the Muskingum scheme so that its numerical
diffusion equals the physical diffusion of the flood wave. For a routing distance step
``dx`` and the reference discharge ``Q`` (NEH-630 chapter 17, eq. 17-20 to 17-22)::

    K = dx / c        X = (1 - Q / (T S0 c dx)) / 2

with ``c`` the celerity of the flood wave, ``T`` the top width and ``S0`` the slope.
The coefficients are constant for the whole run. The reach is divided into equal
distance steps of at most ``dx_c = (c dt + Q / (T S0 c)) / 2`` (eq. 17-21), each
routed as a Muskingum sub-reach, so the volume is conserved. ``X`` may be negative.
The scheme on the chosen grid is the formula
:func:`~hydrolog.routing.formulas.cunge.muskingum_cunge_route` (spec
``muskingum_cunge``), the celerity and the top width of a section those of
:func:`~hydrolog.routing.formulas.manning.normal_flow` (spec ``manning_normal_flow``);
the choice of the grid is this module's Tier B rules (ADR-0061).

Two rules of NEH-630 are applied. The hydrograph must rise from 5 % of its peak to the
peak in at least 10 time steps, otherwise the step is divided (``timestep_refined``).
The grid Reynolds number ``Dg = 1 - 2X`` and the Courant number ``Cg = c dt / dx`` give
the accuracy limit ``Dg <= exp(2.3 Cg)``. Every distance step whose weights are
non-negative meets it (there ``|Cg - Dg| <= 1``), so the routing is never beyond it; the
notice ``accuracy_limit`` says that the step of the NRCS rule would have been beyond the
limit and was replaced (ADR-0008). It is not an error.

A reach for which no division of the reach and of the time step (into at most 100
parts) keeps the weights non-negative is not refused (ADR-0026). Typically its
diffusion length ``D = Q / (T S0 c)`` is long against the distance ``c dt`` that the
wave travels in a step (a flat reach, a large discharge, a narrow channel), and no
whole number of distance steps matches it. It is routed as ``n`` equal linear
reservoirs of ``K = L / (n c)`` with the exact kernel of the cascade
(:class:`~hydrolog.routing.cascade.CascadeReach`), the Muskingum scheme with ``X = 0``:
the diffusion wave of the reach travels ``L / c`` on average with the variance
``D L / c^2``, and ``n = L / D`` rounded (at least 1) matches both moments as nearly as
a whole number of reservoirs can. The warning ``diffusion_dominated`` says so; the
attenuation is approximate.

Every distance step and time step has the one reference of the reach (the inflow
peak, or the discharge that the caller gives), so the coefficients are constant. NRCS
WinTR-20 takes the peak at the upstream end of each distance step as its reference
(for a reach of one step the two are the same), and HEC-HMS recomputes its
coefficients at every time and distance step (a variable-coefficient method).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Final, cast

import numpy as np
from numpy.typing import NDArray
from szkarpawa.nogat_formulas import FormulaSpec, Source, TierBSpec, convert

from hydrolog._field_names import FormerName, takes_former_fields
from hydrolog._warnings import (
    AccuracyLimit,
    DiffusionDominated,
    SubreachesAdjusted,
    SubstepsAdded,
    TimestepRefined,
)
from hydrolog.exceptions import InvalidParameterError
from hydrolog.routing._checks import one_complete_group, positive
from hydrolog.routing.cascade import CascadeReach
from hydrolog.routing.formulas._shared import neh630_17
from hydrolog.routing.formulas.cunge import (
    accuracy_limit,
    distance_step_window,
    muskingum_cunge_route,
)
from hydrolog.routing.formulas.muskingum import WINDOW_ROUNDING
from hydrolog.routing.hydrograph import Hydrograph
from hydrolog.routing.muskingum import MAX_SUBSTEPS
from hydrolog.routing.reach import (
    MAX_ORDINATES,
    REACH_METHODS,
    Reach,
    ReachRun,
    RoutingNotice,
    check_subreaches,
)
from hydrolog.routing.sections import TrapezoidalSection

__all__ = [
    "MIN_RISE_STEPS",
    "SPECS",
    "TIER_B",
    "MuskingumCungeReach",
    "rise_steps",
]

MIN_RISE_STEPS = 10
"""NRCS: at least this many time steps from 5 % of the peak to the peak."""

_RISE_THRESHOLD = 0.05
_MAIN_PEAK = 0.5

_SECTION = ("manning_n", "bottom_width_m")
_WAVE = ("celerity_m_per_s", "top_width_m")


def rise_steps(discharge_m3_per_s: NDArray[np.float64]) -> int:
    """Return the number of time steps from 5 % of the rise to the peak.

    NEH-630 chapter 17, step 1 of the Muskingum-Cunge method, whose floods start at
    zero: here a flood rises from the lowest discharge before it. The end is the first
    peak whose rise is at least half of the highest one, the start the last ordinate
    before it that is not above the base by more than 5 % of the way to the highest
    discharge. A steady flow before the flood, or a recession, adds no steps.

    Parameters
    ----------
    discharge_m3_per_s : numpy.ndarray
        The hydrograph ordinates, not negative.

    Returns
    -------
    int
        The number of steps; 0 for a hydrograph whose discharge never rises by more
        than 5 % of its peak.
    """
    values = np.asarray(discharge_m3_per_s, dtype=np.float64)
    peak = float(values.max())
    lowest = np.minimum.accumulate(values)
    rises = values - lowest
    highest = float(rises.max())
    if highest <= _RISE_THRESHOLD * peak:
        return 0
    # the ordinate of the highest rise is always such a peak, so the search ends
    top = next(
        int(index)
        for index in np.flatnonzero(rises >= _MAIN_PEAK * highest)
        if _is_peak(values, int(index))
    )
    base = float(lowest[top])
    threshold = base + _RISE_THRESHOLD * (peak - base)
    return top - int(np.flatnonzero(values[:top] <= threshold)[-1])


def _is_peak(values: NDArray[np.float64], index: int) -> bool:
    """Whether the ordinate is not below its predecessor and falls after any plateau."""
    level = values[index]
    if index > 0 and level < values[index - 1]:
        return False
    after = index + 1
    while after < len(values) and values[after] == level:
        after += 1
    return bool(after == len(values) or values[after] < level)


def _nrcs_steps(length: float, wave: float, diffusion: float) -> int:
    """Return the number of distance steps of the NRCS rule, ``ceil(L / dx_c)``.

    ``dx_c = (c dt + D) / 2`` (NEH-630 eq. 17-21) with ``wave = c dt`` and
    ``diffusion = D = Q / (T S0 c)`` in metres.
    """
    return max(
        1, math.ceil(length / (0.5 * (wave + diffusion)) * (1.0 - WINDOW_ROUNDING))
    )


@dataclass(frozen=True)
class _Plan:
    """How the reach is routed: reference, distance steps and time sub-steps."""

    reference_m3_per_s: float
    celerity_m_per_s: float
    top_width_m: float
    diffusion_length_m: float
    reference_step_m: float
    steps: int
    substeps: int
    notices: tuple[RoutingNotice, ...]


@dataclass(frozen=True)
class _Reservoirs:
    """How a reach without a grid is routed: ``count`` linear reservoirs (ADR-0026)."""

    reference_m3_per_s: float
    celerity_m_per_s: float
    top_width_m: float
    diffusion_length_m: float
    count: int
    k_min: float
    notice: RoutingNotice


def _reservoirs(
    reference: float,
    celerity: float,
    top_width: float,
    diffusion: float,
    length: float,
    step_min: float,
) -> _Reservoirs:
    """Plan a reach for which no grid has non-negative weights (ADR-0026).

    The diffusion wave of the reach (celerity ``c``, diffusion length ``D`` [m]) has
    the mean travel time ``L / c`` and the variance ``D L / c^2``; ``n`` linear
    reservoirs of ``K`` have ``n K`` and ``n K^2``. ``K = L / (n c)`` keeps the travel
    time, and ``n = L / D`` rounded (a half up, at least 1) the variance as nearly as a
    whole number does.
    """
    count = max(1, math.floor(length / diffusion + 0.5))
    k_min = convert(length / (count * celerity), "s", "min")
    observation = DiffusionDominated(
        length_m=length,
        timestep_min=step_min,
        maximum_substeps=MAX_SUBSTEPS,
        celerity_m_per_s=celerity,
        diffusion_length_m=diffusion,
        muskingum_x=0.5 * (1.0 - diffusion / length) if diffusion > length else None,
        reservoirs=count,
        k_min=k_min,
    )
    return _Reservoirs(
        reference,
        celerity,
        top_width,
        diffusion,
        count,
        k_min,
        RoutingNotice.of(observation),
    )


@REACH_METHODS.register
class MuskingumCungeReach(Reach):
    """Route a hydrograph through a reach with constant-coefficient Muskingum-Cunge.

    The hydraulics of the reach are given either by a prismatic section and Manning's
    roughness (``manning_n`` and ``bottom_width_m``, with ``side_slope_m_per_m``), from
    which the normal depth, top width and celerity at the reference discharge follow
    (:class:`~hydrolog.routing.sections.TrapezoidalSection`), or directly by the
    ``celerity_m_per_s`` and the ``top_width_m`` of the flood wave at that discharge
    (for example from a hydraulic model or from NEH-630 ``c = m Q / A``).

    The reference discharge is the peak of the inflow unless
    ``reference_discharge_m3_per_s`` is given (EM 1110-2-1417 takes the base flow plus
    half of the rise). The routing distance step is the NRCS one,
    ``dx_c = (c dt + Q / (T S0 c)) / 2``, and the reach is divided into
    ``ceil(L / dx_c)`` equal steps. Where the weights of that scheme would not all be
    non-negative, that is unless ``|c dt - D| <= dx <= c dt + D`` with
    ``D = Q / (T S0 c)``, the number of steps is changed (notice
    ``subreaches_adjusted``) or the time step is divided (``substeps_added``). When no
    such combination exists, the reach is routed as ``n = L / D`` (rounded, at least 1)
    linear reservoirs of ``K = L / (n c)`` with the exact kernel of the cascade, and the
    warning ``diffusion_dominated`` says that the attenuation is approximate; the
    ``parameters`` of the run then hold ``scheme`` ``linear_reservoir``, ``n``,
    ``k_min`` (of one reservoir), ``lag_min`` (``L / c``) and ``diffusion_length_m``
    instead of those of the grid (ADR-0026). A rise of fewer than 10 steps from 5 % of
    the peak to the peak divides the time step of a grid (``timestep_refined``). The
    notice ``accuracy_limit`` reports an NRCS grid that was beyond the accuracy limit of
    NEH-630 and was replaced; the routing itself is always inside the limit.

    Parameters
    ----------
    length_km : float
        Length of the reach [km], > 0.
    slope_m_per_m : float
        Friction (bed) slope [m/m], > 0.
    manning_n : float, optional
        Manning's roughness [s/m^(1/3)], > 0; with ``bottom_width_m``.
    bottom_width_m : float, optional
        Bottom width of the section [m], >= 0 (0: a triangle); with ``manning_n``.
    side_slope_m_per_m : float, optional
        Horizontal metres per vertical metre of the banks, >= 0 (0: a rectangle), by
        default 0.
    celerity_m_per_s : float, optional
        Celerity of the flood wave at the reference discharge [m/s], > 0; with
        ``top_width_m``, instead of the section.
    top_width_m : float, optional
        Width of the water surface at the reference discharge [m], > 0; with
        ``celerity_m_per_s``.
    reference_discharge_m3_per_s : float, optional
        Reference discharge [m3/s], > 0; default the inflow peak.

    Raises
    ------
    InvalidParameterError
        If a value is not valid, or not exactly one of the two groups of hydraulics
        options is given (``details.reason`` ``one_of``). Routing raises it, with
        ``details.reason`` ``unstable_timestep``, when the grid needs so many sub-steps
        that the hydrograph would have more than a million ordinates.
    """

    model = "muskingum-cunge"

    reference_discharge_m3s = FormerName("reference_discharge_m3_per_s")

    @takes_former_fields
    def __init__(
        self,
        length_km: float,
        slope_m_per_m: float,
        *,
        manning_n: float | None = None,
        bottom_width_m: float | None = None,
        side_slope_m_per_m: float = 0.0,
        celerity_m_per_s: float | None = None,
        top_width_m: float | None = None,
        reference_discharge_m3_per_s: float | None = None,
    ) -> None:
        """Create the element."""
        self.length_km = positive(length_km, "length_km")
        self.slope_m_per_m = positive(slope_m_per_m, "slope_m_per_m")
        values = {
            "manning_n": manning_n,
            "bottom_width_m": bottom_width_m,
            "celerity_m_per_s": celerity_m_per_s,
            "top_width_m": top_width_m,
        }
        given = [name for name, value in values.items() if value is not None]
        group = one_complete_group(given, (_SECTION, _WAVE), "The reach")
        # the group check has shown which options are given: the casts only tell mypy
        self._source: TrapezoidalSection | tuple[float, float]
        if group == 0:
            self._source = TrapezoidalSection(
                cast(float, bottom_width_m), side_slope_m_per_m, cast(float, manning_n)
            )
        else:
            self._source = (
                positive(cast(float, celerity_m_per_s), "celerity_m_per_s"),
                positive(cast(float, top_width_m), "top_width_m"),
            )
        self.reference_discharge_m3_per_s = (
            None
            if reference_discharge_m3_per_s is None
            else positive(reference_discharge_m3_per_s, "reference_discharge_m3_per_s")
        )

    def options(self) -> dict[str, Any]:
        """Return the arguments that rebuild the element.

        The two groups of hydraulics options are exclusive: the section (``manning_n``,
        ``bottom_width_m``, ``side_slope_m_per_m``) or the wave (``celerity_m_per_s``,
        ``top_width_m``); ``reference_discharge_m3_per_s`` is in it when it was given.
        """
        options: dict[str, Any] = {
            "length_km": self.length_km,
            "slope_m_per_m": self.slope_m_per_m,
        }
        if isinstance(self._source, TrapezoidalSection):
            options["manning_n"] = self._source.manning_n
            options["bottom_width_m"] = self._source.bottom_width_m
            options["side_slope_m_per_m"] = self._source.side_slope_m_per_m
        else:
            options["celerity_m_per_s"], options["top_width_m"] = self._source
        if self.reference_discharge_m3_per_s is not None:
            options["reference_discharge_m3_per_s"] = self.reference_discharge_m3_per_s
        return options

    def _hydraulics(self, reference: float) -> tuple[float, float]:
        """Return the celerity [m/s] and the top width [m] at the reference."""
        if isinstance(self._source, TrapezoidalSection):
            state = self._source.flow(reference, self.slope_m_per_m)
            return state.celerity_m_per_s, state.top_width_m
        return self._source

    def _plan(self, inflow: Hydrograph) -> _Plan | _Reservoirs:
        step_min = inflow.timestep_min
        reference = self.reference_discharge_m3_per_s or inflow.peak_discharge_m3_per_s
        if reference <= 0.0:
            raise InvalidParameterError(
                "Option 'reference_discharge_m3_per_s': the inflow is zero "
                "everywhere, so there is no discharge to take the reference from",
                details={
                    "option": "reference_discharge_m3_per_s",
                    "reason": "missing_option",
                    "value": 0.0,
                },
                hint="Give reference_discharge_m3_per_s, a discharge above zero.",
            )
        celerity, top_width = self._hydraulics(reference)
        diffusion = reference / (top_width * self.slope_m_per_m * celerity)
        length = convert(self.length_km, "km", "m")
        notices: list[RoutingNotice] = []

        rise = rise_steps(inflow.discharge_m3_per_s)
        first = 1
        if 0 < rise < MIN_RISE_STEPS:
            first = min(math.ceil(MIN_RISE_STEPS / rise), MAX_SUBSTEPS)
            notices.append(
                RoutingNotice.of(
                    TimestepRefined(
                        timestep_min=step_min,
                        substeps=first,
                        substep_min=step_min / first,
                        rise_steps=rise,
                        minimum_rise_steps=MIN_RISE_STEPS,
                        subreaches=None,
                        storage_constant_min=None,
                        maximum_timestep_min=None,
                        minimum_flow_m3_per_s=None,
                        maximum_flow_m3_per_s=None,
                    )
                )
            )
        grid = self._grid(step_min, celerity, top_width, reference, diffusion, first)
        if grid is None:
            return _reservoirs(
                reference, celerity, top_width, diffusion, length, step_min
            )
        steps, substeps, preferred = grid
        refined = (len(inflow) - 1) * substeps + 1
        if refined > MAX_ORDINATES:
            raise InvalidParameterError(
                f"Option 'times_min': the time step of {step_min:g} min has to be "
                f"divided into {substeps} parts for this reach, which gives {refined} "
                f"ordinates (at most {MAX_ORDINATES})",
                details={
                    "option": "times_min",
                    "reason": "unstable_timestep",
                    "timestep_min": step_min,
                    "substeps": substeps,
                    "maximum": MAX_ORDINATES,
                },
                hint="Use a shorter hydrograph or a coarser time step.",
            )
        check_subreaches("length_km", steps, refined, self.max_work)
        # NEH-630 appendix B: Dg <= exp(2.3 Cg) on the grid of the NRCS rule. A grid
        # with non-negative weights always meets it, so a grid beyond the limit is one
        # that this planner has replaced.
        nrcs_wave = celerity * convert(step_min / first, "min", "s")
        nrcs_step = length / _nrcs_steps(length, nrcs_wave, diffusion)
        nrcs_courant = nrcs_wave / nrcs_step
        nrcs_limit = accuracy_limit(nrcs_courant)
        if diffusion / nrcs_step > nrcs_limit:
            notices.append(
                RoutingNotice.of(
                    AccuracyLimit(
                        step_m=nrcs_step,
                        grid_reynolds_number=diffusion / nrcs_step,
                        limit=nrcs_limit,
                        courant_number=nrcs_courant,
                    )
                )
            )
        if substeps > first:
            notices.append(
                RoutingNotice.of(
                    SubstepsAdded(
                        timestep_min=step_min / first,
                        substeps=substeps,
                        substep_min=step_min / substeps,
                        k_min=None,
                        muskingum_x=None,
                        subreaches=None,
                    )
                )
            )
        wave = celerity * convert(step_min / substeps, "min", "s")
        reference_step = 0.5 * (wave + diffusion)
        if steps != preferred:
            notices.append(
                RoutingNotice.of(
                    SubreachesAdjusted(
                        length_m=length,
                        preferred_step_m=reference_step,
                        preferred_subreaches=preferred,
                        subreaches=steps,
                        step_m=length / steps,
                    )
                )
            )
        return _Plan(
            reference,
            celerity,
            top_width,
            diffusion,
            reference_step,
            steps,
            substeps,
            tuple(notices),
        )

    def _grid(
        self,
        step_min: float,
        celerity: float,
        top_width: float,
        reference: float,
        diffusion: float,
        first: int,
    ) -> tuple[int, int, int] | None:
        """Choose the distance steps and the sub-steps; also the NRCS number.

        The weights of a distance step ``dx`` on a step ``dt`` are non-negative when
        ``|c dt - D| <= dx <= c dt + D``, ``D = Q / (T S0 c)``: the window of
        :func:`~hydrolog.routing.formulas.cunge.distance_step_window`, the
        precondition of the formula. The NRCS rule gives ``ceil(L / dx_c)`` steps; it
        is kept unless it breaks the lower bound, then the largest number that does
        not is taken. If there is none the step is divided further; ``None`` when no
        division into at most ``MAX_SUBSTEPS`` parts gives one.
        """
        length = convert(self.length_km, "km", "m")
        for substeps in range(first, MAX_SUBSTEPS + 1):
            fine_min = step_min / substeps
            lowest, highest = distance_step_window(
                fine_min,
                self.length_km,
                self.slope_m_per_m,
                celerity,
                top_width,
                reference,
            )
            if not math.isfinite(lowest):
                continue
            fewest = max(1, math.ceil(lowest))
            if fewest > highest:
                continue
            wave = celerity * convert(fine_min, "min", "s")
            preferred = _nrcs_steps(length, wave, diffusion)
            return int(min(max(preferred, fewest), highest)), substeps, preferred
        return None

    def _run(self, inflow: Hydrograph, initial_outflow_m3_per_s: float) -> ReachRun:
        plan = self._plan(inflow)
        if isinstance(plan, _Reservoirs):
            return self._run_reservoirs(plan, inflow, initial_outflow_m3_per_s)
        run = muskingum_cunge_route(
            inflow.refined(plan.substeps).discharge_m3_per_s,
            inflow.timestep_min / plan.substeps,
            self.length_km,
            self.slope_m_per_m,
            plan.celerity_m_per_s,
            plan.top_width_m,
            plan.reference_m3_per_s,
            plan.steps,
            initial_outflow_m3_per_s,
        )
        return ReachRun(
            outflow_m3_per_s=run.outflow_m3_per_s[:: plan.substeps],
            storage_start_m3=run.storage_start_m3,
            storage_end_m3=run.storage_end_m3,
            storage_steady_m3=run.storage_steady_m3,
            parameters={
                "length_km": self.length_km,
                "slope_m_per_m": self.slope_m_per_m,
                "reference_discharge_m3_per_s": plan.reference_m3_per_s,
                "celerity_m_per_s": plan.celerity_m_per_s,
                "top_width_m": plan.top_width_m,
                "k_min": run.k_min,
                "x": run.x,
                "subreaches": plan.steps,
                "substeps": plan.substeps,
                "dx_m": run.dx_m,
                "dx_reference_m": plan.reference_step_m,
                "c_current": run.c_current,
                "c_previous": run.c_previous,
                "c_outflow": run.c_outflow,
                "courant_number": run.courant_number,
                "grid_reynolds_number": run.grid_reynolds_number,
                "grid_reynolds_limit": run.grid_reynolds_limit,
            },
            notices=plan.notices,
        )

    def _run_reservoirs(
        self, plan: _Reservoirs, inflow: Hydrograph, initial_outflow_m3_per_s: float
    ) -> ReachRun:
        """Route the reach as the linear reservoirs of the plan (ADR-0026).

        The run is the one of the cascade method with ``n`` and ``k_min``, so its
        ``parameters`` are those of the cascade with the hydraulics of the reach.
        """
        cascade = CascadeReach(plan.count, k_min=plan.k_min)
        run = cascade._run(inflow, initial_outflow_m3_per_s)
        return replace(
            run,
            parameters={
                "length_km": self.length_km,
                "slope_m_per_m": self.slope_m_per_m,
                "reference_discharge_m3_per_s": plan.reference_m3_per_s,
                "celerity_m_per_s": plan.celerity_m_per_s,
                "top_width_m": plan.top_width_m,
                "diffusion_length_m": plan.diffusion_length_m,
                "scheme": "linear_reservoir",
                "n": plan.count,
                "k_min": plan.k_min,
                "lag_min": plan.count * plan.k_min,
            },
            notices=(plan.notice,),
        )


SPECS: Final[tuple[FormulaSpec, ...]] = ()
"""The module computes through the specs ``muskingum_cunge`` and
``manning_normal_flow``; it declares none itself."""

TIER_B: Final = (
    TierBSpec(
        name="muskingum_cunge_rise",
        function="hydrolog.routing.cunge.rise_steps",
        definition="the steps from the last ordinate not above 5 % of the way from the "
        "base, the lowest inflow before the flood, to the highest inflow, to the first "
        "peak that rises at least half as much as the highest rise; a rise of 1 to 9 "
        "steps "
        "divides each step of a grid into ceil(10 / rise) equal sub-steps (at most "
        "100), the inflow linear between the ordinates (notice timestep_refined)",
        convention="NEH 630 re-interpolates the hydrograph to exactly 10 intervals on "
        "the rise; Hydrolog divides into whole sub-steps, 10 intervals or more, and "
        "keeps the original ordinates; its floods start at zero, where 5 % of the way "
        "from the base is its 5 percent of the peak: over a base flow the flood alone "
        "counts, and a rise within 5 % of the peak is none; the reservoirs of a reach "
        "without a grid are "
        "exact at any step and are not refined",
        source=neh630_17(
            "Muskingum-Cunge method, step 1: at least 10 time intervals from the "
            "point of 5 percent of the peak on the rise to the peak, p. 17-32"
        ),
    ),
    TierBSpec(
        name="muskingum_cunge_grid",
        function="hydrolog.routing.cunge.MuskingumCungeReach._grid",
        definition="the reference discharge is the inflow peak unless one is given; "
        "the NRCS distance step dx_c = (c dt + D) / 2 with D = Q / (T S0 c) gives "
        "ceil(L / dx_c) steps, changed to the nearest number inside the window of "
        "non-negative weights |c dt - D| <= L / N <= c dt + D, each end to 1e-9 of "
        "itself (hydrolog.routing.formulas.cunge.distance_step_window); a step "
        "without a whole number in the window is divided into the fewest of 2 to 100 "
        "equal sub-steps that have one, the inflow linear between the ordinates "
        "(notices subreaches_adjusted, substeps_added); the notice accuracy_limit "
        "reports an NRCS grid whose Dg = D / dx exceeds exp(2.3 Cg)",
        convention="one reference for every distance step, where WinTR-20 takes the "
        "peak at the upstream end of each; a grid with a negative weight, which NEH "
        "accepts (example 17-5), is replaced; a grid that needs more than "
        "a million ordinates is refused (unstable_timestep)",
        source=neh630_17(
            "steps 2 to 4 of the Muskingum-Cunge method and eqs. 17-21 and 17-36, "
            "pp. 17-32 to 17-33"
        ),
    ),
    TierBSpec(
        name="muskingum_cunge_fallback",
        function="hydrolog.routing.cunge._reservoirs",
        definition="a reach without a grid within 100 sub-steps is routed as n = L / D "
        "linear reservoirs (rounded a half up, at least 1) of K = L / (n c) through "
        "the cascade of CascadeReach (notice diffusion_dominated)",
        convention="the n reservoirs, of mean n K and variance n K^2, keep the mean "
        "travel time L / c of the diffusion wave and, as nearly as a whole n can, its "
        "variance D L / c^2 = 2 mu L / c^3 with mu = Q / (2 T S0) (HEC-HMS TRM, "
        "Muskingum-Cunge model, eq. 5)",
        source=Source(
            citation="Hydrolog (2026): a reach without a Muskingum-Cunge grid, "
            "linear reservoirs with a warning, not a refusal",
            locator="Decision, points 1 and 2 "
            "(docs/decisions/0026-a-reach-without-a-muskingum-cunge-grid.md)",
        ),
    ),
)
"""The rules of the grid of a Muskingum-Cunge reach (CMP-2.2)."""
