import ast
import typing

from archdocs.features.http_clients.const import HTTPClientEnum
from archdocs.features.http_clients.parser.request_targets import read_http_target


CLIENT_NAMES: typing.Final = tuple(one_client.value for one_client in HTTPClientEnum)
CLIENT_FACTORIES: typing.Final = frozenset(("Client", "AsyncClient", "ClientSession", "Session"))


def read_client_origin(expression: ast.expr, client_names: typing.Mapping[str, str], /) -> str:
    match expression:
        case ast.Name(id=variable_name) | ast.Attribute(value=ast.Name(id="self"), attr=variable_name):
            return client_names.get(variable_name, "")
        case ast.Attribute(value=receiver, attr=member_name):
            receiver_name: typing.Final = read_client_origin(receiver, client_names)
            if receiver_name in CLIENT_NAMES or receiver_name.rpartition(".")[2] in CLIENT_FACTORIES:
                return f"{receiver_name}.{member_name}"
            return ""
        case ast.Call():
            constructor: typing.Final = read_client_origin(expression.func, client_names)
            return constructor if constructor.rpartition(".")[2] in CLIENT_FACTORIES else ""
        case _:
            return ""


def _collect_imports(one_node: ast.Import | ast.ImportFrom, client_names: dict[str, str], /) -> None:
    if isinstance(one_node, ast.ImportFrom):
        _collect_members(one_node, client_names)
        return
    for one_alias in one_node.names:
        if one_alias.name in CLIENT_NAMES:
            client_names[one_alias.asname or one_alias.name] = one_alias.name


def _collect_members(one_node: ast.ImportFrom, client_names: dict[str, str], /) -> None:
    if one_node.module not in CLIENT_NAMES:
        return
    for one_alias in one_node.names:
        client_names[one_alias.asname or one_alias.name] = f"{one_node.module}.{one_alias.name}"


def collect_bindings(
    one_node: ast.AST,
    client_names: dict[str, str],
    assigned_targets: dict[str, str],
    /,
) -> None:
    match one_node:
        case ast.Import() | ast.ImportFrom():
            _collect_imports(one_node, client_names)
        case (
            ast.Assign(targets=[ast.Name(id=variable_name)], value=expression)
            | ast.AnnAssign(target=ast.Name(id=variable_name), value=ast.expr() as expression)
        ):
            assigned_targets[variable_name] = read_http_target(expression, assigned_targets)
            client_names[variable_name] = read_client_origin(expression, client_names)
        case (
            ast.AnnAssign(target=ast.Name(id=variable_name), annotation=expression)
            | ast.withitem(context_expr=expression, optional_vars=ast.Name(id=variable_name))
        ):
            client_names[variable_name] = read_client_origin(expression, client_names)
        case ast.arg(arg=variable_name, annotation=annotation):
            assigned_targets.pop(variable_name, None)
            client_names[variable_name] = read_client_origin(annotation, client_names) if annotation else ""
