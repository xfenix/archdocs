import pathlib
import typing

import pytest

from tests import diagram_parts, diagram_rendering


_CLIENT_SOURCE: typing.Final = """import httpx as transport
import requests
from aiohttp import ClientSession

CATALOG_URL: str = "https://Catalog.example.test/private"
client = transport.AsyncClient(base_url=CATALOG_URL)
client.get("/items")
client.post(f"/items/{item_id}")
requests.get("https://user:pass@catalog.example.test:443/items?access=restricted#more")
requests.request("PUT", f"https://audit.example.test/events/{event_id}")

async def fetch():
    async with ClientSession() as session:
        await session.get(url=f"{CATALOG_URL}/lookup")
"""
_PROVIDER_SOURCE: typing.Final = """import httpx

storage = session.create_client("storage", endpoint_url=application_settings.storage_endpoint)
engine = build_engine(url=application_settings.database_url)
client = providers.Factory(ReportsClient, client=httpx.AsyncClient(base_url=application_settings.reports.base_url))
sdk = providers.Resource(ServiceSDK, base_url=application_settings.gateway_base_url)
issuer = providers.Singleton(
    Credentials,
    httpx_client=httpx.AsyncClient(),
    token_url=(f"{application_settings.identity.issuer_url}" f"/{realm}/tokens"),
)
validator = Validator(httpx_client=client, jwks_uri=str(application_settings.identity.jwks_uri))
"""
_REQUEST_SOURCE: typing.Final = """import httpx

class Service:
    http_client: httpx.AsyncClient

    async def lookup(self):
        request_url: str = f"{settings.auth.directory_base_url.rstrip('/')}/lookup"
        await self.http_client.post(url=request_url)

    async def verify(self):
        request_url = f"{settings.auth.verify_endpoint}validate/"
        await self.http_client.get(request_url)

    async def unknown(self, request_url):
        await self.http_client.get(request_url)
"""


def test_http_hosts_and_their_clients(tmp_path: pathlib.Path) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, _CLIENT_SOURCE)

    assert set(diagram_parts.extract_edge_lines(rendered_diagram)) == {
        'app_svc --> |"HTTP (async, aiohttp, httpx, requests)"| External_API_catalog_example_test',
        'app_svc --> |"HTTP (requests)"| External_API_audit_example_test',
    }
    assert 'External_API_catalog_example_test["catalog.example.test"]' in rendered_diagram
    assert not any(one_part in rendered_diagram for one_part in ("private", "user:pass", "restricted", "#more"))


def test_http_injected_and_scoped_urls(tmp_path: pathlib.Path) -> None:
    (tmp_path / "providers.py").write_text(_PROVIDER_SOURCE)
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, _REQUEST_SOURCE)

    for one_target in (
        "reports.base_url",
        "gateway_base_url",
        "identity.issuer_url",
        "identity.jwks_uri",
        "auth.directory_base_url",
        "auth.verify_endpoint",
    ):
        assert f'["{one_target}"]' in rendered_diagram
    assert "storage_endpoint" not in rendered_diagram
    assert "database_url" not in rendered_diagram
    assert 'app_svc --> |"HTTP (async, httpx)"| External_API' in diagram_parts.extract_edge_lines(rendered_diagram)


@pytest.mark.parametrize(
    "expression",
    [
        'f"{prefix}@api.example.test/"',
        'f"{prefix}{suffix}/"',
        'f"{prefix}:password@api.example.test/"',
        'f"{prefix!s}@api.example.test/"',
    ],
)
def test_http_prefix_is_not_a_host(tmp_path: pathlib.Path, expression: str) -> None:
    source_code: typing.Final = f"""import requests
prefix = "https://service-user"
requests.get({expression})
"""
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert "service-user" not in rendered_diagram
    assert 'External_API["External API"]' in rendered_diagram
    assert "External_API_" not in rendered_diagram


def test_http_dynamic_calls_keep_their_edge(tmp_path: pathlib.Path) -> None:
    source_code: typing.Final = """import requests
import httpx

client = httpx.Client(base_url="https://orders.example.test")
client.get("/relative")
requests.get(dynamic_url)
"""
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert set(diagram_parts.extract_edge_lines(rendered_diagram)) == {
        'app_svc --> |"HTTP (httpx)"| External_API_orders_example_test',
        'app_svc --> |"HTTP (requests)"| External_API',
    }


@pytest.mark.parametrize(
    "source_code",
    [
        "import httpx\nhttpx.get(url=dynamic_url)",
        "import httpx\nhttpx.get(url=request.callback_url)",
        "import httpx\nhttpx.get(url=resolve().callback_url)",
        "import httpx\nhttpx.get(url=settings.callback_path)",
        'import requests\nrequests.get(f"https://prefix-{tenant}.example.test/")',
        'import requests\nrequests.get("https://[broken")',
        'import requests\nrequests.get("https://unsafe<script>.example.test/")',
        'import httpx\nhttpx.Client().post("/relative")',
    ],
)
def test_unknown_http_targets(tmp_path: pathlib.Path, source_code: str) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert 'External_API["External API"]' in rendered_diagram
    assert "External_API_" not in rendered_diagram


@pytest.mark.parametrize(
    "source_code",
    [
        '# import httpx\nhttpx.get("https://unused.example.test")',
        'import httpx\nheaders: httpx.Headers\ncache.get("https://unused.example.test")',
        'import requests\nsettings = Config(base_url="https://unused.example.test")',
        "import httpx\nprovider = providers.Factory(Client, base_url=runtime.address)",
        "import requests\nrequests.get(",
    ],
)
def test_http_targets_need_a_client_call(tmp_path: pathlib.Path, source_code: str) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert "External_API" not in rendered_diagram


def test_http_hosts_do_not_merge_on_punctuation(tmp_path: pathlib.Path) -> None:
    (tmp_path / "orders.py").write_text('import requests\nrequests.get("https://orders-api.example.test")')
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(
        tmp_path,
        'from requests import get as fetch\nfetch("https://orders.api.example.test")',
    )

    assert '["orders-api.example.test"]' in rendered_diagram
    assert '["orders.api.example.test"]' in rendered_diagram
