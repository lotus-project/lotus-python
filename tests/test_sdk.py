"""Deterministic synthetic fixtures; no network requests or copied datasets."""

import io
import json
import unittest
from datetime import date
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from lotus_sdk import (
    BASE_URL,
    INDICATOR_KEYS,
    BilingualText,
    Commune,
    Directory,
    LotusClient,
    LotusHTTPError,
    LotusInputError,
    LotusNotFound,
    LotusProtocolError,
    LotusTransportError,
    Province,
    UrllibTransport,
)


def text(en="Synthetic label", vi="Nhãn giả lập"):
    return {"en": en, "vi": vi}


def reference(code):
    level = "provinces" if len(code) == 2 else "communes"
    return {"code": code, "name": text(), "url": f"{BASE_URL}/{level}/{code}.json"}


def source():
    return {
        "name": text("Synthetic source", "Nguồn giả lập"),
        "url": "https://example.org/source",
        "updated": "2025-07-01",
        "licence": text("CC BY 4.0", "CC BY 4.0"),
    }


def definition(key):
    return {
        "key": key,
        "label": text(),
        "description": text(),
        "unit": text("minutes", "phút"),
        "period": text("2025", "2025"),
        "source": source(),
    }


def definitions():
    return [definition(key) for key in INDICATOR_KEYS]


def readings():
    result = []
    for i, indicator in enumerate(definitions()):
        indicator.pop("description")
        result.append({**indicator, "value": None if i == 0 else 0 if i == 1 else i})
    return result


def links():
    return text("https://example.org/en", "https://example.org/vi")


def record(code):
    shared = {
        "place": reference(code),
        "map": links(),
        "opportunities": links(),
        "readings": readings(),
    }
    if len(code) == 2:
        return {**shared, "communes": [reference("06517"), reference("06518")]}
    return {**shared, "province": reference("20")}


def edition():
    return {
        "publisher": "Lotus Project",
        "version": "1",
        "licence": "https://creativecommons.org/licenses/by/4.0/",
        "citation": text(),
        "openapi": f"{BASE_URL}/openapi.json",
    }


def directory():
    return {
        **edition(),
        "indicators": f"{BASE_URL}/indicators.json",
        "snapshot": f"{BASE_URL}/snapshot.json",
        "provinces": [reference("20")],
    }


def snapshot():
    return {
        **edition(),
        "indicators": definitions(),
        "places": [
            {
                "place": reference(code),
                "province": None if len(code) == 2 else "20",
                "values": {reading["key"]: reading["value"] for reading in readings()},
            }
            for code in ("20", "06517", "06518")
        ],
    }


