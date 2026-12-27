"""Tests of the ``route`` operations: result, outflow file, check and conflicts."""

import csv
import math
from pathlib import Path

import numpy as np
import pytest
from szkarpawa import Notice, OperationOutput

from hydrolog.catalog.groups.route import FIELD_NAMES
from hydrolog.catalog.inputs import load_hydrograph
from hydrolog.exceptions import (
    CalculationError,
    ConflictError,
    InputDataError,
    InvalidParameterError,
    OutputError,
)
from hydrolog.operations import (
    RouteResult,
    route_cascade,
    route_lag,
    route_level_pool,
    route_muskingum,
    route_muskingum_cunge,
)
from hydrolog.routing import (
    CascadeReach,
    Hydrograph,
    LagReach,
    LevelPoolReach,
    MuskingumCungeReach,
    MuskingumReach,
)
from hydrolog.tool import TOOL

from ._routing_reference import (
    CFS_M3S,
    FT_M,
    IOWA_INFLOW,
    IOWA_K_MIN,
    IOWA_OUTFLOW,
    IOWA_STEP_MIN,
    IOWA_TIMES_MIN,
    IOWA_TOLERANCE,
    IOWA_X,
    NEH17_1_AVERAGE_INFLOW_CFS,
    NEH17_1_OUTFLOW_CFS,
    NEH17_1_ROUNDING_CFS,
    NEH17_1_TOLERANCE_CFS,
    NEH17_4_CELERITY_FT_PER_S,
    NEH17_4_INFLOW_CFS,
    NEH17_4_LENGTH_FT,
    NEH17_4_OUTFLOW_CFS,
    NEH17_4_SLOPE,
    NEH17_4_START_MIN,
    NEH17_4_STEP_MIN,
    NEH17_4_TOP_WIDTH_FT,
)

FIXTURES = Path(__file__).parents[1] / "fixtures"
FLOOD_INFLOW = FIXTURES / "flood_inflow.csv"
NEH_INFLOW = FIXTURES / "neh17_1_inflow.csv"
NEH_RATING = FIXTURES / "neh17_1_rating.csv"
POND_RATING = FIXTURES / "pond_rating.csv"
TIMES = [0.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0]
FLOOD = [0.0, 10.0, 40.0, 90.0, 60.0, 30.0, 10.0, 0.0]


def inline(**options):
    """The options of ``route lag`` for the inline flood."""
    return {"lag_min": 25.0, "times_min": TIMES, "discharge_m3_per_s": FLOOD, **options}


def fields_of(options):
    """The options under the names of the arguments of the class."""
    return {FIELD_NAMES.get(name, name): value for name, value in options.items()}


def assert_the_same_words(via_command, via_class):
    command, by_class = via_command.value.details, via_class.value.details
    assert by_class["reason"] == command["reason"]
    assert by_class["option"] == FIELD_NAMES.get(command["option"], command["option"])


def run(**options) -> OperationOutput:
    return route_lag(**inline(**options))


class TestResult:
    def test_the_series_is_in_the_result_without_an_output(self):
        output = run()

        result = output.result
        assert isinstance(result, RouteResult)
        assert result.times_min.tolist() == [i * 10.0 for i in range(11)]
        np.testing.assert_allclose(
            result.outflow_m3_per_s,
            [0.0, 0.0, 0.0, 5.0, 25.0, 65.0, 75.0, 45.0, 20.0, 5.0, 0.0],
            atol=1e-12,
        )
        assert output.files == ()
        assert output.check is False

    def test_the_summary_follows_from_the_series(self):
        result = run().result

        assert result.model == "lag"
        assert result.parameters == {"lag_min": 25.0, "lag_steps": 2.5}
        assert result.timestep_min == 10.0
        assert result.extension_min == 30.0
        assert (result.inflow_peak_m3_per_s, result.inflow_time_to_peak_min) == (
            90.0,
            30.0,
        )
        assert (result.outflow_peak_m3_per_s, result.outflow_time_to_peak_min) == (
            75.0,
            60.0,
        )
        assert result.peak_attenuation_percent == pytest.approx(100.0 * 15.0 / 90.0)
        assert result.peak_delay_min == 30.0
        assert result.inflow_volume_m3 == pytest.approx(144000.0)
        assert result.outflow_volume_m3 == pytest.approx(144000.0)
        assert abs(result.balance_error_m3) < 1e-6

    def test_the_notices_of_the_run_become_catalog_notices(self):
        notices = run().notices

        assert all(isinstance(notice, Notice) for notice in notices)
        assert [(n.level, n.code) for n in notices] == [
            ("info", "lag_interpolated"),
            ("info", "tail_extended"),
        ]

    def test_the_run_options_reach_the_model(self):
        result = run(initial_outflow_m3_per_s=5.0, extend_min=0.0).result

        assert result.extension_min == 0.0
        assert result.outflow_m3_per_s[0] == 5.0
        assert len(result.outflow_m3_per_s) == len(FLOOD)

    def test_a_file_input_gives_the_same_result_as_the_inline_lists(self):
        from_file = route_lag(lag_min=30.0, input_file=FLOOD_INFLOW).result
        hydrograph = load_hydrograph(input_file=FLOOD_INFLOW)
        inline_lists = route_lag(
            lag_min=30.0,
            times_min=hydrograph.times_min.tolist(),
            discharge_m3_per_s=hydrograph.discharge_m3_per_s.tolist(),
        ).result

        assert from_file.to_dict() == inline_lists.to_dict()

    def test_a_bad_parameter_or_table_is_a_validation_error(self):
        with pytest.raises(InvalidParameterError) as caught:
            route_lag(lag_min=0.0, times_min=TIMES, discharge_m3_per_s=FLOOD)
        assert caught.value.details["option"] == "lag_min"

        with pytest.raises(InvalidParameterError) as caught:
            route_lag(lag_min=10.0, times_min=[0, 10, 25], discharge_m3_per_s=[1, 2, 3])
        assert caught.value.details["reason"] == "irregular_step"

    def test_a_bad_file_is_a_data_error(self, tmp_path):
        path = tmp_path / "bad.csv"
        path.write_text(
            "time_min,discharge_m3_per_s\n0,1\n10,2\n25,3\n", encoding="utf-8"
        )

        with pytest.raises(InputDataError) as caught:
            route_lag(lag_min=10.0, input_file=path)

        assert caught.value.details["reason"] == "irregular_step"


