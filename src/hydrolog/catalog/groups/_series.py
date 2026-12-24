"""Option declarations shared by the groups that read series.

A series reaches a command either inline (``values``, with ``dates`` when the series is
dated) or from a file (``input_file`` with ``value_column`` and ``date_column``); see
:mod:`hydrolog.catalog.inputs`. The commands that need dated series use
:data:`DATED_OPTIONS` and :data:`DATED_ONE_OF`; commands with other wording derive their
options with :func:`dataclasses.replace`.

This module is not a command group: it is not listed in
:data:`hydrolog.catalog.groups.GROUP_MODULES`.
"""

from __future__ import annotations

from szkarpawa import MergedOptions, Option, year_range

VALUES = Option(
    name="values",
    type="number_list",
    description_pl=(
        "Wartości szeregu w kolejności czasowej (np. przepływy dobowe Q [m³/s] albo "
        "stany H [cm]). Długie szeregi podawaj w pliku (`input_file`), nie wklejaj ich "
        "tutaj."
    ),
    description=(
        "Series values in time order (e.g. daily discharge Q [m³/s] or stage H [cm]). "
        "Give long series in a file (`input_file`) instead of pasting them here."
    ),
)

DATES = Option(
    name="dates",
    type="string_list",
    description_pl=(
        "Daty kolejnych wartości w formacie ISO `RRRR-MM-DD`, ściśle rosnące; tyle "
        "samo co `values`."
    ),
    description=(
        "Dates of the values in ISO format `YYYY-MM-DD`, strictly increasing; as many "
        "as `values`."
    ),
)

SERIES_DOCUMENT_PL = (
    "Szereg stacji `hydrolog-series/1`, sam albo w przekazaniu `nogat-handoff/1` z "
    "Archiwisty, ma kolumny `date` (wartości dobowe) albo `year` (roczne) i swojej "
    "zmiennej (np. `Q`)."
)
SERIES_DOCUMENT = (
    "A station's series `hydrolog-series/1`, alone or in Archiwista's hand-off "
    "`nogat-handoff/1`, has the columns `date` (daily values) or `year` (annual "
    "values) and its variable (e.g. `Q`)."
)
"""What an `input_file` of a series says of a station's series (ADR-0068)."""

INPUT_FILE = Option(
    name="input_file",
    type="path",
    path_role="input",
    description_pl=(
        "Plik CSV (przecinek lub średnik, wiersz nagłówka) albo JSON z szeregiem, np. "
        "eksport szeregu z Obserwatora. Kolumny wskazują `value_column` i "
        f"`date_column`. {SERIES_DOCUMENT_PL}"
    ),
    description=(
        "CSV file (comma or semicolon, header row) or JSON file with the series, e.g. "
        "an Obserwator series export. The columns are named by `value_column` and "
        f"`date_column`. {SERIES_DOCUMENT}"
    ),
)

VALUE_COLUMN = Option(
    name="value_column",
    type="string",
    description_pl=(
        "Nazwa kolumny z wartościami w `input_file`; wystarczy nazwa bez jednostki w "
        "nawiasie kwadratowym (`Q` wskazuje kolumnę `Q [m3/s]`). Polecenie liczące w "
        "swojej jednostce przelicza jednostkę z nawiasu (`l/s` na m³/s), odrzuca "
        "nieprzeliczalną, a kolumnę bez jednostki bierze w swojej, z ostrzeżeniem."
    ),
    description=(
        "Name of the value column in `input_file`; the name without the unit in "
        "square brackets is enough (`Q` finds `Q [m3/s]`). A command that computes "
        "in a unit of its own converts the bracketed unit (`l/s` to m³/s), refuses "
        "one that does not convert, and takes a column without one in its unit, with "
        "a warning."
    ),
)

DATE_COLUMN = Option(
    name="date_column",
    type="string",
    description_pl=(
        "Nazwa kolumny z datami ISO `RRRR-MM-DD` w `input_file` (np. `date`)."
    ),
    description=(
        "Name of the column with ISO dates `YYYY-MM-DD` in `input_file` (e.g. `date`)."
    ),
)

DATED_OPTIONS: tuple[Option, ...] = (
    VALUES,
    DATES,
    INPUT_FILE,
    VALUE_COLUMN,
    DATE_COLUMN,
)
"""Series options of a command that needs dates (inline pair or file triple)."""

DATED_ONE_OF: tuple[tuple[str, ...], ...] = (
    ("values", "dates"),
    ("input_file", "value_column", "date_column"),
)
"""Exactly one of: inline values with dates, or a file with its two columns."""

