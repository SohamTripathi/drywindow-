import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from scoring import find_drying_windows, fog_summary


def get_json(url):
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read())


def respond(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def pick_place(params):
    """Use exact coordinates if the page sends them, else search by name."""
    lat, lon = params.get("lat"), params.get("lon")
    if lat and lon:
        try:
            lat, lon = float(lat), float(lon)
        except ValueError:
            return None, respond(400, {"error": "Invalid coordinates"})
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None, respond(400, {"error": "Invalid coordinates"})
        return {
            "name": (params.get("name") or "Selected place")[:80],
            "admin1": (params.get("region") or None),
            "country": (params.get("country") or None),
            "latitude": lat,
            "longitude": lon,
        }, None

    city = (params.get("city") or "").strip()
    if not city:
        return None, respond(400, {"error": "Add ?city=Lucknow to the URL"})

    geo = get_json(
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode(
            {"name": city, "count": 1, "language": "en", "format": "json"}
        )
    )
    if not geo.get("results"):
        return None, respond(404, {"error": f"No place found for '{city}'"})
    return geo["results"][0], None


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}

    try:
        place, error = pick_place(params)
        if error:
            return error

        weather = get_json(
            "https://api.open-meteo.com/v1/forecast?"
            + urllib.parse.urlencode({
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "hourly": "temperature_2m,relative_humidity_2m,"
                          "precipitation_probability,cloud_cover,"
                          "wind_speed_10m,is_day,visibility,dew_point_2m",
                "forecast_days": 2,
                "timezone": "auto",
            })
        )
    except Exception as e:
        return respond(502, {"error": "Weather service failed", "detail": str(e)})

    hourly = weather["hourly"]

    # Local "now" without zoneinfo: UTC plus the offset Open-Meteo returns
    now = (
        datetime.now(timezone.utc)
        + timedelta(seconds=weather["utc_offset_seconds"])
    ).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    end = now + timedelta(hours=24)

    records = []
    for i, ts in enumerate(hourly["time"]):
        if now <= datetime.fromisoformat(ts) < end:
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

    windows = find_drying_windows(records)
    windows.sort(key=lambda w: w["start"])  # show in time order

    return respond(200, {
        "place": place["name"],
        "region": place.get("admin1"),
        "country": place.get("country"),
        "fog": fog_summary(records),
        "windows": windows,
        "generated_at": now.isoformat(),
    })