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
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    monkeypatch.setattr(build, "data_dir", legacy)
    build.create_future_only()
    assert not (legacy / "lookup_name_to_registry.csv").exists()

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


def test_current_name_lookup_refreshes_legacy_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    The legacy URL must serve the same CSV as the past and current package.
    """
    package = tmp_path / "uk_la_past_current"
    package.mkdir()
    monkeypatch.setattr(build, "current_package", package)
    monkeypatch.setattr(build, "data_dir", tmp_path)
    interim = tmp_path / "interim"
    interim.mkdir()
    build.create_overall_file(dest=interim)
    build.create_without_future()
    legacy = tmp_path / "lookup_name_to_registry.csv"
    legacy.write_text("stale", encoding="utf-8")

    build.create_name_lookup()

    assert legacy.read_bytes() == (package / legacy.name).read_bytes()
