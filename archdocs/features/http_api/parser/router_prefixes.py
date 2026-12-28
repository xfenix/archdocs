import ast
import typing

from archdocs import syntax_tree
from archdocs.features.http_api import const
from archdocs.features.http_api.parser import route_decorators
from archdocs.features.http_api.parser.module_imports import ModuleNames


type Mounts = dict[str, list[const.RouterMount]]


def _read_handlers(router_call: ast.Call, module_names: ModuleNames) -> typing.Iterator[str]:
    handlers: typing.Final = route_decorators.read_argument(router_call, "route_handlers")
    if isinstance(handlers, ast.List | ast.Tuple):
        yield from filter(None, map(module_names.read_reference, handlers.elts))


def _read_prefixes(module_tree: ast.Module, module_names: ModuleNames) -> typing.Iterator[const.RouterMount]:
    all_scopes: typing.Final = (
        one_scope
        for one_scope in ast.walk(module_tree)
        if isinstance(one_scope, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef)
    )
    for one_node in all_scopes:
        for one_name, one_expr in route_decorators.iter_assignments(one_node.body):
            if isinstance(one_expr, ast.Call) and syntax_tree.read_callee_name(one_expr) == "APIRouter":
                yield const.RouterMount(
                    module_names.build_name(one_name),
                    "",
                    route_decorators.read_path(route_decorators.read_argument(one_expr, "prefix")),
                )


def read_mounts(module_tree: ast.Module, module_names: ModuleNames) -> typing.Iterator[const.RouterMount]:
    yield from _read_prefixes(module_tree, module_names)
    for one_call in ast.walk(module_tree):
        if isinstance(one_call, ast.Call):
            yield from _read_call_mounts(one_call, module_names)


def _read_call_mounts(one_call: ast.Call, module_names: ModuleNames) -> typing.Iterator[const.RouterMount]:
    callee_name: typing.Final = syntax_tree.read_callee_name(one_call)
    if callee_name == "Router":
        for one_handler in _read_handlers(one_call, module_names):
            yield const.RouterMount(
                one_handler, "", route_decorators.read_path(route_decorators.read_argument(one_call))
            )
    elif callee_name == "include_router" and isinstance(one_call.func, ast.Attribute) and one_call.args:
        yield const.RouterMount(
            module_names.read_reference(one_call.args[0]),
            module_names.read_reference(one_call.func.value),
            route_decorators.read_path(route_decorators.read_argument(one_call, "prefix")),
        )


def _read_parents(
    handler_name: str,
    mount_index: Mounts,
    visited_names: frozenset[str],
    /,
) -> typing.Iterator[str]:
    if handler_name not in mount_index or handler_name in visited_names:
        yield ""
        return
    declarations: typing.Final = mount_index[handler_name]
    inclusions: typing.Final = [one_entry for one_entry in declarations if one_entry.parent_name]
    if not inclusions:
        yield from (one_entry.mount_path for one_entry in declarations)
        return
    path_prefix: typing.Final = next(
        (one_entry.mount_path for one_entry in declarations if not one_entry.parent_name), ""
    )
    for one_mount in inclusions:
        for one_prefix in _read_parents(one_mount.parent_name, mount_index, visited_names.union((handler_name,))):
            yield build_path(one_prefix, one_mount.mount_path, path_prefix)


def build_path(mount_path: str, prefix_path: str, route_path: str, /) -> str:
    path_parts: typing.Final = (mount_path, prefix_path, route_path)
    joined_path: typing.Final = "/".join(
        filter(None, (one_part.strip("/") for one_part in path_parts)),
    )
    if joined_path and next(filter(None, reversed(path_parts))).endswith("/"):
        return f"/{joined_path}/"
    return f"/{joined_path}"


def collect_mounts(features: tuple[const.HTTPApiFeatures, ...]) -> dict[str, set[str]]:
    mount_index: typing.Final[Mounts] = {}
    for one_feature in features:
        for one_mount in one_feature.router_mounts:
            mount_index.setdefault(one_mount.handler_name, []).append(one_mount)
    return {one_name: set(_read_parents(one_name, mount_index, frozenset())) for one_name in mount_index}
