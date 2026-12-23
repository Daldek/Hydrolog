"""Contract tests of Hydrolog's library: the names of ``hydrolog.__all__`` it computes.

Hydrolog's calculation classes are a math library (AGI-7.1): the hyetographs, the
SCS-CN method, the unit hydrographs, the areal precipitation, the CN table, the
equal-area slope, the formula specs a result records (CMP-2.8) and the registry of
notices are public under ``hydrolog``, each the object of its subpackage. Every name is
tested here at work, as a program such as Hydrograf uses it.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
import textwrap
from types import ModuleType

import numpy as np
import pytest

import hydrolog

LIBRARY: dict[str, str] = {
    "AMC": "hydrolog.runoff",
    "BetaHyetograph": "hydrolog.precipitation",
    "BlockHyetograph": "hydrolog.precipitation",
    "EQUAL_AREA_SLOPE": "hydrolog.morphometry.profile",
    "EulerIIHyetograph": "hydrolog.precipitation",
    "FormulaSpec": "hydrolog.nogat_formulas",
    "HydrographGenerator": "hydrolog.runoff",
    "HydrologicCondition": "hydrolog.runoff",
    "Hyetograph": "hydrolog.precipitation",
    "HyetographResult": "hydrolog.precipitation",
    "LandCover": "hydrolog.runoff",
    "NOTICES": "hydrolog.catalog",
    "NashIUH": "hydrolog.runoff",
    "SCSCN": "hydrolog.runoff",
    "SCSUnitHydrograph": "hydrolog.runoff",
    "Station": "hydrolog.precipitation",
    "WatershedParameters": "hydrolog.morphometry",
    "calculate_weighted_cn": "hydrolog.runoff",
    "equal_area_slope": "hydrolog.morphometry",
    "get_cn": "hydrolog.runoff",
    "inverse_distance_weighting": "hydrolog.precipitation",
    "thiessen_polygons": "hydrolog.precipitation",
}
"""The classes, functions and objects of the library and the module each lives in."""

SPEC_MODULES: dict[str, tuple[str, tuple[str, ...]]] = {
    "cn_lookup": ("hydrolog.runoff.cn_lookup", ("TR55_CN",)),
    "concentration": (
        "hydrolog.time.concentration",
        ("FAA", "GIANDOTTI", "KERBY", "KERBY_KIRPICH", "KIRPICH", "NRCS"),
    ),
    "convolution": ("hydrolog.runoff.convolution", ("CONVOLUTION",)),
    "hyetograph": ("hydrolog.precipitation.hyetograph", ("BETA", "BLOCK", "EULER_II")),
    "interpolation": ("hydrolog.precipitation.interpolation", ("IDW", "THIESSEN")),
    "nash_iuh": ("hydrolog.runoff.nash_iuh", ("LUTZ", "NASH_IUH", "URBAN")),
    "scs_cn": ("hydrolog.runoff.scs_cn", ("AMC_CONVERSION", "RETENTION", "RUNOFF")),
    "snyder_uh": ("hydrolog.runoff.snyder_uh", ("SNYDER", "SNYDER_SHAPE")),
    "unit_hydrograph": ("hydrolog.runoff.unit_hydrograph", ("SCS",)),
}
"""The modules of formula specs: their path and the specs a result records from each."""

LIBRARY_CONSUMER = """
import hydrolog
from hydrolog import AMC, SCSCN, BlockHyetograph, HydrographGenerator

