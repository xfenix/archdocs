import ast
import pathlib
import typing

from archdocs import prefilter, syntax_tree
from archdocs.features.http_api import const
from archdocs.features.http_api.parser import route_decorators, router_prefixes
from archdocs.features.http_api.parser.module_imports import ModuleNames


_FRAMEWORK_LITERALS: typing.Final = ("fastapi", "litestar")
_EMPTY_FEATURES: typing.Final = const.HTTPApiFeatures()


def _read_routes(
    one_function: ast.FunctionDef | ast.AsyncFunctionDef,
    module_names: ModuleNames,
) -> typing.Iterator[const.MountedRoute]:
    for one_decorator in one_function.decorator_list:
        if not isinstance(one_decorator, ast.Call):
            continue
        route_info = route_decorators.read_route(one_decorator)
        if route_info:
            yield module_names.build_name(route_decorators.read_owner(one_decorator, one_function.name)), route_info


def _read_declarations(
    statements: list[ast.stmt],
    module_names: ModuleNames,
) -> typing.Iterator[const.MountedRoute]:
    for one_statement in statements:
        if isinstance(one_statement, ast.FunctionDef | ast.AsyncFunctionDef):
            for one_node in ast.walk(one_statement):
                if isinstance(one_node, ast.FunctionDef | ast.AsyncFunctionDef):
                    yield from _read_routes(one_node, module_names)


def _read_controller(class_node: ast.ClassDef, module_names: ModuleNames) -> const.Controller:
    assignments: typing.Final = dict(route_decorators.iter_assignments(class_node.body))
    return const.Controller(
        class_name=module_names.build_name(class_node.name),
        base_names=tuple(module_names.read_reference(one_base) for one_base in class_node.bases),
        path_prefix=route_decorators.read_path(assignments.get("path")),
        declared_routes=tuple(one_route for _, one_route in _read_declarations(class_node.body, module_names)),
    )


def find_fastapi_and_litestar_features(raw_source: str, source_file: pathlib.Path) -> const.HTTPApiFeatures:
    if not prefilter.contains_any_literal(raw_source, _FRAMEWORK_LITERALS):
        return _EMPTY_FEATURES
    module_tree: typing.Final = syntax_tree.parse_syntax_tree(raw_source)
    if module_tree is None or not any(
        one_module.partition(".")[0] in _FRAMEWORK_LITERALS
        for one_statement in module_tree.body
        for one_module in syntax_tree.read_imported_modules(one_statement)
    ):
        return _EMPTY_FEATURES
    module_names: typing.Final = ModuleNames(source_file, module_tree)
    return const.HTTPApiFeatures(
        declared_routes=tuple(_read_declarations(module_tree.body, module_names)),
        controllers=tuple(
            _read_controller(one_node, module_names)
            for one_node in module_tree.body
            if isinstance(one_node, ast.ClassDef)
        ),
        router_mounts=tuple(router_prefixes.read_mounts(module_tree, module_names)),
    )
