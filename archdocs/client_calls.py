import ast
import typing
from collections.abc import Iterator

from archdocs import syntax_tree


type _Bindings = dict[str, str]


def _read_qualified_name(expression: ast.expr, bindings: _Bindings, /) -> str:
    match expression:
        case ast.Name(id=local_name):
            return bindings.get(local_name, "")
        case ast.Attribute(value=owner, attr=attribute):
            return f"{_read_qualified_name(owner, bindings)}.{attribute}"
        case ast.Call(func=factory):
            return f"{_read_qualified_name(factory, bindings)}()"
        case ast.Subscript(value=generic):
            return _read_qualified_name(generic, bindings)
        case _:
            return ""


def _read_module_binding(one_alias: ast.alias, /) -> tuple[str, str]:
    if one_alias.asname:
        return one_alias.asname, one_alias.name
    root_name: typing.Final = one_alias.name.partition(".")[0]
    return root_name, root_name


def _read_imports(one_node: ast.AST, bindings: _Bindings, /) -> None:
    match one_node:
        case ast.Import(names=imports):
            bindings.update(map(_read_module_binding, imports))
        case ast.ImportFrom(module=str() as module, names=imports, level=0):
            for one_alias in imports:
                bindings[one_alias.asname or one_alias.name] = f"{module}.{one_alias.name}"


def _iter_scoped_nodes(
    parent_node: ast.AST,
    bindings: _Bindings,
    /,
) -> Iterator[tuple[ast.AST, _Bindings]]:
    for one_node in ast.iter_child_nodes(parent_node):
        if isinstance(one_node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            yield from _iter_scoped_nodes(one_node, bindings.copy())
            continue
        yield from _iter_scoped_nodes(one_node, bindings)
        yield one_node, bindings


def iter_client_calls(raw_source: str, /) -> Iterator[tuple[str, ast.Call]]:
    parsed_tree: typing.Final = syntax_tree.parse_syntax_tree(raw_source)
    if parsed_tree is None:
        return
    for one_node, one_scope in _iter_scoped_nodes(parsed_tree, {}):
        match one_node:
            case ast.Import() | ast.ImportFrom():
                _read_imports(one_node, one_scope)
            case ast.arg():
                one_scope.pop(one_node.arg, None)
            # Session factories are commonly separate from the calls that select a service.
            case (
                ast.Assign(targets=[ast.Name(id=name)], value=ast.Call() as factory)
                | ast.AnnAssign(target=ast.Name(id=name), value=ast.Call() as factory)
            ):
                one_scope[name] = _read_qualified_name(factory, one_scope)
            case ast.Call():
                yield _read_qualified_name(one_node.func, one_scope), one_node
