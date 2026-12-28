import ast
import pathlib
import typing


type ImportBinding = tuple[str, str]


def _read_package(source_file: pathlib.Path, module_name: str, import_level: int, /) -> str:
    if import_level:
        path_parts: typing.Final = source_file.parent.parts
        return ".".join(path_parts[: len(path_parts) - import_level + 1])
    first_name: typing.Final = module_name.partition(".")[0]
    for one_parent in source_file.parents:
        if one_parent.name == first_name:
            return ".".join(one_parent.parent.parts)
    return ".".join(source_file.parent.parts)


def _build_import(source_file: pathlib.Path, module_name: str, import_level: int, /) -> str:
    return ".".join((_read_package(source_file, module_name, import_level), module_name)).rstrip(".")


def _read_aliases(source_file: pathlib.Path, statement: ast.Import) -> typing.Iterator[ImportBinding]:
    for one_alias in statement.names:
        imported_name = one_alias.name if one_alias.asname else one_alias.name.partition(".")[0]
        yield one_alias.asname or imported_name, _build_import(source_file, imported_name, 0)


def _read_members(source_file: pathlib.Path, statement: ast.ImportFrom) -> typing.Iterator[ImportBinding]:
    module_name: typing.Final = _build_import(source_file, statement.module or "", statement.level)
    for one_alias in statement.names:
        yield one_alias.asname or one_alias.name, f"{module_name}.{one_alias.name}"


def _read_imports(source_file: pathlib.Path, statements: list[ast.stmt]) -> typing.Iterator[ImportBinding]:
    for one_node in statements:
        if isinstance(one_node, ast.ImportFrom):
            yield from _read_members(source_file, one_node)
        elif isinstance(one_node, ast.Import):
            yield from _read_aliases(source_file, one_node)


@typing.final
class ModuleNames:
    def __init__(self, source_file: pathlib.Path, module_tree: ast.Module) -> None:
        self.module_name: typing.Final = ".".join(source_file.with_suffix("").parts).removesuffix(".__init__")
        self.import_names: typing.Final = dict(_read_imports(source_file, module_tree.body))

    def build_name(self, local_name: str) -> str:
        return self.import_names.get(local_name, f"{self.module_name}.{local_name}")

    def read_reference(self, expression: ast.expr) -> str:
        match expression:
            case ast.Name():
                return self.build_name(expression.id)
            case ast.Attribute(value=ast.Name(id=receiver)):
                return f"{self.build_name(receiver)}.{expression.attr}"
            case _:
                return ""
