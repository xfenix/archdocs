import pathlib
import typing

import pytest

from tests import diagram_parts, diagram_rendering


_S3_NODE_ID: typing.Final = "storage_S3"
_REDIS_NODE_ID: typing.Final = "redisdb"
_STORAGE_SOURCE: typing.Final = """import aiobotocore
from pymilvus import AsyncMilvusClient
from taskiq_redis import RedisStreamSentinelBroker

session = aiobotocore.session.get_session()
objects = session.create_client('s3', endpoint_url=settings.endpoint, aws_secret_access_key='private-marker')
vectors = AsyncMilvusClient(uri=settings.uri, token='private-marker')
broker = RedisStreamSentinelBroker(sentinels=settings.hosts, master_name=settings.master)
"""


def test_dynamic_storage_clients_are_distinct(tmp_path: pathlib.Path) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, _STORAGE_SOURCE)
    node_groups: typing.Final = diagram_parts.collect_group_of_every_node(rendered_diagram)
    target_ids: typing.Final = {one_edge.target_id for one_edge in diagram_parts.collect_edge_ends(rendered_diagram)}

    for one_node_id in ("storage_Milvus", _S3_NODE_ID, "redisdb_sentinel0"):
        assert node_groups[one_node_id] == "Data stores"
        assert one_node_id in target_ids
    assert "private-marker" not in rendered_diagram


@pytest.mark.parametrize(
    ("source_code", "target_id"),
    [
        ("import pymilvus as db\ndb.MilvusClient(config.uri)", "storage_Milvus"),
        ("from pymilvus import connections\nconnections.connect(uri=config.uri)", "storage_Milvus"),
        ("import boto3\nboto3.client('s3')", _S3_NODE_ID),
        ("from boto3 import resource as open_store\nopen_store(service_name='s3')", _S3_NODE_ID),
        ("import aioboto3\naioboto3.Session().client('s3')", _S3_NODE_ID),
        ("from boto3.session import Session\ns: Session = Session()\ns.resource('s3')", _S3_NODE_ID),
        ("import taskiq_redis\ntaskiq_redis.ListQueueBroker[Job](url)", _REDIS_NODE_ID),
        ("from taskiq_redis import ListQueueBroker as Queue\nQueue(settings.url)", _REDIS_NODE_ID),
        ("import taskiq_redis as tq\ntq.RedisStreamBroker(url=settings.url)", _REDIS_NODE_ID),
        ("from taskiq_redis import RedisStreamClusterBroker\nRedisStreamClusterBroker()", "redisdb_cluster0"),
    ],
)
def test_storage_client_calls(tmp_path: pathlib.Path, source_code: str, target_id: str) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert target_id in diagram_parts.collect_defined_node_ids(rendered_diagram)


@pytest.mark.parametrize(
    "source_code",
    [
        "from taskiq_redis import RedisStreamBroker\nfrom pymilvus import MilvusClient\nimport boto3",
        "import boto3\nboto3.client('sqs')\nboto3.resource(service_name='dynamodb')\ncustom.client('s3')",
        "import boto3\nboto3.client(settings.service)\nboto3.client(region_name='s3')",
        "import boto3\nsession = other.Session()\nsession.client('s3')\n(lambda: None)()",
        "import taskiq_redis\ntaskiq_redis.RedisScheduleSource()\nother.ListQueueBroker()",
        "from .pymilvus import MilvusClient\nMilvusClient()\nfrom local import RedisStreamBroker\nRedisStreamBroker()",
        "# from taskiq_redis import ListQueueBroker\ntext = 'ListQueueBroker()'\nS3_BUCKET = 's3'",
        "import pymilvus\nimport taskiq_redis\ninvalid = (",
    ],
)
def test_storage_requires_sdk_usage(tmp_path: pathlib.Path, source_code: str) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert "Data stores" not in rendered_diagram


@pytest.mark.parametrize(
    "source_code",
    [
        "import boto3\ndef first():\n    session = boto3.Session()\ndef second(session):\n    session.client('s3')",
        "import boto3\nsession = boto3.Session()\nasync def second(session):\n    session.client('s3')",
        "def first():\n    import boto3 as sdk\ndef second():\n    sdk.client('s3')",
        "import boto3\nfactory = lambda boto3: boto3.client('s3')",
    ],
)
def test_storage_bindings_respect_function_scope(tmp_path: pathlib.Path, source_code: str) -> None:
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)

    assert _S3_NODE_ID not in diagram_parts.collect_defined_node_ids(rendered_diagram)


def test_redis_topologies_coexist(tmp_path: pathlib.Path) -> None:
    source_code: typing.Final = """from redis import Redis
from taskiq_redis import RedisStreamClusterBroker, RedisStreamSentinelBroker

cache = Redis(host=settings.host)
queue = RedisStreamClusterBroker(settings.cluster)
events = RedisStreamSentinelBroker(settings.sentinels)
"""
    rendered_diagram: typing.Final = diagram_rendering.render_source_diagram(tmp_path, source_code)
    target_ids: typing.Final = {one_edge.target_id for one_edge in diagram_parts.collect_edge_ends(rendered_diagram)}

    assert {_REDIS_NODE_ID, "redisdb_cluster0", "redisdb_sentinel0"} <= target_ids
    assert "app_svc --> redisdb" in diagram_parts.extract_edge_lines(rendered_diagram)
