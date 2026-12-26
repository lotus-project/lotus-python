"""Immutable typed records derived from the public Lotus API v1 OpenAPI contract."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from types import MappingProxyType
from typing import Literal, Mapping, TypeAlias, cast
from urllib.parse import urlsplit
import math
import re

from .errors import LotusInputError, LotusProtocolError

IndicatorKey: TypeAlias = Literal[
    "rdm",
    "csi",
    "travel_city",
    "travel_metro",
    "population",
    "pop_density",
    "cropland",
    "travel_health",
]
INDICATOR_KEYS: tuple[IndicatorKey, ...] = (
    "rdm",
    "csi",
    "travel_city",
    "travel_metro",
    "population",
    "pop_density",
    "cropland",
    "travel_health",
)
Number: TypeAlias = int | float


@dataclass(frozen=True, slots=True)
class BilingualText:
    en: str
    vi: str


@dataclass(frozen=True, slots=True)
class PlaceReference:
    code: str
    name: BilingualText
    url: str


@dataclass(frozen=True, slots=True)
class Source:
    name: BilingualText
    url: str
    updated: date
    licence: BilingualText


@dataclass(frozen=True, slots=True)
class Indicator:
    key: IndicatorKey
    label: BilingualText
    description: BilingualText
    unit: BilingualText
    period: BilingualText
    source: Source


@dataclass(frozen=True, slots=True)
class Reading:
    key: IndicatorKey
    value: Number | None
    label: BilingualText
    unit: BilingualText
    period: BilingualText
    source: Source


@dataclass(frozen=True, slots=True)
class PlaceRecord:
    place: PlaceReference
    map: BilingualText
    opportunities: BilingualText
    readings: tuple[Reading, ...]

    def reading(self, key: IndicatorKey) -> Reading:
        """Return a named reading, including its provenance; unknown keys raise KeyError."""
        for reading in self.readings:
            if reading.key == key:
                return reading
        raise KeyError(key)


@dataclass(frozen=True, slots=True)
class Province(PlaceRecord):
    communes: tuple[PlaceReference, ...]


@dataclass(frozen=True, slots=True)
class Commune(PlaceRecord):
    province: PlaceReference


@dataclass(frozen=True, slots=True)
class Edition:
    publisher: str
    version: str
    licence: str
    citation: BilingualText
    openapi: str


@dataclass(frozen=True, slots=True)
class Directory(Edition):
    indicators: str
    snapshot: str
    provinces: tuple[PlaceReference, ...]


@dataclass(frozen=True, slots=True)
class SnapshotPlace:
    place: PlaceReference
    province: str | None
    values: Mapping[IndicatorKey, Number | None]


@dataclass(frozen=True, slots=True)
class Snapshot(Edition):
    indicators: tuple[Indicator, ...]
    places: tuple[SnapshotPlace, ...]

    def lookup(self, code: str) -> SnapshotPlace:
        """Get a place in this saved edition without another HTTP request."""
        validate_code(code, 2, 5)
        for row in self.places:
            if row.place.code == code:
                return row
        raise KeyError(code)

    def indicator(self, key: IndicatorKey) -> Indicator:
        """Return the source, period and definition for a snapshot value."""
        for item in self.indicators:
            if item.key == key:
                return item
        raise KeyError(key)


def validate_code(code: str, *lengths: int) -> None:
    if (
        not isinstance(code, str)
        or len(code) not in lengths
        or not re.fullmatch(r"[0-9]+", code)
    ):
        raise LotusInputError(
            f"Expected a {' or '.join(map(str, lengths))}-digit code as a string"
        )


def _fail(path: str, expected: str) -> LotusProtocolError:
    return LotusProtocolError(f"Invalid {path}: expected {expected}")


def _obj(value: object, keys: set[str], path: str) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) != keys:
        raise _fail(path, "object with fields " + ", ".join(sorted(keys)))
    return cast(dict[str, object], value)


def _text(value: object, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _fail(path, "non-empty string")
    return value


def _url(value: object, path: str) -> str:
    text = _text(value, path)
    try:
        parsed = urlsplit(text)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError
    except ValueError as exc:
        raise _fail(path, "HTTPS URL without credentials") from exc
    return text


def _pair(value: object, path: str, *, urls: bool = False) -> BilingualText:
    item = _obj(value, {"en", "vi"}, path)
    parse = _url if urls else _text
    return BilingualText(
        parse(item["en"], f"{path}.en"), parse(item["vi"], f"{path}.vi")
    )


def _code(value: object, path: str, *lengths: int) -> str:
    if not isinstance(value, str):
        raise _fail(path, "digit string")
    try:
        validate_code(value, *lengths)
    except LotusInputError as exc:
        raise _fail(path, str(exc)) from exc
    return value


def _reference(value: object, path: str, *lengths: int) -> PlaceReference:
    item = _obj(value, {"code", "name", "url"}, path)
    return PlaceReference(
        _code(item["code"], f"{path}.code", *lengths),
        _pair(item["name"], f"{path}.name"),
        _url(item["url"], f"{path}.url"),
    )


def _source(value: object, path: str) -> Source:
    item = _obj(value, {"name", "url", "updated", "licence"}, path)
    updated = _text(item["updated"], f"{path}.updated")
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", updated):
            raise ValueError
        day = date.fromisoformat(updated)
    except ValueError as exc:
        raise _fail(f"{path}.updated", "ISO date YYYY-MM-DD") from exc
    licence = _pair(item["licence"], f"{path}.licence")
    if licence != BilingualText("CC BY 4.0", "CC BY 4.0"):
        raise _fail(f"{path}.licence", "CC BY 4.0")
    return Source(
        _pair(item["name"], f"{path}.name"),
        _url(item["url"], f"{path}.url"),
        day,
        licence,
    )


def _key(value: object, path: str) -> IndicatorKey:
    if not isinstance(value, str) or value not in INDICATOR_KEYS:
        raise _fail(path, "published indicator key")
    return value


def _number(value: object, path: str) -> Number | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or (isinstance(value, float) and not math.isfinite(value))
    ):
        raise _fail(path, "finite number or null")
    return value


def _items(value: object, path: str) -> list[object]:
    if not isinstance(value, list):
        raise _fail(path, "array")
    return value


def _indicators(value: object, path: str) -> tuple[Indicator, ...]:
    items = []
    for i, raw in enumerate(_items(value, path)):
        loc = f"{path}[{i}]"
        item = _obj(
            raw, {"key", "label", "description", "unit", "period", "source"}, loc
        )
        items.append(
            Indicator(
                _key(item["key"], f"{loc}.key"),
                _pair(item["label"], f"{loc}.label"),
                _pair(item["description"], f"{loc}.description"),
                _pair(item["unit"], f"{loc}.unit"),
                _pair(item["period"], f"{loc}.period"),
                _source(item["source"], f"{loc}.source"),
            )
        )
    if len(items) != len(INDICATOR_KEYS) or {item.key for item in items} != set(
        INDICATOR_KEYS
    ):
        raise _fail(path, "one definition for each published indicator")
    return tuple(items)


def _readings(value: object, path: str) -> tuple[Reading, ...]:
    items = []
    for i, raw in enumerate(_items(value, path)):
        loc = f"{path}[{i}]"
        item = _obj(raw, {"key", "label", "unit", "period", "source", "value"}, loc)
        items.append(
            Reading(
                _key(item["key"], f"{loc}.key"),
                _number(item["value"], f"{loc}.value"),
                _pair(item["label"], f"{loc}.label"),
                _pair(item["unit"], f"{loc}.unit"),
                _pair(item["period"], f"{loc}.period"),
                _source(item["source"], f"{loc}.source"),
            )
        )
    if len(items) != len(INDICATOR_KEYS) or {item.key for item in items} != set(
        INDICATOR_KEYS
    ):
        raise _fail(path, "one reading for each published indicator")
    return tuple(items)


def _references(value: object, path: str, length: int) -> tuple[PlaceReference, ...]:
    result = tuple(
        _reference(item, f"{path}[{i}]", length)
        for i, item in enumerate(_items(value, path))
    )
    if not result or len({item.code for item in result}) != len(result):
        raise _fail(path, "non-empty array of unique place references")
    return result


def _edition(item: dict[str, object]) -> Edition:
    publisher = _text(item["publisher"], "publisher")
    version = _text(item["version"], "version")
    if publisher != "Lotus Project" or version != "1":
        raise _fail("edition", "Lotus Project API v1")
    return Edition(
        publisher,
        version,
        _url(item["licence"], "licence"),
        _pair(item["citation"], "citation"),
        _url(item["openapi"], "openapi"),
    )


_EDITION_KEYS = {"publisher", "version", "licence", "citation", "openapi"}
_RECORD_KEYS = {"place", "map", "opportunities", "readings"}


def parse_directory(value: object) -> Directory:
    item = _obj(
        value, _EDITION_KEYS | {"indicators", "snapshot", "provinces"}, "directory"
    )
    ed = _edition(item)
    return Directory(
        ed.publisher,
        ed.version,
        ed.licence,
        ed.citation,
        ed.openapi,
        _url(item["indicators"], "indicators"),
        _url(item["snapshot"], "snapshot"),
        _references(item["provinces"], "provinces", 2),
    )


def parse_indicators(value: object) -> tuple[Indicator, ...]:
    return _indicators(value, "indicators")


def _record(item: dict[str, object], code: str, length: int) -> PlaceRecord:
    ref = _reference(item["place"], "place", length)
    if ref.code != code:
        raise _fail("place.code", f"requested code {code}")
    return PlaceRecord(
        ref,
        _pair(item["map"], "map", urls=True),
        _pair(item["opportunities"], "opportunities", urls=True),
        _readings(item["readings"], "readings"),
    )


def parse_province(value: object, code: str) -> Province:
    item = _obj(value, _RECORD_KEYS | {"communes"}, "province")
    r = _record(item, code, 2)
    return Province(
        r.place,
        r.map,
        r.opportunities,
        r.readings,
        _references(item["communes"], "communes", 5),
    )


def parse_commune(value: object, code: str) -> Commune:
    item = _obj(value, _RECORD_KEYS | {"province"}, "commune")
    r = _record(item, code, 5)
    return Commune(
        r.place,
        r.map,
        r.opportunities,
        r.readings,
        _reference(item["province"], "province", 2),
    )


def parse_snapshot(value: object) -> Snapshot:
    item = _obj(value, _EDITION_KEYS | {"indicators", "places"}, "snapshot")
    ed = _edition(item)
    indicators = _indicators(item["indicators"], "indicators")
    places: list[SnapshotPlace] = []
    for i, raw in enumerate(_items(item["places"], "places")):
        loc = f"places[{i}]"
        row = _obj(raw, {"place", "province", "values"}, loc)
        ref = _reference(row["place"], f"{loc}.place", 2, 5)
        province = (
            None
            if row["province"] is None
            else _code(row["province"], f"{loc}.province", 2)
        )
        if (len(ref.code) == 2) != (province is None):
            raise _fail(f"{loc}.province", "null only for province-level records")
        values = _obj(row["values"], set(INDICATOR_KEYS), f"{loc}.values")
        frozen = MappingProxyType(
            {key: _number(values[key], f"{loc}.values.{key}") for key in INDICATOR_KEYS}
        )
        places.append(SnapshotPlace(ref, province, frozen))
    codes = {row.place.code for row in places}
    parents = {row.place.code for row in places if row.province is None}
    if (
        not places
        or len(codes) != len(places)
        or any(
            row.province is not None and row.province not in parents for row in places
        )
    ):
        raise _fail("places", "unique place codes with all parent provinces present")
    return Snapshot(
        ed.publisher,
        ed.version,
        ed.licence,
        ed.citation,
        ed.openapi,
        indicators,
        tuple(places),
    )
