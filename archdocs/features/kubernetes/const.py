import dataclasses
import typing


# The narrow pair keeps the columns of the configuration table in `parser.py` from being
# swappable: both are strings, and only the types tell a kind from an attachment.
type ConfigurationKind = typing.Literal["ConfigMap", "Secret"]
type AttachmentKind = typing.Literal["env", "volume"]

CONFIG_MAP_KIND: typing.Final = "ConfigMap"
SECRET_KIND: typing.Final = "Secret"  # noqa: S105 — a manifest kind, not a credential
INGRESS_KIND: typing.Final = "Ingress"
AUTOSCALER_KIND: typing.Final = "HorizontalPodAutoscaler"
VOLUME_CLAIM_KIND: typing.Final = "PersistentVolumeClaim"
DEFAULT_WORKLOAD_KIND: typing.Final = "Deployment"
CRON_JOB_KIND: typing.Final = "CronJob"
WORKLOAD_KINDS: typing.Final = frozenset((DEFAULT_WORKLOAD_KIND, "StatefulSet", "DaemonSet", "Job"))
EXPOSED_SERVICE_TYPES: typing.Final = frozenset(("LoadBalancer", "NodePort"))
ENVIRONMENT_ATTACHMENT: typing.Final = "env"
VOLUME_ATTACHMENT: typing.Final = "volume"
GPU_RESOURCE_KEYS: typing.Final = ("nvidia.com/gpu", "amd.com/gpu", "gpu")
REPOSITORY_MARKER_NAME: typing.Final = ".git"
PARENT_SEARCH_DEPTH: typing.Final = 2
TEMPLATES_DIR_NAME: typing.Final = "templates"
VALUES_FILE_STEM: typing.Final = "values"
MANIFEST_FILE_SUFFIXES: typing.Final = (".yaml", ".yml")

type ValuePath = tuple[str, ...]


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class ManifestValue:
    value_path: ValuePath
    raw_value: str


type ManifestValues = tuple[ManifestValue, ...]


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class ResourceAmounts:
    requested_amount: str = ""
    limited_amount: str = ""


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class ConfigurationSource:
    source_kind: ConfigurationKind
    source_name: str
    attachment_kind: AttachmentKind


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class TrafficFeatures:
    ingress_enabled: bool = False
    ingress_hosts: tuple[str, ...] = ()
    ingress_tls_enabled: bool = False
    service_type: str = ""
    service_port: int = 0


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class ScalingFeatures:
    workload_kind: str = ""
    replica_count: int = 0
    min_replicas: int = 0
    max_replicas: int = 0
    target_cpu_utilization: int = 0


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class ResourceFeatures:
    cpu_amounts: ResourceAmounts = ResourceAmounts()
    memory_amounts: ResourceAmounts = ResourceAmounts()
    gpu_amounts: ResourceAmounts = ResourceAmounts()
    persistence_enabled: bool = False
    persistence_size: str = ""


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class KubernetesFeatures:
    traffic_features: TrafficFeatures = TrafficFeatures()
    scaling_features: ScalingFeatures = ScalingFeatures()
    resource_features: ResourceFeatures = ResourceFeatures()
    configuration_sources: tuple[ConfigurationSource, ...] = ()
    cron_job_names: tuple[str, ...] = ()
