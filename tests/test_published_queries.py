from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import pytest

from data_common.dataset.resource_management import DataPackage
from data_common.dataset.site.catalogue import SiteCatalogue
from data_common.dataset.site.models import route_version
from data_common.dataset.site.settings import get_site_settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("slug", ["uk_la_past_current", "uk_la_future"])
def test_published_queries(
    slug: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    Check the resolved resource schemas and versioned downloads in isolation.
    """
    shutil.copy(ROOT / "pyproject.toml", tmp_path)
    shutil.copy(ROOT / "data/packages/shared_fields.yaml", tmp_path)
    monkeypatch.chdir(tmp_path)
    source = ROOT / "data/packages" / slug
    package = DataPackage(
        shutil.copytree(
            source, tmp_path / slug, ignore=shutil.ignore_patterns("versions")
        )
    )
    package.rebuild_all_resources(force_schema=True)
    package.build_json()
    package.copy_resources()
    package.check_build_integrity()
    directory = package.build_path()
    descriptor = json.loads((directory / "datapackage.json").read_text())
    site = SiteCatalogue(get_site_settings())
    version = descriptor["version"]
    page = site.dataset(slug, route_version(version))
    details = page.data.model_dump(by_alias=True, exclude_unset=True)
    files = site.data_index().root[slug].versions[version].files
    assert files["datapackage.json"].url.endswith(
        f"/data/{slug}/{version}/datapackage.json"
    )
    assert "shared_fields" not in descriptor["custom"]
    assert details["resources"] == descriptor["resources"]
    assert details["description"] == descriptor["description"]

    with duckdb.connect() as db:
        db.execute(f"CREATE SCHEMA {slug}")
        for resource in details["resources"]:
            name = resource["name"]
            for extension in ["csv", "parquet"]:
                filename = f"{name}.{extension}"
                assert files[filename].url.endswith(
                    f"/data/{slug}/{version}/{filename}"
                )
            db.read_parquet(str(directory / f"{name}.parquet")).create_view(name)
            db.execute(f"CREATE VIEW {slug}.{name} AS SELECT * FROM main.{name}")
            schema = resource["schema"]
            fields = {field["name"]: field for field in schema["fields"]}
            assert all(
                field["description"] and "shared_field" not in field
                for field in fields.values()
            )
            assert (
                fields["local-authority-code"]["custom"]["concept"]
                == "mysoc:local-authority-code"
            )
            main = name.startswith("uk_local_authorities")
            expected = {"local-authority-code": "primary" if main else "subject"}
            if main:
                expected.update(
                    {
                        "county-la": "overlapping-county",
                        "combined-authority": "combined-authority",
                        "replaced-by": "successor",
                        "former-gss-codes": "former-geography",
                    }
                )
                assert schema["primaryKey"] == "local-authority-code"
            if "gss-code" in fields:
                expected["gss-code"] = "geography"
            if "lsoa" in fields:
                expected["lsoa"] = "geography"
                assert schema["primaryKey"] == "lsoa"
            if "la-name" in fields:
                assert schema["primaryKey"] == ["la-name", "local-authority-code"]
            assert len(schema["foreignKeys"]) == (2 if main else 1)
            for column, role in expected.items():
                scheme = "mysoc:local-authority"
                if "gss" in column:
                    scheme = "mysoc:gss-lad-unknown"
                if column == "lsoa":
                    scheme = "mysoc:gss-lsoa-2011"
                identifier = {"scheme": scheme, "role": role}
                if column in {"replaced-by", "former-gss-codes"}:
                    identifier.update(multiple=True, separator=",")
                assert fields[column]["custom"]["identifier"] == identifier
