"""Curve numbers of the land cover classes of BDOT10k, the table other tools read.

``src/hydrolog/_data/tables/cover_cn.csv`` gives each class of the Polish topographic
database BDOT10k the row of the TR-55 table (:mod:`hydrolog.runoff.cn_lookup`) that
describes it, with the reason; the curve numbers themselves stay in that table. The
assignment is Hydrograf's (ADR-0074, ADR-0075 and ADR-0078 of its repository), kept here
so that every tool gives one place one curve number.

A tool reads the table through this module, never the file: :data:`COVER_ROWS` are its
rows, :func:`cover_curve_number` is one number, ``COVER_CN.formula_version`` is its
version and ``COVER_CN.sources`` its sources. The version rises with every change of a
class, a cover or a curve number, so it belongs to the version of any stored product
made with the table.

Examples
--------
>>> from hydrolog import cover_cn
>>> cover_cn.cover_curve_number("B", "PTTR", "roślinność trawiasta")
58
>>> [row.curve_numbers for row in cover_cn.COVER_ROWS if row.layer == "PTLZ"]
[{'A': 30, 'B': 55, 'C': 70, 'D': 77}]
"""

import csv
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from szkarpawa import checked_inputs, checked_outputs
from szkarpawa.nogat_formulas import (
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Source,
    Table,
    Values,
    Variable,
)

from hydrolog.runoff.cn_lookup import (
    HydrologicCondition,
    LandCover,
    table_curve_number,
)

__all__ = ["COVER_CN", "COVER_ROWS", "CoverRow", "cover_curve_number"]

_TABLE_PATH = Path(__file__).resolve().parents[1] / "_data" / "tables" / "cover_cn.csv"
_HSG = ("A", "B", "C", "D")
_NONE = "none"


@dataclass(frozen=True)
class CoverRow:
    """One class of BDOT10k and the TR-55 cover that describes it.

    Attributes
    ----------
    layer : str
        Layer code without its prefix and suffix (``"PTLZ"`` of ``OT_PTLZ_A``).
    attribute : str | None
        The attribute that names the class; None for a whole layer and for a polygon
        without that attribute.
    value : str | None
        The value of the attribute, as BDOT10k writes it; None where ``attribute`` is.
    land_cover : LandCover
        The TR-55 cover.
    condition : HydrologicCondition | None
        Its hydrologic condition; None for a cover of a single row.
    reason : str
        Why this cover.
    """

    layer: str
    attribute: str | None
    value: str | None
    land_cover: LandCover
    condition: HydrologicCondition | None
    reason: str

    @property
    def curve_numbers(self) -> dict[str, int]:
        """Curve number (ARC II) of each hydrologic soil group, from the TR-55 table."""
        return {group: self._curve_number(group) for group in _HSG}

    def _curve_number(self, hsg: str) -> int:
        condition = _NONE if self.condition is None else self.condition.value
        return table_curve_number(hsg, self.land_cover.value, condition)


def _read_rows() -> tuple[CoverRow, ...]:
    with _TABLE_PATH.open(encoding="utf-8", newline="") as handle:
        return tuple(
            CoverRow(
                layer=row["layer"],
                attribute=row["attribute"] or None,
                value=row["value"] or None,
                land_cover=LandCover(row["land_cover"]),
                condition=(
                    HydrologicCondition(row["condition"]) if row["condition"] else None
                ),
                reason=row["reason"],
            )
            for row in csv.DictReader(handle)
        )


COVER_ROWS: Final[tuple[CoverRow, ...]] = _read_rows()
"""The rows of ``cover_cn.csv``, in its order."""

_BY_CLASS: Final = {(row.layer, row.value or _NONE): row for row in COVER_ROWS}

_HYDROGRAF = Source(
    citation="Hydrograf (2026). ADR-0074, ADR-0075 and ADR-0078: the land cover from "
    "the BDOT10k partition, the CN of the soil-cover complexes, lawns as open space",
    locator="docs/decisions, the sections 'Decision' of the three records",
    url="https://github.com/Daldek/Hydrograf/tree/develop/docs/decisions",
)
_BDOT10K = Source(
    citation="Rozporządzenie Ministra Rozwoju, Pracy i Technologii z dnia 27 lipca "
    "2021 r. w sprawie bazy danych obiektów topograficznych oraz bazy danych obiektów "
    "ogólnogeograficznych (Dz.U. 2021 poz. 1412)",
    locator="annex 3, ch. 5 (the land cover, layers OT_PT) and ch. 7 (the land use "
    "complexes, layers OT_KU)",
    url="https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id=WDU20210001412",
)
_TR55 = Source(
    citation="USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical "
    "Release 55, 2nd ed. (210-VI-TR-55, June 1986)",
    locator="tables 2-2a, 2-2b and 2-2c, pp. 2-5 to 2-7 (spec tr55_cn)",
    url="https://www.hydrocad.net/pdf/TR-55%20Manual.pdf",
)


def _groups_in_order(run: Callable[..., Values]) -> None:
    for layer, value in _BY_CLASS:
        cns = [run(hsg=group, layer=layer, value=value).integer("cn") for group in _HSG]
        assert cns == sorted(cns), (layer, value, cns)


