import ast
import typing

from archdocs import prefilter
from archdocs.client_calls import iter_client_calls
from archdocs.features.storage_clients.const import StorageClientKind


_MILVUS_CLIENTS: typing.Final = frozenset(
    ("pymilvus.MilvusClient", "pymilvus.AsyncMilvusClient", "pymilvus.connections.connect"),
)
_BOTO_MODULES: typing.Final = ("boto3", "aioboto3", "botocore", "aiobotocore")
_BOTO_FACTORIES: typing.Final = frozenset(
    (
        "boto3.client",
        "boto3.resource",
        "botocore.session.get_session().create_client",
        "botocore.session.Session().create_client",
        "aiobotocore.session.get_session().create_client",
        "aiobotocore.session.AioSession().create_client",
    ),
) | frozenset(
    f"{one_session}().{one_method}"
    for one_session in ("boto3.Session", "boto3.session.Session", "aioboto3.Session", "aioboto3.session.Session")
    for one_method in ("client", "resource")
)


def _is_s3_call(one_call: ast.Call, /) -> bool:
    service_name: typing.Final = (
        one_call.args[0]
        if one_call.args
        else next(
            (one_keyword.value for one_keyword in one_call.keywords if one_keyword.arg == "service_name"),
            None,
        )
    )
    return isinstance(service_name, ast.Constant) and service_name.value == "s3"


def find_storage_clients(raw_source: str) -> frozenset[StorageClientKind]:
    if not prefilter.contains_any_literal(raw_source, ("pymilvus", *_BOTO_MODULES)):
        return frozenset()
    data_stores: typing.Final[set[StorageClientKind]] = set()
    for one_callee, one_call in iter_client_calls(raw_source):
        if one_callee in _MILVUS_CLIENTS:
            data_stores.add("Milvus")
        elif one_callee in _BOTO_FACTORIES and _is_s3_call(one_call):
            data_stores.add("S3")
    return frozenset(data_stores)
