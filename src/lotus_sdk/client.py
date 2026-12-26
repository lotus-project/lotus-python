"""Synchronous HTTPS client using only Python's standard library."""

from __future__ import annotations

import json
import math
from http.client import HTTPException
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .errors import (
    LotusHTTPError,
    LotusInputError,
    LotusNotFound,
    LotusProtocolError,
    LotusTransportError,
)
from .models import (
    Commune,
    Directory,
    Indicator,
    Province,
    Snapshot,
    parse_commune,
    parse_directory,
    parse_indicators,
    parse_province,
    parse_snapshot,
    validate_code,
)

BASE_URL = "https://analytics.lotus-project.org/api/v1"
OPENAPI_URL = f"{BASE_URL}/openapi.json"
MCP_URL = "https://analytics.lotus-project.org/mcp"


class Transport(Protocol):
    """Inject a deterministic transport for offline tests or custom integrations."""

    def get(self, url: str, *, timeout: float, max_bytes: int) -> bytes: ...


class _NoRedirect(HTTPRedirectHandler):
    # The SDK addresses only fixed HTTPS v1 paths. Do not follow redirects to
    # other destinations or non-HTTPS URLs, even though the API has no credentials.
    def redirect_request(
        self,
        req: Request,
        fp: object,
        code: int,
        msg: str,
        headers: object,
        newurl: str,
    ) -> Request | None:
        return None


class UrllibTransport:
    """Default HTTPS GET transport, with normal certificate verification."""

    def get(self, url: str, *, timeout: float, max_bytes: int) -> bytes:
        request = Request(
            url,
            method="GET",
            headers={
                "Accept": "application/json",
                "User-Agent": "lotus-project-sdk/0.1.1",
            },
        )
        try:
            with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
                if response.headers.get_content_type() != "application/json":
                    raise LotusProtocolError(
                        "Lotus API response was not application/json"
                    )
                data = response.read(max_bytes + 1)
        except HTTPError as exc:
            exc.close()
            error = LotusNotFound if exc.code == 404 else LotusHTTPError
            raise error(exc.code, url) from exc
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise LotusTransportError(
                f"Unable to read {url}: {type(exc).__name__}"
            ) from exc
        if not isinstance(data, bytes):
            raise LotusProtocolError("HTTP response must contain bytes")
        if len(data) > max_bytes:
            raise LotusProtocolError(
                f"Response exceeded the configured {max_bytes}-byte limit"
            )
        return data


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise LotusProtocolError("JSON response contains a duplicate field")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise LotusProtocolError(f"JSON response contains invalid numeric constant {value}")


class LotusClient:
    """Read the public Lotus v1 data edition, without a key or external dependencies.

    ``timeout`` is a positive finite per-socket-operation timeout in seconds.
    ``max_response_bytes`` caps an individual response before parsing.
    """

    def __init__(
        self,
        *,
        timeout: float = 10.0,
        max_response_bytes: int = 8 * 1024 * 1024,
        transport: Transport | None = None,
    ) -> None:
        if isinstance(timeout, bool) or not isinstance(timeout, (float, int)):
            raise LotusInputError("timeout must be positive and finite")
        try:
            seconds = float(timeout)
        except (ValueError, OverflowError) as exc:
            raise LotusInputError("timeout must be positive and finite") from exc
        if not math.isfinite(seconds) or seconds <= 0:
            raise LotusInputError("timeout must be positive and finite")
        if (
            isinstance(max_response_bytes, bool)
            or not isinstance(max_response_bytes, int)
            or max_response_bytes < 1
        ):
            raise LotusInputError("max_response_bytes must be a positive integer")
        self._timeout = seconds
        self._max_response_bytes = max_response_bytes
        self._transport = transport if transport is not None else UrllibTransport()

    def _read(self, path: str) -> object:
        data = self._transport.get(
            f"{BASE_URL}/{path}",
            timeout=self._timeout,
            max_bytes=self._max_response_bytes,
        )
        if not isinstance(data, bytes):
            raise LotusProtocolError("Transport must return bytes")
        if len(data) > self._max_response_bytes:
            raise LotusProtocolError(
                f"Response exceeded the configured {self._max_response_bytes}-byte limit"
            )
        try:
            return json.loads(
                data.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
        except (UnicodeError, ValueError, RecursionError) as exc:
            raise LotusProtocolError("Invalid UTF-8 JSON response from Lotus") from exc

    def directory(self) -> Directory:
        """Public edition metadata and the province/city directory."""
        return parse_directory(self._read("index.json"))

    def indicators(self) -> tuple[Indicator, ...]:
        """All published indicator definitions, units, periods and sources."""
        return parse_indicators(self._read("indicators.json"))

    def province(self, code: str) -> Province:
        """Read a province or city and its commune directory (two-digit string)."""
        validate_code(code, 2)
        return parse_province(self._read(f"provinces/{code}.json"), code)

    def commune(self, code: str) -> Commune:
        """Read a commune or ward and its parent province (five-digit string)."""
        validate_code(code, 5)
        return parse_commune(self._read(f"communes/{code}.json"), code)

    def place(self, code: str) -> Province | Commune:
        """Dispatch by code length, preserving leading zeroes."""
        validate_code(code, 2, 5)
        return self.province(code) if len(code) == 2 else self.commune(code)

    def snapshot(self) -> Snapshot:
        """Download the complete public edition for offline analysis."""
        return parse_snapshot(self._read("snapshot.json"))
