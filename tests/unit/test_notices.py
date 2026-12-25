"""Tests of Hydrolog's notice codes: its own warnings, its registry and its routing.

Every notice has a stable code of ``NOTICES``: a warning of Hydrolog's own
(``hydrolog._warnings``) gives the code, message and details of its class, and the
registry of Hydrolog, the framework's codes extended with Hydrolog's, words each of
them. The registry, the capture and the framework's warnings themselves are
Szkarpawa's (its ``tests/unit/test_notices.py`` and ``test_warnings.py``).
"""

from __future__ import annotations

import copy
import pickle
import string
import warnings

import pytest
from szkarpawa import (
    Deprecated,
    Notice,
    OutsideApplicability,
    OutsideUnverifiedRange,
    SzkarpawaWarning,
    UnreferencedFormula,
    capture_warnings,
)

from hydrolog._warnings import (
    LIBRARY_WARNINGS,
    AccuracyLimit,
    DiffusionDominated,
    HydrologWarning,
    IncompleteYears,
    IntervalNotComputed,
    IuhPeakUndefined,
    JunctionTailHeld,
    LagInterpolated,
    NegativeQuantiles,
    PositionsIgnored,
    SmallSample,
    SubreachesAdjusted,
    SubstepsAdded,
    TailExtended,
    TailTruncated,
    TimestepRefined,
    UhDurationRaised,
    UhModelMismatch,
    UhSubsteps,
    UhVolumeIncomplete,
    UnitNotRead,
    UnknownHyetographType,
)
from hydrolog.catalog.notices import NOTICES
from hydrolog.operations import route_lag, route_network
from hydrolog.routing import RUNOFF_MODELS
from hydrolog.routing.network import _observed

from ._network_documents import document, outlet
from ._routing_extensions import Share

FRAMEWORK_WARNINGS = (
    OutsideApplicability,
    OutsideUnverifiedRange,
    UnreferencedFormula,
    Deprecated,
)
"""The framework's warnings that Hydrolog's formulas and documents issue."""

