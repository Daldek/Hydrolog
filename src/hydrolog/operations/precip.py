"""Operations of the group ``precip``: design hyetographs and areal precipitation.

Wrappers over the hyetograph generators of :mod:`hydrolog.precipitation.hyetograph` and
the interpolation functions of :mod:`hydrolog.precipitation.interpolation`.
:func:`build_hyetograph` is shared with ``hydrograph generate``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, get_args

import numpy as np
from numpy.typing import NDArray
from szkarpawa import JsonResultMixin, Notice, OperationOutput, check_work, cite

from hydrolog.catalog.inputs import load_depth_duration, load_stations
from hydrolog.catalog.notices import notice
from hydrolog.operations._common import (
    check_choice,
    forbid_options,
    option_error,
    option_names,
    real_number,
    require_option,
    select_group,
)
from hydrolog.precipitation import (
    BetaHyetograph,
    BlockHyetograph,
    EulerIIHyetograph,
    HyetographResult,
    TriangularHyetograph,
    areal_precipitation_idw,
    arithmetic_mean,
    inverse_distance_weighting,
    isohyet_method,
    thiessen_polygons,
)

__all__ = [
    "AREAL_METHODS",
    "HYETOGRAPH_TYPES",
    "ArealMethod",
    "ArealPrecipitationResult",
    "HyetographType",
    "PrecipHyetographResult",
    "build_hyetograph",
    "precip_areal",
    "precip_hyetograph",
]

HyetographType = Literal["block", "triangular", "beta", "euler_ii"]
ArealMethod = Literal["arithmetic", "thiessen", "idw", "isohyet"]
HYETOGRAPH_TYPES: tuple[str, ...] = get_args(HyetographType)
AREAL_METHODS: tuple[str, ...] = get_args(ArealMethod)
_MAX_DISTANCES = 2_000_000  # ten seconds: 20 gauges and 100,000 points of a grid


@dataclass
class PrecipHyetographResult(JsonResultMixin):
    """Design hyetograph.

    Attributes
    ----------
    hyetograph_type : str
        ``"block"``, ``"triangular"``, ``"beta"`` or ``"euler_ii"``.
    total_mm : float
        Total precipitation depth [mm]; for ``euler_ii`` the depth of the curve at the
        duration.
    duration_min : float
        Requested duration [min].
    timestep_min : float
        Time step [min].
    n_steps : int
        Number of steps, ``duration_min / timestep_min`` (a whole number).
    parameters : dict of str to float
        Shape parameters used: ``alpha`` and ``beta`` (beta type), ``peak_position``
        (triangular type) or ``peak_start_min`` (Euler II: the start of the peak
        interval [min], 0.3 of the duration rounded down to a multiple of the step);
        empty for ``block``.
    peak_intensity_mm_per_h : float
        Highest intensity [mm/h].
    times_min : numpy.ndarray
        End of each step [min].
    depths_mm : numpy.ndarray
        Precipitation depth of each step [mm] (``HyetographResult.intensities_mm``).
    intensities_mm_per_h : numpy.ndarray
        Intensity of each step [mm/h].
    """

    hyetograph_type: str
    total_mm: float
    duration_min: float
    timestep_min: float
    n_steps: int
    parameters: dict[str, float]
    peak_intensity_mm_per_h: float
    times_min: NDArray[np.float64]
    depths_mm: NDArray[np.float64]
    intensities_mm_per_h: NDArray[np.float64]


@dataclass
class ArealPrecipitationResult(JsonResultMixin):
    """Areal precipitation.

    Attributes
    ----------
    method : str
        ``"arithmetic"``, ``"thiessen"``, ``"idw"`` or ``"isohyet"``.
    areal_precipitation_mm : float
        Areal precipitation [mm].
    n_stations : int or None
        Number of gauges given (``None`` for ``isohyet``).
    station_weights : dict of str to float or None
        Weight of each gauge (``thiessen`` and ``idw`` at a point).
    station_contributions_mm : dict of str to float or None
        ``precipitation * weight`` of each gauge (``thiessen``).
    power : float or None
        IDW distance exponent.
    n_grid_points : int or None
        Number of grid points (``idw`` over a grid).
    isohyet_values_mm : numpy.ndarray or None
        Isohyet values [mm] (``isohyet``).
    area_fractions : numpy.ndarray or None
        Area fractions of the zones between the isohyets (``isohyet``).
    """

    method: str
    areal_precipitation_mm: float
    n_stations: int | None = None
    station_weights: dict[str, float] | None = None
    station_contributions_mm: dict[str, float] | None = None
    power: float | None = None
    n_grid_points: int | None = None
    isohyet_values_mm: NDArray[np.float64] | None = None
    area_fractions: NDArray[np.float64] | None = None


def build_hyetograph(
    hyetograph_type: str,
    total_mm: float | None,
    duration_min: float,
    timestep_min: float = 5.0,
    *,
    alpha: float | None = None,
    beta: float | None = None,
    peak_position: float | None = None,
    depth_duration_mm: Mapping[str, Any] | None = None,
    depth_duration_file: str | None = None,
) -> tuple[HyetographResult, dict[str, float]]:
    """Generate a hyetograph with the generator of the chosen type.

    Parameters
    ----------
    hyetograph_type : {"block", "triangular", "beta", "euler_ii"}
        Distribution.
    total_mm : float or None
        Total depth [mm], > 0; required except for ``euler_ii``, whose total is the
        depth of its curve at ``duration_min`` (a total given must equal it to
        :attr:`~hydrolog.precipitation.EulerIIHyetograph.TOTAL_TOLERANCE_MM`).
    duration_min : float
        Duration [min], > 0, a whole number of steps (``details.reason``
        ``not_multiple`` otherwise).
    timestep_min : float, optional
        Time step [min], by default 5.
    alpha, beta : float, optional
        Beta distribution parameters (``beta`` type only; library defaults 2 and 5).
    peak_position : float, optional
        Relative peak position (``triangular`` only; library default 0.5).
    depth_duration_mm : Mapping, optional
        The depth-duration curve of ``euler_ii``: duration [min] -> depth [mm].
    depth_duration_file : str, optional
        A file with that curve (:func:`hydrolog.catalog.inputs.load_depth_duration`),
        instead of ``depth_duration_mm``.

    Returns
    -------
    HyetographResult
        The hyetograph.
    dict of str to float
        The shape parameters actually used (``peak_start_min`` for ``euler_ii``).

    Raises
    ------
    InvalidParameterError
        If the type is unknown, a parameter of another type is given, ``total_mm``
        or the curve is missing, or a value is out of range (for ``euler_ii`` see
        :class:`~hydrolog.precipitation.EulerIIHyetograph`; an error of a curve read
        from a file names ``depth_duration_file``).
    NotFoundError
        If ``depth_duration_file`` does not exist.
    InputDataError
        If ``depth_duration_file`` cannot be read as a curve.
    """
    kind = check_choice("hyetograph_type", hyetograph_type, HYETOGRAPH_TYPES)
    if kind == "euler_ii":
        forbid_options(
            {"alpha": alpha, "beta": beta, "peak_position": peak_position},
            context="hyetograph_type is 'euler_ii'",
            hint=(
                "An Euler II storm is shaped by its depth-duration curve "
                "(depth_duration_mm or depth_duration_file); its peak starts at 0.3 "
                "of the duration."
            ),
        )
        curve = load_depth_duration(
            depth_duration_mm=depth_duration_mm,
            depth_duration_file=depth_duration_file,
        )
        from_file = {"depth_duration_mm": "depth_duration_file"}
        with option_names(from_file if depth_duration_file is not None else {}):
            euler = EulerIIHyetograph(curve)
            total = euler.depth_mm(duration_min) if total_mm is None else total_mm
            result = euler.generate(
                total_mm=total, duration_min=duration_min, timestep_min=timestep_min
            )
        start = EulerIIHyetograph.peak_block(result.n_steps) * result.timestep_min
        return result, {"peak_start_min": start}
    forbid_options(
        {
            "depth_duration_mm": depth_duration_mm,
            "depth_duration_file": depth_duration_file,
        },
        context=f"hyetograph_type is {kind!r}",
        hint="Only the euler_ii hyetograph is built from a depth-duration curve.",
    )
    total = require_option("total_mm", total_mm, when=f"hyetograph_type is {kind!r}")
    parameters: dict[str, float] = {}
    if kind == "block":
        forbid_options(
            {"alpha": alpha, "beta": beta, "peak_position": peak_position},
            context="hyetograph_type is 'block'",
            hint="The block hyetograph has no shape parameters.",
        )
        generator: Any = BlockHyetograph()
    elif kind == "beta":
        forbid_options(
            {"peak_position": peak_position},
            context="hyetograph_type is 'beta'",
            hint="Use alpha and beta to shape the Beta hyetograph.",
        )
        shape = {"alpha": alpha, "beta": beta}
        generator = BetaHyetograph(
            **{name: value for name, value in shape.items() if value is not None}
        )
        parameters = {"alpha": generator.alpha, "beta": generator.beta}
    else:
        forbid_options(
            {"alpha": alpha, "beta": beta},
            context="hyetograph_type is 'triangular'",
            hint="Use peak_position to shape the triangular hyetograph.",
        )
        generator = TriangularHyetograph(
            **({} if peak_position is None else {"peak_position": peak_position})
        )
        parameters = {"peak_position": generator.peak_position}
    result = generator.generate(
        total_mm=total, duration_min=duration_min, timestep_min=timestep_min
    )
    return result, parameters


def precip_hyetograph(
    *,
    hyetograph_type: HyetographType,
    total_mm: float | None = None,
    duration_min: float,
    timestep_min: float = 5.0,
    alpha: float | None = None,
    beta: float | None = None,
    peak_position: float | None = None,
    depth_duration_mm: Mapping[str, Any] | None = None,
    depth_duration_file: str | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Design hyetograph (``precip hyetograph``).

    Parameters
    ----------
    hyetograph_type : {"block", "triangular", "beta", "euler_ii"}
        Temporal distribution; ``euler_ii`` is the Euler type II storm of ATV-DVWK-A
        118 built from a depth-duration curve
        (:class:`~hydrolog.precipitation.EulerIIHyetograph`).
    total_mm : float, optional
        Total precipitation depth [mm], > 0; required except for ``euler_ii``,
        whose total is the depth of the curve at ``duration_min`` (a total given
        must equal it to 0.005 mm).
    duration_min : float
        Storm duration [min], > 0, >= ``timestep_min`` and a whole number of steps
        (``details.reason`` ``not_multiple`` otherwise).
    timestep_min : float, optional
        Time step [min], > 0, by default 5.
    alpha : float, optional
        Beta distribution parameter (``beta`` type), > 0, default 2.
    beta : float, optional
        Beta distribution parameter (``beta`` type), > 0, default 5.
    peak_position : float, optional
        Relative peak position in (0, 1) (``triangular`` type, default 0.5).
    depth_duration_mm : Mapping, optional
        The depth-duration curve of one probability for ``euler_ii``: duration [min]
        (an object key) -> depth [mm]; not decreasing, from the step to the duration;
        depths between its points are interpolated linearly in ln D.
    depth_duration_file : str, optional
        The curve from a file instead (CSV ``duration_min,depth_mm`` or JSON, whose
        attribution lines the envelope then carries).
    attribution : list of str, optional
        Lines of the providers of ``total_mm`` or of the curve (ADR-0028); the
        envelope carries them.

    Returns
    -------
    OperationOutput
        :class:`PrecipHyetographResult`.

    Raises
    ------
    InvalidParameterError
        If a parameter is not a finite number, is out of range, missing or does not
        apply to the chosen type, or the duration is not a whole number of steps.
    NotFoundError
        If ``depth_duration_file`` does not exist.
    InputDataError
        If ``depth_duration_file`` cannot be read as a curve.
    """
    cite(attribution)
    hyetograph, parameters = build_hyetograph(
        hyetograph_type,
        total_mm,
        duration_min,
        timestep_min,
        alpha=alpha,
        beta=beta,
        peak_position=peak_position,
        depth_duration_mm=depth_duration_mm,
        depth_duration_file=depth_duration_file,
    )
    rates = hyetograph.intensity_mm_per_h
    result = PrecipHyetographResult(
        hyetograph_type=hyetograph_type,
        total_mm=hyetograph.total_mm,
        duration_min=hyetograph.duration_min,
        timestep_min=hyetograph.timestep_min,
        n_steps=hyetograph.n_steps,
        parameters=parameters,
        peak_intensity_mm_per_h=float(np.max(rates)),
        times_min=hyetograph.times_min,
        depths_mm=hyetograph.intensities_mm,
        intensities_mm_per_h=rates,
    )
    return OperationOutput(result)


