import dataclasses
import typing


type Route = tuple[str, str]
type RouteTable = tuple[RouteEntry, ...]
type MountedRoute = tuple[str, Route]
type RouteEntry = tuple[str, tuple[str, ...]]


@typing.final
class RouterMount(typing.NamedTuple):
    handler_name: str
    parent_name: str
    mount_path: str


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class Controller:
    class_name: str
    base_names: tuple[str, ...]
    path_prefix: str
    declared_routes: tuple[Route, ...]


@typing.final
@dataclasses.dataclass(slots=True, kw_only=True, frozen=True)
class HTTPApiFeatures:
    declared_routes: tuple[MountedRoute, ...] = ()
    controllers: tuple[Controller, ...] = ()
    router_mounts: tuple[RouterMount, ...] = ()
