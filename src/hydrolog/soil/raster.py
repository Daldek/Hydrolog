"""GeoTIFF input and output of the HSG computation (extra ``hydrolog[raster]``).

Builds an HSG GeoTIFF from clay, sand and silt rasters and summarises an HSG
GeoTIFF as areas per Hydrologic Soil Group. The classification itself is
:func:`hydrolog.soil.hsg.classify_hsg`; this module only reads and writes rasters.

Ported from Kartograf 0.8.0 (``kartograf.hydrology.hsg``, Kartograf ADR-025) without
its download, version store and reprojection logic: the three inputs must already
share one grid (see :func:`hsg_from_rasters`).

``rasterio`` and ``pyproj`` are imported lazily, so importing this module needs
neither; the functions raise :class:`~hydrolog.exceptions.MissingDependencyError`
when the extra ``raster`` is not installed; its hint is the command that installs it.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from szkarpawa import JsonResultMixin, atomic_output, is_same_file

from hydrolog._install import install_command
from hydrolog.exceptions import (
    InputDataError,
    InvalidParameterError,
    MissingDependencyError,
    NotFoundError,
    OutputError,
)
from hydrolog.soil.hsg import (
    HSG_CODES,
    HsgStatistics,
    _checked_codes,
    _class_sums,
    _statistics_of_sums,
    classify_hsg,
)

__all__ = ["HsgRasterResult", "hsg_from_rasters", "hsg_statistics"]

# Statistics area: where the bbox is not along the cells, each cell is cut into
# _SUBCELLS x _SUBCELLS parts to measure its share inside (in steps of 1 % of a cell).
_SUBCELLS = 10
# A bbox edge this close to a cell's edge lies on it [cells]: the last digits of metres.
_ON_EDGE = 1e-9
# Upper bound of the sub-cell mask of one block of rows [pixels]; the bbox window is
# processed in blocks so that a large raster does not need one huge mask.
_MAX_BLOCK_SUBCELLS = 50_000_000
# The areal scale of a projection is measured on squares of the plane of this side [m],
# at nodes at most this far apart [m], and is bilinear between them: the areas are
# within 1e-5 of those on the ellipsoid. The last digit of a longitude or a latitude is
# some 1e-9 m, so the area of a square of 1 km is known to 1e-11 only and differs from
# one machine to another; that of a square of 10 km is known to 1e-12.
_SCALE_SQUARE_M = 10_000.0
_SCALE_STEP_M = 10_000.0
# Cells whose areas and codes are held at once.
_MAX_BLOCK_CELLS = 4_000_000
# Semi-major axis of WGS 84 [m]; the ellipsoids of the Earth lie within the tolerance.
_EARTH_A_M = 6_378_137.0
_EARTH_TOLERANCE = 0.01
# Points per edge of the densified bbox outline.
_EDGE_POINTS = 64

_NODATA_CODE = 0

HSG_RASTER_SCHEMA = "hydrolog-hsg-raster/1"
"""Schema of the HSG raster, in the tag ``hydrolog_schema`` of its dataset (Nogat
DAT-6.4; the form is in docs/USAGE.md)."""
_SAME_GRID_HINT = (
    "Resample the three rasters onto one grid (same CRS, extent and cell size), "
    "e.g. with gdalwarp."
)


@dataclass
class HsgRasterResult(JsonResultMixin):
    """
    Result of :func:`hsg_from_rasters`.

    Attributes
    ----------
    output_path : Path
        The HSG GeoTIFF that was written.
    shape : tuple[int, int]
        Raster size as ``(rows, columns)``.
    crs : str
        Coordinate reference system of the raster (``"EPSG:2180"`` or WKT).
    counts : dict[str, int]
        Number of cells per class: ``"A"``, ``"B"``, ``"C"``, ``"D"`` and
        ``"nodata"`` (class 0).
    """

    output_path: Path
    shape: tuple[int, int]
    crs: str
    counts: dict[str, int]


@dataclass(frozen=True)
class _Grid:
    """Shape, CRS and affine transform of a raster."""

    shape: tuple[int, int]
    crs: Any
    transform: Any


def _import_raster_libs() -> tuple[Any, Any]:
    """Import ``rasterio`` and ``pyproj``.

    Raises
    ------
    MissingDependencyError
        If the ``raster`` extra is not installed.
    """
    try:
        import pyproj
        import rasterio  # type: ignore[import-untyped]
    except ImportError as exc:
        raise MissingDependencyError(
            "HSG rasters need the optional packages rasterio and pyproj "
            "(extra 'raster')",
            hint=install_command("raster"),
            details={"extra": "raster", "package": exc.name},
        ) from exc
    return rasterio, pyproj


def _open_raster(rasterio: Any, path: Path, label: str) -> Any:
    """Open a raster for reading.

    Raises
    ------
    NotFoundError
        If ``path`` does not exist.
    InputDataError
        If GDAL cannot read it as a raster.
    """
    if not path.exists():
        raise NotFoundError(
            f"The {label} raster does not exist: {path}",
            details={"path": str(path), "reason": "path_missing", "layer": label},
        )
    try:
        return rasterio.open(path)
    except rasterio.errors.RasterioError as exc:
        raise InputDataError(
            f"Cannot read the {label} raster {path}: {exc}",
            details={"path": str(path), "layer": label},
        ) from exc


def _grid_of(src: Any, path: Path, label: str) -> _Grid:
    """Grid of an open raster; a raster without a CRS is rejected."""
    if src.crs is None:
        raise InputDataError(
            f"The {label} raster {path} has no coordinate reference system",
            hint="Assign the CRS to the raster first (e.g. with gdal_edit.py -a_srs).",
            details={"path": str(path), "layer": label},
        )
    return _Grid((int(src.height), int(src.width)), src.crs, src.transform)


def _read_band(
    rasterio: Any,
    src: Any,
    path: Path,
    label: str,
    window: tuple[tuple[int, int], tuple[int, int]] | None = None,
) -> NDArray[Any]:
    """First band of an open raster, or of the window ``((row0, row1), (col0, col1))``.

    Raises
    ------
    InputDataError
        If the data cannot be read (e.g. a truncated file).
    """
    try:
        band: NDArray[Any] = src.read(1, window=window)
    except rasterio.errors.RasterioError as exc:
        raise InputDataError(
            f"Cannot read the data of the {label} raster {path}: {exc}",
            hint="The file may be truncated or corrupted.",
            details={"path": str(path), "layer": label},
        ) from exc
    return band


def _same_transform(first: Any, second: Any) -> bool:
    """Whether two affine transforms agree within a millionth of a cell."""
    tolerance = 1e-6 * max(abs(first.a), abs(first.b), abs(first.d), abs(first.e))
    return all(
        abs(a - b) <= tolerance for a, b in zip(first[:6], second[:6], strict=True)
    )


def _check_same_grid(
    first_label: str, first: _Grid, second_label: str, second: _Grid
) -> None:
    """Raise if two rasters differ in shape, CRS or transform."""
    layers = [first_label, second_label]
    if first.shape != second.shape:
        raise InputDataError(
            f"The {first_label} and {second_label} rasters differ in shape: "
            f"{first.shape} vs {second.shape} (rows, columns)",
            hint=_SAME_GRID_HINT,
            details={"property": "shape", "layers": layers},
        )
    if first.crs != second.crs:
        raise InputDataError(
            f"The {first_label} and {second_label} rasters differ in CRS: "
            f"{first.crs.to_string()} vs {second.crs.to_string()}",
            hint=_SAME_GRID_HINT,
            details={"property": "crs", "layers": layers},
        )
    if not _same_transform(first.transform, second.transform):
        raise InputDataError(
            f"The {first_label} and {second_label} rasters differ in transform "
            f"(extent or cell size): {tuple(first.transform)[:6]} vs "
            f"{tuple(second.transform)[:6]}",
            hint=_SAME_GRID_HINT,
            details={"property": "transform", "layers": layers},
        )


def _write_hsg_geotiff(
    rasterio: Any, output_path: Path, hsg: NDArray[np.uint8], grid: _Grid
) -> None:
    """Write HSG classes as ``uint8`` GeoTIFF (nodata 0) with the band tags.

    The file appears atomically (written aside, then renamed), and the directory
    only now, so a failed input leaves nothing behind.

    Raises
    ------
    OutputError
        If the file cannot be written.
    """
    profile = {
        "driver": "GTiff",
        "dtype": "uint8",
        "count": 1,
        "height": grid.shape[0],
        "width": grid.shape[1],
        "crs": grid.crs,
        "transform": grid.transform,
        "nodata": _NODATA_CODE,
        "compress": "deflate",
    }
    classes = ", ".join(f"{code}={name}" for name, code in HSG_CODES.items())
    try:
        with (
            atomic_output(output_path) as temporary,
            rasterio.open(temporary, "w", **profile) as dst,
        ):
            dst.write(hsg, 1)
            dst.update_tags(hydrolog_schema=HSG_RASTER_SCHEMA)
            dst.update_tags(
                1,
                LAYER_NAME="Hydrologic Soil Group",
                LAYER_DESCRIPTION=f"HSG classification: {classes}",
            )
    except OSError as exc:
        raise OutputError(
            f"Cannot write the HSG raster {output_path}: {exc}",
            details={"path": str(output_path), "reason": "output_unwritable"},
        ) from exc


def hsg_from_rasters(
    clay_path: str | Path,
    sand_path: str | Path,
    silt_path: str | Path,
    output_path: str | Path,
) -> HsgRasterResult:
    """
    Write an HSG GeoTIFF computed from clay, sand and silt rasters.

    Each cell is classified with :func:`hydrolog.soil.hsg.classify_hsg` from the raw
    values of the three rasters (any unit shared by them, e.g. the g/kg of
    SoilGrids). The nodata value of every input is taken from its tag only (no tag
    means no nodata value); NaN/Inf cells and cells that are zero in all three
    inputs are gaps (class 0).

    Parameters
    ----------
    clay_path : str or Path
        Clay raster (the first band is read).
    sand_path : str or Path
        Sand raster, on the same grid.
    silt_path : str or Path
        Silt raster, on the same grid.
    output_path : str or Path
        HSG GeoTIFF to write (missing directories are created, an existing file
        is replaced).

    Returns
    -------
    HsgRasterResult
        Output path, raster shape, CRS and the number of cells per class.

    Raises
    ------
    MissingDependencyError
        If ``rasterio`` or ``pyproj`` is not installed (extra ``raster``).
    NotFoundError
        If an input raster does not exist.
    InputDataError
        If an input cannot be read, has no CRS, the three inputs differ in shape,
        CRS or transform, or a cell with data holds a negative amount that is not
        marked as nodata.
    InvalidParameterError
        If ``output_path`` is one of the input files.
    OutputError
        If the output cannot be written.

    Notes
    -----
    The output is a single-band ``uint8`` GeoTIFF with the grid of the inputs,
    Deflate compression and nodata ``0``; ``1..4`` are the groups ``A..D``. The
    band tags are ``LAYER_NAME="Hydrologic Soil Group"`` and
    ``LAYER_DESCRIPTION="HSG classification: 1=A, 2=B, 3=C, 4=D"`` (as in Kartograf).
    Inputs are not resampled: bring them onto one grid first (e.g. with
    ``gdalwarp``); transforms that agree within a millionth of a cell are accepted.

    Examples
    --------
    >>> result = hsg_from_rasters(
    ...     "clay.tif", "sand.tif", "silt.tif", "hsg.tif"
    ... )  # doctest: +SKIP
    >>> result.counts  # doctest: +SKIP
    {'A': 0, 'B': 120, 'C': 80, 'D': 0, 'nodata': 0}
    """
    rasterio, _ = _import_raster_libs()
    layers = {
        "clay": Path(clay_path),
        "sand": Path(sand_path),
        "silt": Path(silt_path),
    }
    output = Path(output_path)
    for label, path in layers.items():
        if is_same_file(path, output):
            raise InvalidParameterError(
                f"output_path must not be the {label} input raster: {output}",
                details={"option": "output_path"},
            )

    amounts: dict[str, NDArray[Any]] = {}
    nodata: dict[str, float | None] = {}
    first_label = ""
    grid: _Grid | None = None
    for label, path in layers.items():
        with _open_raster(rasterio, path, label) as src:
            layer_grid = _grid_of(src, path, label)
            if grid is None:
                first_label, grid = label, layer_grid
            else:
                _check_same_grid(first_label, grid, label, layer_grid)
            amounts[label] = _read_band(rasterio, src, path, label)
            nodata[label] = src.nodata
    assert grid is not None

    try:
        hsg = classify_hsg(
            amounts["clay"],
            amounts["sand"],
            amounts["silt"],
            nodata=(nodata["clay"], nodata["sand"], nodata["silt"]),
        )
    except InvalidParameterError as exc:
        raise InputDataError(
            f"Invalid soil amounts in the input rasters: {exc}",
            hint="Mark the fill value of the rasters as their nodata value.",
            details={
                "layer": exc.details.get("option"),
                "value": exc.details.get("value"),
            },
        ) from exc

    _write_hsg_geotiff(rasterio, output, hsg, grid)

    per_code = np.bincount(hsg.ravel(), minlength=len(HSG_CODES) + 1)
    counts = {name: int(per_code[code]) for name, code in HSG_CODES.items()}
    counts["nodata"] = int(per_code[_NODATA_CODE])
    return HsgRasterResult(
        output_path=output,
        shape=grid.shape,
        crs=grid.crs.to_string(),
        counts=counts,
    )


def _no_area(path: Path, why: str, hint: str) -> InputDataError:
    """Error of a raster whose cells have no true area on the Earth."""
    return InputDataError(
        f"The areas of the HSG raster {path} cannot be given: {why}",
        hint=hint,
        details={"path": str(path), "layer": "HSG", "reason": "no_true_area"},
    )


def _geographic_row_cell_areas(
    transform: Any, geod: Any, degrees: float, first_row: int, last_row: int
) -> NDArray[np.float64]:
    """
    Area on the ellipsoid (m2) of one cell in each of the rows ``first_row:last_row``.

    For a CRS in degrees the affine determinant is square degrees, not square
    metres. The area of a cell on the ellipsoid depends on the latitude only (all
    cells of a row are congruent), so one polygon per row is enough. ``degrees`` is
    the angular unit of the CRS in degrees.

    Raises
    ------
    InputDataError
        If the transform is rotated or sheared (the cells of a row would differ).
    """
    tolerance = 1e-9 * abs(transform.a)
    if abs(transform.b) > tolerance or abs(transform.d) > tolerance:
        raise InputDataError(
            "Rotated rasters in a geographic CRS are not supported",
            hint="Resample the raster onto a north-up grid first.",
        )
    areas = np.empty(last_row - first_row, dtype=np.float64)
    for index, row in enumerate(range(first_row, last_row)):
        west, north = (degrees * v for v in transform * (0, row))
        east, south = (degrees * v for v in transform * (1, row + 1))
        area, _ = geod.polygon_area_perimeter(
            [west, east, east, west], [south, south, north, north]
        )
        areas[index] = abs(area)
    return areas


def _nodes(first: int, last: int, cell_m: float) -> NDArray[np.float64]:
    """Positions between the centres of the cells ``first`` and ``last - 1``.

    They include both centres and lie at most :data:`_SCALE_STEP_M` apart.
    """
    steps = max(math.ceil((last - 1 - first) * cell_m / _SCALE_STEP_M), 0)
    return np.linspace(first + 0.5, last - 0.5, steps + 1)


def _projected_cell_areas(
    transform: Any,
    crs: Any,
    pyproj: Any,
    window: tuple[int, int, int, int],
    path: Path,
) -> Callable[[int, int], NDArray[np.float64]]:
    """
    Areas on the ellipsoid of the cells of a raster in a projected CRS.

    The plane area of a cell is divided by the areal scale of the projection there.
    The scale is measured at nodes at most :data:`_SCALE_STEP_M` apart: the area on
    the ellipsoid of a square of the plane around the node, over the area of the
    square; between the nodes it is bilinear.

    Returns
    -------
    callable
        ``areas(start, stop)``: the areas (m2) of the cells of the rows
        ``start:stop`` and of the columns of the window.

    Raises
    ------
    InputDataError
        If a node lies outside the domain of the projection.
    """
    geodetic = crs.geodetic_crs
    degrees = math.degrees(geodetic.axis_info[0].unit_conversion_factor)
    geod = geodetic.get_geod()
    unit_m = float(crs.axis_info[0].unit_conversion_factor)
    first_row, last_row, first_col, last_col = window
    rows = _nodes(first_row, last_row, math.hypot(transform.b, transform.e) * unit_m)
    cols = _nodes(first_col, last_col, math.hypot(transform.a, transform.d) * unit_m)
    x, y = transform * (np.tile(cols, len(rows)), np.repeat(rows, len(cols)))
    half = _SCALE_SQUARE_M / 2 / unit_m
    lon, lat = pyproj.Transformer.from_crs(crs, geodetic, always_xy=True).transform(
        x[:, np.newaxis] + half * np.array([-1, 1, 1, -1]),
        y[:, np.newaxis] + half * np.array([-1, -1, 1, 1]),
    )
    if not (np.isfinite(lon).all() and np.isfinite(lat).all()):
        raise _no_area(
            path,
            "a part of it lies outside the domain of its projection",
            "Cut the raster to the area of interest or give a `bbox` inside it.",
        )
    true_m2 = [
        abs(geod.polygon_area_perimeter(degrees * node_lon, degrees * node_lat)[0])
        for node_lon, node_lat in zip(lon, lat, strict=True)
    ]
    plane_m2 = abs(transform.determinant) * unit_m**2
    nodes_m2 = (
        np.reshape(true_m2, (len(rows), len(cols))) * plane_m2 / _SCALE_SQUARE_M**2
    )
    centres = np.arange(first_col, last_col) + 0.5
    left = np.clip(np.searchsorted(cols, centres) - 1, 0, max(len(cols) - 2, 0))
    right = np.minimum(left + 1, len(cols) - 1)
    part = (centres - cols[left]) / np.where(
        right > left, cols[right] - cols[left], 1.0
    )

    def areas(start: int, stop: int) -> NDArray[np.float64]:
        at = np.arange(start, stop) + 0.5
        by_node = np.column_stack(
            [np.interp(at, rows, nodes_m2[:, j]) for j in range(len(cols))]
        )
        west = by_node[:, left]
        cells: NDArray[np.float64] = west + (by_node[:, right] - west) * part
        return cells

    return areas


def _cell_areas_of(
    src: Any, pyproj: Any, window: tuple[int, int, int, int], path: Path
) -> Callable[[int, int], NDArray[np.float64]]:
    """
    Return ``areas(start, stop)``: the areas on the ellipsoid (m2) of a window's cells.

    The areas are those of the rows ``start:stop`` of the raster: one per row in a
    geographic CRS, one per cell in a projected one. The ellipsoid is the CRS's.

    Raises
    ------
    InputDataError
        If the CRS does not place the raster on the Earth, or the raster is rotated
        in a geographic CRS.
    """
    crs = pyproj.CRS.from_wkt(src.crs.to_wkt())
    geodetic = crs.geodetic_crs
    geod = None if geodetic is None else geodetic.get_geod()
    if geod is None or not (crs.is_projected or crs.is_geographic):
        raise _no_area(
            path,
            f"its CRS ({crs.name}) does not say where on the Earth it lies",
            "Give the raster a projected or geographic CRS (e.g. with gdal_edit.py "
            "-a_srs).",
        )
    if abs(geod.a / _EARTH_A_M - 1) > _EARTH_TOLERANCE:
        raise _no_area(
            path,
            f"its CRS ({crs.name}) is not of the Earth",
            "Give the raster a CRS of the Earth.",
        )
    if crs.is_projected:
        return _projected_cell_areas(src.transform, crs, pyproj, window, path)
    first_row, last_row = window[:2]
    degrees = math.degrees(crs.axis_info[0].unit_conversion_factor)
    rows_m2 = _geographic_row_cell_areas(
        src.transform, geod, degrees, first_row, last_row
    )
    return lambda start, stop: rows_m2[start - first_row : stop - first_row]


def _bbox_outline(
    bbox: tuple[float, float, float, float],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Densified outline of a bbox (counter-clockwise from the south-west corner)."""
    min_x, min_y, max_x, max_y = bbox
    steps = np.linspace(0.0, 1.0, _EDGE_POINTS, endpoint=False)
    dx, dy = max_x - min_x, max_y - min_y
    xs = np.concatenate(
        [
            min_x + steps * dx,
            np.full(steps.size, max_x),
            max_x - steps * dx,
            np.full(steps.size, min_x),
        ]
    )
    ys = np.concatenate(
        [
            np.full(steps.size, min_y),
            min_y + steps * dy,
            np.full(steps.size, max_y),
            max_y - steps * dy,
        ]
    )
    return xs, ys