_STATION_METHODS = ("arithmetic", "thiessen", "idw")


def _areas_by_station(areas: dict[str, Any]) -> dict[str, float]:
    parsed: dict[str, float] = {}
    for name, value in areas.items():
        area = real_number("polygon_areas_km2", value)
        if area < 0:
            raise option_error(
                "polygon_areas_km2",
                "out_of_range",
                f"Area of {name!r} must be non-negative, got {area}",
                station=name,
                value=area,
            )
        parsed[str(name)] = area
    return parsed


def precip_areal(
    *,
    method: ArealMethod,
    gauges: list[dict[str, Any]] | None = None,
    gauges_file: str | None = None,
    polygon_areas_km2: dict[str, Any] | None = None,
    target_x: float | None = None,
    target_y: float | None = None,
    grid_x: list[float] | None = None,
    grid_y: list[float] | None = None,
    power: float | None = None,
    max_distance: float | None = None,
    isohyet_values_mm: list[float] | None = None,
    area_fractions: list[float] | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Areal precipitation from point data or isohyets (``precip areal``).

    Parameters
    ----------
    method : {"arithmetic", "thiessen", "idw", "isohyet"}
        Method. ``arithmetic``, ``thiessen`` and ``idw`` need gauges (exactly one
        of ``gauges`` and ``gauges_file``); ``thiessen`` also needs
        ``polygon_areas_km2``; ``idw`` needs a target point (``target_x`` and
        ``target_y``) or a grid (``grid_x`` and ``grid_y``); ``isohyet`` needs
        ``isohyet_values_mm`` and ``area_fractions``.
    gauges : list of dict, optional
        Gauges ``{"name", "x", "y", "precipitation_mm"[, "elevation_m"]}``.
    gauges_file : str, optional
        CSV or JSON file with the gauges.
    polygon_areas_km2 : dict, optional
        Thiessen polygon area [km2] by gauge name.
    target_x, target_y : float, optional
        IDW target point (coordinate unit of the gauges).
    grid_x, grid_y : list of float, optional
        IDW grid points; the result is the mean of their IDW values.
    power : float, optional
        IDW distance exponent, > 0, default 2.
    max_distance : float, optional
        IDW maximum gauge distance at a target point.
    isohyet_values_mm : list of float, optional
        Isohyet values [mm], at least two.
    area_fractions : list of float, optional
        Area fraction of each zone between isohyets, summing to 1.
    attribution : list of str, optional
        Lines of the providers of the gauges' precipitation (ADR-0028); the envelope
        carries them, with those of ``gauges_file``.

    Returns
    -------
    OperationOutput
        :class:`ArealPrecipitationResult`; for ``thiessen`` a warning notice names
        the gauges without a polygon area (they are not used).

    Raises
    ------
    InvalidParameterError
        If an option the method needs is missing or an option of another method is
        given (``reason`` ``missing_option`` or ``not_applicable``), or a value is
        invalid.
    NotFoundError
        If ``gauges_file`` does not exist.
    InputDataError
        If ``gauges_file`` is malformed.
    """
    cite(attribution)
    kind = check_choice("method", method, AREAL_METHODS)
    gauge_options = {"gauges": gauges, "gauges_file": gauges_file}
    if kind == "isohyet":
        forbid_options(
            {
                **gauge_options,
                "polygon_areas_km2": polygon_areas_km2,
                "target_x": target_x,
                "target_y": target_y,
                "grid_x": grid_x,
                "grid_y": grid_y,
                "power": power,
                "max_distance": max_distance,
            },
            context="method is 'isohyet'",
            hint="The isohyet method takes isohyet_values_mm and area_fractions.",
        )
        values = require_option(
            "isohyet_values_mm", isohyet_values_mm, when="method is 'isohyet'"
        )
        fractions = require_option(
            "area_fractions", area_fractions, when="method is 'isohyet'"
        )
        zones = isohyet_method(np.asarray(values), np.asarray(fractions))
        return OperationOutput(
            ArealPrecipitationResult(
                method=kind,
                areal_precipitation_mm=zones.areal_precipitation_mm,
                isohyet_values_mm=zones.isohyet_values_mm,
                area_fractions=zones.area_fractions,
            )
        )
    forbid_options(
        {"isohyet_values_mm": isohyet_values_mm, "area_fractions": area_fractions},
        context=f"method is {kind!r}",
        hint="isohyet_values_mm and area_fractions belong to method 'isohyet'.",
    )
    points = load_stations(gauges=gauges, gauges_file=gauges_file)
    notices: list[Notice] = []
    if kind == "arithmetic":
        forbid_options(
            {
                "polygon_areas_km2": polygon_areas_km2,
                "target_x": target_x,
                "target_y": target_y,
                "grid_x": grid_x,
                "grid_y": grid_y,
                "power": power,
                "max_distance": max_distance,
            },
            context="method is 'arithmetic'",
        )
        return OperationOutput(
            ArealPrecipitationResult(
                method=kind,
                areal_precipitation_mm=arithmetic_mean(points),
                n_stations=len(points),
            )
        )
    if kind == "thiessen":
        forbid_options(
            {
                "target_x": target_x,
                "target_y": target_y,
                "grid_x": grid_x,
                "grid_y": grid_y,
                "power": power,
                "max_distance": max_distance,
            },
            context="method is 'thiessen'",
        )
        areas = _areas_by_station(
            require_option(
                "polygon_areas_km2", polygon_areas_km2, when="method is 'thiessen'"
            )
        )
        polygons = thiessen_polygons(points, areas)
        skipped = [
            gauge.station_id for gauge in points if gauge.station_id not in areas
        ]
        if skipped:
            notices.append(notice("stations_without_polygon", stations=skipped))
        return OperationOutput(
            ArealPrecipitationResult(
                method=kind,
                areal_precipitation_mm=polygons.areal_precipitation_mm,
                n_stations=len(points),
                station_weights=polygons.station_weights,
                station_contributions_mm=polygons.station_contributions_mm,
            ),
            notices,
        )
    forbid_options(
        {"polygon_areas_km2": polygon_areas_km2},
        context="method is 'idw'",
        hint="polygon_areas_km2 belongs to method 'thiessen'.",
    )
    exponent = 2.0 if power is None else power
    chosen = select_group(
        {
            "target_x": target_x,
            "target_y": target_y,
            "grid_x": grid_x,
            "grid_y": grid_y,
            "max_distance": max_distance,
        },
        {"point": ("target_x", "target_y"), "grid": ("grid_x", "grid_y")},
        extra={"max_distance": "point"},
    )
    if chosen == "grid":
        assert grid_x is not None and grid_y is not None
        distances = len(points) * len(grid_x)
        check_work(
            "grid_x", distances, _MAX_DISTANCES, "distances of gauges to grid points"
        )
        mean = areal_precipitation_idw(
            points, np.asarray(grid_x, dtype=np.float64), np.asarray(grid_y), exponent
        )
        return OperationOutput(
            ArealPrecipitationResult(
                method=kind,
                areal_precipitation_mm=mean,
                n_stations=len(points),
                power=exponent,
                n_grid_points=len(grid_x),
            )
        )
    assert target_x is not None and target_y is not None
    interpolated = inverse_distance_weighting(
        points, target_x, target_y, power=exponent, max_distance=max_distance
    )
    return OperationOutput(
        ArealPrecipitationResult(
            method=kind,
            areal_precipitation_mm=interpolated.areal_precipitation_mm,
            n_stations=len(points),
            station_weights=interpolated.station_weights,
            power=interpolated.power,
        )
    )
