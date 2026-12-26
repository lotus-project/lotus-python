"""Fetch a commune and print its measurement with provenance."""

from lotus_sdk import LotusClient

client = LotusClient()
commune = client.commune("06517")
reading = commune.reading("travel_health")
print(commune.place.name.vi)
print(
    f"{reading.label.en}: {reading.value if reading.value is not None else 'missing'} {reading.unit.en}"
)
print(f"Period: {reading.period.en}")
print(f"Source: {reading.source.name.en} ({reading.source.url})")
print(f"Licence: {reading.source.licence.en}")
print(f"Map: {commune.map.en}")