class TestOutputFile:
    def test_the_outflow_is_written_as_a_hydrograph_table(self, tmp_path):
        target = tmp_path / "out" / "outflow.csv"

        output = run(output=target)

        expected = LagReach(25.0).route(Hydrograph(TIMES, FLOOD)).outflow
        assert target.read_bytes() == expected.to_table().encode()
        assert output.files == (target,)
        assert output.replaced == ()
        assert output.result.times_min is None
        assert output.result.outflow_m3_per_s is None
        assert output.result.outflow_peak_m3_per_s == 75.0

    def test_the_file_is_a_valid_input_of_the_next_command(self, tmp_path):
        target = tmp_path / "outflow.csv"
        run(output=target)

        again = route_lag(lag_min=20.0, input_file=target).result

        assert again.inflow_peak_m3_per_s == 75.0
        assert again.outflow_peak_m3_per_s == 75.0
        assert again.peak_delay_min == 20.0

    def test_an_existing_file_is_a_conflict_that_leaves_it_alone(self, tmp_path):
        target = tmp_path / "outflow.csv"
        target.write_text("keep me", encoding="utf-8")

        with pytest.raises(ConflictError) as caught:
            run(output=target)

        assert caught.value.details["reason"] == "output_exists"
        assert caught.value.details["paths"] == [str(target)]
        assert target.read_text(encoding="utf-8") == "keep me"

    def test_force_replaces_the_file_and_reports_it(self, tmp_path):
        target = tmp_path / "outflow.csv"
        target.write_text("old", encoding="utf-8")

        output = run(output=target, force=True)

        assert output.replaced == (str(target),)
        assert target.read_text(encoding="utf-8").startswith(
            "time_min,discharge_m3_per_s\n"
        )

    def test_the_output_must_not_be_the_input_file(self, tmp_path):
        source = tmp_path / "inflow.csv"
        source.write_text(Hydrograph(TIMES, FLOOD).to_table(), encoding="utf-8")
        before = source.read_bytes()

        with pytest.raises(InvalidParameterError) as caught:
            route_lag(lag_min=10.0, input_file=source, output=source, force=True)

        assert caught.value.details == {
            "option": "output",
            "reason": "conflict",
            "input": "input_file",
        }
        assert source.read_bytes() == before

    def test_an_invalid_inflow_writes_nothing(self, tmp_path):
        target = tmp_path / "out" / "outflow.csv"

        with pytest.raises(InvalidParameterError):
            route_lag(
                lag_min=10.0,
                times_min=[0, 10, 25],
                discharge_m3_per_s=[1, 2, 3],
                output=target,
            )

        assert not target.parent.exists()

    def test_an_unwritable_target_is_an_output_error(self, tmp_path):
        blocker = tmp_path / "file"
        blocker.write_text("x", encoding="utf-8")

        with pytest.raises(OutputError) as caught:
            run(output=blocker / "outflow.csv")

        assert caught.value.details["reason"] == "output_unwritable"


