"""Nogat's reference module of formulas (CMP-8.1), under the name Hydrolog gave it.

A tool on Szkarpawa keeps no copy of Nogat's ``nogat_formulas.py`` (Nogat ECO-106):
the module is :mod:`szkarpawa.nogat_formulas`, and every name of its ``__all__`` is the
same object here, so a spec of Hydrolog's formulas (``FormulaSpec``) is an instance of
the class a consumer imports from ``hydrolog.nogat_formulas``. Hydrolog's own code
imports :mod:`szkarpawa.nogat_formulas`; this module keeps the import path of its
consumers (Hydrograf's ``hydrolog.nogat_formulas.FormulaSpec``).
"""

from szkarpawa.nogat_formulas import *  # noqa: F403
from szkarpawa.nogat_formulas import __all__ as __all__
