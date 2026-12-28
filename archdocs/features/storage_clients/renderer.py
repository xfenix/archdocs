from archdocs import diagram_model
from archdocs.features.storage_clients.const import StorageClientKind


def render_storage_clients(
    service_node: diagram_model.DiagramNode,
    data_stores: frozenset[StorageClientKind],
    /,
) -> tuple[diagram_model.DiagramEdge, ...]:
    return tuple(
        diagram_model.DiagramEdge(
            source_node=service_node,
            target_node=diagram_model.build_diagram_node(
                f"storage_{one_store}",
                one_store,
                diagram_model.NodeGroup.data_stores,
            ),
        )
        for one_store in sorted(data_stores)
    )
