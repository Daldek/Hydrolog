"""The server's worker with Obserwator's PMAXTP fetch answered from a recording.

The server runs ``precip pmaxtp`` in a worker process, where the autouse fixture of
``tests/conftest.py`` does not reach: this module patches ``obserwator.fetch_pmaxtp``
with the same recorded table, then serves as ``hydrolog.server._worker`` does.
"""

import obserwator

from hydrolog.server import _worker
from tests.conftest import recorded_fetch

obserwator.fetch_pmaxtp = recorded_fetch()  # type: ignore[assignment]

if __name__ == "__main__":
    _worker.main()
