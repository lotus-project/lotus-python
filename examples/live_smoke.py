"""Optional live, read-only smoke test. Not run by the offline CI suite."""

from lotus_sdk import INDICATOR_KEYS, LotusClient

client = LotusClient(timeout=15)
directory = client.directory()
assert directory.publisher == "Lotus Project"
province = client.province("20")
commune = client.commune("06517")
assert commune.province.code == province.place.code
assert any(item.code == commune.place.code for item in province.communes)
assert {reading.key for reading in commune.readings} == set(INDICATOR_KEYS)
assert all(reading.source.licence.en == "CC BY 4.0" for reading in commune.readings)
assert {item.key for item in client.indicators()} == set(INDICATOR_KEYS)
print(
    f"OK: {len(directory.provinces)} provinces/cities; {commune.place.name.vi}; {len(commune.readings)} attributed readings"
)