rain = BlockHyetograph().generate(total_mm=30.0, duration_min=60.0, timestep_min=10.0)
result = HydrographGenerator(area_km2=10.0, cn=80, tc_min=60.0).generate(rain)
effective = SCSCN(80).effective_precipitation(30.0, amc=AMC.III)
cn = hydrolog.get_cn("B", hydrolog.LandCover.FOREST, hydrolog.HydrologicCondition.GOOD)
version = hydrolog.scs_cn.RUNOFF.formula_version
reveal_type(result.peak_discharge_m3s)
reveal_type(effective.total_effective_mm)
reveal_type(cn)
reveal_type(version)
"""


class TestNames:
    """The library names are public and are the objects of their subpackages."""

    def test_every_library_name_is_in_all(self):
        assert set(LIBRARY) | set(SPEC_MODULES) <= set(hydrolog.__all__)

    @pytest.mark.parametrize("name", sorted(LIBRARY))
    def test_a_name_is_the_object_of_its_subpackage(self, name):
        home = importlib.import_module(LIBRARY[name])
        assert getattr(hydrolog, name) is getattr(home, name)

    @pytest.mark.parametrize("name", sorted(SPEC_MODULES))
    def test_a_spec_module_is_the_module_itself(self, name):
        path, _ = SPEC_MODULES[name]
        module = getattr(hydrolog, name)
        assert isinstance(module, ModuleType)
        assert module is importlib.import_module(path)

    def test_dir_lists_the_library(self):
        assert set(LIBRARY) | set(SPEC_MODULES) <= set(dir(hydrolog))

    def test_an_unknown_name_is_an_attribute_error(self):
        with pytest.raises(AttributeError, match="no attribute 'nonsense'"):
            _ = hydrolog.nonsense  # type: ignore[attr-defined]

    def test_a_library_name_imports_its_module_on_first_use(self):
        code = textwrap.dedent(
            """
            import sys
            import hydrolog
            assert "hydrolog.runoff" not in sys.modules
            assert "numpy" not in sys.modules
            assert hydrolog.SCSCN(80).retention(80) == 63.5
            assert "hydrolog.runoff" in sys.modules
            """
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr


class TestSpecs:
    """The formula specs a result records (CMP-2.8)."""

    @pytest.mark.parametrize("name", sorted(SPEC_MODULES))
    def test_a_spec_module_holds_the_recorded_specs(self, name):
        _, specs = SPEC_MODULES[name]
        module = getattr(hydrolog, name)
        for spec_name in specs:
            spec = getattr(module, spec_name)
            assert isinstance(spec, hydrolog.FormulaSpec), spec_name
            assert spec.name and spec.formula_version >= 1, spec_name

    def test_the_spec_names_are_unique(self):
        names = [
            getattr(getattr(hydrolog, module), spec).name
            for module, (_, specs) in SPEC_MODULES.items()
            for spec in specs
        ]
        assert len(names) == len(set(names))

    def test_the_equal_area_slope_has_its_spec(self):
        assert isinstance(hydrolog.EQUAL_AREA_SLOPE, hydrolog.FormulaSpec)
        assert hydrolog.EQUAL_AREA_SLOPE.name == "equal_area_slope"

    def test_the_notices_give_the_level_of_a_code(self):
        assert hydrolog.NOTICES["outside_applicability"].level == "warning"


class TestRunoff:
    """SCS-CN, the CN table and the hydrographs."""

    def test_scs_cn_effective_precipitation(self):
        result = hydrolog.SCSCN(80).effective_precipitation(50.0)
        assert result.retention_mm == pytest.approx(63.5)
        assert result.initial_abstraction_mm == pytest.approx(12.7)
        # (P - Ia)^2 / (P - Ia + S) = 37.3^2 / 100.8
        assert result.total_effective_mm == pytest.approx(37.3**2 / 100.8)

    def test_amc_converts_the_cn(self):
        scs = hydrolog.SCSCN(80)
        dry = scs.adjust_cn_for_amc(hydrolog.AMC.I)
        wet = scs.adjust_cn_for_amc(hydrolog.AMC.III)
        assert dry < 80 < wet
        assert scs.adjust_cn_for_amc(hydrolog.AMC.II) == 80

    def test_get_cn_reads_the_tr55_table(self):
        good = hydrolog.get_cn(
            "B", hydrolog.LandCover.FOREST, hydrolog.HydrologicCondition.GOOD
        )
        assert good == 55
        assert hydrolog.get_cn("B", "forest", "poor") > good

    def test_weighted_cn_is_the_area_weighted_mean(self):
        assert hydrolog.calculate_weighted_cn([(80, 1.0), (60, 3.0)]) == 65.0

    def test_scs_unit_hydrograph_holds_one_millimetre(self):
        result = hydrolog.SCSUnitHydrograph(10.0, 60.0).generate(10.0)
        volume = float(np.sum(result.ordinates_m3s)) * 600.0
        assert volume == pytest.approx(10.0e6 * 1e-3, rel=0.01)

    def test_nash_unit_hydrograph_holds_one_millimetre(self):
        result = hydrolog.NashIUH(n=3, k_min=20.0, area_km2=10.0).generate(
            timestep_min=10.0
        )
        volume = float(np.sum(result.ordinates_m3s)) * 600.0
        assert volume == pytest.approx(10.0e6 * 1e-3, rel=0.02)

    def test_the_generator_holds_the_effective_rain(self):
        rain = hydrolog.BlockHyetograph().generate(
            total_mm=30.0, duration_min=60.0, timestep_min=10.0
        )
        result = hydrolog.HydrographGenerator(
            area_km2=10.0, cn=80, tc_min=60.0
        ).generate(rain, timestep_min=10.0)
        effective = hydrolog.SCSCN(80).effective_precipitation(30.0).total_effective_mm
        assert result.total_effective_mm == pytest.approx(effective)
        assert result.total_volume_m3 == pytest.approx(effective * 1e4, rel=0.01)
        assert result.peak_discharge_m3s > 0


class TestPrecipitation:
    """The hyetographs and the areal precipitation."""

    def test_the_block_hyetograph_is_uniform(self):
        result = hydrolog.BlockHyetograph().generate(
            total_mm=30.0, duration_min=60.0, timestep_min=10.0
        )
        assert isinstance(result, hydrolog.HyetographResult)
        assert result.intensities_mm.tolist() == [5.0] * 6

    @pytest.mark.parametrize(
        "shape",
        [
            pytest.param(lambda: hydrolog.BlockHyetograph(), id="block"),
            pytest.param(lambda: hydrolog.BetaHyetograph(), id="beta"),
            pytest.param(
                lambda: hydrolog.EulerIIHyetograph(
                    {15.0: 10.0, 30.0: 15.0, 45.0: 18.0, 60.0: 20.0}
                ),
                id="euler_ii",
            ),
        ],
    )
    def test_a_hyetograph_holds_its_total(self, shape):
        hyetograph = shape()
        assert isinstance(hyetograph, hydrolog.Hyetograph)
        result = hyetograph.generate(
            total_mm=20.0, duration_min=60.0, timestep_min=15.0
        )
        assert float(np.sum(result.intensities_mm)) == pytest.approx(20.0)
        assert result.total_mm == pytest.approx(20.0)

    def test_euler_ii_puts_the_peak_in_the_second_block(self):
        result = hydrolog.EulerIIHyetograph(
            {15.0: 10.0, 30.0: 15.0, 45.0: 18.0, 60.0: 20.0}
        ).generate(total_mm=20.0, duration_min=60.0, timestep_min=15.0)
        assert result.intensities_mm.tolist() == pytest.approx([5.0, 10.0, 3.0, 2.0])

    def test_inverse_distance_weighting(self):
        stations = [
            hydrolog.Station("a", 0.0, 0.0, 10.0),
            hydrolog.Station("b", 2.0, 0.0, 20.0),
        ]
        result = hydrolog.inverse_distance_weighting(stations, 1.0, 0.0)
        assert result.areal_precipitation_mm == pytest.approx(15.0)

    def test_thiessen_polygons_weigh_by_area(self):
        stations = [
            hydrolog.Station("a", 0.0, 0.0, 10.0),
            hydrolog.Station("b", 2.0, 0.0, 20.0),
        ]
        result = hydrolog.thiessen_polygons(stations, {"a": 1.0, "b": 3.0})
        assert result.areal_precipitation_mm == pytest.approx(17.5)
        assert result.station_weights == {"a": 0.25, "b": 0.75}


class TestMorphometry:
    """The parameters of a watershed and the equal-area slope."""

    def test_watershed_parameters_keep_what_is_given(self):
        parameters = hydrolog.WatershedParameters(area_km2=10.0, length_km=5.0)
        assert parameters.to_dict() == {"area_km2": 10.0, "length_km": 5.0}

    def test_equal_area_slope_of_a_straight_profile(self):
        assert hydrolog.equal_area_slope([0.0, 1000.0], [0.0, 10.0]) == pytest.approx(
            0.01
        )

    def test_equal_area_slope_refuses_a_profile_below_its_outlet(self):
        with pytest.raises(hydrolog.InvalidParameterError):
            hydrolog.equal_area_slope([0.0, 1000.0], [10.0, 0.0])


class TestTypes:
    """A program computing with the library type-checks under ``--strict``."""

    def test_library_consumer_passes_mypy_strict(self, tmp_path):
        from mypy import api

        snippet = tmp_path / "library.py"
        snippet.write_text(textwrap.dedent(LIBRARY_CONSUMER), encoding="utf-8")
        stdout, stderr, status = api.run(
            [
                "--strict",
                "--no-incremental",
                "--cache-dir",
                str(tmp_path / "mypy-cache"),
                "--config-file",
                "",
                str(snippet),
            ]
        )
        errors = [line for line in stdout.splitlines() if ": error:" in line]
        assert errors == [], stdout + stderr
        revealed = [
            line.split('"')[1] for line in stdout.splitlines() if "Revealed" in line
        ]
        assert revealed == [
            "float",
            "float",
            "int",
            "int",
        ]
        assert status == 0