class TestCheck:
    def test_with_an_output_it_plans_and_writes_nothing(self, tmp_path):
        target = tmp_path / "outflow.csv"

        output = run(output=target, check=True)

        assert output.check is True
        assert output.result["targets"] == [
            {"option": "output", "path": str(path), "action": "write"}
            for path in (target, tmp_path / "PROVENANCE.json")
        ]
        assert list(tmp_path.iterdir()) == []

    def test_the_plan_of_an_existing_file_shows_the_conflict_or_the_replacement(
        self, tmp_path
    ):
        target = tmp_path / "outflow.csv"
        target.write_text("old", encoding="utf-8")

        without = run(output=target, check=True).result["targets"][0]
        forced = run(output=target, check=True, force=True).result["targets"][0]

        assert (without["action"], without["reason"]) == ("conflict", "output_exists")
        assert forced["action"] == "replace"
        assert target.read_text(encoding="utf-8") == "old"

    def test_without_an_output_there_is_nothing_to_plan_and_it_computes(self):
        output = run(check=True)

        assert output.check is False
        assert isinstance(output.result, RouteResult)
        assert output.result.outflow_peak_m3_per_s == 75.0


class TestThroughTheCatalog:
    def test_an_example_option_set_gives_a_valid_envelope(self, tmp_path):
        envelope = TOOL.run_command(
            "route lag",
            {
                "lag_min": 30.0,
                "input_file": str(FLOOD_INFLOW),
                "output": str(tmp_path / "outflow.csv"),
            },
        ).to_dict()

        assert envelope["result"]["schema"] == "hydrolog-route-lag/1"
        assert [record["status"] for record in envelope["result"]["files"]] == [
            "written"
        ]
        assert envelope["result"]["outflow_m3_per_s"] is None

    def test_the_inline_and_the_file_alternative_exclude_each_other(self):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command("route lag", inline(input_file=str(FLOOD_INFLOW)))

        assert caught.value.details["reason"] == "one_of"


class TestRouteMuskingum:
    def iowa(self, **options) -> OperationOutput:
        return route_muskingum(
            k_min=IOWA_K_MIN,
            muskingum_x=IOWA_X,
            subreaches=1,
            times_min=IOWA_TIMES_MIN,
            discharge_m3_per_s=IOWA_INFLOW,
            extend_min=0.0,
            **options,
        )

    def test_the_published_example_gives_the_published_outflow(self):
        result = self.iowa().result

        assert isinstance(result, RouteResult)
        np.testing.assert_allclose(
            result.outflow_m3_per_s, IOWA_OUTFLOW, rtol=0, atol=IOWA_TOLERANCE
        )
        assert result.times_min.tolist() == IOWA_TIMES_MIN

    def test_the_summary_of_the_published_example(self):
        result = self.iowa().result

        assert result.model == "muskingum"
        assert result.timestep_min == IOWA_STEP_MIN
        assert result.parameters["subreaches"] == 1
        assert result.parameters["substeps"] == 1
        assert (result.inflow_peak_m3_per_s, result.inflow_time_to_peak_min) == (
            680.0,
            3 * IOWA_STEP_MIN,
        )
        assert result.outflow_time_to_peak_min == pytest.approx(5 * IOWA_STEP_MIN)
        assert result.outflow_peak_m3_per_s == pytest.approx(487.2, abs=IOWA_TOLERANCE)
        assert result.peak_delay_min == pytest.approx(2 * IOWA_STEP_MIN)
        assert result.peak_attenuation_percent == pytest.approx(
            100.0 * (1.0 - 487.2 / 680.0), abs=0.01
        )
        # the water the reach holds: K [X I + (1 - X) O] at the first and last ordinate
        assert result.storage_start_m3 == pytest.approx(IOWA_K_MIN * 60.0 * 100.0)
        assert result.storage_end_m3 > result.storage_start_m3
        assert abs(result.balance_error_m3) < 1e-6 * result.inflow_volume_m3

    def test_the_notices_of_a_divided_step_become_catalog_notices(self):
        # K = 0.4 steps: no whole number of sub-reaches fits, the step is halved
        output = route_muskingum(
            k_min=4.0, muskingum_x=0.2, times_min=TIMES, discharge_m3_per_s=FLOOD
        )

        assert output.result.parameters["substeps"] == 2
        assert all(isinstance(notice, Notice) for notice in output.notices)
        assert [(n.level, n.code) for n in output.notices] == [
            ("info", "substeps_added"),
            ("info", "tail_extended"),
        ]

    def test_a_number_of_sub_reaches_outside_the_window_is_a_validation_error(self):
        with pytest.raises(InvalidParameterError) as caught:
            route_muskingum(
                k_min=60.0,
                muskingum_x=0.2,
                subreaches=2,
                times_min=TIMES,
                discharge_m3_per_s=FLOOD,
            )

        details = caught.value.details
        assert (details["option"], details["reason"]) == (
            "subreaches",
            "unstable_timestep",
        )
        assert (details["minimum"], details["maximum"]) == (3, 9)

    def test_the_outflow_file_is_the_inflow_of_the_next_reach(self, tmp_path):
        target = tmp_path / "upstream.csv"
        first = route_muskingum(
            k_min=40.0, muskingum_x=0.2, input_file=FLOOD_INFLOW, output=target
        )
        series = load_hydrograph(input_file=target)

        from_file = route_muskingum(
            k_min=30.0, muskingum_x=0.1, input_file=target
        ).result
        from_memory = route_muskingum(
            k_min=30.0,
            muskingum_x=0.1,
            times_min=series.times_min.tolist(),
            discharge_m3_per_s=series.discharge_m3_per_s.tolist(),
        ).result

        assert first.result.outflow_m3_per_s is None
        assert from_file.to_dict() == from_memory.to_dict()
        assert from_file.inflow_peak_m3_per_s == first.result.outflow_peak_m3_per_s

    @pytest.mark.parametrize(
        ("name", "value"),
        [
            ("muskingum_x", 0.51),
            ("muskingum_x", -0.01),
            ("k_min", 0.0),
            ("k_min", -5.0),
            ("subreaches", 0),
            ("subreaches", 2.5),
        ],
    )
    def test_the_command_and_the_class_refuse_a_value_in_the_same_words(
        self, name, value
    ):
        options = {"k_min": 60.0, "muskingum_x": 0.2, **{name: value}}

        with pytest.raises(InvalidParameterError) as via_command:
            TOOL.run_command(
                "route muskingum",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )
        with pytest.raises(InvalidParameterError) as via_class:
            MuskingumReach(**fields_of(options))

        assert_the_same_words(via_command, via_class)

    def test_an_example_option_set_gives_a_valid_envelope(self, tmp_path):
        envelope = TOOL.run_command(
            "route muskingum",
            {
                "k_min": 40.0,
                "muskingum_x": 0.2,
                "input_file": str(FLOOD_INFLOW),
                "output": str(tmp_path / "outflow.csv"),
            },
        ).to_dict()

        assert envelope["result"]["schema"] == "hydrolog-route-muskingum/1"
        assert [record["status"] for record in envelope["result"]["files"]] == [
            "written"
        ]
        assert envelope["result"]["parameters"]["subreaches"] == 4
        assert envelope["result"]["outflow_m3_per_s"] is None


