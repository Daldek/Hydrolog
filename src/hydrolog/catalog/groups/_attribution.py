"""The option shared by the commands that compute with data of a provider (ADR-0028).

A command that takes a provider's data inline (a design depth as ``total_mm``, a
station's values) cannot see where they came from: ``attribution`` gives it the lines
the providers' terms require (Nogat DEV-20), which its result and the files it writes
then carry (:mod:`hydrolog._attribution`). The lines of an input file are read without
it.

This module is not a command group: it is not listed in
:data:`hydrolog.catalog.groups.GROUP_MODULES`.
"""

from __future__ import annotations

from szkarpawa import Option

ATTRIBUTION = Option(
    name="attribution",
    type="string_list",
    split=False,
    description=(
        "Attribution lines of the providers of the data in the other options (Nogat "
        "DEV-20), e.g. the lines of the source of a design depth you type, or the "
        "`attribution` and `terms_notice` of the hand-off a series came from; on the "
        "command line one line per flag. The result's `attribution` and `terms_notice` "
        "and the files the command writes carry them, with the lines the providers' "
        "terms add once data are processed. An input file's lines are read without it."
    ),
    description_pl=(
        "Wiersze przypisania dostawców danych podanych w innych opcjach (Nogat "
        "DEV-20), np. wiersze źródła wpisanej wysokości opadu projektowego albo "
        "`attribution` i `terms_notice` przekazania, z którego pochodzi szereg; w "
        "wierszu poleceń jeden wiersz na flagę. Przenoszą je pola `attribution` i "
        "`terms_notice` wyniku oraz pliki zapisane przez polecenie, z wierszami, które "
        "regulaminy "
        "dostawców dodają po przetworzeniu danych. Wiersze pliku wejściowego Hydrolog "
        "czyta sam."
    ),
)
