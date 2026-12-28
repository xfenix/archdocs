archdocs
===
[![PyPI](https://img.shields.io/pypi/v/archdocs.svg?label=pypi)](https://pypi.org/project/archdocs/)
[![Python versions](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue.svg)](https://pypi.org/project/archdocs/)
[![CI Pipeline](https://github.com/xfenix/archdocs/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/xfenix/archdocs/actions/workflows/ci.yaml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/xfenix/archdocs/main/.github/badges/coverage.json)](https://xfenix.github.io/archdocs/)
[![Lines of code](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/xfenix/archdocs/main/.github/badges/lines.json)](https://github.com/xfenix/archdocs/tree/main/archdocs)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![wemake-python-styleguide](https://img.shields.io/badge/style-wemake-000000.svg)](https://github.com/wemake-services/wemake-python-styleguide)

<p><img src="https://raw.githubusercontent.com/xfenix/archdocs/main/logo.svg" alt="archdocs logo" width="300"/></p>

archdocs is OpenAPI and SwaggerUI, but for architecture. It reads the source code of your
fastapi or litestar service and serves a diagram of it: who calls the service, what the
service calls itself, where it keeps data and how it is deployed.

* the code is the schema, so there is no second copy to keep in sync
* nothing to annotate: no decorators, no magic comments, no meta files. You bind the library
  to your app once and archdocs finds the rest on its own

Quickstart
===
Install the package:

```shell
uv add archdocs
```

Bind it to your app.

FastAPI:

```python
import typing

import fastapi

from archdocs.integrations.fastapi import add_architecture_doc_routes
from archdocs.main import SettingsForArchdocs


example_app: typing.Final = fastapi.FastAPI()

add_architecture_doc_routes(
    example_app,
    arch_settings=SettingsForArchdocs(root_dir="src/", service_name="my-service"),
)
```

Litestar:

```python
import typing

import litestar

from archdocs.integrations.litestar import add_architecture_doc_routes
from archdocs.main import SettingsForArchdocs


example_app: typing.Final = litestar.Litestar()

add_architecture_doc_routes(
    example_app,
    arch_settings=SettingsForArchdocs(root_dir="src/", service_name="my-service"),
)
```

`root_dir` is where your sources live, `service_name` is the label of your service on the
diagram. Both integrations take the same arguments and serve the page at `route_path`, which
is `/docs/architecture/` until you set another one.

Start the app, open <a href="http://127.0.0.1:8000/docs/architecture/">/docs/architecture/</a>
and the schema is already there.

The page carries no authentication of its own and it names what it found: database hosts and
drivers, ingress hosts, ports, queue names, ConfigMaps and Secrets. Credentials are stripped
out of a DSN before it is drawn, but the rest is your internal topology, so put the route
behind the same thing you put `/docs` behind, or keep it off your public deployment.

If your app already needs one of the two frameworks, that is all archdocs needs too — it
declares neither as a dependency. `archdocs[fastapi]` and `archdocs[litestar]` are there when
you would rather say it out loud.

What archdocs finds
===
* HTTP endpoints: one REST arrow for the service and a table of methods grouped by path on
  the HTML page. The scanner reads FastAPI router prefixes and Litestar controller paths
  and router mounts from source. Dynamic registrations may only show a relative path.
* Application servers: granian, uvicorn, gunicorn with its worker class, hypercorn, daphne,
  waitress and the rest of the ASGI/WSGI family, with worker count, port, TLS and HTTP/2
* HTTP clients: httpx, aiohttp, requests, niquests. Identifiable targets get separate nodes;
  unresolved calls still appear as External API.
* Databases: SQLAlchemy engines, sync and async, with pool settings and the driver behind the DSN
* Data stores: Redis (plain, Sentinel and Cluster), including Taskiq Redis brokers, Milvus and S3
* Message brokers: FastStream over RabbitMQ, Kafka, NATS and Redis
* Task queues: Celery, Taskiq, Arq, RQ, Dramatiq, Huey
* Kubernetes: ingress hosts and TLS, service type and port, workload kind, replicas, the HPA
  range and its CPU target, cpu, RAM and GPU requests and limits, ConfigMaps and Secrets as
  environment or as volumes, volume claims and their size. CronJobs appear separately so their
  resource limits are not attributed to the web service.

The HTML page opens in **Fit** mode and adjusts to the window until you zoom manually.
Choose **100%** for the original size or **Fit** to see the whole graph again.
Use **+** and **−** to adjust the zoom and scroll inside the graph to view a larger diagram.

Kubernetes
===
Manifests are read straight from your repository. A Helm chart and a plain directory of
manifests both work, no `helm template` run and no extra dependency: templated `{{ ... }}`
values are skipped in favour of what `values.yaml` says. archdocs looks under `root_dir` and,
if nothing is there, a couple of directories above it, never outside the repository your
sources live in. If your layout differs, point it at the right place with `kubernetes_dir`. A
relative path is taken from `root_dir`, not from the working directory of the process:

```python
add_architecture_doc_routes(
    example_app,
    arch_settings=SettingsForArchdocs(
        root_dir="src/",
        service_name="my-service",
        kubernetes_dir="deploy/my-chart/",
    ),
)
```

Without internet access
===
The page loads mermaid from cdn.jsdelivr.net and the Inter font from fonts.googleapis.com. If
your browsers cannot reach them, serve mermaid from your own static files and drop the font,
the page falls back to the system sans-serif:

```python
SettingsForArchdocs(
    root_dir="src/",
    service_name="my-service",
    mermaid_script_url="/static/mermaid.min.js",
    font_stylesheet_url=None,
)
```

`font_stylesheet_url` also takes a URL of your own stylesheet.

Command line
===
The same diagram without starting the app, for CI, a wiki or the README of your service:

```shell
archdocs render --root-dir src/ --service-name my-service --format markdown --output ARCHITECTURE.md
```

`--format` is `mermaid` (the default), `markdown` (a ```` ```mermaid ```` block GitHub and GitLab
render) or `html` (the same page the app serves). Without `--output` it prints to stdout.
`--kubernetes-dir` and `--mermaid-script-url` mean the same as in the settings above.

How it looks
===
Your service sits in the middle of the page, every dependency around it, boxed by the role it
plays: inbound API, outbound calls, messaging and tasks, data stores, configuration. The
diagram is Mermaid and your own application serves it.

<p><img src="https://raw.githubusercontent.com/xfenix/archdocs/main/screenshot.png" alt="architecture page served by archdocs" width="900"/></p>

That page is `tests/showcase`, an example service that uses everything from the list above at
once. The playground serves it next to the fastapi and litestar examples, so you can click
through the same pages yourself:

```shell
just playground
```

It starts on <a href="http://127.0.0.1:8000/">127.0.0.1:8000</a> and lists every example it
serves.
