import ast
import typing

from archdocs import prefilter, syntax_tree
from archdocs.features.http_clients.const import HTTPClientFeatures
from archdocs.features.http_clients.parser import client_bindings
from archdocs.features.http_clients.parser.request_targets import read_http_target, read_request_target


type _ClientGroups = dict[str, set[str]]
type _ClientCall = tuple[str | None, str]
_REQUEST_METHODS: typing.Final = frozenset(
    ("get", "post", "head", "put", "delete", "patch", "options", "request", "stream"),
)
_PROVIDER_NAMES: typing.Final = frozenset(("Resource", "Factory", "Singleton"))
_BASE_ARGUMENTS: typing.Final = frozenset(("base_url", "endpoint_url", "endpoint"))
_INJECTED_ARGUMENTS: typing.Final = _BASE_ARGUMENTS.union(("token_url", "jwks_uri"))


def _read_request_url(one_call: ast.Call, request_method: str, /) -> ast.expr | None:
    url_index: typing.Final = int(request_method in {"request", "stream"})
    if len(one_call.args) > url_index:
        return one_call.args[url_index]
    return next((one_keyword.value for one_keyword in one_call.keywords if one_keyword.arg == "url"), None)


def _read_injected_targets(
    one_call: ast.Call,
    assigned_targets: typing.Mapping[str, str],
    /,
) -> typing.Iterator[_ClientCall]:
    # A provider may configure an SDK instead of the transport imported in the same file.
    # Draw the endpoint without claiming that the SDK uses that transport.
    if syntax_tree.read_callee_name(one_call) not in _PROVIDER_NAMES and not any(
        one_keyword.arg in {"http_client", "httpx_client"} for one_keyword in one_call.keywords
    ):
        return
    for one_keyword in one_call.keywords:
        if one_keyword.arg in _INJECTED_ARGUMENTS:
            target_name = read_http_target(one_keyword.value, assigned_targets)
            if target_name:
                yield target_name, ""


def _read_call_targets(
    one_call: ast.Call,
    client_names: typing.Mapping[str, str],
    assigned_targets: typing.Mapping[str, str],
    /,
) -> typing.Iterator[_ClientCall]:
    call_origin: typing.Final = client_bindings.read_client_origin(one_call.func, client_names)
    client_origin, _, member_name = call_origin.rpartition(".")
    if member_name in client_bindings.CLIENT_FACTORIES:
        base_url: typing.Final = next(
            (one_keyword.value for one_keyword in one_call.keywords if one_keyword.arg in _BASE_ARGUMENTS),
            None,
        )
        yield read_http_target(base_url, assigned_targets) if base_url else None, call_origin
    elif member_name in _REQUEST_METHODS:
        yield read_request_target(_read_request_url(one_call, member_name), assigned_targets), client_origin
    elif one_call.keywords and any(client_names.values()):
        yield from _read_injected_targets(one_call, assigned_targets)


def _collect_client_calls(
    one_node: ast.AST,
    client_names: dict[str, str],
    assigned_targets: dict[str, str],
    /,
) -> typing.Iterator[_ClientCall]:
    if isinstance(one_node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        client_names = client_names.copy()
        assigned_targets = assigned_targets.copy()
    if isinstance(one_node, ast.Call):
        yield from _read_call_targets(one_node, client_names, assigned_targets)
    else:
        client_bindings.collect_bindings(one_node, client_names, assigned_targets)
    for one_child in ast.iter_child_nodes(one_node):
        yield from _collect_client_calls(one_child, client_names, assigned_targets)


def _collect_clients(parsed_source: ast.Module) -> _ClientGroups:
    clients_by_target: typing.Final[_ClientGroups] = {}
    unbound_clients: typing.Final[set[str]] = set()
    for call_target, client_origin in _collect_client_calls(parsed_source, {}, {}):
        if call_target is None:
            unbound_clients.add(client_origin)
        else:
            clients_by_target.setdefault(call_target, set()).add(client_origin)
    if unbound_clients and not clients_by_target:
        clients_by_target[""] = unbound_clients
    return clients_by_target


def find_http_client_features(raw_source: str) -> tuple[HTTPClientFeatures, ...]:
    if not prefilter.contains_any_literal(raw_source.lower(), client_bindings.CLIENT_NAMES):
        return ()
    parsed_source: typing.Final = syntax_tree.parse_syntax_tree(raw_source)
    if parsed_source is None:
        return ()
    return tuple(
        HTTPClientFeatures(
            target_name=target_name,
            clients_used=frozenset(one_origin.partition(".")[0] for one_origin in client_origins if one_origin),
            async_used=bool(client_origins.intersection(("httpx.AsyncClient", "aiohttp.ClientSession"))),
        )
        for target_name, client_origins in _collect_clients(parsed_source).items()
    )