SAMPLES: dict[type[SzkarpawaWarning], dict[str, object]] = {
    OutsideApplicability: {
        "method": "kirpich",
        "parameter": "length_km",
        "field": "channel_length_km",
        "value": 120.0,
        "minimum": 0.001,
        "maximum": 80.0,
        "constraint": None,
        "condition": None,
        "source": None,
    },
    OutsideUnverifiedRange: {
        "method": "nash",
        "parameter": "n",
        "field": "nash_n",
        "value": 12.0,
        "minimum": 1.0,
        "maximum": 10.0,
        "constraint": None,
        "condition": None,
        "source": None,
    },
    SmallSample: {"years": 6, "minimum": 10},
    NegativeQuantiles: {"return_periods": [500.0, 1000.0], "zero_return_period": 312.5},
    IntervalNotComputed: {
        "reason": "below_physical_range",
        "confidence_levels": [0.95],
        "distribution": "gev",
        "fit_method": "mle",
        "return_periods": [500.0, 1000.0],
        "complete_years": None,
        "required_years": None,
    },
    IncompleteYears: {
        "skipped": 2,
        "total": 31,
        "years": [1991, 2021],
        "days_with_data": [304, 61],
        "days_in_year": [365, 365],
    },
    UnitNotRead: {
        "path": "pond.csv",
        "column": "stage_m [m a.s.l.]",
        "declared": "m a.s.l.",
        "unit": "m",
    },
    UnknownHyetographType: {
        "hyetograph_type": "gamma",
        "allowed": ["beta", "block", "euler_ii", "triangular"],
    },
    UhModelMismatch: {"uh_model": "scs", "result_uh_model": "nash"},
    UhSubsteps: {
        "timestep_min": 1440.0,
        "maximum_min": 193.605,
        "substeps": 93,
        "substep_min": 15.4839,
    },
    UhDurationRaised: {"duration_min": 5.0, "timestep_min": 30.0},
    UhVolumeIncomplete: {
        "volume_mm": 0.99523,
        "lost_volume_mm": 0.00477,
        "end_min": 335.0,
    },
    IuhPeakUndefined: {"n": 0.5, "k_min": 30.0},
    PositionsIgnored: {"reason": "partial", "node_id": "R3"},
    JunctionTailHeld: {
        "inflows": ["A", "B"],
        "added_volume_m3": 2400,
        "added_percent": 5,
    },
    TailExtended: {"extension_min": 90.0},
    TailTruncated: {"duration_min": 6480.0},
    LagInterpolated: {"lag_min": 25.0, "lag_steps": 2.5, "timestep_min": 10.0},
    TimestepRefined: {
        "timestep_min": 60.0,
        "substeps": 3,
        "substep_min": 20.0,
        "rise_steps": None,
        "minimum_rise_steps": None,
        "subreaches": 2,
        "storage_constant_min": 11.0,
        "maximum_timestep_min": 22.0,
        "minimum_flow_m3_per_s": 7.0,
        "maximum_flow_m3_per_s": 41.0,
    },
    SubstepsAdded: {
        "timestep_min": 10.0,
        "substeps": 4,
        "substep_min": 2.5,
        "k_min": 7.0,
        "muskingum_x": 0.4,
        "subreaches": 3,
    },
    SubreachesAdjusted: {
        "length_m": 5000.0,
        "preferred_step_m": 1200.0,
        "preferred_subreaches": 4,
        "subreaches": 3,
        "step_m": 1666.0,
    },
    AccuracyLimit: {
        "step_m": 850.0,
        "grid_reynolds_number": 9.0,
        "limit": 6.0,
        "courant_number": 0.78,
    },
    DiffusionDominated: {
        "length_m": 100.0,
        "timestep_min": 10.0,
        "maximum_substeps": 77,
        "celerity_m_per_s": 1.5,
        "diffusion_length_m": 3333.0,
        "muskingum_x": -16.2,
        "reservoirs": 2,
        "k_min": 1.66,
    },
    UnreferencedFormula: {
        "formula": "rating_curve_plausibility",
        "title": "Plausibility of a rating curve",
        "formula_version": 1,
    },
    Deprecated: {
        "name": "hietogram_type",
        "replacement": "hyetograph_type",
        "removed_in": None,
    },
}


def _fields(template: str) -> set[str]:
    """The names of the fields of a ``str.format`` template."""
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


