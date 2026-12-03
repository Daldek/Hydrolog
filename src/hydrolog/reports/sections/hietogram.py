"""Deprecated name of :mod:`hydrolog.reports.sections.hyetograph` (ADR-0077).

Hydrolog 0.11.1 renamed the module. Imported by this name it warns, and every name of it
is the new module's, an old function name among them with its own warning. Hydrolog
0.12.0 removes it.
"""

from hydrolog._deprecation import renamed_module

__getattr__ = renamed_module(__name__)
