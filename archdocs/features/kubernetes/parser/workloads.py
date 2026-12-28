import re as py_re
import typing

from archdocs.features.kubernetes import const
from archdocs.features.kubernetes.parser import manifest_values


_DOCUMENT_SEPARATOR: typing.Final = py_re.compile(r"^---[ \t]*(?:#.*)?\r?$", flags=py_re.MULTILINE)


def _read_exact_value(document_values: const.ManifestValues, value_path: const.ValuePath, /) -> str:
    return next((one_value.raw_value for one_value in document_values if one_value.value_path == value_path), "")


def read_workloads(raw_source: str, /) -> tuple[const.ManifestValues, tuple[str, ...]]:
    service_values: typing.Final[list[const.ManifestValue]] = []
    cron_job_names: typing.Final[list[str]] = []
    for one_document in _DOCUMENT_SEPARATOR.split(raw_source):
        document_values = manifest_values.read_manifest_values(one_document)
        if _read_exact_value(document_values, ("kind",)) != const.CRON_JOB_KIND:
            service_values.extend(document_values)
            continue
        # A template may hide metadata.name. Never substitute a nested job or container name.
        cron_job_names.append(_read_exact_value(document_values, ("metadata", "name")))
    return tuple(service_values), tuple(dict.fromkeys(cron_job_names))