class TestLibraryWarnings:
    def test_the_codes_of_the_classes(self):
        assert [kind.code() for kind in LIBRARY_WARNINGS] == [
            "small_sample",
            "negative_quantiles",
            "interval_not_computed",
            "incomplete_years",
            "unit_not_read",
            "unknown_hyetograph_type",
            "uh_model_mismatch",
            "uh_substeps",
            "uh_duration_raised",
            "uh_volume_incomplete",
            "iuh_peak_undefined",
            "positions_ignored",
            "junction_tail_held",
            "tail_extended",
            "tail_truncated",
            "lag_interpolated",
            "timestep_refined",
            "substeps_added",
            "subreaches_adjusted",
            "accuracy_limit",
            "diffusion_dominated",
        ]

    def test_every_subclass_is_listed(self):
        found: set[type[HydrologWarning]] = set()
        pending = [HydrologWarning]
        while pending:
            for kind in pending.pop().__subclasses__():
                found.add(kind)
                pending.append(kind)
        assert found == set(LIBRARY_WARNINGS)

    @pytest.mark.parametrize("kind", LIBRARY_WARNINGS, ids=lambda k: k.__name__)
    def test_the_registry_has_the_level_template_and_keys_of_the_class(self, kind):
        spec = NOTICES[kind.code()]
        assert (spec.level, spec.template, spec.details) == (
            kind.level,
            kind.template,
            kind.keys,
        )
        assert not spec.own_text
        assert spec.warning is kind

    @pytest.mark.parametrize("kind", LIBRARY_WARNINGS, ids=lambda k: k.__name__)
    def test_the_registry_words_a_notice_as_its_class(self, kind):
        """The message of a notice is its code's registry entry applied to
        its details, the same text a caught warning carries."""
        warning = kind(**SAMPLES[kind])
        assert NOTICES[kind.code()].message(SAMPLES[kind]) == str(warning)

    @pytest.mark.parametrize("kind", LIBRARY_WARNINGS, ids=lambda k: k.__name__)
    def test_a_warning_is_a_user_warning_with_its_details_and_message(self, kind):
        warning = kind(**SAMPLES[kind])
        assert isinstance(warning, UserWarning)
        assert warning.details == SAMPLES[kind]
        # the class's wording: its template, or a form of its own (the reason of
        # interval_not_computed)
        assert str(warning) == kind.message_of(SAMPLES[kind])
        assert set(_fields(kind.template)) <= set(kind.keys)

    @pytest.mark.parametrize("kind", LIBRARY_WARNINGS, ids=lambda k: k.__name__)
    @pytest.mark.parametrize(
        "clone", [copy.copy, copy.deepcopy, lambda w: pickle.loads(pickle.dumps(w))]
    )
    def test_a_warning_pickles_and_copies(self, kind, clone):
        warning = kind(**SAMPLES[kind])
        again = clone(warning)
        assert type(again) is kind
        assert again.details == warning.details
        assert str(again) == str(warning)

    @pytest.mark.parametrize("kind", LIBRARY_WARNINGS, ids=lambda k: k.__name__)
    def test_a_warning_issued_again_by_its_text_and_class_is_made_again(self, kind):
        """Code that records warnings and issues them again by their text and class
        (numba's WarningsFixer: warn_explicit(str(message), category, ...)) made
        warn_explicit raise TypeError: __init__ took the details only (E5b-08)."""
        first = kind(**SAMPLES[kind])
        with warnings.catch_warnings(record=True) as recorded:
            warnings.simplefilter("always")
            warnings.warn(first, stacklevel=1)
        with capture_warnings() as notices:
            for item in recorded:
                warnings.warn_explicit(
                    str(item.message), item.category, item.filename, item.lineno
                )
        assert [(n.code, n.message, n.details) for n in notices] == [
            (kind.code(), str(first), None)
        ]

    def test_the_base_class_has_no_code_to_warn_with(self):
        with pytest.raises(TypeError, match="subclasses"):
            HydrologWarning()

    def test_inside_a_routing_network_each_class_keeps_its_code_and_level(self):
        """The network names a caught warning after its class (routing/network.py),
        at the level of its class: uh_substeps is info, as in an operation."""
        kinds = (*FRAMEWORK_WARNINGS, *LIBRARY_WARNINGS)
        with _observed() as caught:
            for kind in kinds:
                warnings.warn(kind(**SAMPLES[kind]), stacklevel=2)
        assert [item.code for item in caught] == [k.code() for k in kinds]
        assert [item.level for item in caught] == [k.level for k in kinds]
        assert all(item.code in NOTICES for item in caught)


class TestRegistry:
    @pytest.mark.parametrize("code", list(NOTICES))
    def test_a_spec_is_a_valid_notice_and_names_only_its_details(self, code):
        spec = NOTICES[code]
        assert spec.code == code
        assert spec.level in ("info", "warning")
        Notice(spec.level, spec.code, spec.template)  # snake_case, a message
        assert _fields(spec.template) <= set(spec.details)
        assert len(set(spec.details)) == len(spec.details)
        if spec.own_text:
            assert spec.details == () and _fields(spec.template) == set()

    def test_only_the_captured_codes_carry_their_own_text(self):
        own = {code for code, spec in NOTICES.items() if spec.own_text}
        assert own == {"user_warning", "runtime_warning"}


