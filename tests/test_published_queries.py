from __future__ import annotations

import json
import shutil
from pathlib import Path

import duckdb
import pytest

from data_common.dataset.resource_management import DataPackage
from data_common.dataset.site import create_app
from data_common.dataset.site.models import route_version
from data_common.dataset.site.settings import get_site_settings

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("slug", ["uk_la_past_current", "uk_la_future"])
def test_published_queries(
    slug: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    Publish in isolation, import into the publisher site and run the descriptor
    queries against the generated Parquet files under the portal view names.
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
    settings = get_site_settings()
    app = create_app(settings=settings)
    site = app.extensions["dataset_catalogue"]
    version = descriptor["version"]
    page = site.dataset(slug, route_version(version))
    details = page.data.model_dump(by_alias=True, exclude_unset=True)
    files = site.data_index().root[slug].versions[version].files
    assert files["datapackage.json"].url.endswith(
        f"/data/{slug}/{version}/datapackage.json"
    )
    assert "shared_fields" not in descriptor["custom"]
    assert details["custom"]["recipes"] == descriptor["custom"]["recipes"]
    assert details["resources"] == descriptor["resources"]
    assert details["description"] == descriptor["description"]

    response = app.test_client().get(
        settings.site_path(f"datasets/{slug}/{route_version(version)}")
    )
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert html.index("Which table do I need?") < html.index("Individual tables")
    if slug == "uk_la_past_current":
        guide, tables = html.split("Individual tables", 1)
        assert guide.index('href="#uk_local_authorities_current"') < guide.index(
            'href="#lookup_'
        )
        assert tables.index('id="uk_local_authorities_current"') < tables.index(
            'id="lookup_'
        )
    assert "Primary key" in html
    assert "Worked examples" not in html
    assert "Related tables" not in html
    assert "Coverage</th>" not in html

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
            tasks = resource["custom"]["use_for"]
            assert isinstance(tasks, list) and tasks
            assert all(task in html for task in tasks)
            schema = resource["schema"]
            fields = {field["name"]: field for field in schema["fields"]}
            assert all(
                field["title"] and field["description"] and "shared_field" not in field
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

        views = {f"{slug}.{resource.name}" for resource in page.data.resources}
        recipes = page.data.custom.recipes
        assert recipes
        for recipe in recipes:
            assert recipe.dialect == "duckdb" and recipe.result_grain
            assert recipe.views
            assert set(recipe.views) == {view for view in views if view in recipe.sql}
            assert recipe.minimum_rows is not None
            assert recipe.caveat and recipe.question
            rows = db.execute(recipe.sql).fetchall()
            assert len(rows) >= recipe.minimum_rows
            if recipe.id == "somerset-emissions":
                assert [row[0] for row in rows] == ["SOM", "SMT"]
            elif recipe.id == "somerset-predecessors":
                assert [row[0] for row in rows] == ["MEN", "SEG", "SOM", "SSO", "SWT"]
            elif recipe.id == "historical-gss":
                assert len(rows) == 1
                assert rows[0][1] == "EDU" and "S12000009" in rows[0][4]
            elif recipe.id == "small-area-tiers":
                assert len(rows) == 1 and rows[0][1] == "CAB"
            elif recipe.id == "surrey-successors":
                assert [row[2] for row in rows] == ["ESY", "WSY"]
