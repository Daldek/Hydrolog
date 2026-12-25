"""Operations of the group ``report``: the Markdown calculation report.

``report generate`` runs the design hydrograph of :mod:`hydrolog.operations.hydrograph`
(:func:`~hydrolog.operations.hydrograph.compute_hydrograph`: the same inputs as
``hydrograph generate``) and documents the whole calculation with
:class:`~hydrolog.reports.HydrologyReportGenerator`. The function is re-exported by
:mod:`hydrolog.operations`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from szkarpawa import (
    AttributionLike,
    JsonResultMixin,
    Notice,
    OperationOutput,
    atomic_output,
    capture_warnings,
    conflict_error,
    current_attribution,
    plan_output,
    plan_outputs,
    refuse_input_as_output,
)

from hydrolog._field_names import PresentName
from hydrolog._former_names import takes_former_names
from hydrolog._warnings import UnknownHyetographType
from hydrolog.exceptions import InvalidParameterError, OutputError
from hydrolog.morphometry.watershed_params import WatershedParameters
from hydrolog.operations.hydrograph import (
    HydrographRun,
    NashEstimation,
    UhModel,
    compute_hydrograph,
)
from hydrolog.operations.precip import HyetographType
from hydrolog.operations.scs import Amc
from hydrolog.operations.tc import TcMethod
from hydrolog.reports import HydrologyReportGenerator, ReportConfig

__all__ = ["ReportResult", "report_generate"]

_TC_GIVEN_LABEL = "wartość zadana"
_SERIES_LABEL = "opad zadany szeregiem"
_SECTION_PREFIX = "## "
_SOURCES_TITLE = "Źródła danych"
"""The closing section of the providers' lines (Nogat DEV-20.5, ADR-0028)."""


@dataclass
class ReportResult(JsonResultMixin):
    """The report and the key numbers it documents.

    Attributes
    ----------
    output_path : str or None
        Absolute path of the Markdown file; ``None`` when no ``output`` was given.
    size_bytes : int
        Size of the report, its UTF-8 text [bytes].
    sections : list of str
        Titles of the sections of the report, in order.
    watershed_name : str
        Name used in the report header.
    peak_discharge_m3s : float
        Peak discharge of the hydrograph [m3/s].
    time_to_peak_min : float
        Time of the peak from the start of the precipitation [min].
    total_volume_m3 : float
        Direct runoff volume [m3].
    total_precipitation_mm : float
        Total precipitation [mm].
    total_effective_mm : float
        Total effective precipitation [mm].
    runoff_coefficient : float
        Effective over total precipitation [-].
    cn_used : float
        Curve Number used in the computation (after the AMC adjustment).
    markdown : str or None
        Without ``output``: the whole report, the text the file would hold; ``None``
        when it is written to ``output``.
    """

    output_path: str | None
    size_bytes: int
    sections: list[str]
    watershed_name: str
    peak_discharge_m3s: float
    time_to_peak_min: float
    total_volume_m3: float
    total_precipitation_mm: float
    total_effective_mm: float
    runoff_coefficient: float
    cn_used: float
    markdown: str | None = None

    peak_discharge_m3_per_s = PresentName("peak_discharge_m3s")


# --- inputs of the report generator ---------------------------------------------------


def _watershed_params(parameters: WatershedParameters) -> dict[str, Any]:
    """Build the watershed section inputs of the report generator.

    Only the keys of ``generate_watershed_section`` that the generator can pass on
    (the area and the CN are passed separately), and only those the watershed has
    the fields for: the width needs the length, the relief both elevations and the
    shape indicators the perimeter and the length.
    """
    has_length = parameters.length_km is not None
    has_relief = (
        parameters.elevation_min_m is not None
        and parameters.elevation_max_m is not None
    )
    values: dict[str, Any] = {
        "name": parameters.name,
        "perimeter_km": parameters.perimeter_km,
        "length_km": parameters.length_km,
        "width_km": parameters.width_km if has_length else None,
        "elevation_min_m": parameters.elevation_min_m,
        "elevation_max_m": parameters.elevation_max_m,
        "elevation_mean_m": parameters.elevation_mean_m,
        "relief_m": parameters.relief_m if has_relief else None,
        "mean_slope_percent": (
            None
            if parameters.mean_slope_m_per_m is None
            else parameters.mean_slope_m_per_m * 100.0
        ),
        "channel_length_km": parameters.channel_length_km,
        "channel_slope_m_per_m": parameters.channel_slope_m_per_m,
        "flow_path_length_km": parameters.flow_path_length_km,
        "flow_path_slope_m_per_m": parameters.flow_path_slope_m_per_m,
        "flow_path_equal_area_slope_m_per_m": (
            parameters.flow_path_equal_area_slope_m_per_m
        ),
    }
    if has_length and parameters.perimeter_km is not None:
        indicators = parameters.to_geometry().get_shape_indicators()
        values.update(
            form_factor=indicators.form_factor,
            compactness=indicators.compactness_coefficient,
            circularity=indicators.circularity_ratio,
            elongation=indicators.elongation_ratio,
        )
    return {key: value for key, value in values.items() if value is not None}