class TestRouteMuskingumCunge:
    SECTION = {
        "length_km": 5.0,
        "slope_m_per_m": 0.001,
        "manning_n": 0.03,
        "bottom_width_m": 10.0,
        "side_slope_m_per_m": 2.0,
    }
    WAVE = {
        "length_km": 5.0,
        "slope_m_per_m": 0.001,
        "celerity_m_per_s": 1.0,
        "top_width_m": 20.0,
    }

    def neh(self, **options) -> OperationOutput:
        """Example 17-4 of NEH-630 in SI, with the published celerity and top width."""
        count = len(NEH17_4_INFLOW_CFS)
        arguments = {
            "length_km": NEH17_4_LENGTH_FT * FT_M / 1000.0,
            "slope_m_per_m": NEH17_4_SLOPE,
            "celerity_m_per_s": NEH17_4_CELERITY_FT_PER_S * FT_M,
            "top_width_m": NEH17_4_TOP_WIDTH_FT * FT_M,
            "times_min": [
                NEH17_4_START_MIN + NEH17_4_STEP_MIN * i for i in range(count)
            ],
            "discharge_m3_per_s": [q * CFS_M3S for q in NEH17_4_INFLOW_CFS],
            "extend_min": 0.0,
            **options,
        }
        return route_muskingum_cunge(**arguments)

    def test_the_published_example_gives_the_published_outflow(self):
        output = self.neh()
        result = output.result

        assert isinstance(result, RouteResult)
        # the exact weights differ from the three printed decimals, which moves the
        # outflow by up to 0.24 ft3/s (0.04 % of the peak): 0.25 is the bound
        np.testing.assert_allclose(
            result.outflow_m3_per_s / CFS_M3S, NEH17_4_OUTFLOW_CFS, rtol=0, atol=0.25
        )
        assert result.outflow_time_to_peak_min == pytest.approx(13.1 * 60.0)
        assert result.parameters["subreaches"] == 1
        assert result.parameters["k_min"] * 60.0 == pytest.approx(605.07, abs=0.005)
        assert result.parameters["x"] == pytest.approx(-0.254, abs=5e-4)
        assert abs(result.balance_error_m3) < 1e-9 * result.inflow_volume_m3
        # the printed table ends in the recession: the axis is not extended (extend_min
        # 0) and nothing else was changed in the NRCS grid or the time step
        assert [(n.level, n.code) for n in output.notices] == [
            ("warning", "tail_truncated")
        ]

    def test_the_section_of_the_example_gives_the_table_to_the_celerity(self):
        # b = 15 ft, 2:1, n = 0.04: Manning's celerity is 2 % below the text's m Q / A
        output = route_muskingum_cunge(
            length_km=NEH17_4_LENGTH_FT * FT_M / 1000.0,
            slope_m_per_m=NEH17_4_SLOPE,
            manning_n=0.04,
            bottom_width_m=15.0 * FT_M,
            side_slope_m_per_m=2.0,
            times_min=[NEH17_4_START_MIN + NEH17_4_STEP_MIN * i for i in range(37)],
            discharge_m3_per_s=[q * CFS_M3S for q in NEH17_4_INFLOW_CFS],
            extend_min=0.0,
        )

        np.testing.assert_allclose(
            output.result.outflow_m3_per_s / CFS_M3S,
            NEH17_4_OUTFLOW_CFS,
            rtol=0,
            atol=2.5,
        )

    @pytest.mark.parametrize(
        ("options", "given"),
        [
            ({"length_km": 5.0, "slope_m_per_m": 0.001}, []),
            (
                {
                    "length_km": 5.0,
                    "slope_m_per_m": 0.001,
                    "manning_n": 0.03,
                    "celerity_m_per_s": 1.0,
                },
                ["manning_n", "celerity_m_per_s"],
            ),
            ({**SECTION, **WAVE}, None),
        ],
        ids=["none", "halves", "both"],
    )
    def test_exactly_one_group_of_hydraulics_is_needed(self, options, given):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "route muskingum-cunge",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )

        details = caught.value.details
        reason = "one_of" if given is None else "missing_option"
        assert details["reason"] == reason
        assert details["groups"] == [
            ["manning_n", "bottom_width_m"],
            ["celerity_m_per_s", "top_width_m"],
        ]
        if given is not None:
            assert details["given"] == given

    @pytest.mark.parametrize(
        ("base", "name", "value"),
        [
            (SECTION, "length_km", 0.0),
            (SECTION, "slope_m_per_m", -0.001),
            (SECTION, "manning_n", 0.0),
            (SECTION, "bottom_width_m", -1.0),
            (SECTION, "side_slope_m_per_m", -0.5),
            (WAVE, "celerity_m_per_s", 0.0),
            (WAVE, "top_width_m", -3.0),
            (WAVE, "reference_discharge_m3_per_s", 0.0),
        ],
    )
    def test_the_command_and_the_class_refuse_a_value_in_the_same_words(
        self, base, name, value
    ):
        options = {**base, name: value}

        with pytest.raises(InvalidParameterError) as via_command:
            TOOL.run_command(
                "route muskingum-cunge",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )
        with pytest.raises(InvalidParameterError) as via_class:
            MuskingumCungeReach(**fields_of(options))

        assert_the_same_words(via_command, via_class)

    def test_a_short_flat_reach_is_routed_as_a_reservoir_with_a_warning(self):
        # D = 200 / (60 * 0.0002 * 1) = 16,667 m against a 100 m reach: no grid
        envelope = TOOL.run_command(
            "route muskingum-cunge",
            {
                "length_km": 0.1,
                "slope_m_per_m": 0.0002,
                "celerity_m_per_s": 1.0,
                "top_width_m": 60.0,
                "reference_discharge_m3_per_s": 200.0,
                "times_min": TIMES,
                "discharge_m3_per_s": FLOOD,
            },
        ).to_dict()

        parameters = envelope["result"]["parameters"]
        assert (parameters["scheme"], parameters["n"]) == ("linear_reservoir", 1)
        assert parameters["k_min"] == pytest.approx(100.0 / 60.0)
        warning = envelope["notices"][0]
        assert (warning["level"], warning["code"]) == ("warning", "diffusion_dominated")
        assert warning["details"]["length_m"] == pytest.approx(100.0)
        assert min(envelope["result"]["outflow_m3_per_s"]) >= 0.0

    def test_an_example_option_set_gives_a_valid_envelope(self, tmp_path):
        envelope = TOOL.run_command(
            "route muskingum-cunge",
            {
                **self.SECTION,
                "input_file": str(FLOOD_INFLOW),
                "output": str(tmp_path / "outflow.csv"),
            },
        ).to_dict()

        assert envelope["result"]["schema"] == "hydrolog-route-muskingum-cunge/1"
        assert [record["status"] for record in envelope["result"]["files"]] == [
            "written"
        ]
        assert envelope["result"]["outflow_m3_per_s"] is None
        assert [notice["code"] for notice in envelope["notices"]] == [
            "timestep_refined",
            "tail_extended",
        ]


