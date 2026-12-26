<div align="center">

<img src="assets/lotus-logo.webp" alt="Lotus Project logo" width="170" />

# Lotus Project

**Python SDK**

**Explore rural Vietnam with trusted, openly attributed data.**

[![CI](https://github.com/lotus-project/lotus-python/actions/workflows/ci.yml/badge.svg)](https://github.com/lotus-project/lotus-python/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-223253?logo=python&logoColor=white)
![Read only](https://img.shields.io/badge/API-read--only-52c769)
![Licence MIT](https://img.shields.io/badge/SDK-MIT-223253)

[Explore the map](https://analytics.lotus-project.org/) · [Public API](https://analytics.lotus-project.org/data) · [OpenAPI schema](https://analytics.lotus-project.org/api/v1/openapi.json) · [Lotus Project](https://www.lotus-project.org/)

</div>

---

The official Lotus Project Python SDK for the **Lotus Rural Prosperity Map**
public data API. Access the published province, city, commune and ward indicators
for Vietnam with bilingual names, measurement units, periods and original sources.
Designed for researchers, NGOs, application developers and anyone working with
rural development data.

- **No API key or account required.** All requests are read-only HTTPS GETs.
- **Typed and dependency-free at runtime.** Immutable dataclasses, standard-library
  networking, explicit protocol errors and configurable timeouts.
- **Provenance first.** Every reading includes its original source, period and
  licence; every place includes a link back to the map.
- **Offline-friendly.** Download the entire published edition once and look up
  values locally, including genuine zeroes and missing values (`None`).

## Getting started

Requires **Python 3.11 or later**. Install from this GitHub repository:

```bash
python -m pip install 'git+https://github.com/lotus-project/lotus-python.git'
```

Or clone and install from source:

```bash
git clone https://github.com/lotus-project/lotus-python.git
cd lotus-python
python -m pip install .
```

The package distribution is named `lotus-project-sdk`; import it as `lotus_sdk`.
The GitHub instructions work before a PyPI release is available. Once the
approved release appears on [PyPI](https://pypi.org/pypi/lotus-project-sdk/json),
you can also install the published package with:

```bash
python -m pip install lotus-project-sdk
```

## A first reading

```python
from lotus_sdk import LotusClient

lotus = LotusClient(timeout=10)
commune = lotus.commune("06517")  # Quan Sơn, Lạng Sơn
reading = commune.reading("travel_health")

print(commune.place.name.vi)
print(reading.value, reading.unit.en)  # None means missing; 0 is a measured zero
print(reading.period.en)
print(reading.source.name.en, reading.source.url)
print(reading.source.licence.en)
print(commune.map.en)
```

Use strings for administrative codes, including leading zeroes. `"20"` identifies
Lạng Sơn Province; `"06517"` identifies Quan Sơn Commune. Do not convert codes to
integers.

### Browse a province

```python
province = lotus.province("20")
for place in province.communes:
    print(place.code, place.name.vi)
```

### Work with a saved edition

```python
snapshot = lotus.snapshot()  # one download, no subsequent requests for lookups
place = snapshot.lookup("06517")
metric = snapshot.indicator("travel_health")

print(place.values["travel_health"])
print(metric.label.en, metric.period.en, metric.source.name.en)
```

Each `SnapshotPlace.values` is an immutable mapping. Use the matching indicator
definition for the period, unit and source of each snapshot value. Do not compare
observations with incompatible periods or units; missing observations should not
be ranked as zero.

## API reference

Base URL: `https://analytics.lotus-project.org/api/v1`

| Method | HTTPS GET path | Returns |
| --- | --- | --- |
| `directory()` | `/index.json` | `Directory`: publisher, version, citation, licences and province references |
| `indicators()` | `/indicators.json` | `tuple[Indicator, ...]`: definitions, units, periods, source attribution |
| `province("20")` | `/provinces/20.json` | `Province`: readings and commune directory |
| `commune("06517")` | `/communes/06517.json` | `Commune`: readings and parent province |
| `snapshot()` | `/snapshot.json` | `Snapshot`: all places, definitions and observations |
| `place(code)` | Dispatches to province or commune path | `Province` or `Commune` |

Find the current machine-readable contract in the [OpenAPI 3.1 description](https://analytics.lotus-project.org/api/v1/openapi.json).
The SDK validates the v1 contract and does not silently accept an invalid or
incomplete response. It checks published indicator keys, numeric/null values,
source licences, dates, bilingual names and administrative codes.

### Published indicators

| Key | Measure |
| --- | --- |
| `rdm` | Rural Development Model suitability |
| `csi` | Climate stress |
| `travel_city` | Travel time to a city |
| `travel_metro` | Travel time to a metropolitan area |
| `population` | Population |
| `pop_density` | Population density |
| `cropland` | Cropland |
| `travel_health` | Travel time to health care |

The live [`indicators.json`](https://analytics.lotus-project.org/api/v1/indicators.json)
contains authoritative labels, precise definitions, units, dates and sources for
this edition. The published snapshot currently covers 34 provinces/cities and
3,321 commune-level areas; coverage can change. This SDK is limited to the
versioned public API, not every layer of the interactive map. It does not fetch
live weather, loans or grants, contact details, sign-ups or personal data, and
cannot create or change records.

## Error handling and limits

```python
from lotus_sdk import LotusClient, LotusNotFound, LotusTransportError, LotusProtocolError

lotus = LotusClient(timeout=15, max_response_bytes=8 * 1024 * 1024)
try:
    commune = lotus.commune("06517")
except LotusNotFound as exc:
    print("Unknown place:", exc.status)
except LotusTransportError as exc:
    print("Network or timeout:", exc)
except LotusProtocolError as exc:
    print("Invalid API response:", exc)
```

The SDK validates inputs locally (`LotusInputError`, a `ValueError`) before sending
requests. Other non-successful status codes are `LotusHTTPError` with `status` and
`url` attributes. All SDK errors inherit from `LotusError`. Default timeout is ten
seconds per socket operation; a response is limited to 8 MiB by default. Normal
TLS certificate validation is enabled, redirects are not followed, and requests
are never automatically retried. The SDK makes no guarantee about API quotas or
availability. For bulk analysis, download a snapshot rather than issuing thousands
of individual requests. Do not send personal information.

### For AI assistants

Lotus also has an independent **read-only remote MCP server**, using Streamable
HTTP at `https://analytics.lotus-project.org/mcp`. Add that URL to a compatible MCP
client. The four public tools are `list_indicators`, `search_places`, `get_place`
and `compare_places`. This Python SDK targets the JSON API, not the MCP protocol;
no LLM account, model or API key is required to use it.

## Attribution and responsible use

**SDK code and documentation:** MIT. See [LICENSE](LICENSE).

**Public data:** CC BY 4.0 ([licence](https://creativecommons.org/licenses/by/4.0/)).
Credit Lotus Project **and each named original source** in your work, with the
measurement period, licence, map link and a description of any changes. Consult
the source metadata in each response. The data describe geographic areas, not
individual households; they cannot establish personal eligibility or circumstances.

The Lotus name and logo remain Lotus Project branding. See [logo notice](assets/NOTICE.md).
Other map downloads have their own terms and are not part of this SDK.

## Development

```bash
python -m pip install .
python -m unittest discover -s tests -v      # deterministic offline tests
python examples/live_smoke.py               # optional public API smoke test
python examples/quan_son.py                 # example with real public readings
```

Tests use synthetic fixtures and an injectable transport; they do not rely on
network availability. CI tests Python 3.11–3.14 and builds the source and wheel
packages. No API credentials, private data or database are needed.

---

<div align="center">

**Lotus Project** · Rural development & renewable energy · Vietnam

[Visit Lotus Project](https://www.lotus-project.org/) · [Explore rural prosperity](https://analytics.lotus-project.org/)

</div>
