"""The deprecated names of the 0.11.x line (Nogat ECO-101; ADR-0077).

Hydrolog 0.11.1 renamed its public names that held the Polish word ``hietogram``
(``hyetograph``): the command ``precip hietogram`` is ``precip hyetograph``, the
option ``hietogram_type`` is ``hyetograph_type``, ``BetaHietogram`` is
``BetaHyetograph``, and so on. Through the 0.11.x line every old name still works as
its replacement:

* the catalog (the command line, MCP, ``hydrolog server`` and
  :func:`hydrolog.catalog.run_command`) takes an old command or option by
  ``Command.deprecated_names`` and ``Option.deprecated_names`` and puts the notice
  ``deprecated`` in the envelope;
* in Python an old module, class, function, keyword or attribute resolves to the new
  one with a :class:`~hydrolog._warnings.Deprecated` warning, a ``DeprecationWarning``:
  a module's ``__getattr__`` is :func:`renamed_attributes` (the names of
  :data:`RENAMED_ATTRIBUTES`), an old module is :func:`renamed_module` (those of
  :data:`RENAMED_MODULES`), and :func:`renamed_keywords` and :func:`renamed_fields` take
  a function's or a class's old keywords and attributes.

Hydrolog :data:`REMOVED_IN` removes them.
"""

from __future__ import annotations

import functools
import importlib
import os
import warnings
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, Final, TypeVar, cast

from hydrolog.exceptions import InvalidParameterError

__all__ = [
    "REMOVED_IN",
    "RENAMED_ATTRIBUTES",
    "RENAMED_MODULES",
    "renamed_attributes",
    "renamed_fields",
    "renamed_keywords",
    "renamed_module",
    "warn",
]

REMOVED_IN: Final = "0.12.0"
"""The version that removes the deprecated names of the 0.11.x line."""

_CLASSES: Final = MappingProxyType(
    {
        "Hietogram": "Hyetograph",
        "HietogramResult": "HyetographResult",
        "BlockHietogram": "BlockHyetograph",
        "TriangularHietogram": "TriangularHyetograph",
        "BetaHietogram": "BetaHyetograph",
        "EulerIIHietogram": "EulerIIHyetograph",
    }
)
_OPERATIONS: Final = MappingProxyType(
    {
        "precip_hietogram": "precip_hyetograph",
        "PrecipHietogramResult": "PrecipHyetographResult",
    }
)
_PLOTS: Final = MappingProxyType(
    {
        "plot_hietogram": "plot_hyetograph",
        "plot_hietogram_comparison": "plot_hyetograph_comparison",
    }
)
_SECTIONS: Final = MappingProxyType(
    {"generate_hietogram_section": "generate_hyetograph_section"}
)
_REGISTRY: Final = MappingProxyType({"HIETOGRAMS": "HYETOGRAPHS"})

RENAMED_ATTRIBUTES: Final[Mapping[str, Mapping[str, str]]] = MappingProxyType(
    {
        "hydrolog._warnings": MappingProxyType(
            {"UnknownHietogramType": "UnknownHyetographType"}
        ),
        "hydrolog.precipitation": _CLASSES,
        "hydrolog.precipitation.hyetograph": _CLASSES,
        "hydrolog.operations": _OPERATIONS,
        "hydrolog.operations.precip": _OPERATIONS,
        "hydrolog.routing": _REGISTRY,
        "hydrolog.routing.rainfall": _REGISTRY,
        "hydrolog.visualization": _PLOTS,
        "hydrolog.visualization.hyetograph": _PLOTS,
        "hydrolog.reports.sections": _SECTIONS,
        "hydrolog.reports.sections.hyetograph": _SECTIONS,
        "hydrolog.testing": MappingProxyType(
            {
                "hietogram_envelope": "hyetograph_envelope",
                "write_hietogram_envelope": "write_hyetograph_envelope",
            }
        ),
    }
)
"""The names each module renamed in Hydrolog 0.11.1: old name to new name, by module."""

RENAMED_MODULES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "hydrolog.precipitation.hietogram": "hydrolog.precipitation.hyetograph",
        "hydrolog.visualization.hietogram": "hydrolog.visualization.hyetograph",
        "hydrolog.reports.sections.hietogram": "hydrolog.reports.sections.hyetograph",
    }
)
"""The modules renamed in Hydrolog 0.11.1: old module to new module."""

_SKIPPED: Final = (
    "<frozen importlib",
    os.path.dirname(importlib.__file__),
    __file__,
)
"""The frames a warning skips to name the caller: the import system's
(``importlib.import_module`` among them) and this module's (the wrappers and the
``__getattr__`` it makes)."""

_T = TypeVar("_T")
_F = TypeVar("_F", bound=Callable[..., Any])


