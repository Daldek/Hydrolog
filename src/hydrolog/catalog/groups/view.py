"""Group ``view``: read-only views for a client (Nogat's Latarnik plan, G1).

A view takes no option, changes nothing and gives the same answer until Hydrolog
changes, so a client may cache it; like every command it is open to an agent (AGI-1.1).
``view attribution`` gives the lines that each data provider's terms require
(:func:`hydrolog._attribution.provider_lines`) and the lines Nogat retired with the
lines that replace them (:func:`hydrolog._attribution.retired_lines`), for a client that
shows a provider's data without a run. The operation is in
:mod:`hydrolog.operations.view`.
"""

from __future__ import annotations

from szkarpawa import Command

from hydrolog._attribution import (
    IMGW_PROCESSED,
    IMGW_SOURCE,
    TERMS_DANEPUBLICZNE,
)

COMMANDS: tuple[Command, ...] = (
    Command(
        name="view attribution",
        operation_id="hydrolog_view_attribution",
        summary=(
            "List the lines each data provider's terms require, and the retired lines."
        ),
        summary_pl=(
            "Podaj wiersze, których wymagają regulaminy dostawców danych, i wiersze "
            "wycofane."
        ),
        description=(
            "The attribution and terms lines that the terms of each data provider "
            "Hydrolog knows require on a product of its data (Nogat DEV-20): `imgw`, "
            "`imgw_hydro` (IMGW-PIB), `pmaxtp`, `chmu`, `soilgrids`; and the lines "
            "Nogat retired, each with the line that replaces it (null: dropped). For a "
            "client that shows a provider's data without a run; a run carries its own "
            "lines."
        ),
        description_pl=(
            "Wiersze przypisania i regulaminów, których regulamin każdego znanego "
            "Hydrologowi dostawcy danych wymaga na produkcie z jego danymi (Nogat "
            "DEV-20): `imgw`, `imgw_hydro` (IMGW-PIB), `pmaxtp`, `chmu`, `soilgrids`; "
            "oraz wiersze wycofane przez Nogat, każdy z wierszem, który go zastępuje "
            "(null: usunięty). Dla klienta, który pokazuje dane dostawcy bez "
            "obliczenia; obliczenie ma własne wiersze."
        ),
        function="hydrolog.operations.view_attribution",
        options=(),
        examples=({},),
        result_schema="hydrolog-view-attribution/1",
        rules=(
            "Show a provider's `attribution`, then its `terms_notice`, verbatim with "
            "its data.",
            "A kept line found in `retired_lines` becomes its value; null drops it.",
        ),
        rules_pl=(
            "Pokaż `attribution` dostawcy, potem jego `terms_notice`, dosłownie, przy "
            "jego danych.",
            "Zachowany wiersz z `retired_lines` zastąp jego wartością; null go usuwa.",
        ),
        errors=("validation_error",),
        example_results=(
            {
                "providers": {
                    "imgw": {
                        "attribution": [IMGW_SOURCE, IMGW_PROCESSED],
                        "terms_notice": [TERMS_DANEPUBLICZNE],
                    },
                    "chmu": {"terms_notice": []},
                },
                "retired_lines": {
                    "Regulamin: https://danepubliczne.imgw.pl/regulations": (
                        TERMS_DANEPUBLICZNE
                    ),
                },
            },
        ),
        computation_version=1,
    ),
)