def _uh_params(run: HydrographRun) -> dict[str, Any]:
    """Collect what the report needs of the unit hydrograph model besides its result.

    The values of the model (Nash n and K, Clark R and tc, Snyder Ct and Cp, the
    SCS lag time) are read by the report from the unit hydrograph the hydrograph was
    computed with; the Snyder stream lengths and the steps of Lutz's estimation of
    Nash's n and K (``nash_estimation``) are not part of that result.
    """
    if run.uh_model == "snyder":
        return {
            key: run.uh_params[key] for key in ("L_km", "Lc_km") if key in run.uh_params
        }
    if run.lutz is not None:
        lutz = run.lutz
        return {
            "estimation_method": "from_lutz",
            "L_km": lutz.L_km,
            "Lc_km": lutz.Lc_km,
            "slope": lutz.slope,
            "manning_n": lutz.manning_n,
            "urban_pct": lutz.urban_pct,
            "forest_pct": lutz.forest_pct,
            "P1": lutz.P1,
            "tp_hours": lutz.tp_hours,
            "up_per_hour": lutz.up_per_hour,
            "f_N": lutz.f_N_target,
        }
    return {}


def _tc_inputs(run: HydrographRun) -> dict[str, Any] | None:
    """Collect the arguments the time of concentration method was fed with.

    Under the names the report section reads (``TcResult.parameters`` already uses
    them; the NRCS slope is given in percent there). ``None`` when the time of
    concentration was given as a value: there is no formula to show.
    """
    if run.tc_parameters is None:
        return None
    inputs: dict[str, Any] = dict(run.tc_parameters)
    if run.tc_method == "nrcs":
        inputs["slope_percent"] = inputs.pop("slope_m_per_m") * 100.0
    if "cn" in inputs:
        inputs["cn"] = _curve_number(inputs["cn"])
    return inputs


def _curve_number(cn: float) -> Any:
    """Format the CN as the report prints it: an integer without a trailing ``.0``.

    The report generator is typed for integer curve numbers; a weighted (fractional)
    CN is passed on as it is.
    """
    return int(cn) if float(cn).is_integer() else cn


def _with_sources(content: str, attribution: AttributionLike) -> str:
    """Return the report with the closing section of the providers' lines.

    Each attribution line, then each line of the terms notice, verbatim as an item of
    a list, under the title :data:`_SOURCES_TITLE`, after the last section; the
    report is unchanged without lines.
    """
    if not attribution:
        return content
    blocks = [content.rstrip("\n"), f"{_SECTION_PREFIX}{_SOURCES_TITLE}"]
    for lines in (attribution.lines, attribution.terms_notice):
        if lines:
            blocks.append("\n".join(f"- {line}" for line in lines))
    return "\n\n".join(blocks) + "\n"