OTHER_FORMS: dict[type[HydrologWarning], dict[str, object]] = {
    TimestepRefined: {
        **dict.fromkeys(TimestepRefined.keys),
        "timestep_min": 60.0,
        "substeps": 4,
        "substep_min": 15.0,
        "rise_steps": 3,
        "minimum_rise_steps": 11,
    },
    SubstepsAdded: {
        **dict.fromkeys(SubstepsAdded.keys),
        "timestep_min": 10.0,
        "substeps": 4,
        "substep_min": 2.5,
    },
    DiffusionDominated: {**SAMPLES[DiffusionDominated], "muskingum_x": None},
}
"""The details of the codes that word a second cause, whose own details are null."""

ROUTING = [
    JunctionTailHeld,
    TailExtended,
    TailTruncated,
    LagInterpolated,
    TimestepRefined,
    SubstepsAdded,
    SubreachesAdjusted,
    AccuracyLimit,
    DiffusionDominated,
]


class TestThePolishOfTheRoutingNotices:
    @pytest.mark.parametrize(
        ("kind", "details"),
        [(kind, SAMPLES[kind]) for kind in ROUTING] + list(OTHER_FORMS.items()),
        ids=lambda item: item.__name__ if isinstance(item, type) else "",
    )
    def test_it_has_every_number_of_the_english_text_and_the_node(self, kind, details):
        english = str(kind(**details))
        polish = NOTICES[kind.code()].message_pl({"node_id": "R1", **details})

        assert polish.startswith("R1: ")
        assert polish.removeprefix("R1: ") != english
        for name, value in details.items():
            if value is not None:
                shown = ", ".join(value) if isinstance(value, list) else f"{value:g}"
                assert shown in english and shown in polish, name
        assert "None" not in english + polish


class LooseParameters(UserWarning):
    """A warning of another library, a class that the registry does not know."""


class _Noisy(Share):
    """A runoff model that warns the way another library does, and the library."""

    model = "noisy-share"

    def hydrograph(self, rainfall, watershed, timestep_min):
        warnings.warn("loose parameters", LooseParameters, stacklevel=2)
        warnings.warn(SmallSample(years=3, minimum=10), stacklevel=2)
        return super().hydrograph(rainfall, watershed, timestep_min)


class TestRouting:
    def test_the_notices_of_a_routing_model_have_its_numbers_in_details(self):
        output = route_lag(
            lag_min=12.0, times_min=[0, 10, 20, 30], discharge_m3_per_s=[0, 5, 2, 0]
        )
        assert [n.code for n in output.notices] == ["lag_interpolated", "tail_extended"]
        assert [n.details for n in output.notices] == [
            {"lag_min": 12.0, "lag_steps": 1.2, "timestep_min": 10.0},
            {"extension_min": 20.0},
        ]

    def test_a_code_outside_the_registry_becomes_user_warning_of_its_node(
        self, monkeypatch
    ):
        monkeypatch.setitem(RUNOFF_MODELS._classes, _Noisy.model, _Noisy)
        made = {
            "id": "A",
            "type": "subcatchment",
            "watershed": {
                "area_km2": 12.0,
                "perimeter_km": 18.0,
                "length_km": 6.0,
                "elevation_min_m": 210.0,
                "elevation_max_m": 330.0,
            },
            "runoff": {"model": _Noisy.model, "share": 0.5},
            "rainfall": {
                "kind": "design",
                "hyetograph_type": "block",
                "total_mm": 45,
                "duration_min": 60,
            },
        }

        notices = route_network(network=document(made, outlet("A"))).notices

        assert [(n.code, n.message, n.details) for n in notices] == [
            ("user_warning", "A: loose parameters", {"node_id": "A"}),
            (
                "small_sample",
                f"A: {SmallSample(years=3, minimum=10)}",
                {"node_id": "A", "years": 3, "minimum": 10},
            ),
        ]
