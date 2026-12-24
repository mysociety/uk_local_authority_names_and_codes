from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from uk_local_authority_names_and_codes import build


def test_future_build_creates_complete_name_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    A standalone future build must map every name from the register it just wrote.
    """
    monkeypatch.setattr(build, "future_package", tmp_path)
    build.create_future_only()

    register = json.loads(
        (tmp_path / "uk_local_authorities_future.json").read_text(encoding="utf-8")
    )
    expected = [
        [name, authority["local-authority-code"]]
        for authority in register
        for name in [authority["official-name"], *authority["alt-names"]]
    ]
    with (tmp_path / "lookup_name_to_registry.csv").open(
        encoding="utf-8", newline=""
    ) as lookup:
        rows = csv.reader(lookup)
        assert next(rows) == ["la-name", "local-authority-code"]
        assert sorted(rows) == sorted(expected)
