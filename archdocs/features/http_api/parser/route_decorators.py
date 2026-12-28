import ast
import typing

from archdocs import syntax_tree
from archdocs.features.http_api import const


type Assignment = tuple[str, ast.expr | None]
_METHODS: typing.Final = frozenset(("get", "post", "put", "patch", "delete", "head", "options", "trace"))


def read_path(expression: ast.expr | None) -> str:
    match expression:
        case ast.Constant(value=str() as literal_path):
            return literal_path
        case ast.JoinedStr():
            return "".join(_render_segment(one_part) for one_part in expression.values)
        case _:
            return ""


def _render_segment(expression: ast.expr) -> str:
    if isinstance(expression, ast.Constant):
        return str(expression.value)
    return "{...}"


def read_argument(call_node: ast.Call, keyword_name: str = "path") -> ast.expr | None:
    if keyword_name == "path" and call_node.args:
        return call_node.args[0]
    return next((one_option.value for one_option in call_node.keywords if one_option.arg == keyword_name), None)


def iter_assignments(statements: list[ast.stmt]) -> typing.Iterator[Assignment]:
    for one_statement in statements:
        match one_statement:
            case ast.Assign(targets=[ast.Name(id=target_name)], value=expression):
                yield target_name, expression
            case ast.AnnAssign(target=ast.Name(id=target_name), value=expression):
                yield target_name, expression


def read_owner(decorator: ast.Call, handler_name: str) -> str:
    receiver: typing.Final = decorator.func
    if isinstance(receiver, ast.Attribute) and isinstance(receiver.value, ast.Name):
        return receiver.value.id
    return handler_name


def read_route(decorator: ast.Call) -> const.Route | None:
    method_name: typing.Final = syntax_tree.read_callee_name(decorator)
    if method_name not in _METHODS:
        return None
    argument: typing.Final = read_argument(decorator)
    if argument is not None and not isinstance(argument, ast.Constant | ast.JoinedStr):
        return None
    route_path: typing.Final = read_path(argument)
    if route_path and not route_path.startswith(("/", "{")):
        return None
    return method_name, route_path
