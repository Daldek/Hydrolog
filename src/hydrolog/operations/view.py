"""Operations of the group ``view``: read-only views for a client (Latarnik plan, G1).

A view takes no input, changes nothing and gives the same answer until Hydrolog
changes, so a client may keep it. :func:`view_attribution` gives the lines of the data
providers' terms (:mod:`hydrolog._attribution`, Nogat DEV §20).
"""

from __future__ import annotations

from dataclasses import dataclass

from hydrolog._attribution import provider_lines, retired_lines
from hydrolog._serialization import JsonResultMixin

__all__ = ["ViewAttribution", "view_attribution"]


@dataclass
class ViewAttribution(JsonResultMixin):
    """The providers' lines as ``view attribution`` gives them.

    Attributes
    ----------
    providers : dict
        ``{provider: {"attribution": [...], "terms_notice": [...]}}`` for every
        provider whose terms Hydrolog knows, in the order of
        :data:`hydrolog._attribution.PROVIDERS` (``imgw``, ``imgw_hydro``, ``pmaxtp``,
        ``chmu``, ``soilgrids``): the complete lines a product made with its data
        carries (:func:`hydrolog._attribution.provider_lines`); ``terms_notice`` is
        empty for ČHMÚ and SoilGrids, whose lines link their licence.
    retired_lines : dict
        ``{retired line: the line that replaces it, or None when it is dropped}``,
        the lines Nogat retired (ECO-065, :func:`hydrolog._attribution.retired_lines`),
        for a client that keeps lines given before.
    """

    providers: dict[str, dict[str, list[str]]]
    retired_lines: dict[str, str | None]


def view_attribution() -> ViewAttribution:
    """Give the lines that the data providers' terms require (``view attribution``).

    For a client that shows a provider's data without a run, such as the GUI with a
    kept PMAXTP depth: a run's envelope carries the lines of its own data
    (``attribution`` and ``terms_notice``), this view those of every provider, and the
    lines Nogat retired with the lines that replace them.

    Returns
    -------
    ViewAttribution
        ``providers`` (the attribution and terms lines of each provider) and
        ``retired_lines``.

    Examples
    --------
    >>> view = view_attribution()
    >>> list(view.providers)
    ['imgw', 'imgw_hydro', 'pmaxtp', 'chmu', 'soilgrids']
    >>> view.providers["chmu"]["terms_notice"]
    []
    """
    return ViewAttribution(providers=provider_lines(), retired_lines=retired_lines())
