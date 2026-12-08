"""Operations of the group ``meteo``: aliases of Meteorolog's commands (Nogat ECO-108).

The statistics of a meteorological station moved to Meteorolog's group ``climate``:
each command of ``meteo`` keeps its declaration and options as an alias of its
``meteorolog climate`` command (``replaced_by``), and its operation runs that command
(:func:`hydrolog.operations._replaced.run_replacement`): the envelope of the alias
carries the result and the notices of Meteorolog's command, after the notice
``deprecated``. Hydrolog 0.15.0 removes the group. The functions are re-exported by
:mod:`hydrolog.operations`.
"""

from __future__ import annotations

from typing import Any

from szkarpawa import OperationOutput

from hydrolog.operations._replaced import run_replacement

__all__ = [
    "meteo_hydrothermal",
    "meteo_precipitation",
    "meteo_snow",
    "meteo_spells",
    "meteo_spi",
    "meteo_temperature",
]


def meteo_precipitation(**options: Any) -> OperationOutput:
    """Precipitation statistics (``meteo precipitation``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo precipitation``, those of ``meteorolog climate
        precipitation``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate precipitation``.
    """
    return run_replacement("meteorolog climate precipitation", options)


def meteo_spells(**options: Any) -> OperationOutput:
    """Dry or wet spells of a daily precipitation series (``meteo spells``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo spells``, those of ``meteorolog climate spells``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate spells``.
    """
    return run_replacement("meteorolog climate spells", options)


def meteo_spi(**options: Any) -> OperationOutput:
    """Standardized precipitation index (``meteo spi``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo spi``, those of ``meteorolog climate spi``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate spi``.
    """
    return run_replacement("meteorolog climate spi", options)


def meteo_temperature(**options: Any) -> OperationOutput:
    """Air temperature statistics (``meteo temperature``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo temperature``, those of ``meteorolog climate
        temperature``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate temperature``.
    """
    return run_replacement("meteorolog climate temperature", options)


def meteo_snow(**options: Any) -> OperationOutput:
    """Snow cover statistics per winter (``meteo snow``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo snow``, those of ``meteorolog climate snow``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate snow``.
    """
    return run_replacement("meteorolog climate snow", options)


def meteo_hydrothermal(**options: Any) -> OperationOutput:
    """Sielianinov's hydrothermal coefficient (``meteo hydrothermal``, deprecated).

    Parameters
    ----------
    **options
        The options of ``meteo hydrothermal``, those of ``meteorolog climate
        hydrothermal``.

    Returns
    -------
    OperationOutput
        The result and the notices of ``meteorolog climate hydrothermal``.
    """
    return run_replacement("meteorolog climate hydrothermal", options)