class TestRouteCascade:
    def test_one_reservoir_gives_its_closed_form(self):
        # n = 1 and a step equal to K: the inflow is a hat on the second ordinate, and
        # the weights of the kernel are 1/e, (1 - 1/e)^2 and (1 - 1/e)^2 / e^m by hand
        output = route_cascade(
            n=1,
            k_min=10.0,
            times_min=[0, 10, 20, 30, 40, 50],
            discharge_m3_per_s=[0.0, 1.0, 0.0, 0.0, 0.0, 0.0],
            extend_min=0.0,
        )

        e = math.exp(-1.0)
        square = (1.0 - e) ** 2
        np.testing.assert_allclose(
            output.result.outflow_m3_per_s,
            [0.0, e] + [square * e**m for m in range(4)],
            rtol=0,
            atol=1e-13,
        )
        assert output.result.model == "cascade"
        assert output.result.parameters == {
            "n": 1.0,
            "k_min": 10.0,
            "lag_min": 10.0,
            "timestep_over_k": 1.0,
        }

    def test_a_step_far_longer_than_the_storage_constant_is_routed_as_it_is(self):
        # TIMES has a step of 10 min: ten storage constants, where a recurrence would
        # be unstable or would have to divide the step
        output = route_cascade(
            n=2, k_min=1.0, times_min=TIMES, discharge_m3_per_s=FLOOD
        )

        result = output.result
        assert result.parameters["timestep_over_k"] == 10.0
        assert [notice.code for notice in output.notices] == ["tail_extended"]
        assert result.timestep_min == 10.0
        assert result.outflow_m3_per_s.min() >= 0.0
        assert result.outflow_peak_m3_per_s == pytest.approx(
            result.inflow_peak_m3_per_s, rel=0.2
        )

    def test_the_travel_time_of_the_reach_fixes_the_storage_constant(self):
        # 12 km at 2 m/s is 100 min: four reservoirs of 25 min
        by_reach = route_cascade(
            n=4,
            length_km=12.0,
            celerity_m_per_s=2.0,
            times_min=TIMES,
            discharge_m3_per_s=FLOOD,
        ).result
        by_storage = route_cascade(
            n=4, k_min=25.0, times_min=TIMES, discharge_m3_per_s=FLOOD
        ).result

        np.testing.assert_allclose(
            by_reach.outflow_m3_per_s,
            by_storage.outflow_m3_per_s,
            rtol=1e-12,
            atol=1e-12,
        )
        assert by_reach.parameters["k_min"] == pytest.approx(25.0, rel=1e-12)
        assert by_reach.parameters["lag_min"] == pytest.approx(100.0, rel=1e-12)
        assert by_reach.parameters["length_km"] == 12.0
        assert "length_km" not in by_storage.parameters

    def test_the_volume_balance_is_the_quadrature_error_of_the_series(self):
        result = route_cascade(n=3, k_min=20.0, input_file=FLOOD_INFLOW).result

        # the outflow between the ordinates is a curve: the trapezoid volume is off by
        # a few m3 in 240,000, at rest at both ends
        assert abs(result.balance_error_m3) < 1e-4 * result.inflow_volume_m3
        assert result.storage_end_m3 == pytest.approx(result.storage_start_m3, rel=0.05)

    @pytest.mark.parametrize(
        ("options", "given"),
        [
            ({"n": 3.0}, []),
            ({"n": 3.0, "length_km": 12.0}, ["length_km"]),
            ({"n": 3.0, "celerity_m_per_s": 2.0}, ["celerity_m_per_s"]),
            (
                {"n": 3.0, "k_min": 20.0, "length_km": 12.0, "celerity_m_per_s": 2.0},
                None,
            ),
        ],
        ids=["none", "length", "celerity", "both"],
    )
    def test_exactly_one_time_scale_is_needed(self, options, given):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "route cascade",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )

        details = caught.value.details
        reason = "one_of" if given is None else "missing_option"
        assert details["reason"] == reason
        assert details["groups"] == [["k_min"], ["length_km", "celerity_m_per_s"]]
        if given is not None:
            assert details["given"] == given

    @pytest.mark.parametrize(
        ("base", "name", "value"),
        [
            ({"k_min": 20.0}, "n", 0.0),
            ({"k_min": 20.0}, "n", -2.0),
            ({"k_min": 20.0}, "k_min", 0.0),
            ({"length_km": 12.0, "celerity_m_per_s": 2.0}, "length_km", -1.0),
            ({"length_km": 12.0, "celerity_m_per_s": 2.0}, "celerity_m_per_s", 0.0),
        ],
    )
    def test_the_command_and_the_class_refuse_a_value_in_the_same_words(
        self, base, name, value
    ):
        options = {"n": 3.0, **base, name: value}

        with pytest.raises(InvalidParameterError) as via_command:
            TOOL.run_command(
                "route cascade",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )
        with pytest.raises(InvalidParameterError) as via_class:
            CascadeReach(**options)

        for key in ("option", "reason"):
            assert via_class.value.details[key] == via_command.value.details[key]

    def test_an_example_option_set_gives_a_valid_envelope(self, tmp_path):
        envelope = TOOL.run_command(
            "route cascade",
            {
                "n": 3.0,
                "k_min": 20.0,
                "input_file": str(FLOOD_INFLOW),
                "output": str(tmp_path / "outflow.csv"),
            },
        ).to_dict()

        assert envelope["result"]["schema"] == "hydrolog-route-cascade/1"
        assert [record["status"] for record in envelope["result"]["files"]] == [
            "written"
        ]
        assert envelope["result"]["parameters"]["lag_min"] == 60.0
        assert envelope["result"]["outflow_m3_per_s"] is None
        assert [notice["code"] for notice in envelope["notices"]] == ["tail_extended"]


