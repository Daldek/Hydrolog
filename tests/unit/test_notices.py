"""Tests of Hydrolog's notice codes: its own warnings, its registry and its routing.

Every notice has a stable code of ``NOTICES`` (plan D16): a warning of Hydrolog's own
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
    UnreferencedFormula,
    capture_warnings,
)

from hydrolog._warnings import (
    LIBRARY_WARNINGS,
    DistributionLeftOut,
    HydrologWarning,
    IncompleteYears,
    IntervalNotComputed,
    IuhPeakUndefined,
    KsTestApproximate,
    NegativeQuantiles,
    OutsideSupport,
    PositionsIgnored,
    ShortRecord,
    SmallSample,
    UhModelMismatch,
    UhSubsteps,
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

SAMPLES = {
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
    ShortRecord: {"years": 20, "minimum": 30},
    KsTestApproximate: {},
    DistributionLeftOut: {
        "distribution": "weibull",
        "fit_method": "moments",
        "reason": "out_of_range",
        "cause": "The method of moments cannot fit the Weibull distribution",
    },
    OutsideSupport: {
        "distribution": "pearson3",
        "fit_method": "l_moments",
        "values": [81.6, 87.2],
    },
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
    IuhPeakUndefined: {"n": 0.5, "k_min": 30.0},
    PositionsIgnored: {"reason": "partial", "node_id": "R3"},
    UnreferencedFormula: {
        "formula": "rybczynski_zones",
        "title": "Rybczyński's zones",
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
            "short_record",
            "ks_test_approximate",
            "distribution_left_out",
            "outside_support",
            "negative_quantiles",
            "interval_not_computed",
            "incomplete_years",
            "unknown_hyetograph_type",
            "uh_model_mismatch",
            "uh_substeps",
            "iuh_peak_undefined",
            "positions_ignored",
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
        """Plan D16: the message of a notice is its code's registry entry applied to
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

    def test_the_captured_and_routing_codes_carry_their_own_text(self):
        own = {code for code, spec in NOTICES.items() if spec.own_text}
        assert own == {
            "user_warning",
            "runtime_warning",
            "tail_extended",
            "lag_interpolated",
            "timestep_refined",
            "substeps_added",
            "subreaches_adjusted",
            "accuracy_limit",
            "diffusion_dominated",
            "tail_truncated",
        }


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
    def test_the_notices_of_a_routing_model_keep_its_text_without_details(self):
        output = route_lag(
            lag_min=12.0, times_min=[0, 10, 20, 30], discharge_m3s=[0, 5, 2, 0]
        )
        assert [n.code for n in output.notices] == ["lag_interpolated", "tail_extended"]
        assert all(n.details is None for n in output.notices)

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
                {"node_id": "A"},
            ),
        ]
