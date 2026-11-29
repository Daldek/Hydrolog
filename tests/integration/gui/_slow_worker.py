"""The server's worker with a slow ``tc kirpich``: it first sleeps ``length_km`` s.

The tests of the timeout, of the newest run and of the jobs need runs that take long;
this is ``hydrolog.server._worker`` with that one operation slowed down, started by the
app when ``hydrolog.server._runner.WORKER_MODULE`` names this module.
"""

import time
from typing import Any

import hydrolog.operations
from hydrolog.server import _worker

_kirpich = hydrolog.operations.tc_kirpich


def _slow_kirpich(**options: Any) -> Any:
    time.sleep(options["length_km"])
    return _kirpich(**options)


hydrolog.operations.tc_kirpich = _slow_kirpich  # type: ignore[assignment]

if __name__ == "__main__":
    _worker.main()
