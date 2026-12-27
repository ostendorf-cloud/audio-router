# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""The schema of the chart names the keys of values.yaml.

The keys come from the table of the chart README, which helm-docs writes from values.yaml and
which task check:chart-docs keeps current.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

CHART = Path(__file__).resolve().parents[2] / "charts" / "audio-router"
ROW = re.compile(r"^\| ([A-Za-z][\w.]*) \| (?:string|bool|int|list|object) \|", re.MULTILINE)


def schema_keys(schema: dict, keys: list[str], node: dict | None = None) -> set[str]:
    """The given keys that the schema declares, following each part of a dotted key."""
    found = set()
    for key in keys:
        node = schema
        for part in key.split("."):
            while "$ref" in node:
                target = schema
                for step in node["$ref"].removeprefix("#/").split("/"):
                    target = target[step]
                node = target
            node = node.get("properties", {}).get(part)
            if node is None:
                break
        if node is not None:
            found.add(key)
    return found


class Schema(unittest.TestCase):
    def test_every_value_of_the_table_is_in_the_schema(self) -> None:
        keys = ROW.findall((CHART / "README.md").read_text(encoding="utf-8"))
        self.assertIn("landing.repositoryUrl", keys)
        self.assertIn("operator.name", keys)
        schema = json.loads((CHART / "values.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(set(keys) - schema_keys(schema, keys)), [])

    def test_the_schema_has_no_top_level_key_that_the_table_lacks(self) -> None:
        keys = ROW.findall((CHART / "README.md").read_text(encoding="utf-8"))
        schema = json.loads((CHART / "values.schema.json").read_text(encoding="utf-8"))
        tops = {key.split(".")[0] for key in keys}
        self.assertEqual(sorted(set(schema["properties"]) - tops - {"global"}), [])


if __name__ == "__main__":
    unittest.main()
