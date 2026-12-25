"""Operations of the group ``scs``: effective precipitation by SCS-CN.

Computes with :func:`~hydrolog.runoff.scs_cn.runoff_depths` (spec ``scs_cn_runoff``)
and the AMC conversion of :class:`~hydrolog.runoff.SCSCN` (spec ``scs_cn_amc``). The
helpers :func:`to_amc`, :func:`load_precipitation_depths`, :func:`rain_step` and
:func:`ia_coefficient_notices` are shared with ``hydrograph generate``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args

import numpy as np
from numpy.typing import NDArray
from szkarpawa import (
    JsonResultMixin,
    Notice,
    OperationOutput,
    capture_warnings,
    cite,
)

from hydrolog._former_names import takes_former_names
from hydrolog.catalog._columns import Times
from hydrolog.catalog.inputs import load_series
from hydrolog.catalog.notices import notice
from hydrolog.exceptions import InputDataError
from hydrolog.operations._common import (
    check_choice,
    option_error,
    option_names,
    select_group,
)
from hydrolog.runoff import AMC, SCSCN
from hydrolog.runoff.scs_cn import runoff_depths

__all__ = [
    "AMC_CLASSES",
    "DEFAULT_STEP_MIN",
    "Amc",
    "ScsEffectiveResult",
    "ia_coefficient_notices",
    "load_precipitation_depths",
    "rain_step",
    "scs_effective",
    "to_amc",
]

Amc = Literal["I", "II", "III"]
AMC_CLASSES: tuple[str, ...] = get_args(Amc)

_AMC = {"I": AMC.I, "II": AMC.II, "III": AMC.III}
_STANDARD_IA = 0.2
DEFAULT_STEP_MIN = 5.0
"""The time step [min] of a storm when nothing gives another."""


@dataclass
class ScsEffectiveResult(JsonResultMixin):
    """Effective precipitation by SCS-CN.

    Attributes
    ----------
    cn : float
        Curve Number for AMC II as given.
    amc : str
        Antecedent moisture condition used (``"I"``, ``"II"`` or ``"III"``).
    cn_adjusted : float
        CN after the AMC adjustment (an integer for AMC I and III).
    ia_coefficient : float
        Initial abstraction ratio.
    retention_mm : float
        Maximum retention S [mm].
    initial_abstraction_mm : float
        Initial abstraction Ia [mm].
    total_precipitation_mm : float
        Total precipitation [mm] (sum of the series).
    total_effective_mm : float
        Total effective precipitation [mm].
    runoff_coefficient : float
        ``total_effective_mm / total_precipitation_mm`` (0 without precipitation).
    effective_mm : numpy.ndarray or None
        Effective precipitation of each step [mm]; ``None`` for a total.
    """

    cn: float
    amc: str
    cn_adjusted: float
    ia_coefficient: float
    retention_mm: float
    initial_abstraction_mm: float
    total_precipitation_mm: float
    total_effective_mm: float
    runoff_coefficient: float
    effective_mm: NDArray[np.float64] | None = None


def to_amc(amc: str) -> AMC:
    """Convert ``"I"``, ``"II"`` or ``"III"`` to :class:`~hydrolog.runoff.AMC`.

    Parameters
    ----------
    amc : str
        Antecedent moisture condition.

    Returns
    -------
    AMC
        The enum member.

    Raises
    ------
    InvalidParameterError
        If ``amc`` is not one of :data:`AMC_CLASSES`.
    """
    return _AMC[check_choice("amc", amc, AMC_CLASSES)]


def ia_coefficient_notices(ia_coefficient: float) -> list[Notice]:
    """Notice for an initial abstraction ratio other than the standard 0.2.

    Parameters
    ----------
    ia_coefficient : float
        Initial abstraction ratio.

    Returns
    -------
    list of Notice
        One info notice when the ratio differs from 0.2 (the standard CN tables
        are calibrated for it), else empty.
    """
    if ia_coefficient == _STANDARD_IA:
        return []
    return [notice("ia_coefficient_nonstandard", ia_coefficient=ia_coefficient)]


def load_precipitation_depths(
    *,
    depths_mm: list[float] | None,
    input_file: str | None,
    value_column: str | None,
) -> tuple[NDArray[np.float64], Times | None, list[Notice]]:
    """Precipitation depths per step from inline values or a file.

    The depths of a file are in mm: converted from the unit their column declares
    (``P [cm]``), refused in a unit that is not one of length (``details.reason``
    ``unit_mismatch``), taken as mm with the warning ``unit_assumed`` when the column
    declares none (a column named ``…_mm`` declares mm).

    Parameters
    ----------
    depths_mm : list of float, optional
        Inline depths [mm].
    input_file : str, optional
        CSV or JSON file (see :func:`hydrolog.catalog.inputs.load_series`).
    value_column : str, optional
        Column of ``input_file`` holding the depths.

    Returns
    -------
    numpy.ndarray
        Depths [mm], one per step.
    Times or None
        The times of the rows of ``input_file``, when a column gives them
        (:meth:`hydrolog.catalog.inputs.Table.times_of_rows`); see :func:`rain_step`.
    list of Notice
        The warning ``unit_assumed`` of a column without a unit.

    Raises
    ------
    InvalidParameterError
        If neither or both sources are given, an inline value is missing or
        negative, or the column's unit is not one of length.
    InputDataError
        If the file is malformed, holds a missing or negative value, or a row
        earlier than the one before it (``details.reason`` ``times_not_increasing``).
    NotFoundError
        If ``input_file`` does not exist.
    """
    with option_names({"values": "depths_mm"}):
        series = load_series(
            values=depths_mm,
            input_file=input_file,
            value_column=value_column,
            unit="mm",
            inline_unit="mm",
            with_times=True,
        )
    depths = series.values
    for problem, mask in (
        ("missing_value", np.isnan(depths)),
        ("negative_value", depths < 0),
    ):
        if mask.any():
            row = int(np.flatnonzero(mask)[0]) + 1
            what = "is missing" if problem == "missing_value" else "is negative"
            message = f"precipitation value in row {row} {what}"
            if series.source == "inline":
                raise option_error(
                    "depths_mm",
                    problem,
                    f"Option 'depths_mm': {message}",
                    index=row - 1,
                )
            raise InputDataError(
                f"{series.source}: {message}",
                details={
                    "path": str(series.source),
                    "reason": problem,
                    "row": row,
                },
            )
    if series.times is not None:
        column, times = series.times
        back = np.flatnonzero(np.diff(times) < 0)
        if back.size:
            row = int(back[0]) + 2
            raise InputDataError(
                f"{series.source}: row {row} is earlier than the row before it "
                f"(column {column!r})",
                details={
                    "path": str(series.source),
                    "reason": "times_not_increasing",
                    "row": row,
                    "column": column,
                },
                hint="Sort the rows by time, the oldest first.",
            )
    return depths, series.times, series.unit_notices()


def rain_step(
    timestep_min: float | None, times: Times | None
) -> tuple[float, list[Notice]]:
    """Choose the time step of a precipitation series and tell what the file says.

    A step that is given is used. Without one it is the step of the file's rows (their
    median step, one that occurs in the file), and 5 min when the depths have no times.

    Parameters
    ----------
    timestep_min : float or None
        The step given [min].
    times : Times or None
        The times of the rows, not decreasing.

    Returns
    -------
    float
        The step [min].
    list of Notice
        ``timestep_assumed`` when 5 min were taken for want of a time;
        ``step_not_of_the_file`` when the rows are not all as far apart as the step;
        ``step_of_the_file`` when they are and the step was read from them and is not
        the default.
    """
    used = DEFAULT_STEP_MIN if timestep_min is None else timestep_min
    if times is None or len(times.minutes) < 2:
        if timestep_min is None:
            return used, [notice("timestep_assumed", timestep_min=used)]
        return used, []
    column, minutes = times
    steps = np.sort(np.diff(minutes))
    # times in hours or days are rounded: 0.333333 h is 20 min
    file_step = round(float(steps[(len(steps) - 1) // 2]), 3)
    if timestep_min is None:
        if file_step <= 0:  # most rows have the time of the one before them
            return used, [notice("timestep_assumed", timestep_min=used)]
        used = file_step
    if not np.allclose(steps, used, rtol=1e-3, atol=1e-3):
        return used, [
            notice(
                "step_not_of_the_file",
                column=column,
                file_step_min=file_step,
                timestep_min=float(used),
            )
        ]
    if timestep_min is None and used != DEFAULT_STEP_MIN:
        return used, [notice("step_of_the_file", column=column, timestep_min=used)]
    return used, []


@takes_former_names("scs effective")
def scs_effective(
    *,
    cn: float,
    precipitation_mm: float | None = None,
    depths_mm: list[float] | None = None,
    input_file: str | None = None,
    value_column: str | None = None,
    amc: Amc = "II",
    ia_coefficient: float = 0.2,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Effective precipitation by the SCS-CN method (``scs effective``).

    Give exactly one of ``precipitation_mm``, ``depths_mm`` and ``input_file``.

    Parameters
    ----------
    cn : float
        Curve Number for AMC II, 1-100 (fractional values are accepted).
    precipitation_mm : float, optional
        Total precipitation [mm], >= 0.
    depths_mm : list of float, optional
        Precipitation depths per time step [mm], each >= 0.
    input_file : str, optional
        CSV or JSON file with the depths per step.
    value_column : str, optional
        Column of ``input_file`` with the depths.
    amc : {"I", "II", "III"}, optional
        Antecedent moisture condition, by default ``"II"``.
    ia_coefficient : float, optional
        Initial abstraction ratio, 0 < ratio <= 1, by default 0.2.
    attribution : list of str, optional
        Lines of the providers of the precipitation (ADR-0028); the envelope carries
        them, with those of ``input_file``.

    Returns
    -------
    OperationOutput
        :class:`ScsEffectiveResult`, an info notice when ``ia_coefficient`` is
        not the standard 0.2, and an ``outside_applicability`` notice for a ``cn``
        outside the applicability of the formulas (``docs/FORMULAS.md``): method
        ``scs_cn_amc`` for AMC I or III outside 55-95, method ``scs_cn_runoff`` for
        the CN of the computation below 40 (TR-55).

    Raises
    ------
    InvalidParameterError
        If the precipitation source is ambiguous or missing, ``cn`` or
        ``ia_coefficient`` is out of range, or an inline value is missing or
        negative.
    InputDataError
        If ``input_file`` is malformed or holds a missing or negative value.
    NotFoundError
        If ``input_file`` does not exist.
    """
    cite(attribution)
    select_group(
        {
            "precipitation_mm": precipitation_mm,
            "depths_mm": depths_mm,
            "input_file": input_file,
            "value_column": value_column,
        },
        {
            "total": ("precipitation_mm",),
            "steps": ("depths_mm",),
            "file": ("input_file",),
        },
        extra={"value_column": "file"},
    )
    moisture = to_amc(amc)
    storm: list[float] | NDArray[np.float64]
    read: list[Notice] = []
    if precipitation_mm is not None:
        storm = [precipitation_mm]
        total = float(precipitation_mm)
    else:
        storm, _, read = load_precipitation_depths(
            depths_mm=depths_mm, input_file=input_file, value_column=value_column
        )
        total = float(np.sum(storm))
    with capture_warnings() as warned:
        calculator = SCSCN(cn=cn, ia_coefficient=ia_coefficient)
        cn_adjusted = calculator.adjust_cn_for_amc(moisture)
        outcome = runoff_depths(storm, cn_adjusted, ia_coefficient)
    result = ScsEffectiveResult(
        cn=float(cn),
        amc=amc,
        cn_adjusted=cn_adjusted,
        ia_coefficient=ia_coefficient,
        retention_mm=outcome.retention_mm,
        initial_abstraction_mm=outcome.initial_abstraction_mm,
        total_precipitation_mm=total,
        total_effective_mm=outcome.total_effective_mm,
        runoff_coefficient=outcome.runoff_coefficient,
        effective_mm=None if precipitation_mm is not None else outcome.effective_mm,
    )
    return OperationOutput(
        result, [*read, *warned, *ia_coefficient_notices(ia_coefficient)]
    )
