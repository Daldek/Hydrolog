"""Hydrolog's own layouts of results on the command line (:attr:`szkarpawa.Tool`).

Szkarpawa's command line shows any result in its generic layout
(:mod:`szkarpawa.cli.render`); Hydrolog adds what its documents need:

* :data:`RENDERERS` -- the layouts of two result documents: ``view attribution``
  (``hydrolog-view-attribution/1``: the lines of each provider, verbatim, then each
  retired line with the line that replaces it) and ``report generate``
  (``hydrolog-report-generate/1``: without ``output``, the text of the report alone;
  a report written to a file has the generic layout);
* :func:`result_view` -- what the generic layout shows of a result: a network
  schematic (``hydrolog-network-schematic/1``) and its SVG drawing as one line each.

The confidence intervals beside ``quantiles`` and ``annual_median_values`` are the
framework's (:attr:`szkarpawa.Tool.interval_estimates`). The labels are Polish and
English (``--lang``); the providers' lines stay verbatim in every language.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from szkarpawa import Rendered, Renderer

__all__ = ["RENDERERS", "render_report", "render_view_attribution", "result_view"]

_SCHEMATIC_SCHEMA: Final = "hydrolog-network-schematic/1"
"""``schema`` of a schematic (:data:`hydrolog.routing.schematic.SCHEMA`)."""

_TEXTS: Final[Mapping[str, tuple[str, str]]] = {
    "schematic_summary": (
        "węzły: {nodes}, linie: {lines}, siatka {width} × {height} (dokument: --json)",
        "nodes: {nodes}, lines: {lines}, grid {width} x {height} (document: --json)",
    ),
    "schematic_svg_summary": (
        "SVG, {size} B (rysunek: --json)",
        "SVG, {size} B (drawing: --json)",
    ),
    "view_providers": ("Dostawcy danych", "Data providers"),
    "view_retired": ("Wiersze wycofane", "Retired lines"),
    "view_dropped": ("usunięty", "dropped"),
    "view_replaced": ("obecnie: {line}", "now: {line}"),
}
"""Labels of the layouts: key -> (Polish, English)."""


def _label(key: str, lang: str, **values: object) -> str:
    """Return the label ``key`` in ``lang`` (English for ``"en"``, else Polish)."""
    polish, english = _TEXTS[key]
    chosen = english if lang == "en" else polish
    return chosen.format(**values) if values else chosen


def render_view_attribution(result: Mapping[str, Any], lang: str) -> list[str]:
    """Write the ``hydrolog-view-attribution/1`` document of ``view attribution``.

    The lines are the providers' own words, so they are shown whole and verbatim in
    every language, like the providers' lines of any result.

    Parameters
    ----------
    result : Mapping[str, Any]
        The ``result`` of the envelope: ``providers`` and ``retired_lines``.
    lang : {"pl", "en"}
        Language of the labels.

    Returns
    -------
    list of str
        The providers, each with its attribution and terms lines, then each retired
        line with the line that replaces it (or that it is dropped).
    """
    lines = [f"{_label('view_providers', lang)}:"]
    for provider, entry in (result.get("providers") or {}).items():
        lines.append(f"  {provider}:")
        given = [*(entry.get("attribution") or []), *(entry.get("terms_notice") or [])]
        lines.extend(f"    {line}" for line in given)
    lines.append(f"{_label('view_retired', lang)}:")
    for retired, current in (result.get("retired_lines") or {}).items():
        lines.append(f"  {retired}")
        shown = (
            _label("view_dropped", lang)
            if current is None
            else _label("view_replaced", lang, line=current)
        )
        lines.append(f"    {shown}")
    return lines


def render_report(result: Mapping[str, Any], lang: str) -> Rendered | None:
    """Write the ``hydrolog-report-generate/1`` document of ``report generate``.

    Without ``output`` the result carries the report (``markdown``), which is shown
    alone, without the title line: the text the file would hold. A report written to
    a file keeps the generic layout (its inputs, values and the written file).

    Parameters
    ----------
    result : Mapping[str, Any]
        The ``result`` of the envelope.
    lang : {"pl", "en"}
        Language of the labels (unused: the report is written in Polish).

    Returns
    -------
    Rendered or None
        The lines of the markdown without the title line; ``None`` (the generic
        layout) when the report was written to a file.
    """
    markdown = result.get("markdown")
    if not isinstance(markdown, str):
        return None
    return Rendered(markdown.rstrip("\n").splitlines(), title=False)


def result_view(result: Mapping[str, Any], lang: str) -> Mapping[str, Any]:
    """Return what the generic layout shows of a result: a schematic as one line.

    The document of a schematic is for a program that draws it (``--json``), and a
    page of coordinates tells a person nothing: the layout names its size, and the
    file that holds the drawing is listed with the written files. The drawing returned
    in the result (``schematic_svg``) is named by its size too.

    Parameters
    ----------
    result : Mapping[str, Any]
        The ``result`` of the envelope without its ``schema`` and ``files``.
    lang : {"pl", "en"}
        Language of the labels.

    Returns
    -------
    Mapping[str, Any]
        ``result`` with ``schematic`` and ``schematic_svg`` replaced by one line each;
        ``result`` itself when it has neither.
    """
    document = result.get("schematic")
    drawing = result.get("schematic_svg")
    is_schematic = (
        isinstance(document, Mapping) and document.get("schema") == _SCHEMATIC_SCHEMA
    )
    if not is_schematic and not isinstance(drawing, str):
        return result
    shown = dict(result)
    if isinstance(document, Mapping) and is_schematic:
        grid = document.get("grid", {})
        shown["schematic"] = _label(
            "schematic_summary",
            lang,
            nodes=len(document.get("nodes", ())),
            lines=len(document.get("lines", ())),
            width=grid.get("width", 0),
            height=grid.get("height", 0),
        )
    if isinstance(drawing, str):
        shown["schematic_svg"] = _label(
            "schematic_svg_summary", lang, size=len(drawing.encode("utf-8"))
        )
    return shown


RENDERERS: Final[Mapping[str, Renderer]] = {
    "hydrolog-view-attribution/1": render_view_attribution,
    "hydrolog-report-generate/1": render_report,
}
"""Hydrolog's layouts of result documents, by their schema (:attr:`Tool.renderers`)."""
