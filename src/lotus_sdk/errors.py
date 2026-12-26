"""Exceptions raised by the Lotus SDK."""


class LotusError(Exception):
    """Base exception for SDK failures."""


class LotusInputError(LotusError, ValueError):
    """The caller supplied an invalid administrative code or setting."""


class LotusTransportError(LotusError):
    """The server could not be reached or a connection timed out."""


class LotusHTTPError(LotusError):
    """The API returned a non-successful HTTP status."""

    def __init__(self, status: int, url: str) -> None:
        self.status = status
        self.url = url
        super().__init__(f"Lotus API returned HTTP {status} for {url}")


class LotusNotFound(LotusHTTPError):
    """No resource exists at the requested API path (HTTP 404)."""


class LotusProtocolError(LotusError):
    """A response was not valid JSON or did not match the API v1 contract."""
