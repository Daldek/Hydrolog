"""Hydrograf's cover of every BDOT10k class, run once as a frozen oracle (CMP-6.4).

Hydrograf gave the classes of BDOT10k their TR-55 covers before the table moved to
Hydrolog: ``scripts/import_landcover.py`` gives a polygon its category and source, and
``core/cn_tables.py`` the cover and the curve numbers of both. This script asks them for
every class they name and writes ``hydrograf_56ac012b_cover_cn.csv`` beside itself. The
curve numbers are those of the Hydrolog that Hydrograf imports (``hydrolog.get_cn``), so
the oracle proves the covers, and the TR-55 oracles the numbers.

Run once (2026-12-24) in an unpacked ``git archive 56ac012b backend`` of Hydrograf; the
output is kept and never regenerated into the same file::

    git -C <hydrograf> archive 56ac012b backend | tar -x -C /tmp/hydrograf
    cd /tmp/hydrograf/backend
    PYTHONPATH=. python <hydrolog>/tests/oracles/hydrograf_cover_oracle.py
"""

import csv
import datetime
import platform
import sys
from pathlib import Path

from core.cn_tables import (  # type: ignore[import-not-found]
    HSG_GROUPS,
    complex_cn,
    cover_for,
)

# mypy on Windows finds the virtual environment's `Scripts` directory under this name.
from scripts.import_landcover import (  # type: ignore[import-not-found,import-untyped]
    INDUSTRIAL_COMPLEX_CLASSES,
    INDUSTRIAL_POWER_PLANT_CLASSES,
    OPEN_SPACE_COMPLEX_CLASSES,
    PT_KIND_CLASSES,
    PT_LAYER_CLASSES,
)

import hydrolog

HERE = Path(__file__).resolve().parent


def main() -> None:
    classes = {
        **{(layer, ""): c for layer, c in PT_LAYER_CLASSES.items()},
        **PT_KIND_CLASSES,
        **{("KUPG", kind): c for kind, c in INDUSTRIAL_COMPLEX_CLASSES.items()},
        **{("KUPG", kind): c for kind, c in INDUSTRIAL_POWER_PLANT_CLASSES.items()},
        **OPEN_SPACE_COMPLEX_CLASSES,
    }
    header = [
        "# tool: Hydrograf (git commit 56ac012b), scripts.import_landcover and "
        "core.cn_tables",
        f"# packages: hydrolog {hydrolog.__version__}, python {sys.version.split()[0]}",
        f"# platform: {platform.platform()}",
        f"# date: {datetime.date.today().isoformat()}",
        "# script: tests/oracles/hydrograf_cover_oracle.py",
        "# contents: the category, the source (bdot_class), the TR-55 cover and the "
        "curve numbers of every BDOT10k class Hydrograf names; an empty value is a "
        "polygon without the attribute",
    ]
    path = HERE / "hydrograf_56ac012b_cover_cn.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(header) + "\n")
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            ["layer", "value", "category", "bdot_class", "land_cover", "condition"]
            + list(HSG_GROUPS)
        )
        for (layer, value), found in sorted(classes.items()):
            cover = cover_for(found.category, found.bdot_class)
            writer.writerow(
                [
                    layer,
                    value,
                    found.category,
                    found.bdot_class,
                    cover.land_cover.value,
                    cover.condition.value if cover.condition else "",
                ]
                + [
                    complex_cn(found.category, found.bdot_class, group)
                    for group in HSG_GROUPS
                ]
            )


if __name__ == "__main__":
    main()