_FIRST_YEAR = Option(
    name="first_year",
    type="integer",
    description_pl=(
        "Pierwszy rok hydrologiczny okresu (XI–X, nazwany rokiem, w którym się "
        "kończy); domyślnie pierwszy rok z danymi. Zalecany okres to co najmniej 30 "
        "lat."
    ),
    description=(
        "First hydrological year of the period (Nov–Oct, named after the year in "
        "which it ends); by default the first year with a value. At least 30 years "
        "are recommended."
    ),
    minimum=1,
)

_LAST_YEAR = Option(
    name="last_year",
    type="integer",
    description_pl=(
        "Ostatni rok hydrologiczny okresu; domyślnie ostatni rok z danymi."
    ),
    description=(
        "Last hydrological year of the period; by default the last year with a value."
    ),
    minimum=1,
)

YEARS = Option(
    name="years",
    type="years",
    description_pl=(
        "Lata hydrologiczne okresu (XI–X, nazwane rokiem, w którym się kończą): "
        "`1991-2020`, `1991-`, `-2020` albo `2024`; domyślnie wszystkie lata z danymi. "
        "Zalecany okres to co najmniej 30 lat."
    ),
    description=(
        "The hydrological years of the period (Nov–Oct, named after the year in which "
        "they end): `1991-2020`, `1991-`, `-2020` or `2024`; by default every year "
        "with a value. At least 30 years are recommended."
    ),
    merges=MergedOptions((_FIRST_YEAR, _LAST_YEAR), year_range),
)
"""The reference period of a dated series, one range of hydrological years; the whole
record by default. It replaces ``first_year`` and ``last_year`` (Nogat AGI-3.13)."""

MIN_YEAR_DAYS_OPTION = Option(
    name="min_year_days",
    type="integer",
    description_pl=(
        "Najmniejsza liczba dni z wartością, przy której rok hydrologiczny szeregu "
        "dobowego ma wartości roczne. Domyślne 300 to granica Statystyka, "
        "łagodniejsza od zwykle stosowanych (329–350). 366 oznacza każdy dzień: tak, "
        "gdy maksimum ma być na pewno najwyższe w roku (KZGW 2017) albo jak w "
        "charakterystykach IMGW-PIB. Rok, w którym zapis się zaczyna lub kończy, nie "
        "ma ich nigdy."
    ),
    description=(
        "The least number of days with a value of a hydrological year of a daily "
        "series that has annual values. The default 300 is Statystyk's own limit, "
        "wider than those in use (329 to 350). 366 asks for every day: when a maximum "
        "must be known to be the highest of its year (KZGW 2017), or as in IMGW-PIB's "
        "characteristics. A year that the record begins or ends inside never has "
        "them."
    ),
    minimum=1,
    maximum=366,
    default=300,
)
"""How complete a hydrological year must be to have annual values, in the words of
Statystyk's option (ADR-0087). The default is ``statystyk.MIN_YEAR_DAYS``, written out
because its module loads NumPy and the catalog must not; the contract tests compare it
with the operations' own default."""

HALF_YEAR_FILE = Option(
    name="half_year_file",
    type="path",
    path_role="input",
    description_pl=(
        "Eksport półrocznych i rocznych charakterystyk IMGW-PIB z Obserwatora "
        "(`pl.imgw.hydro_semiannual`, CSV albo JSON) zamiast szeregu dobowego: "
        "kolumny `year`, `period` (winter, summer, annual) oraz `<P>_min`, `<P>_mean`, "
        "`<P>_max` i daty `<P>_min_start`, `<P>_max_start` zmiennej `parameter`."
    ),
    description=(
        "Obserwator's export of IMGW-PIB's half-year and annual characteristics "
        "(`pl.imgw.hydro_semiannual`, CSV or JSON) instead of a daily series: the "
        "columns `year`, `period` (winter, summer, annual) and `<P>_min`, `<P>_mean`, "
        "`<P>_max` with the dates `<P>_min_start`, `<P>_max_start` of the variable "
        "`parameter`."
    ),
)

HALF_YEARS = Option(
    name="half_years",
    type="object_list",
    description_pl=(
        "Rekordy pliku `half_year_file` w JSON podane wprost, zamiast niego: obiekty z "
        "polami `year`, `period` (winter, summer, annual) oraz `<P>_min`, `<P>_mean`, "
        "`<P>_max` i opcjonalnie datami `<P>_min_start`, `<P>_max_start` zmiennej "
        "`parameter`; wynik jest taki sam jak z pliku."
    ),
    description=(
        "The records of a JSON `half_year_file` given inline, instead of it: objects "
        "with `year`, `period` (winter, summer, annual) and `<P>_min`, `<P>_mean`, "
        "`<P>_max`, optionally with the dates `<P>_min_start`, `<P>_max_start`, of "
        "the variable `parameter`; the result is the file's."
    ),
)

HALF_YEAR_ONE_OF: tuple[tuple[str, ...], ...] = (("half_year_file",), ("half_years",))
"""IMGW-PIB's half-years: a file, or its records inline."""
