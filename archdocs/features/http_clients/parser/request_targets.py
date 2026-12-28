import ast
import re as py_re
import typing
from urllib import parse as url_parser


_HOST_PATTERN: typing.Final = py_re.compile(r"[a-z0-9._:-]+")
_SETTING_PATTERN: typing.Final = py_re.compile(r"(?:^|_)(?:url|uri|endpoint)$", flags=py_re.IGNORECASE)
_AUTHORITY_END: typing.Final = py_re.compile(r"[/#?]")


def _read_http_host(literal_url: str, *, interpolated: bool = False) -> str:
    if not literal_url.lower().startswith(("http://", "https://")):
        return ""
    # A partial authority in f"https://prefix-{tenant}/..." is not a host.
    if interpolated and not _AUTHORITY_END.search(literal_url.partition("://")[2]):
        return ""
    try:
        hostname: typing.Final = url_parser.urlsplit(literal_url).hostname
    except ValueError:
        return ""
    return hostname if hostname and _HOST_PATTERN.fullmatch(hostname) else ""


def _read_setting_path(expression: ast.expr) -> tuple[str, ...] | None:
    if isinstance(expression, ast.Name):
        return () if expression.id.lower().endswith(("settings", "config")) else None
    if isinstance(expression, ast.Attribute):
        parent_path: typing.Final = _read_setting_path(expression.value)
        if parent_path is not None:
            return (*parent_path, expression.attr)
    return None


def _is_safe_suffix(url_base: ast.expr, suffixes: list[ast.expr]) -> bool:
    # A setting is drawn by name only. A resolved literal could still be userinfo
    # until a fixed path, query or fragment delimiter ends its authority.
    if isinstance(url_base, ast.Attribute) or not suffixes:
        return True
    match suffixes:
        case [ast.Constant(value=str() as suffix_text), *_]:
            return suffix_text.startswith(("/", "?", "#"))
        case _:
            return False


def read_request_target(
    expression: ast.expr | None,
    assigned_targets: typing.Mapping[str, str],
    /,
) -> str | None:
    first_part: typing.Final = (
        expression.values[0] if isinstance(expression, ast.JoinedStr) and expression.values else expression
    )
    if (
        isinstance(first_part, ast.Constant)
        and isinstance(first_part.value, str)
        and first_part.value.startswith(("/", "?", "#"))
        and not first_part.value.startswith("//")
    ):
        return None
    return read_http_target(expression, assigned_targets)


def read_http_target(expression: ast.expr | None, assigned_targets: typing.Mapping[str, str], /) -> str:
    match expression:
        case (
            ast.Constant(value=str() as literal_url)
            | ast.JoinedStr(values=[ast.Constant(value=str() as literal_url), *_])
        ):
            return _read_http_host(literal_url, interpolated=isinstance(expression, ast.JoinedStr))
        case ast.JoinedStr(values=[ast.FormattedValue(value=url_base, format_spec=None, conversion=-1), *suffixes]) if (
            _is_safe_suffix(url_base, suffixes)
        ):
            return read_http_target(url_base, assigned_targets)
        case (
            ast.Call(func=ast.Attribute(value=url_base, attr="rstrip"))
            | ast.Call(func=ast.Name(id="str"), args=[url_base])
        ):
            return read_http_target(url_base, assigned_targets)
    return _read_symbolic_target(expression, assigned_targets)


def _read_symbolic_target(expression: ast.expr | None, assigned_targets: typing.Mapping[str, str], /) -> str:
    match expression:
        case ast.Name(id=variable_name):
            return assigned_targets.get(variable_name, "")
        case ast.Attribute() if _SETTING_PATTERN.search(expression.attr):
            return ".".join(_read_setting_path(expression) or ())
    return ""
