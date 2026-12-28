import re as py_re
import types
import typing

from archdocs import prefilter, settings
from archdocs.features.redis.const import RedisConnectionKind, RedisFeatures
from archdocs.features.storage_clients.calls import iter_client_calls


_REDIS_IMPORT_PATTERN: typing.Final = py_re.compile(
    r"\b(?:from\s+redis\b|import\s+redis\b)",
    flags=settings.TYPICAL_RE_FLAGS,
)
_ASYNC_REDIS_PATTERN: typing.Final = py_re.compile(
    r"\b(?:from\s+redis\.asyncio\b|import\s+redis\.asyncio\b)",
    flags=settings.TYPICAL_RE_FLAGS,
)
type _ConnectionPatterns = types.MappingProxyType[RedisConnectionKind, py_re.Pattern[str]]

# Declaration order is probing order, so the specific kinds go before plain: a file importing
# both a Sentinel and a plain Redis client is drawn by the topology, not by the fallback.
_REDIS_CONNECTION_PATTERNS: typing.Final[_ConnectionPatterns] = types.MappingProxyType(
    {
        "sentinel": py_re.compile(
            r"\b(?:redis\.(?:asyncio\.)?sentinel\.|from\s+redis(?:\.asyncio)?(?:\.sentinel)?\s+import\s+)"
            r".*\bSentinel\b",
            flags=settings.TYPICAL_RE_FLAGS,
        ),
        "cluster": py_re.compile(
            r"\b(?:redis\.(?:asyncio\.)?cluster\.|from\s+redis(?:\.asyncio)?(?:\.cluster)?\s+import\s+)"
            r".*\bRedisCluster\b",
            flags=settings.TYPICAL_RE_FLAGS,
        ),
        "plain": py_re.compile(r"\b(?:redis\.|from\s+redis\s+import\s+).*\bRedis\b", flags=settings.TYPICAL_RE_FLAGS),
    },
)
_REDIS_RETRY_PATTERN: typing.Final = py_re.compile(
    r"\bredis\.Retry\s*\(",
    flags=settings.TYPICAL_RE_FLAGS,
)


def _read_broker_kind(one_callee: str, /) -> RedisConnectionKind:
    if "Sentinel" in one_callee:
        return "sentinel"
    if "Cluster" in one_callee:
        return "cluster"
    return "plain"


def _find_taskiq_brokers(raw_source: str, /) -> tuple[RedisFeatures, ...]:
    if "taskiq_redis" not in raw_source:
        return ()
    broker_kinds: typing.Final = {
        _read_broker_kind(one_callee)
        for one_callee, _ in iter_client_calls(raw_source)
        if one_callee.startswith("taskiq_redis.") and one_callee.endswith("Broker")
    }
    return tuple(
        RedisFeatures(connection_type=one_kind, async_used=True, retry_used=False) for one_kind in sorted(broker_kinds)
    )


def find_redis_features(raw_source: str) -> tuple[RedisFeatures, ...]:
    if not prefilter.contains_any_literal(raw_source.lower(), ("redis",)):
        return ()
    brokers_found: typing.Final = _find_taskiq_brokers(raw_source)
    if not _REDIS_IMPORT_PATTERN.search(raw_source):
        return brokers_found
    connection_type: typing.Final = next(
        (
            one_type_name
            for one_type_name, one_pattern in _REDIS_CONNECTION_PATTERNS.items()
            if one_pattern.search(raw_source)
        ),
        None,
    )
    direct_client: typing.Final = RedisFeatures(
        connection_type=connection_type,
        async_used=bool(_ASYNC_REDIS_PATTERN.search(raw_source)),
        retry_used=bool(_REDIS_RETRY_PATTERN.search(raw_source)),
    )
    return (direct_client, *brokers_found)