COVER_CN: Final = FormulaSpec(
    name="cover_cn",
    title="Curve number of a BDOT10k land cover class on a hydrologic soil group",
    function="hydrolog.runoff.cover_cn.cover_curve_number",
    family="classification",
    equation="CN = T(K(layer, value), hydrologic soil group), K the table cover_cn.csv "
    "(a land cover and its condition), T the TR-55 table of tr55_cn",
    latex=r"CN = T(K(\text{layer}, \text{value}), \text{HSG})",
    variables=(
        Variable(
            name="hsg",
            symbol=r"\text{HSG}",
            unit="-",
            kind="choice",
            description="Hydrologic soil group.",
            choices=_HSG,
        ),
        Variable(
            name="layer",
            symbol=r"\text{layer}",
            unit="-",
            kind="choice",
            description="BDOT10k layer, its code without the prefix OT_ and the suffix "
            "_A.",
            choices=tuple(dict.fromkeys(row.layer for row in COVER_ROWS)),
        ),
        Variable(
            name="value",
            symbol=r"\text{value}",
            unit="-",
            kind="choice",
            description="Value of the attribute that names the class; none for a layer "
            "without classes and for a polygon without the attribute.",
            choices=tuple(dict.fromkeys(value for _, value in _BY_CLASS)),
        ),
    ),
    outputs=(
        Output(
            name="cn",
            unit="-",
            kind="integer",
            symbol="CN",
            description="Curve number for ARC II and Ia = 0.2 S.",
            physical=Range(low=1.0, high=100.0),
        ),
    ),
    constraints=(
        Constraint(
            name="class_in_table",
            cls="precondition",
            check=lambda x: (x.choice("layer"), x.choice("value")) in _BY_CLASS,
            text="the table has the value in the layer",
            source=_HYDROGRAF,
            satisfied={"layer": "PTLZ", "value": _NONE},
            violated={"layer": "PTLZ", "value": "beton"},
        ),
    ),
    sources=(_HYDROGRAF, _BDOT10K, _TR55),
    properties=Properties(
        units="unit_specific",
        limits=(
            Limit(
                name="groups_in_order",
                text="CN does not fall from group A to D in any class",
                check=_groups_in_order,
            ),
        ),
    ),
    validation="none: an assignment of covers by their descriptions, not a fit to "
    "observed runoff",
    formula_version=1,
    status="referenced",
    conventions=(
        "ARC (AMC) II and Ia = 0.2 S, as the TR-55 table (spec tr55_cn)",
        (
            "the layers PT are a partition of the land: each polygon has one class; "
            "a class the table does not list is refused, never given another's cover"
        ),
        (
            "the layers KU are complexes drawn over the partition: a class of KUPG "
            "replaces everything under it but water and industrial land, a class of "
            "KUKO or KUSK only the grass (PTTR roślinność trawiasta, PTRK and PTUT); "
            "a complex the table does not list keeps the cover under it"
        ),
        (
            "a mapped wetland (OT_OIMK_A) is not a cover: the soil under it is "
            "group D and its land keeps the class of the partition"
        ),
    ),
    assumptions=(
        (
            "arable land is small grain in good condition: BDOT10k does not say what "
            "is sown"
        ),
    ),
    no_traps_reason=(
        "a lookup of categorical keys: no numeric class limit and no series"
    ),
    reference_cases=("tests/fixtures/formulas/cover-cases.json",),
    oracles=(
        Oracle(
            kind="frozen",
            description="Hydrograf's own table at its commit 56ac012b: the class of "
            "scripts/import_landcover.py and the cover of core/cn_tables.py",
            test="tests/oracles/hydrograf_56ac012b_cover_cn.csv (written once by "
            "tests/oracles/hydrograf_cover_oracle.py), compared by "
            "tests/unit/test_formulas_cover_cn.py",
        ),
    ),
    tables=(
        Table(
            path="src/hydrolog/_data/tables/cover_cn.csv",
            sha256="2638f74fe0c4c190455bb2e9c0db307aba8d652def34871312dc52e6c3c06ebc",
            source=_HYDROGRAF,
            comparison="tests/oracles/hydrograf_56ac012b_cover_cn.csv (Hydrograf's "
            "code run on every class), compared with the data file by "
            "tests/unit/test_formulas_cover_cn.py",
        ),
    ),
    base={"layer": "PTLZ", "value": _NONE},
)


def cover_curve_number(hsg: str, layer: str, value: str = _NONE) -> int:
    """Return the curve number of a land cover class on a soil group, spec cover_cn.

    Parameters
    ----------
    hsg : {"A", "B", "C", "D"}
        Hydrologic soil group.
    layer : str
        Layer code of the topographic database without its prefix and suffix
        (``"PTZB"``).
    value : str, optional
        Value of the attribute that names the class, as the database writes it;
        ``none`` (default) for a layer without classes or a polygon without the
        attribute.

    Returns
    -------
    int
        Curve number.

    Raises
    ------
    InvalidParameterError
        If a choice is unknown or the table has no such class in the layer.
    """
    x = checked_inputs(COVER_CN, hsg=hsg, layer=layer, value=value)
    row = _BY_CLASS[(x.choice("layer"), x.choice("value"))]
    cn = row._curve_number(x.choice("hsg"))
    return checked_outputs(COVER_CN, {"cn": cn}).integer("cn")


SPECS: Final = (COVER_CN,)
"""The Tier A formula of the module."""
