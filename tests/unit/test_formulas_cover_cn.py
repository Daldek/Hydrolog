"""The cover table of BDOT10k against its spec and Hydrograf's own table (CMP-6.4)."""

import csv
from pathlib import Path

import pytest
from szkarpawa.testing.formulas import ERRORS, as_standard

from hydrolog.exceptions import InvalidParameterError
from hydrolog.nogat_formulas import (
    Case,
    ReferenceCase,
    assert_case,
    assert_limits,
    load_cases,
    range_cases,
    read_frozen_oracle,
    run_case,
    type_cases,
)
from hydrolog.runoff.cover_cn import COVER_CN, COVER_ROWS, cover_curve_number

pytestmark = pytest.mark.formula

ROOT = Path(__file__).parents[2]
CASES = ROOT / "tests" / "fixtures" / "formulas" / "cover-cases.json"
ORACLES = ROOT / "tests" / "oracles"


def test_the_table_is_hydrografs_class_by_class():
    oracle = read_frozen_oracle(ORACLES / "hydrograf_56ac012b_cover_cn.csv")

    ours = {
        (row.layer, row.value or ""): (
            row.land_cover.value,
            row.condition.value if row.condition else "",
            *(str(cn) for cn in row.curve_numbers.values()),
        )
        for row in COVER_ROWS
    }

    assert len(ours) == len(COVER_ROWS)
    assert ours == {
        (row["layer"], row["value"]): tuple(
            row[name] for name in ("land_cover", "condition", "A", "B", "C", "D")
        )
        for row in oracle.rows
    }


def test_every_row_has_its_reason_and_names_its_attribute_with_its_value():
    path = ROOT / "src" / "hydrolog" / "_data" / "tables" / "cover_cn.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert [row for row in rows if not row["reason"]] == []
    assert [row for row in rows if bool(row["attribute"]) != bool(row["value"])] == []


@pytest.mark.parametrize(
    "case", [p.values[0] for p in range_cases(COVER_CN) + type_cases(COVER_CN)]
)
def test_ranges_and_types(case: Case):
    run_case(COVER_CN, as_standard(cover_curve_number), case, ERRORS)


@pytest.mark.parametrize(
    "case", load_cases(CASES, "cover_cn"), ids=lambda case: case.case_id
)
def test_reference_cases(case: ReferenceCase):
    assert_case(COVER_CN, as_standard(cover_curve_number), case, ERRORS)


def test_limits():
    assert_limits(COVER_CN, as_standard(cover_curve_number), ERRORS)


@pytest.mark.parametrize(
    ("layer", "value"),
    [
        pytest.param("PTXX", "none", id="layer"),
        pytest.param("PTZB", "nowa", id="value"),
        pytest.param("PTZB", "beton", id="value-of-another-layer"),
        pytest.param("KUPG", "none", id="complex-without-its-kind"),
    ],
)
def test_a_class_the_table_lacks_is_refused(layer, value):
    with pytest.raises(InvalidParameterError):
        cover_curve_number("B", layer, value)
