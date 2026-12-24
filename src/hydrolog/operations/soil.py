"""Operations of the group ``soil``: soil texture and Hydrologic Soil Groups (HSG).

The USDA texture class and HSG of one soil sample, HSG GeoTIFFs from clay, sand and
silt rasters, and area statistics of HSG rasters (:mod:`hydrolog.soil`). The raster
operations need the extra ``hydrolog[raster]``. The functions are re-exported by
:mod:`hydrolog.operations`.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from szkarpawa import (
    JsonResultMixin,
    Notice,
    OperationOutput,
    cite,
    conflict_error,
    plan_output,
    plan_outputs,
)

from hydrolog._attribution import lines_of_kartograf
from hydrolog._former_names import REMOVED_IN, takes_former_names
from hydrolog.catalog.notices import notice
from hydrolog.operations._common import option_error, option_names
from hydrolog.soil import (
    HSG_CODES,
    TEXTURE_CLASSES,
    HsgRasterResult,
    HsgStatistics,
    classify_usda_texture,
    hsg_from_rasters,
    hsg_statistics,
    texture_to_hsg,
)

__all__ = ["SoilTextureResult", "soil_hsg", "soil_hsg_stats", "soil_texture"]

_WHOLES = (100.0, 1000.0)
"""Sum of clay, sand and silt in percent and in g/kg."""
_SUM_TOLERANCE = 0.05
"""Relative departure of the sum from a whole that rounded amounts may show."""


@dataclass
class SoilTextureResult(JsonResultMixin):
    """USDA texture class and Hydrologic Soil Group of a soil sample.

    Attributes
    ----------
    texture_class : str
        USDA texture class (``"sand"``, ``"loamy_sand"``, ``"sandy_loam"``,
        ``"loam"``, ``"silt_loam"``, ``"silt"``, ``"sandy_clay_loam"``,
        ``"clay_loam"``, ``"silty_clay_loam"``, ``"sandy_clay"``, ``"silty_clay"``
        or ``"clay"``).
    texture_code : int
        Code of the class, 1-12 (the order above).
    hsg : str
        Hydrologic Soil Group ``"A"``, ``"B"``, ``"C"`` or ``"D"``.
    hsg_code : int
        Raster code of the group: 1 for A ... 4 for D.
    """

    texture_class: str
    texture_code: int
    hsg: str
    hsg_code: int


def soil_texture(*, clay: float, sand: float, silt: float) -> SoilTextureResult:
    """USDA texture class and Hydrologic Soil Group (``soil texture``).

    Classifies the sample with the USDA texture triangle
    (:func:`hydrolog.soil.classify_usda_texture`, spec ``usda_texture``) and maps the
    class to its Hydrologic Soil Group (:func:`hydrolog.soil.texture_to_hsg`, spec
    ``texture_hsg``: the group NEH 630 ch. 7 gives the saturated conductivity of the
    class in a deep soil; stricter than TR-55's for sandy loam, loam and silt loam,
    milder for clay loam and silty clay loam).

    Parameters
    ----------
    clay, sand, silt : float
        Amounts of the three fractions, not negative, all in percent or all in g/kg:
        their sum lies within 5 % of 100 or of 1000 (laboratory results are rounded).
        Another sum means amounts in different units or a missing fraction.

    Returns
    -------
    SoilTextureResult
        Texture class and code, HSG letter and code.

    Raises
    ------
    InvalidParameterError
        If an amount is not a finite number or is negative (``details.reason``
        ``outside_physical_range``), or all three are zero (no soil data:
        ``precondition_failed``, ``details.constraint`` ``positive_total``), or their
        sum is neither about 100 nor about 1000 (``texture_sum``, ``details.sum``).
    """
    name = classify_usda_texture(clay=clay, sand=sand, silt=silt)
    total = float(clay) + float(sand) + float(silt)
    if not any(abs(total - whole) <= _SUM_TOLERANCE * whole for whole in _WHOLES):
        raise option_error(
            "clay",
            "texture_sum",
            "clay, sand and silt must sum to about 100 (percent) or 1000 (g/kg), "
            f"within {_SUM_TOLERANCE:.0%}; they sum to {total:g}",
            hint="Give the three amounts in one unit, percent or g/kg.",
            options=["clay", "sand", "silt"],
            sum=total,
        )
    group = texture_to_hsg(name)
    return SoilTextureResult(
        texture_class=name,
        texture_code=TEXTURE_CLASSES[name],
        hsg=group,
        hsg_code=HSG_CODES[group],
    )


@takes_former_names("soil hsg")
def soil_hsg(
    *,
    clay_file: str | os.PathLike[str],
    sand_file: str | os.PathLike[str],
    silt_file: str | os.PathLike[str],
    output: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> OperationOutput:
    """HSG GeoTIFF from clay, sand and silt rasters (``soil hsg``).

    Classifies every cell with the USDA texture triangle and the texture to HSG table
    and writes a single-band ``uint8`` GeoTIFF (Deflate, nodata 0; 1-4 are the groups
    A-D) on the grid of the inputs (:func:`hydrolog.soil.hsg_from_rasters`). Needs the
    extra ``hydrolog[raster]``. The lines of an input that Kartograf wrote are carried
    into the result (:func:`hydrolog._attribution.lines_of_kartograf`): SG for
    SoilGrids (Nogat DEV-20.10) and any ``attribution`` or ``terms_notice`` of its
    sidecar ``<raster>.meta.json``.

    Parameters
    ----------
    clay_file, sand_file, silt_file : str or os.PathLike
        Rasters of the clay, sand and silt amounts (any unit shared by the three, e.g.
        the g/kg of SoilGrids) on one grid (same CRS, transform and shape).
    output : str or os.PathLike
        HSG GeoTIFF to write; missing directories are created. An existing file is
        replaced only with ``force``.
    force : bool, optional
        Replace an existing ``output`` file, by default ``False``.
    check : bool, optional
        Plan without effects: return the ``hydrolog-plan/1`` document of the target
        and write nothing.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.soil.HsgRasterResult`; the written file is
        listed in ``files``; ``attribution`` holds the lines of the inputs. With
        ``check`` the result is the plan.

    Raises
    ------
    MissingDependencyError
        If ``rasterio`` or ``pyproj`` is not installed.
    NotFoundError
        If an input raster does not exist.
    InputDataError
        If an input cannot be read, has no CRS, the grids differ or an amount is
        invalid.
    InvalidParameterError
        If ``output`` is one of the inputs.
    ConflictError
        If ``output`` exists and ``force`` is not given (``details.reason``
        ``output_exists``).
    OutputError
        If the output cannot be written.
    """
    plan = plan_outputs({"output": output}, force=force)
    if check:
        return plan_output(plan, tool="hydrolog")
    if (error := conflict_error(plan)) is not None:
        raise error
    result: HsgRasterResult = hsg_from_rasters(
        Path(os.fspath(clay_file)),
        Path(os.fspath(sand_file)),
        Path(os.fspath(silt_file)),
        Path(os.fspath(output)),
    )
    for path in (clay_file, sand_file, silt_file):
        cite(lines_of_kartograf(path))
    return OperationOutput(result, files=(result.output_path,), replaced=plan.replaced)


@takes_former_names("soil hsg-stats")
def soil_hsg_stats(
    *,
    hsg_file: str | os.PathLike[str],
    bbox: Sequence[float] | None = None,
    crs: str | None = None,
) -> OperationOutput:
    """Area statistics of an HSG raster (``soil hsg-stats``).

    Count, area [m2, ha] and percent of every group A-D and of the no-data class
    (:func:`hydrolog.soil.hsg_statistics`), optionally inside a bounding box (cells cut
    by its edges count with their share). The areas are true areas on the ellipsoid,
    whatever the projection of the raster. Needs the extra ``hydrolog[raster]``.

    Parameters
    ----------
    hsg_file : str or os.PathLike
        HSG GeoTIFF: codes 1-4 for A-D, 0 for no data.
    bbox : sequence of float, optional
        Area of interest ``(min_x, min_y, max_x, max_y)``; x is easting or longitude,
        y is northing or latitude. Default: the whole raster.
    crs : str, optional
        CRS of ``bbox`` (e.g. ``"EPSG:2180"``), to be given with it. Without it, until
        :data:`~hydrolog._former_names.REMOVED_IN`, ``bbox`` is in the CRS of the
        raster, with the notice ``crs_assumed``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.soil.HsgStatistics`; a notice reports a
        ``bbox`` that does not overlap the raster (all areas are then zero), another a
        ``bbox`` without ``crs``.

    Raises
    ------
    MissingDependencyError
        If ``rasterio`` or ``pyproj`` is not installed.
    NotFoundError
        If ``hsg_file`` does not exist.
    InputDataError
        If the file cannot be read or is not an HSG raster, or its CRS gives its cells
        no true area (``details.reason`` ``no_true_area``; a raster without a CRS).
    InvalidParameterError
        If ``bbox`` or ``crs`` is invalid, or ``crs`` is given without ``bbox``.
    """
    with option_names({"bbox_crs": "crs"}):
        result: HsgStatistics = hsg_statistics(
            Path(os.fspath(hsg_file)), bbox=bbox, bbox_crs=crs
        )
    notices: list[Notice] = []
    if bbox is not None and crs is None:
        notices.append(notice("crs_assumed", removed_in=REMOVED_IN))
    if bbox is not None and result.total_area_m2 == 0:
        notices.append(notice("empty_area"))
    return OperationOutput(result, notices)