def _write(content: str, output: Path) -> None:
    """Write the report atomically (written aside, then renamed)."""
    try:
        with atomic_output(output) as temporary:
            temporary.write_text(content, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise OutputError(
            f"Cannot write the report {output}: {exc}",
            details={"path": str(output), "reason": "output_unwritable"},
        ) from exc


# --- operation ------------------------------------------------------------------------


@takes_former_names("report generate")
def report_generate(
    *,
    output: str | os.PathLike[str] | None = None,
    watershed_name: str | None = None,
    watershed: dict[str, Any] | None = None,
    watershed_file: str | None = None,
    area_km2: float | None = None,
    cn: float | None = None,
    tc_min: float | None = None,
    tc_method: TcMethod | None = None,
    ia_coefficient: float = 0.2,
    amc: Amc = "II",
    hyetograph_type: HyetographType | None = None,
    total_mm: float | None = None,
    duration_min: float | None = None,
    alpha: float | None = None,
    beta: float | None = None,
    peak_position: float | None = None,
    depth_duration_mm: dict[str, Any] | None = None,
    depth_duration_file: str | None = None,
    depths_mm: list[float] | None = None,
    input_file: str | None = None,
    value_column: str | None = None,
    timestep_min: float | None = None,
    uh_model: UhModel = "scs",
    nash_n: float | None = None,
    nash_k_min: float | None = None,
    nash_estimation: NashEstimation | None = None,
    clark_r_min: float | None = None,
    clark_r_tc_ratio: float | None = None,
    snyder_length_km: float | None = None,
    snyder_centroid_length_km: float | None = None,
    snyder_ct: float | None = None,
    snyder_cp: float | None = None,
    attribution: list[str] | None = None,
    include_formulas: bool = True,
    include_tables: bool = True,
    max_table_rows: int = 50,
    force: bool = False,
    check: bool = False,
) -> OperationOutput:
    """Markdown calculation report of a design hydrograph (``report generate``).

    Computes the design hydrograph exactly as ``hydrograph generate`` does (the
    parameters from ``watershed`` to ``attribution`` are those of
    :func:`hydrolog.operations.hydrograph.hydrograph_generate`) and writes the
    calculation report to ``output``, or returns its text without it
    (:class:`hydrolog.reports.HydrologyReportGenerator`): header,
    watershed parameters (when a watershed is given), time of concentration,
    hyetograph, SCS-CN effective precipitation, unit hydrograph, convolution, result
    characteristics and water balance, with LaTeX formulas and time series tables.
    A report of data of IMGW-PIB or ČHMÚ (the option ``attribution``, an input file
    that carries their lines) ends with the section „Źródła danych”: the lines the
    providers' terms require and the terms notice (ADR-0028).

    The report documents the computation that was performed: the unit hydrograph
    section shows the ordinates and the parameters of the model that was used, the
    initial abstraction formula uses ``ia_coefficient`` and the time of concentration
    section shows the arguments the method was fed with (derived from the watershed).

    Parameters
    ----------
    output : str or os.PathLike, optional
        Markdown file to write; missing directories are created. An existing file is
        replaced only with ``force``. It must not be one of the input files. Without
        it nothing is written and the result carries the report as ``markdown``.
    watershed_name : str, optional
        Name in the report header; default: ``name`` of the watershed, else
        ``"Zlewnia"``.
    watershed : dict, optional
        Watershed parameters as an object (the keys of ``WatershedParameters``).
    watershed_file : str, optional
        JSON file with the watershed parameters, instead of ``watershed``.
    area_km2, cn : float, optional
        Catchment area [km2] and Curve Number (AMC II) when no watershed is given;
        ``cn`` also overrides the CN of a watershed.
    tc_min : float, optional
        Time of concentration [min]; computed from the watershed when omitted.
    tc_method : str, optional
        Method that computes the time of concentration from the watershed
        (``kirpich`` by default).
    ia_coefficient : float, optional
        Initial abstraction coefficient λ (Ia = λ·S), by default 0.2.
    amc : {"I", "II", "III"}, optional
        Antecedent moisture condition, by default ``"II"``.
    hyetograph_type, total_mm, duration_min, alpha, beta, peak_position : optional
        A design hyetograph: its type, total depth [mm], duration [min] and the shape
        parameters of the type.
    depth_duration_mm, depth_duration_file : optional
        The depth-duration curve of an ``euler_ii`` storm, inline or from a file.
    depths_mm, input_file, value_column : optional
        A precipitation series instead of the design hyetograph: depths [mm] per
        step, inline or from a file column.
    timestep_min : float, optional
        Time step of the hyetograph or series [min]; by default the step of the rows
        of ``input_file`` when a column of it gives their times, else 5.
    uh_model : {"scs", "nash", "clark", "snyder"}, optional
        Unit hydrograph model, by default ``"scs"``.
    nash_n, nash_k_min : float, optional
        Nash model: number of reservoirs and storage constant [min].
    nash_estimation : {"lutz"}, optional
        Nash model: estimate n and K from the watershed by Lutz instead of giving
        them; the unit hydrograph section then shows the steps of the estimation.
    clark_r_min, clark_r_tc_ratio : float, optional
        Clark model: storage coefficient [min], or its ratio to the time of
        concentration.
    snyder_length_km, snyder_centroid_length_km, snyder_ct, snyder_cp : float, optional
        Snyder model: stream length and length to the centroid [km] and the
        coefficients Ct and Cp.
    attribution : list of str, optional
        Lines of the providers of the rainfall (ADR-0028), e.g. those of the source
        of ``total_mm``; the report, like the envelope, carries them, with those of
        ``input_file``.
    include_formulas : bool, optional
        Include the LaTeX formulas, by default ``True``.
    include_tables : bool, optional
        Include the time series tables and the shape indicators, by default ``True``.
    max_table_rows : int, optional
        Rows of a table before it is abbreviated, at least 1, by default 50.
    force : bool, optional
        Replace an existing ``output`` file, by default ``False``.
    check : bool, optional
        Plan without effects: return the ``hydrolog-plan/1`` document of the target
        (``write``, ``replace`` or ``conflict``; none without ``output``) and write
        nothing.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`ReportResult`; ``files`` lists the report (none
        without ``output``); the notices are those of the hydrograph computation.
        With ``check`` the result is the plan.

    Raises
    ------
    InvalidParameterError
        If the inputs are invalid (see ``hydrograph generate``), ``max_table_rows``
        is below 1, or ``output`` is an input file.
    NotFoundError, InputDataError
        If an input file does not exist or cannot be read.
    ConflictError
        If ``output`` exists and ``force`` is not given (``details.reason``
        ``output_exists``).
    OutputError
        If the report cannot be written.
    """
    if max_table_rows < 1:
        raise InvalidParameterError(
            f"Option 'max_table_rows': must be >= 1, got {max_table_rows!r}",
            details={
                "option": "max_table_rows",
                "reason": "out_of_range",
                "minimum": 1,
                "value": str(max_table_rows),
            },
        )
    target = None if output is None else Path(os.fspath(output))
    if target is not None:
        refuse_input_as_output(
            target,
            {
                "watershed_file": watershed_file,
                "input_file": input_file,
                "depth_duration_file": depth_duration_file,
            },
            hint="Give another file name for the report.",
        )
    plan = plan_outputs({"output": target}, force=force)
    if check:
        return plan_output(plan, tool="hydrolog")
    if (error := conflict_error(plan)) is not None:
        raise error

    # compute_hydrograph captures warnings itself: it must not run inside our block
    run = compute_hydrograph(
        watershed=watershed,
        watershed_file=watershed_file,
        area_km2=area_km2,
        cn=cn,
        tc_min=tc_min,
        tc_method=tc_method,
        ia_coefficient=ia_coefficient,
        amc=amc,
        hyetograph_type=hyetograph_type,
        total_mm=total_mm,
        duration_min=duration_min,
        alpha=alpha,
        beta=beta,
        peak_position=peak_position,
        depth_duration_mm=depth_duration_mm,
        depth_duration_file=depth_duration_file,
        depths_mm=depths_mm,
        input_file=input_file,
        value_column=value_column,
        timestep_min=timestep_min,
        uh_model=uh_model,
        nash_n=nash_n,
        nash_k_min=nash_k_min,
        nash_estimation=nash_estimation,
        clark_r_min=clark_r_min,
        clark_r_tc_ratio=clark_r_tc_ratio,
        snyder_length_km=snyder_length_km,
        snyder_centroid_length_km=snyder_centroid_length_km,
        snyder_ct=snyder_ct,
        snyder_cp=snyder_cp,
        attribution=attribution,
    )
    catchment = run.watershed
    title = watershed_name or (catchment.name if catchment else None) or "Zlewnia"
    method_label = run.tc_method or _TC_GIVEN_LABEL
    series_given = run.hyetograph_type is None
    generator = HydrologyReportGenerator(
        ReportConfig(
            tc_method=method_label,
            uh_model=run.uh_model,
            hyetograph_type=run.hyetograph_type or _SERIES_LABEL,
            include_formulas=include_formulas,
            include_tables=include_tables,
            max_table_rows=max_table_rows,
        )
    )
    with capture_warnings() as warned:
        content = generator.generate(
            result=run.result,
            hyetograph=run.hyetograph,
            watershed_name=title,
            area_km2=run.area_km2,
            cn_ii=_curve_number(run.cn),
            amc=run.amc,
            tc_min=run.tc_min,
            tc_method=method_label,
            watershed_params=_watershed_params(catchment) if catchment else None,
            uh_params=_uh_params(run),
            ia_coefficient=run.ia_coefficient,
            tc_params=_tc_inputs(run),
        )
    # a given precipitation series has no distribution type: its label is not a warning
    kept: list[Notice] = [
        notice
        for notice in warned
        if not (series_given and notice.code == UnknownHyetographType.code())
    ]
    content = _with_sources(content, current_attribution())
    if target is not None:
        _write(content, target)
    result = run.result
    summary = ReportResult(
        output_path=None if target is None else os.path.abspath(target),
        size_bytes=len(content.encode("utf-8")),
        sections=[
            line[len(_SECTION_PREFIX) :].strip()
            for line in content.splitlines()
            if line.startswith(_SECTION_PREFIX)
        ],
        watershed_name=title,
        peak_discharge_m3s=result.peak_discharge_m3s,
        time_to_peak_min=result.time_to_peak_min,
        total_volume_m3=result.total_volume_m3,
        total_precipitation_mm=result.total_precip_mm,
        total_effective_mm=result.total_effective_mm,
        runoff_coefficient=result.runoff_coefficient,
        cn_used=result.cn_used,
        markdown=content if target is None else None,
    )
    return OperationOutput(
        summary,
        [*run.notices, *kept],
        files=() if target is None else (target,),
        replaced=plan.replaced,
    )
