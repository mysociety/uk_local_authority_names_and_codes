from __future__ import annotations

import csv
import json
from datetime import date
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


@pytest.mark.parametrize(
    ("as_of", "active"), [(date(2027, 5, 9), False), (date(2027, 5, 10), True)]
)
def test_combined_authority_start_dates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, as_of: date, active: bool
) -> None:
    """
    Publish the authorities and their council links together on 10 May 2027.
    """
    interim = tmp_path / "interim"
    interim.mkdir()
    monkeypatch.setattr(build, "data_dir", tmp_path)
    monkeypatch.setattr(build, "current_package", tmp_path)
    build.create_overall_file(dest=interim, as_of=as_of)
    build.create_without_future(as_of=as_of)

    future = json.loads((interim / "uk_local_authorities_future.json").read_text())
    current = json.loads((tmp_path / "uk_local_authorities_current.json").read_text())
    for rows, include in [(future, True), (current, active)]:
        register = {row["local-authority-code"]: row for row in rows}
        for code, members in {
            "CUCA": {"CBD", "WAF"},
            "CWCA": {"CHE", "CHW", "WRT"},
        }.items():
            assert (code in register) == include
            if include:
                assert register[code]["current-authority"] is active
            for member in members:
                assert register[member]["combined-authority"] == (
                    code if include else ""
                )


@pytest.mark.parametrize(
    ("as_of", "active"), [(date(2027, 3, 31), False), (date(2027, 4, 1), True)]
)
def test_surrey_reorganisation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, as_of: date, active: bool
) -> None:
    """
    Switch Surrey councils and their LSOAs together, leaving Wokingham unchanged.
    """
    interim = tmp_path / "interim"
    interim.mkdir()
    monkeypatch.setattr(build, "data_dir", tmp_path)
    monkeypatch.setattr(build, "current_package", tmp_path)
    build.create_overall_file(dest=interim, as_of=as_of)
    build.create_without_future(as_of=as_of)
    build.lsoa_to_registry()

    successors = {
        **dict.fromkeys(["ELM", "EPS", "MOL", "REI", "TAN"], "ESY"),
        **dict.fromkeys(["GRT", "RUN", "SPE", "SUR", "WAE", "WOI"], "WSY"),
        "SRY": "ESY,WSY",
    }
    for path, include in [
        (interim / "uk_local_authorities_future.json", True),
        (tmp_path / "uk_local_authorities_current.json", active),
    ]:
        register = {
            row["local-authority-code"]: row for row in json.loads(path.read_text())
        }
        for code in ("ESY", "WSY"):
            assert (code in register) == include
            if include:
                assert register[code]["start-date"] == "2027-04-01"
                assert register[code]["current-authority"] is active
        for code, successor in successors.items():
            assert register[code]["current-authority"] is not active
            assert register[code]["end-date"] == ("2027-04-01" if include else "")
            assert register[code]["replaced-by"] == (successor if include else "")
        assert register["WOK"]["current-authority"]
        assert register["WOK"]["replaced-by"] == ""

    source = build.top_level / "data" / "source" / "lsoa_la_2021.csv"
    with (
        source.open() as original,
        (tmp_path / "lookup_lsoa_to_registry.csv").open() as result,
    ):
        lookup = {
            row["lsoa"]: row["local-authority-code"] for row in csv.DictReader(result)
        }
        checked: set[str] = set()
        for row in csv.DictReader(original):
            district = row["local-authority-code"]
            if district in successors or district == "WOK":
                checked.add(district)
                expected = successors.get(district, district) if active else district
                assert lookup[row["lsoa"]] == expected
        assert checked == (set(successors) - {"SRY"}) | {"WOK"}


def test_pipe_separated_aliases_round_trip(tmp_path: Path) -> None:
    """
    Recover every alias in source order, including names with embedded commas.
    """
    build.create_overall_file(dest=tmp_path)
    register = tmp_path / "uk_local_authorities_future.json"
    names_by_code = {
        row["local-authority-code"]: row["alt-names"]
        for row in json.loads(register.read_text(encoding="utf-8"))
    }
    with register.with_suffix(".csv").open(encoding="utf-8", newline="") as lookup:
        for row in csv.DictReader(lookup):
            names = names_by_code.pop(row["local-authority-code"])
            encoded = row["alt-names-pipe-separated"]
            assert (encoded.split("|") if encoded else []) == names
            assert row["alt-names"] == ",".join(names)
    assert not names_by_code


@pytest.mark.parametrize("name", ["A|B", ""])
def test_reject_ambiguous_aliases(name: str) -> None:
    """
    An alias must be distinguishable from two aliases or an empty list.
    """
    with pytest.raises(ValueError, match="alt-names-pipe-separated"):
        build.pipe_separated_aliases([name])
