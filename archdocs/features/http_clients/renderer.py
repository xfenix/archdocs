import re as py_re
import typing

from archdocs import diagram_model
from archdocs.features.http_clients.const import HTTPClientFeatures


_DOTTED_NAME: typing.Final = py_re.compile(r"[a-zA-Z0-9]+(?:\.[a-zA-Z0-9]+)*")


def _build_target_id(target_name: str) -> str:
    # Keep dotted hostnames readable. Encode everything else outside that namespace so
    # the shared sanitizer cannot merge e.g. orders-api and orders.api across files.
    node_prefix: typing.Final = diagram_model.EXTERNAL_API_NODE.defined_node_id
    if _DOTTED_NAME.fullmatch(target_name):
        return f"{node_prefix}_{target_name}"
    return "__".join((node_prefix, target_name.encode().hex()))


def _render_target_edge(
    service_node: diagram_model.DiagramNode,
    features_to_draw: HTTPClientFeatures,
    /,
) -> diagram_model.DiagramEdge:
    target_name: typing.Final = features_to_draw.target_name
    target_node: typing.Final = (
        diagram_model.build_diagram_node(
            _build_target_id(target_name),
            target_name,
            diagram_model.NodeGroup.outbound_calls,
        )
        if target_name
        else diagram_model.EXTERNAL_API_NODE
    )
    properties_on_arrow: typing.Final = ", ".join(
        filter(
            None,
            [
                "async" if features_to_draw.async_used else "",
                ", ".join(sorted(features_to_draw.clients_used)),
            ],
        ),
    )

    return diagram_model.DiagramEdge(
        source_node=service_node,
        target_node=target_node,
        edge_label=f"HTTP ({properties_on_arrow})" if properties_on_arrow else "HTTP",
    )


def render_http_client_features(
    service_node: diagram_model.DiagramNode,
    features_to_draw: tuple[HTTPClientFeatures, ...],
    /,
) -> tuple[diagram_model.DiagramEdge, ...]:
    return tuple(_render_target_edge(service_node, one_target) for one_target in features_to_draw)