def warn(
    name: str,
    replacement: str,
    *,
    removed_in: str | None = REMOVED_IN,
    stacklevel: int = 1,
) -> None:
    """Warn that ``name`` is deprecated and ``replacement`` replaces it.

    Parameters
    ----------
    name, replacement : str
        The old name, as given, and the name to use.
    removed_in : str or None, optional
        The version that removes the old name; ``None`` names none.
    stacklevel : int, optional
        The frame the warning names, counted outward from the first frame outside this
        module and the import system (1, by default: the caller).
    """
    # hydrolog._warnings imports this module for its own __getattr__
    from hydrolog._warnings import Deprecated

    warnings.warn(
        Deprecated(name=name, replacement=replacement, removed_in=removed_in),
        stacklevel=stacklevel + 1,
        skip_file_prefixes=_SKIPPED,
    )


def renamed_attributes(
    module: str, namespace: Mapping[str, Any]
) -> Callable[[str], Any]:
    """Return the ``__getattr__`` of a module of :data:`RENAMED_ATTRIBUTES`.

    The module makes it its ``__getattr__`` with its ``globals()``: an old name gives
    what the new one names, with a warning (``from hydrolog.precipitation import
    BetaHietogram`` gives ``BetaHyetograph``). Any other name, ``__path__`` that every
    ``from`` import looks up among them, is an ``AttributeError`` at once.

    Returns
    -------
    callable
        The ``__getattr__`` of the module.
    """
    renamed = RENAMED_ATTRIBUTES[module]

    def __getattr__(name: str) -> Any:
        new = renamed.get(name)
        if new is None or new not in namespace:
            raise AttributeError(f"module {module!r} has no attribute {name!r}")
        warn(f"{module}.{name}", f"{module}.{new}")
        return namespace[new]

    return __getattr__


def renamed_module(module: str) -> Callable[[str], Any]:
    """Warn that an old module of :data:`RENAMED_MODULES` was imported.

    The old module calls it when it is imported and makes the function it returns its
    ``__getattr__``: every name of the old module is the new module's, an old class name
    among them.

    Returns
    -------
    callable
        The ``__getattr__`` of the old module.
    """
    new = RENAMED_MODULES[module]
    warn(module, new, stacklevel=2)

    def __getattr__(name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(f"module {module!r} has no attribute {name!r}")
        return getattr(importlib.import_module(new), name)

    return __getattr__


def _merged(old: str, new: str, value: object, current: object) -> object:
    """Return the value of ``new`` given as ``old``; refuse two values that differ."""
    if current is not None and current is not value:
        try:
            same = bool(current == value)
        except (TypeError, ValueError):
            same = False
        if not same:
            raise InvalidParameterError(
                f"{old!r} and {new!r} give different values; {old!r} is the deprecated "
                f"name of {new!r}",
                details={"option": old, "reason": "conflict", "replacement": new},
                hint=f"Give only {new!r}.",
            )
    warn(old, new)
    return value


def renamed_keywords(**renames: str) -> Callable[[_F], _F]:
    """Let a function take each old keyword (a key of ``renames``) as its new one.

    An old keyword warns; given beside its new one, both must be equal
    (``InvalidParameterError``, reason ``conflict``). ``None`` counts as not given. The
    function keeps its signature (``inspect.signature`` follows ``__wrapped__``).

    Examples
    --------
    >>> @renamed_keywords(hietogram_type="hyetograph_type")
    ... def shape(*, hyetograph_type: str = "beta") -> str:
    ...     return hyetograph_type
    >>> import warnings
    >>> with warnings.catch_warnings():
    ...     warnings.simplefilter("ignore")
    ...     shape(hietogram_type="block")
    'block'
    """

    def decorate(function: _F) -> _F:
        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for old, new in renames.items():
                if old in kwargs:
                    value = kwargs.pop(old)
                    if value is not None:
                        kwargs[new] = _merged(old, new, value, kwargs.get(new))
            return function(*args, **kwargs)

        return cast(_F, wrapper)

    return decorate


def _alias(owner: str, old: str, new: str) -> property:
    """Return the property that reads the attribute ``new`` as ``old``, warning."""

    def read(self: Any) -> Any:
        warn(f"{owner}.{old}", f"{owner}.{new}")
        return getattr(self, new)

    read.__doc__ = (
        f"Deprecated name of :attr:`{new}`; Hydrolog {REMOVED_IN} removes it."
    )
    return property(read)


def renamed_fields(**renames: str) -> Callable[[type[_T]], type[_T]]:
    """Let a class take each old keyword of its constructor and read each old attribute.

    The decorator of a (data)class, outermost: its ``__init__`` takes the old keywords
    as :func:`renamed_keywords` does, and each old attribute reads the new one with a
    warning. Its fields, its ``repr`` and its document keep the new names only.
    """

    def decorate(cls: type[_T]) -> type[_T]:
        init = cls.__dict__["__init__"]
        cls.__init__ = renamed_keywords(**renames)(init)  # type: ignore[method-assign]
        for old, new in renames.items():
            setattr(cls, old, _alias(cls.__name__, old, new))
        return cls

    return decorate
