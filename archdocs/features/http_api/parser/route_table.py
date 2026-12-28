import typing

from archdocs import diagram_model
from archdocs.features.http_api import const
from archdocs.features.http_api.parser import router_prefixes


type _RouteIndex = dict[str, set[str]]
type _Features = tuple[const.HTTPApiFeatures, ...]


def _read_controller_routes(
    controller: const.Controller,
    controllers: dict[str, const.Controller],
    mount_paths: set[str],
    /,
) -> typing.Iterator[const.Route]:
    base_classes: typing.Final = tuple(
        controllers[one_name] for one_name in controller.base_names if one_name in controllers
    )
    path_prefix: typing.Final = controller.path_prefix or next(
        (one_base.path_prefix for one_base in base_classes if one_base.path_prefix),
        "",
    )
    for one_mount in mount_paths:
        for one_owner in (controller, *base_classes):
            for one_route in one_owner.declared_routes:
                yield one_route[0], router_prefixes.build_path(one_mount, path_prefix, one_route[1])


def _read_standalone_routes(features: _Features, mount_paths: _RouteIndex) -> typing.Iterator[const.Route]:
    for one_feature in features:
        for one_owner, one_route in one_feature.declared_routes:
            for one_mount in mount_paths.get(one_owner, {""}):
                yield one_route[0], router_prefixes.build_path(one_mount, "", one_route[1])


def _iter_routes(features: _Features) -> typing.Iterator[const.Route]:
    controllers: typing.Final = {
        one_class.class_name: one_class for one_feature in features for one_class in one_feature.controllers
    }
    mount_paths: typing.Final = router_prefixes.collect_mounts(features)
    base_names: typing.Final = {one_name for one_class in controllers.values() for one_name in one_class.base_names}
    yield from _read_standalone_routes(features, mount_paths)
    for one_controller in controllers.values():
        if one_controller.class_name in base_names and one_controller.class_name not in mount_paths:
            continue
        yield from _read_controller_routes(
            one_controller, controllers, mount_paths.get(one_controller.class_name, {""})
        )


def collect_routes(features: _Features) -> diagram_model.RouteTable:
    grouped_routes: typing.Final[_RouteIndex] = {}
    for one_method, one_path in _iter_routes(features):
        grouped_routes.setdefault(one_path or "/", set()).add(one_method)
    return tuple(_build_entry(one_pair) for one_pair in sorted(grouped_routes.items()))


def _build_entry(path_entry: tuple[str, set[str]]) -> diagram_model.RouteEntry:
    route_path, route_methods = path_entry
    return route_path, tuple(sorted(route_methods))
