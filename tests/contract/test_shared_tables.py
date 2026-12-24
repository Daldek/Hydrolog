"""The tables other tools read keep one version for one set of values (ADR-0086).

``shared_tables.json`` records, for every version of each table, the SHA-256 of its
values. A tool stores the version with what it made from the table, so values changed
under an old version would leave its stored products wrong without a word.
"""

import hashlib
import json
from pathlib import Path

import pytest

import hydrolog
from hydrolog.tool import TOOL

RECORD: dict[str, dict[str, str]] = json.loads(
    Path(__file__).with_name("shared_tables.json").read_text(encoding="utf-8")
)

COVER_VALUES = [
    [
        row.layer,
        row.attribute,
        row.value,
        row.land_cover.value,
        row.condition.value if row.condition else None,
        *row.curve_numbers.values(),
    ]
    for row in hydrolog.cover_cn.COVER_ROWS
]
TABLES = {
    "cover_cn": (hydrolog.cover_cn.COVER_CN, COVER_VALUES),
    "texture_hsg": (
        hydrolog.texture.TEXTURE_HSG,
        [list(item) for item in hydrolog.texture.TEXTURE_TO_HSG.items()],
    ),
}

NAMES = {
    "description": {
        "sand": "sand",
        "loamy_sand": "loamy sand",
        "sandy_loam": "sandy loam",
        "loam": "loam",
        "silt_loam": "silt loam",
        "silt": "silt",
        "sandy_clay_loam": "sandy clay loam",
        "clay_loam": "clay loam",
        "silty_clay_loam": "silty clay loam",
        "sandy_clay": "sandy clay",
        "silty_clay": "silty clay",
        "clay": "clay",
    },
    "description_pl": {
        "sand": "piasek",
        "loamy_sand": "piasek gliniasty",
        "sandy_loam": "glina piaszczysta",
        "loam": "glina",
        "silt_loam": "pył gliniasty",
        "silt": "pył",
        "sandy_clay_loam": "glina piaszczysto-ilasta",
        "clay_loam": "glina ilasta",
        "silty_clay_loam": "glina pylasto-ilasta",
        "sandy_clay": "ił piaszczysty",
        "silty_clay": "ił pylasty",
        "clay": "ił",
    },
}
"""The texture classes as the two languages of the catalog name them."""


@pytest.mark.parametrize("name", sorted(TABLES))
def test_changed_values_need_a_new_version(name):
    spec, values = TABLES[name]
    text = json.dumps(sorted(values, key=str), ensure_ascii=False)
    digest = hashlib.sha256(text.encode()).hexdigest()
    versions = RECORD[name]

    assert list(versions) == [str(n + 1) for n in range(spec.formula_version)]
    assert versions[str(spec.formula_version)] == digest, (
        f"the values of {name} changed under version {spec.formula_version}: raise "
        f"its formula_version and add the new version to shared_tables.json with "
        f"{digest}; never change a recorded version"
    )


@pytest.mark.parametrize("language", ["description", "description_pl"])
def test_cn_lookup_names_the_textures_soil_texture_puts_in_a_group(language):
    command = next(c for c in TOOL.commands() if c.name == "cn lookup")
    hsg = next(option for option in command.options if option.name == "hsg")
    meanings = hsg.meanings if language == "description" else hsg.meanings_pl

    named = {}
    for group, text in meanings.items():
        left = text.lower()
        for texture, words in sorted(
            NAMES[language].items(), key=lambda item: -len(item[1])
        ):
            if words in left:
                named[texture] = group
                left = left.replace(words, "")

    assert named == hydrolog.texture.TEXTURE_TO_HSG
