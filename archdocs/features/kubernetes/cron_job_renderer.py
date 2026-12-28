from archdocs import diagram_model
from archdocs.features.kubernetes import const


def _build_cron_job_id(cron_job_name: str, /) -> str:
    if not cron_job_name:
        return const.CRON_JOB_KIND
    if cron_job_name.isascii() and cron_job_name.isalnum():
        return f"{const.CRON_JOB_KIND}_{cron_job_name}"
    # The diagram sanitizer otherwise collapses dots and hyphens into identical IDs.
    return "__".join((const.CRON_JOB_KIND, cron_job_name.encode().hex()))


def render_cron_job_edges(
    service_node: diagram_model.DiagramNode,
    cron_job_names: tuple[str, ...],
    /,
) -> tuple[diagram_model.DiagramEdge, ...]:
    return tuple(
        diagram_model.DiagramEdge(
            source_node=diagram_model.build_diagram_node(
                _build_cron_job_id(one_name),
                f"{one_name} ({const.CRON_JOB_KIND})" if one_name else const.CRON_JOB_KIND,
                diagram_model.NodeGroup.messaging_and_tasks,
            ),
            target_node=service_node,
            edge_label="scheduled workload",
        )
        for one_name in cron_job_names
    )