def read_columns(path: Path) -> dict[str, list[float]]:
    """The columns of a numeric CSV fixture, read without the code under test."""
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return {name: [float(row[name]) for row in rows] for name in rows[0]}


class TestRouteLevelPool:
    def test_example_17_1_through_the_command_is_the_printed_table(self):
        # the SI fixtures of Tables 17-4 and 17-7 (30 min, 19 ordinates, rounded to
        # 1e-6 m3/s): the outflow is printed to 1 ft3/s
        output = route_level_pool(
            rating_file=NEH_RATING, input_file=NEH_INFLOW, extend_min=0.0
        )

        result = output.result
        np.testing.assert_allclose(
            result.outflow_m3_per_s / CFS_M3S,
            NEH17_1_OUTFLOW_CFS,
            rtol=0,
            atol=NEH17_1_TOLERANCE_CFS,
        )
        assert result.model == "level-pool"
        assert result.outflow_time_to_peak_min == 180.0
        assert result.parameters["substeps"] == 1
        assert "stage_peak_m" not in result.parameters

    def test_the_printed_average_inflows_give_the_table_to_its_rounding(self):
        # Table 17-7 prints an average that ends in .5 rounded up, so its ordinates are
        # 1 ft3/s above the table of inflows at 2.5, 3.5, 4.5 and 5.5 h
        ordinates = [0.0]
        for average in NEH17_1_AVERAGE_INFLOW_CFS[1:]:
            ordinates.append(2.0 * average - ordinates[-1])
        table = read_columns(NEH_RATING)

        result = route_level_pool(
            storage_m3=table["storage_m3"],
            outflow_m3_per_s=table["outflow_m3_per_s"],
            times_min=[30.0 * i for i in range(len(ordinates))],
            discharge_m3_per_s=[cfs * CFS_M3S for cfs in ordinates],
            extend_min=0.0,
        ).result

        np.testing.assert_allclose(
            result.outflow_m3_per_s / CFS_M3S,
            NEH17_1_OUTFLOW_CFS,
            rtol=0,
            atol=NEH17_1_ROUNDING_CFS,
        )

    def test_a_rating_file_gives_the_same_result_as_the_inline_table(self):
        table = read_columns(NEH_RATING)
        inflow = read_columns(NEH_INFLOW)

        from_file = route_level_pool(rating_file=NEH_RATING, input_file=NEH_INFLOW)
        inline_lists = route_level_pool(
            storage_m3=table["storage_m3"],
            outflow_m3_per_s=table["outflow_m3_per_s"],
            times_min=inflow["time_min"],
            discharge_m3_per_s=inflow["discharge_m3_per_s"],
        )

        assert from_file.result.to_dict() == inline_lists.result.to_dict()

    def test_the_stage_of_the_file_is_reported_at_the_peak_storage(self):
        table = read_columns(POND_RATING)

        result = route_level_pool(
            rating_file=POND_RATING, input_file=FLOOD_INFLOW
        ).result

        # the stage on the straight line of the table at the peak storage
        assert result.parameters["stage_peak_m"] == pytest.approx(
            np.interp(
                result.parameters["storage_peak_m3"],
                table["storage_m3"],
                table["stage_m"],
            ),
            rel=1e-12,
        )
        assert (
            result.parameters["stage_peak_time_min"]
            == (result.parameters["storage_peak_time_min"])
        )
        assert abs(result.balance_error_m3) < 1e-6 * result.inflow_volume_m3

    def test_a_step_too_long_for_the_table_is_divided_and_says_so(self):
        # K = dS/dO = 3,600 s, so the step may be 2 K = 120 min: 300 min takes 3 parts
        output = route_level_pool(
            storage_m3=[0.0, 3600.0],
            outflow_m3_per_s=[0.0, 1.0],
            times_min=[0.0, 300.0, 600.0, 900.0],
            discharge_m3_per_s=[0.0, 0.5, 0.5, 0.0],
        )

        assert output.result.parameters["substeps"] == 3
        assert output.result.parameters["timestep_limit_min"] == pytest.approx(120.0)
        assert "timestep_refined" in [notice.code for notice in output.notices]

    @pytest.mark.parametrize(
        ("options", "given", "missing"),
        [
            ({}, [], ["storage_m3", "outflow_m3_per_s"]),
            ({"storage_m3": [0.0, 1.0]}, ["storage_m3"], ["outflow_m3_per_s"]),
            ({"outflow_m3_per_s": [0.0, 1.0]}, ["outflow_m3_per_s"], ["storage_m3"]),
            (
                {
                    "storage_m3": [0.0, 1.0],
                    "outflow_m3_per_s": [0.0, 1.0],
                    "rating_file": str(NEH_RATING),
                },
                ["storage_m3", "outflow_m3_per_s", "rating_file"],
                None,
            ),
            ({"stage_m": [0.0, 1.0]}, [], ["storage_m3", "outflow_m3_per_s"]),
        ],
        ids=["none", "storage only", "outflow only", "both", "stage only"],
    )
    def test_exactly_one_source_of_the_table_is_needed(self, options, given, missing):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "route level-pool",
                {**options, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )

        details = caught.value.details
        reason = "one_of" if missing is None else "missing_option"
        assert details["reason"] == reason
        assert details["groups"] == [
            ["storage_m3", "outflow_m3_per_s"],
            ["rating_file"],
        ]
        assert details["given"] == given
        assert details.get("missing") == missing

    def test_a_stage_belongs_to_the_inline_table_not_to_the_file(self):
        with pytest.raises(InvalidParameterError) as caught:
            route_level_pool(
                rating_file=NEH_RATING, stage_m=[0.0, 1.0], input_file=NEH_INFLOW
            )

        assert caught.value.details == {"option": "stage_m", "reason": "conflict"}

    @pytest.mark.parametrize(
        "table",
        [
            {"storage_m3": [0, 10, 5], "outflow_m3_per_s": [0, 1, 2]},
            {"storage_m3": [0, 10, 20], "outflow_m3_per_s": [0, 2, 1]},
            {"storage_m3": [0, 10, 10], "outflow_m3_per_s": [0, 1, 1]},
            {"storage_m3": [0, 10, 20], "outflow_m3_per_s": [0, 1]},
            {"storage_m3": [0], "outflow_m3_per_s": [0]},
            {"storage_m3": [0, 10], "outflow_m3_per_s": [0, 1], "stage_m": [1, 0]},
            {"storage_m3": [0, 10], "outflow_m3_per_s": [0, 1], "subreaches": 0},
        ],
        ids=[
            "storage decreasing",
            "outflow decreasing",
            "repeated row",
            "length mismatch",
            "one row",
            "stage decreasing",
            "no sub-reach",
        ],
    )
    def test_the_command_and_the_class_refuse_a_table_in_the_same_words(self, table):
        with pytest.raises(InvalidParameterError) as via_command:
            TOOL.run_command(
                "route level-pool",
                {**table, "times_min": TIMES, "discharge_m3_per_s": FLOOD},
            )
        with pytest.raises(InvalidParameterError) as via_class:
            LevelPoolReach(**fields_of(table))

        assert_the_same_words(via_command, via_class)

    def test_a_bad_rating_file_is_a_data_error_that_names_the_row(self, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text(
            "storage_m3,outflow_m3_per_s\n0,0\n100,10\n90,20\n", encoding="utf-8"
        )

        with pytest.raises(InputDataError) as caught:
            route_level_pool(rating_file=path, input_file=FLOOD_INFLOW)

        details = caught.value.details
        assert details["reason"] == "decreasing"
        assert (details["column"], details["row"]) == ("storage_m3", 3)
        assert details["path"] == str(path)

    def test_a_rating_file_without_a_column_is_a_data_error(self, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text("storage_m3,flow\n0,0\n100,10\n", encoding="utf-8")

        with pytest.raises(InputDataError) as caught:
            route_level_pool(rating_file=path, input_file=FLOOD_INFLOW)

        details = caught.value.details
        assert details["reason"] == "missing_column"
        assert details["column"] == "outflow_m3_per_s"
        assert details["available"] == ["storage_m3", "flow"]

    def test_the_output_must_not_be_the_rating_file(self, tmp_path):
        rating = tmp_path / "rating.csv"
        rating.write_bytes(NEH_RATING.read_bytes())
        before = rating.read_bytes()

        with pytest.raises(InvalidParameterError) as caught:
            route_level_pool(
                rating_file=rating, input_file=NEH_INFLOW, output=rating, force=True
            )

        assert caught.value.details == {
            "option": "output",
            "reason": "conflict",
            "input": "rating_file",
        }
        assert rating.read_bytes() == before

    def test_a_flood_beyond_the_table_is_a_calculation_error_and_writes_nothing(
        self, tmp_path
    ):
        target = tmp_path / "out" / "outflow.csv"

        with pytest.raises(CalculationError) as caught:
            route_level_pool(
                storage_m3=[0.0, 36000.0],
                outflow_m3_per_s=[0.0, 10.0],
                times_min=[0.0, 60.0, 120.0, 180.0, 240.0, 300.0],
                discharge_m3_per_s=[0.0, 20.0, 20.0, 20.0, 20.0, 0.0],
                output=target,
            )

        assert caught.value.details["reason"] == "table_exceeded"
        assert not target.parent.exists()

    def test_an_example_option_set_gives_a_valid_envelope(self, tmp_path):
        envelope = TOOL.run_command(
            "route level-pool",
            {
                "rating_file": str(POND_RATING),
                "input_file": str(FLOOD_INFLOW),
                "output": str(tmp_path / "outflow.csv"),
            },
        ).to_dict()

        assert envelope["result"]["schema"] == "hydrolog-route-level-pool/1"
        assert [record["status"] for record in envelope["result"]["files"]] == [
            "written"
        ]
        assert envelope["result"]["parameters"]["subreaches"] == 1
        assert envelope["result"]["outflow_m3_per_s"] is None
        assert envelope["inputs"]["subreaches"] == 1
        assert [notice["code"] for notice in envelope["notices"]] == ["tail_extended"]
