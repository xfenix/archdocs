import typing

from archdocs import diagram_model


def render_http_api_features(
    service_node: diagram_model.DiagramNode,
    route_table: diagram_model.RouteTable,
    /,
) -> tuple[diagram_model.DiagramEdge, ...]:
    if not route_table:
        return ()
    served_methods: typing.Final = ", ".join(
        sorted({one_method for _, one_methods in route_table for one_method in one_methods}),
    )
    return (
        diagram_model.DiagramEdge(
            source_node=diagram_model.EXTERNAL_CLIENT_NODE,
            target_node=service_node,
            edge_label=f"REST ({served_methods})",
            route_table=route_table,
        ),
    )
