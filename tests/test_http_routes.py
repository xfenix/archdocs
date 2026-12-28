import pathlib
import typing

import pytest

from archdocs.main import SettingsForArchdocs
from tests import diagram_rendering, served_page


pytestmark = pytest.mark.parametrize("render_page", served_page.ALL_PAGE_RENDERERS, ids=served_page.FRAMEWORK_IDS)
_CONTROLLERS: typing.Final = """import litestar

class Catalog(litestar.Controller):
    path = "/books/"

    @litestar.get(tags=["catalog"])
    def list_books(self): ...

class Editor(Catalog):
    @litestar.post()
    def create_book(self): ...

    @litestar.delete(path="/{book_id:int}")
    def remove_book(self): ...
"""
_ROUTERS: typing.Final = """from litestar import Router
from catalog import Catalog
import catalog

public = Router("/public", route_handlers=[Catalog])
private = Router(path="/staff/", route_handlers=[catalog.Editor])
"""


def _render_page(project_path: pathlib.Path, render_page: served_page.PageRenderer) -> str:
    return render_page(
        SettingsForArchdocs(
            root_dir=project_path,
            service_name="catalog",
            kubernetes_dir=diagram_rendering.WITHOUT_MANIFESTS,
        ),
        None,
    )


def test_routers_expose_own_methods(tmp_path: pathlib.Path, render_page: served_page.PageRenderer) -> None:
    (tmp_path / "catalog.py").write_text(_CONTROLLERS)
    (tmp_path / "routers.py").write_text(_ROUTERS)

    rendered_page: typing.Final = _render_page(tmp_path, render_page)

    assert rendered_page.count('external_client --&gt; |"REST') == 1
    assert "GET, POST</td><td><code>/staff/books/" in rendered_page
    assert "GET</td><td><code>/public/books/" in rendered_page
    assert "DELETE</td><td><code>/staff/books/{book_id:int}" in rendered_page
    assert "/public/books/{book_id:int}" not in rendered_page


def test_paths_are_grouped_and_escaped(tmp_path: pathlib.Path, render_page: served_page.PageRenderer) -> None:
    (tmp_path / "first.py").write_text(
        'from fastapi import APIRouter\nrouter = APIRouter(prefix="/api")\n'
        '@router.get("/items")\ndef items(): ...\n@router.get("/<script>")\ndef detail(): ...\n',
    )
    (tmp_path / "second.py").write_text(
        'from litestar import post\n@post(path="/api/items")\ndef create(): ...\n',
    )

    rendered_page: typing.Final = _render_page(tmp_path, render_page)

    assert rendered_page.count('external_client --&gt; |"REST (get, post)"') == 1
    assert rendered_page.count("/api/items") == 1
    assert "GET, POST</td><td><code>/api/items" in rendered_page
    assert "/api/&lt;script&gt;" in rendered_page


def test_unmounted_controller_routes(tmp_path: pathlib.Path, render_page: served_page.PageRenderer) -> None:
    (tmp_path / "catalog.py").write_text(_CONTROLLERS)
    (tmp_path / "broken.py").write_text("import litestar\n(")
    (tmp_path / "other.py").write_text(
        'import litestar\n@litestar.get(dynamic_path)\ndef dynamic(): ...\n@litestar.get("/")\ndef index(): ...\n',
    )

    rendered_page: typing.Final = _render_page(tmp_path, render_page)

    assert "GET, POST</td><td><code>/books/" in rendered_page
    assert "GET</td><td><code>/</code>" in rendered_page
    assert rendered_page.count("<code>/books/</code>") == 1


def test_dynamic_router_without_routes(tmp_path: pathlib.Path, render_page: served_page.PageRenderer) -> None:
    (tmp_path / "dynamic.py").write_text(
        'import litestar\nlitestar.Router("/api", route_handlers=handlers)\n'
        'litestar.Router("/other", route_handlers=[make_handler()])\n',
    )

    rendered_page: typing.Final = _render_page(tmp_path, render_page)

    assert "<table>" not in rendered_page
    assert "REST" not in rendered_page


def test_router_imports_and_factories(render_page: served_page.PageRenderer) -> None:
    fastapi_page: typing.Final = _render_page(diagram_rendering.FASTAPI_ROOT, render_page)
    litestar_page: typing.Final = _render_page(diagram_rendering.LITESTAR_ROOT, render_page)

    assert "<code>/api/v1/login</code>" in fastapi_page
    assert "<code>/docs</code>" in fastapi_page
    assert "<code>/api/v1/items</code>" in litestar_page


def test_same_class_in_two_modules(tmp_path: pathlib.Path, render_page: served_page.PageRenderer) -> None:
    (tmp_path / "catalog.py").write_text(_CONTROLLERS)
    (tmp_path / "routers.py").write_text(_ROUTERS)
    (tmp_path / "archive.py").write_text(
        'import litestar\nclass Catalog(litestar.Controller):\n'
        '    @litestar.get("/search")\n    def search(self): ...\n'
        'router = litestar.Router("/archive", route_handlers=[Catalog])\n',
    )

    rendered_page: typing.Final = _render_page(tmp_path, render_page)

    assert "<code>/archive/search</code>" in rendered_page
    assert "<code>/public/books/</code>" in rendered_page
    assert "/archive/books/" not in rendered_page
    assert "/public/search" not in rendered_page
