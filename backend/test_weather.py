import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from scoring import find_drying_windows, fog_summary

def get_json(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())

city = input("Enter city: ").strip()

# Step 1: city -> coordinates
geo_url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
    {"name": city, "count": 1, "language": "en", "format": "json"}
)
geo = get_json(geo_url)
if not geo.get("results"):
    raise SystemExit(f"No location found for {city!r}")

location = geo["results"][0]
latitude, longitude = location["latitude"], location["longitude"]
print("Location:", location["name"], location.get("country"))
print("Latitude:", latitude, "Longitude:", longitude)

# Step 2: hourly forecast
forecast_url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": latitude,
    "longitude": longitude,
    "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability,cloud_cover,wind_speed_10m,is_day,visibility,dew_point_2m",
    "forecast_days": 2,
    "timezone": "auto",
})
weather = get_json(forecast_url)
hourly = weather["hourly"]

# All arrays must be the same length
n = len(hourly["time"])
assert all(len(v) == n for v in hourly.values()), "Array lengths differ"

# Step 3: keep the next 24 hours (local wall-clock time, rounded down to the hour)
now = datetime.now(ZoneInfo(weather["timezone"])).replace(
    tzinfo=None, minute=0, second=0, microsecond=0
)
end = now + timedelta(hours=24)

records = []
for i, ts in enumerate(hourly["time"]):
    t = datetime.fromisoformat(ts)
    if now <= t < end:
        records.append({
    "time": ts,
    "temperature_2m": hourly["temperature_2m"][i],
    "relative_humidity_2m": hourly["relative_humidity_2m"][i],
    "precipitation_probability": hourly["precipitation_probability"][i],
    "cloud_cover": hourly["cloud_cover"][i],
    "wind_speed_10m": hourly["wind_speed_10m"][i],
    "is_day": hourly["is_day"][i],
    "visibility": hourly["visibility"][i],
    "dew_point_2m": hourly["dew_point_2m"][i],
})

print(f"\n{len(records)} hourly records. First 2:\n")
for r in records[:2]:
    print(r)

print("\nFog:", fog_summary(records))
windows = find_drying_windows(records)
if not windows:
    print("No good drying window in the next 24 hours. Dry indoors.")
for w in windows:
    print(w)