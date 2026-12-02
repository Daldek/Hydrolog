"""Lumped hydrologic flood routing (ADR-0007).

The package routes a discharge hydrograph through a reach, a reservoir or a network
with storage-based methods. It computes discharge only: water levels, inundation,
backwater and structures are hydraulics and stay with Hydraulik, HEC-RAS and IMGW HD.
Time is in minutes and discharge in m3/s.

* :class:`Hydrograph` -- the discharge table every model takes and gives;
* :class:`Reach` -- the base class of the routing elements; :meth:`Reach.route`
  returns a :class:`RoutingResult` (outflow, storage at both ends, volume balance,
  notices);
* :class:`LagReach` -- lag routing;
* :class:`MuskingumReach` -- the Muskingum method, with sub-reaches inside the window of
  non-negative weights;
* :class:`MuskingumCungeReach` -- Muskingum-Cunge with constant coefficients (the NRCS
  form), from the celerity and top width or from a channel section
  (:class:`TrapezoidalSection`, Manning's equation);
* :class:`CascadeReach` -- a cascade of ``n`` linear reservoirs (Nash, Kalinin-Milyukov)
  with the exact kernel for a piecewise-linear inflow (:func:`cascade_weights`);
* :class:`LevelPoolReach` -- a reservoir or a reach with a storage-outflow table, by
  storage indication (the modified Puls method; :func:`timestep_limit_min`);
* :class:`RoutingNetwork` -- the elements above composed over a river network, a
  directed acyclic graph of :class:`Node` objects that link by reference
  (:class:`Subcatchment` brings a hydrograph, :class:`Channel` routes through a
  :class:`Reach`, :class:`Reservoir` through a level pool, :class:`Junction` adds,
  :class:`Outlet` ends the network); :meth:`RoutingNetwork.route` gives a
  :class:`NetworkResult`, the hydrograph, the figures and the parameters
  (:class:`Parameter`) of every node; a node can carry a description and its
  :class:`Position` in the grid of the schematic, and the network a description
  (ADR-0023);
* :class:`RainfallSource` and :class:`RunoffModel` -- a subcatchment can make its own
  hydrograph: its rainfall is a :class:`DesignStorm` or a :class:`RainfallSeries` (any
  object with the protocol will do) and its runoff :class:`CurveNumberRunoff`, that is
  :class:`~hydrolog.runoff.HydrographGenerator` as a model, with Nash's n and K given
  or estimated from the watershed (:data:`NASH_ESTIMATIONS`, ADR-0024).
* :class:`ControlPointNetwork` -- a network as an application picks it: the outlet
  first, then points upstream of it (:class:`OutletPoint`, :class:`ControlPoint`), each
  one closing its own residual area, joined by channels and confluences; it expands
  into the nodes of a :class:`RoutingNetwork` (:meth:`ControlPointNetwork.network`).
* :func:`structure_schematic` -- the schematic of the structure of a network document
  alone (ids, types, links), a draft whose values are not complete yet (ADR-0025).

A new kind of node, a new method of a reach, a new kind of rainfall, a new runoff model
and a new shape of a design storm are classes that are registered in
:data:`NODE_TYPES`, :data:`REACH_METHODS`, :data:`RAINFALL_KINDS`, :data:`RUNOFF_MODELS`
and :data:`HYETOGRAPHS`, which is how a document names them (ADR-0012). The recurrences
shared with the Clark unit hydrograph are in ``hydrolog.routing._kernels``.

Examples
--------
>>> from hydrolog.routing import Hydrograph, LagReach
>>> inflow = Hydrograph.from_step([0.0, 10.0, 40.0, 20.0, 0.0], timestep_min=30.0)
>>> LagReach(lag_min=60.0).route(inflow).outflow.time_to_peak_min
120.0
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hydrolog._deprecation import renamed_attributes
from hydrolog.routing.cascade import CascadeReach, cascade_weights
from hydrolog.routing.cunge import MuskingumCungeReach
from hydrolog.routing.hydrograph import Hydrograph
from hydrolog.routing.lag import LagReach
from hydrolog.routing.level_pool import LevelPoolReach, timestep_limit_min
from hydrolog.routing.muskingum import MuskingumReach
from hydrolog.routing.network import (
    MAX_DESCRIPTION_CHARS,
    MAX_POSITION,
    NODE_TYPES,
    Axis,
    Channel,
    Context,
    Junction,
    NetworkResult,
    Node,
    NodeOutput,
    NodeSummary,
    Outlet,
    Position,
    Reservoir,
    RoutingNetwork,
    Subcatchment,
)
from hydrolog.routing.parameters import Parameter
from hydrolog.routing.points import ControlPoint, ControlPointNetwork, OutletPoint
from hydrolog.routing.rainfall import (
    HYETOGRAPHS,
    RAINFALL_KINDS,
    DesignStorm,
    RainfallSeries,
    RainfallSource,
)
from hydrolog.routing.reach import (
    REACH_METHODS,
    Reach,
    RoutingNotice,
    RoutingResult,
)
from hydrolog.routing.runoff import (
    NASH_ESTIMATIONS,
    RUNOFF_MODELS,
    CurveNumberRunoff,
    RunoffModel,
)
from hydrolog.routing.schematic import structure_schematic
from hydrolog.routing.sections import FlowState, TrapezoidalSection

__all__ = [
    "HYETOGRAPHS",
    "MAX_DESCRIPTION_CHARS",
    "MAX_POSITION",
    "NASH_ESTIMATIONS",
    "NODE_TYPES",
    "RAINFALL_KINDS",
    "REACH_METHODS",
    "RUNOFF_MODELS",
    "Axis",
    "CascadeReach",
    "Channel",
    "Context",
    "ControlPoint",
    "ControlPointNetwork",
    "CurveNumberRunoff",
    "DesignStorm",
    "FlowState",
    "Hydrograph",
    "Junction",
    "LagReach",
    "LevelPoolReach",
    "MuskingumCungeReach",
    "MuskingumReach",
    "NetworkResult",
    "Node",
    "NodeOutput",
    "NodeSummary",
    "Outlet",
    "OutletPoint",
    "Parameter",
    "Position",
    "RainfallSeries",
    "RainfallSource",
    "Reach",
    "Reservoir",
    "RoutingNetwork",
    "RoutingNotice",
    "RoutingResult",
    "RunoffModel",
    "Subcatchment",
    "TrapezoidalSection",
    "cascade_weights",
    "structure_schematic",
    "timestep_limit_min",
]

if not TYPE_CHECKING:
    # the old names of Hydrolog 0.11.0, with a warning (ADR-0077)
    __getattr__ = renamed_attributes(__name__, globals())