class MockTransport:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, *, timeout, max_bytes):
        self.calls.append((url, timeout, max_bytes))
        if url not in self.routes:
            raise LotusNotFound(404, url)
        response = self.routes[url]
        if isinstance(response, Exception):
            raise response
        return (
            response if isinstance(response, bytes) else json.dumps(response).encode()
        )


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.transport = MockTransport(
            {
                f"{BASE_URL}/index.json": directory(),
                f"{BASE_URL}/indicators.json": definitions(),
                f"{BASE_URL}/provinces/20.json": record("20"),
                f"{BASE_URL}/communes/06517.json": record("06517"),
                f"{BASE_URL}/snapshot.json": snapshot(),
            }
        )
        self.client = LotusClient(transport=self.transport, timeout=3.5)

    def test_directory_and_indicator_metadata(self):
        result = self.client.directory()
        self.assertIsInstance(result, Directory)
        self.assertEqual(result.publisher, "Lotus Project")
        self.assertEqual(result.provinces[0].code, "20")
        metrics = self.client.indicators()
        self.assertEqual(tuple(metric.key for metric in metrics), INDICATOR_KEYS)
        self.assertEqual(metrics[0].description.en, "Synthetic label")
        self.assertEqual(metrics[0].source.updated, date(2025, 7, 1))
        self.assertEqual(
            metrics[0].source.licence, BilingualText("CC BY 4.0", "CC BY 4.0")
        )
        self.assertEqual(
            self.transport.calls[0], (f"{BASE_URL}/index.json", 3.5, 8 * 1024 * 1024)
        )

    def test_place_codes_and_provenance(self):
        province = self.client.place("20")
        commune = self.client.place("06517")
        self.assertIsInstance(province, Province)
        self.assertIsInstance(commune, Commune)
        self.assertEqual(province.communes[0], commune.place)
        self.assertEqual(commune.province, province.place)
        self.assertIsNone(commune.reading("rdm").value)
        self.assertEqual(commune.reading("csi").value, 0)
        self.assertEqual(
            commune.reading("travel_health").source.name.en, "Synthetic source"
        )
        self.assertEqual(commune.map.vi, "https://example.org/vi")
        self.assertEqual(self.transport.calls[-1][0], f"{BASE_URL}/communes/06517.json")
        with self.assertRaises(KeyError):
            commune.reading("unknown")

    def test_snapshot_lookups_are_offline_and_immutable(self):
        saved = self.client.snapshot()
        self.assertEqual(len(self.transport.calls), 1)
        place = saved.lookup("06517")
        self.assertEqual(place.province, "20")
        self.assertIsNone(place.values["rdm"])
        self.assertEqual(place.values["csi"], 0)
        self.assertEqual(
            saved.indicator("travel_health").source.licence.en, "CC BY 4.0"
        )
        self.assertEqual(len(self.transport.calls), 1)
        with self.assertRaises(TypeError):
            place.values["csi"] = 9
        with self.assertRaises(KeyError):
            saved.lookup("99999")

    def test_bad_codes_rejected_without_http(self):
        for code in (6517, "6517", "../20", "５２", "06517\n", " 20", "20/", ""):
            with self.subTest(code=code), self.assertRaises(LotusInputError):
                self.client.place(code)
        with self.assertRaises(LotusInputError):
            self.client.province("06517")
        with self.assertRaises(LotusInputError):
            self.client.commune("20")
        self.assertEqual(self.transport.calls, [])

    def test_settings_rejected(self):
        for timeout in (0, -1, float("inf"), float("nan"), True, "10", 10**1000):
            with (
                self.subTest(timeout=type(timeout)),
                self.assertRaises(LotusInputError),
            ):
                LotusClient(timeout=timeout)
        for limit in (0, -1, 1.5, True):
            with self.subTest(limit=limit), self.assertRaises(LotusInputError):
                LotusClient(max_response_bytes=limit)

    def test_missing_http_and_network_errors(self):
        with self.assertRaises(LotusNotFound) as missing:
            self.client.commune("99999")
        self.assertEqual(missing.exception.status, 404)
        self.assertTrue(missing.exception.url.endswith("99999.json"))
        for error in (
            LotusTransportError("timeout"),
            LotusHTTPError(503, f"{BASE_URL}/index.json"),
        ):
            client = LotusClient(
                transport=MockTransport({f"{BASE_URL}/index.json": error})
            )
            with self.assertRaises(type(error)):
                client.directory()

    def test_invalid_json_and_response_size(self):
        for data in (
            b"<html>oops</html>",
            b"\xff",
            b'{"x": 1, "x": 2}',
            b'{"value":NaN}',
            b'{"value":Infinity}',
            b"[]",
        ):
            with self.subTest(data=data), self.assertRaises(LotusProtocolError):
                LotusClient(
                    transport=MockTransport({f"{BASE_URL}/index.json": data})
                ).directory()
        with self.assertRaisesRegex(LotusProtocolError, "byte limit"):
            LotusClient(transport=self.transport, max_response_bytes=100).snapshot()
        self.assertEqual(self.transport.calls[-1][2], 100)

    def test_invalid_schema_and_licence(self):
        for field, invalid in (
            ("value", True),
            ("value", "3"),
            ("key", "private_data"),
            ("unit", {"en": "minutes"}),
        ):
            raw = record("06517")
            raw["readings"][0][field] = invalid
            with self.subTest(field=field), self.assertRaises(LotusProtocolError):
                LotusClient(
                    transport=MockTransport({f"{BASE_URL}/communes/06517.json": raw})
                ).commune("06517")
        raw = record("06517")
        raw["readings"][0]["source"]["licence"] = text("Private", "Private")
        with self.assertRaises(LotusProtocolError):
            LotusClient(
                transport=MockTransport({f"{BASE_URL}/communes/06517.json": raw})
            ).commune("06517")
        raw = record("06517")
        raw["readings"][0]["source"]["updated"] = "2025-02-30"
        with self.assertRaises(LotusProtocolError):
            LotusClient(
                transport=MockTransport({f"{BASE_URL}/communes/06517.json": raw})
            ).commune("06517")

    def test_duplicate_or_mismatched_records(self):
        raw = record("06517")
        raw["readings"][1] = raw["readings"][0]
        with self.assertRaises(LotusProtocolError):
            LotusClient(
                transport=MockTransport({f"{BASE_URL}/communes/06517.json": raw})
            ).commune("06517")
        with self.assertRaises(LotusProtocolError):
            LotusClient(
                transport=MockTransport(
                    {f"{BASE_URL}/communes/06517.json": record("06518")}
                )
            ).commune("06517")
        raw = snapshot()
        raw["places"][1]["province"] = "99"
        with self.assertRaises(LotusProtocolError):
            LotusClient(
                transport=MockTransport({f"{BASE_URL}/snapshot.json": raw})
            ).snapshot()


class TransportTests(unittest.TestCase):
    def test_get_timeout_headers_and_bounded_read(self):
        with patch("lotus_sdk.client.build_opener") as factory:
            opener = factory.return_value
            response = opener.open.return_value.__enter__.return_value
            response.headers.get_content_type.return_value = "application/json"
            response.read.return_value = b"{}"
            self.assertEqual(
                UrllibTransport().get(
                    f"{BASE_URL}/index.json", timeout=2, max_bytes=10
                ),
                b"{}",
            )
            args, kwargs = opener.open.call_args
            request = args[0]
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(request.get_header("Accept"), "application/json")
            self.assertEqual(kwargs["timeout"], 2)
            response.read.assert_called_once_with(11)
            response.read.return_value = b"x" * 11
            with self.assertRaises(LotusProtocolError):
                UrllibTransport().get(f"{BASE_URL}/index.json", timeout=2, max_bytes=10)
            response.headers.get_content_type.return_value = "text/html"
            with self.assertRaises(LotusProtocolError):
                UrllibTransport().get(f"{BASE_URL}/index.json", timeout=2, max_bytes=10)

    def test_http_and_network_errors_are_typed(self):
        url = f"{BASE_URL}/index.json"
        with patch("lotus_sdk.client.build_opener") as factory:
            for status, error in (
                (404, LotusNotFound),
                (429, LotusHTTPError),
                (503, LotusHTTPError),
                (302, LotusHTTPError),
            ):
                fp = io.BytesIO(b"error")
                factory.return_value.open.side_effect = HTTPError(
                    url, status, "fixture", None, fp
                )
                with self.assertRaises(error) as result:
                    UrllibTransport().get(url, timeout=2, max_bytes=10)
                self.assertEqual(result.exception.status, status)
                self.assertTrue(fp.closed)
            for failure in (URLError("offline"), TimeoutError()):
                factory.return_value.open.side_effect = failure
                with self.assertRaises(LotusTransportError):
                    UrllibTransport().get(url, timeout=2, max_bytes=10)


if __name__ == "__main__":
    unittest.main()