def _parts_inside(
    first: int, last: int, low: float, high: float
) -> NDArray[np.float64]:
    """Return the part of each cell of an axis that lies from ``low`` to ``high``."""
    edges = np.arange(first, last + 1, dtype=np.float64)
    inside = np.minimum(edges[1:], high) - np.maximum(edges[:-1], low)
    return np.asarray(np.clip(inside, 0.0, 1.0), dtype=np.float64)


def _bbox_shares(
    src: Any,
    pyproj: Any,
    bbox: tuple[float, float, float, float],
    bbox_crs: str | None,
) -> tuple[tuple[int, int, int, int], NDArray[np.float64]]:
    """
    Share (0-1) of every raster cell inside ``bbox``, for the cells it can touch.

    A bbox in the raster's CRS, on a raster that is not rotated, runs along the cells:
    the share is the product of the parts of the row and of the column inside.
    Otherwise the bbox outline (densified edges) is transformed to the raster CRS and
    rasterized on a grid ``_SUBCELLS`` times finer; the share of a cell is the part
    of its sub-cells inside. Only the window of the raster that the outline can
    touch is evaluated (in blocks of rows), so the work and memory depend on the
    bbox, not on the raster.

    Returns
    -------
    window : tuple of int
        ``(first_row, last_row, first_col, last_col)``; cells outside it have a
        share of 0 (an empty window when the bbox misses the raster).
    shares : NDArray[np.float64]
        Shares of the cells of the window.

    Raises
    ------
    InvalidParameterError
        If the bbox cannot be transformed to the raster CRS.
    """
    from rasterio.features import (  # type: ignore[import-untyped]
        geometry_mask,
    )
    from rasterio.transform import (  # type: ignore[import-untyped]
        Affine,
    )

    xs, ys = _bbox_outline(bbox)
    if bbox_crs is not None:
        to_raster = pyproj.Transformer.from_crs(
            bbox_crs, src.crs.to_wkt(), always_xy=True
        )
        xs, ys = to_raster.transform(xs, ys)
    if not (np.isfinite(xs).all() and np.isfinite(ys).all()):
        raise InvalidParameterError(
            f"bbox cannot be transformed from {bbox_crs} to the CRS of the raster",
            details={"option": "bbox"},
        )

    cols, rows = ~src.transform * (xs, ys)
    along = src.transform.b == src.transform.d == 0.0 and (
        bbox_crs is None
        or pyproj.CRS.from_user_input(bbox_crs).equals(
            pyproj.CRS.from_wkt(src.crs.to_wkt()), ignore_axis_order=True
        )
    )
    if along:
        cols, rows = (
            np.where(np.abs(x - np.round(x)) <= _ON_EDGE, np.round(x), x)
            for x in (cols, rows)
        )
    first_col = max(math.floor(float(cols.min())), 0)
    last_col = min(math.ceil(float(cols.max())), src.width)
    first_row = max(math.floor(float(rows.min())), 0)
    last_row = min(math.ceil(float(rows.max())), src.height)
    if first_col >= last_col or first_row >= last_row:
        return (0, 0, 0, 0), np.zeros((0, 0), dtype=np.float64)

    if along:
        return (first_row, last_row, first_col, last_col), np.outer(
            _parts_inside(first_row, last_row, float(rows.min()), float(rows.max())),
            _parts_inside(first_col, last_col, float(cols.min()), float(cols.max())),
        )

    n_cols = last_col - first_col
    ring = [(float(x), float(y)) for x, y in zip(xs, ys, strict=True)]
    polygon = {"type": "Polygon", "coordinates": [[*ring, ring[0]]]}
    block_rows = max(1, _MAX_BLOCK_SUBCELLS // (n_cols * _SUBCELLS * _SUBCELLS))
    shares = np.zeros((last_row - first_row, n_cols), dtype=np.float64)
    for start in range(first_row, last_row, block_rows):
        stop = min(start + block_rows, last_row)
        inside = geometry_mask(
            [polygon],
            out_shape=((stop - start) * _SUBCELLS, n_cols * _SUBCELLS),
            transform=src.transform
            * Affine.translation(first_col, start)
            * Affine.scale(1 / _SUBCELLS),
            invert=True,
        )
        shares[start - first_row : stop - first_row] = inside.reshape(
            stop - start, _SUBCELLS, n_cols, _SUBCELLS
        ).mean(axis=(1, 3))
    return (first_row, last_row, first_col, last_col), shares


def _checked_bbox(
    bbox: Any, bbox_crs: str | None, pyproj: Any
) -> tuple[float, float, float, float] | None:
    """Validate ``bbox`` as four floats, or return ``None`` when no bbox is given."""
    if bbox is None:
        if bbox_crs is not None:
            raise InvalidParameterError(
                "bbox_crs was given without bbox", details={"option": "bbox_crs"}
            )
        return None
    try:
        min_x, min_y, max_x, max_y = (float(value) for value in bbox)
    except (TypeError, ValueError) as exc:
        raise InvalidParameterError(
            "bbox must be four numbers: min_x, min_y, max_x, max_y",
            details={"option": "bbox"},
        ) from exc
    if not all(math.isfinite(v) for v in (min_x, min_y, max_x, max_y)):
        raise InvalidParameterError(
            "bbox coordinates must be finite", details={"option": "bbox"}
        )
    if min_x >= max_x or min_y >= max_y:
        raise InvalidParameterError(
            f"bbox needs min_x < max_x and min_y < max_y, got "
            f"({min_x}, {min_y}, {max_x}, {max_y})",
            details={"option": "bbox"},
        )
    if bbox_crs is not None:
        try:
            pyproj.CRS.from_user_input(bbox_crs)
        except pyproj.exceptions.CRSError as exc:
            raise InvalidParameterError(
                f"Unknown bbox_crs {bbox_crs!r}", details={"option": "bbox_crs"}
            ) from exc
    return min_x, min_y, max_x, max_y


def hsg_statistics(
    hsg_path: str | Path,
    *,
    bbox: Sequence[float] | None = None,
    bbox_crs: str | None = None,
) -> HsgStatistics:
    """
    Area statistics of an HSG GeoTIFF, optionally inside a bounding box.

    Parameters
    ----------
    hsg_path : str or Path
        HSG GeoTIFF: integer codes ``1..4`` for ``A..D`` and ``0`` for no data
        (:func:`hsg_from_rasters`, Kartograf).
    bbox : sequence of float, optional
        Area of interest ``(min_x, min_y, max_x, max_y)``; by default the whole
        raster. Cells cut by its edges count with the share inside (a SoilGrids
        grid reaches beyond the catchment). Axis order is x = easting / longitude,
        y = northing / latitude.
    bbox_crs : str, optional
        CRS of ``bbox`` (e.g. ``"EPSG:2180"``); by default the CRS of the raster.

    Returns
    -------
    HsgStatistics
        Count, area and percent per group and for the no-data class; the areas of
        all classes add up to the area of interest.

    Raises
    ------
    MissingDependencyError
        If ``rasterio`` or ``pyproj`` is not installed (extra ``raster``).
    NotFoundError
        If ``hsg_path`` does not exist.
    InputDataError
        If the file cannot be read, is not an HSG raster (not integer codes 0-4), or
        its cells have no true area: no CRS, or one that does not place the raster on
        the Earth (a local or a geocentric system, another celestial body), or a
        raster beyond the domain of its projection (``details.reason``
        ``no_true_area``).
    InvalidParameterError
        If ``bbox`` or ``bbox_crs`` is invalid, or ``bbox_crs`` is given without
        ``bbox``.

    Notes
    -----
    Areas are true areas, on the ellipsoid of the raster's CRS, whatever its
    projection: in a geographic CRS each row of cells is measured as a polygon on the
    ellipsoid; in a projected one the plane area of a cell is divided by the areal
    scale of the projection at the cell, measured on the ellipsoid at nodes at most
    10 km apart and bilinear between them (within 1e-5 of the area). Up to 0.16.0 the
    plane area was given, 2.5 times the true one for EPSG:3857 in Poland.

    A ``bbox`` that does not overlap the raster is not an error: all counts and
    areas are zero (check ``total_area_m2``).

    Examples
    --------
    >>> stats = hsg_statistics("hsg.tif")  # doctest: +SKIP
    >>> stats.groups["B"].area_ha  # doctest: +SKIP
    2500.0
    """
    rasterio, pyproj = _import_raster_libs()
    area = _checked_bbox(bbox, bbox_crs, pyproj)
    path = Path(hsg_path)
    with _open_raster(rasterio, path, "HSG") as src:
        _grid_of(src, path, "HSG")  # rejects a raster without CRS
        if area is None:
            window = (0, int(src.height), 0, int(src.width))
            shares = None
        else:
            window, shares = _bbox_shares(src, pyproj, area, bbox_crs)
        first_row, last_row, first_col, last_col = window
        cells_m2 = _cell_areas_of(src, pyproj, window, path)
        counts = np.zeros(len(HSG_CODES) + 1, dtype=np.int64)
        sums = []
        block_rows = max(1, _MAX_BLOCK_CELLS // max(1, last_col - first_col))
        for start in range(first_row, last_row, block_rows):
            stop = min(start + block_rows, last_row)
            band = _read_band(
                rasterio,
                src,
                path,
                "HSG",
                window=((start, stop), (first_col, last_col)),
            )
            try:
                codes = _checked_codes(band)
            except InvalidParameterError as exc:
                raise InputDataError(
                    f"{path} is not a valid HSG raster: {exc}",
                    hint="Expected integer codes 0-4 (0 = no data, 1..4 = A..D).",
                    details={"path": str(path)},
                ) from exc
            share = (
                None if shares is None else shares[start - first_row : stop - first_row]
            )
            block_counts, block_m2 = _class_sums(codes, cells_m2(start, stop), share)
            counts += block_counts
            sums.append(block_m2)
    areas_m2 = [math.fsum(column) for column in zip(*sums, strict=True)]
    return _statistics_of_sums(
        counts.tolist(), areas_m2 or [0.0] * len(counts), area_method="ellipsoidal"
    )
