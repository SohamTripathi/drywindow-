from datetime import datetime, timedelta


def clamp(value, minimum=0, maximum=100):
    return max(minimum, min(value, maximum))


REQUIRED_FIELDS = [
    "time", "temperature_2m", "relative_humidity_2m",
    "precipitation_probability", "cloud_cover", "wind_speed_10m",
    "is_day", "visibility", "dew_point_2m",
]

FOG_VISIBILITY_M = 1000    # below this: fog, don't dry outside
HAZE_VISIBILITY_M = 3000   # below this: haze, score reduced


def calculate_hour_score(record):
    """Drying score 0-100 for one hour, or None if the hour is unusable.
    Wind is km/h, visibility is metres (Open-Meteo defaults)."""
    if any(record.get(f) is None for f in REQUIRED_FIELDS):
        return None
    if record["is_day"] != 1:
        return None
    if record["precipitation_probability"] >= 50:
        return None
    if record["visibility"] < FOG_VISIBILITY_M:
        return None

    humidity_score = clamp(100 - record["relative_humidity_2m"])
    rain_score = clamp(100 - record["precipitation_probability"])
    temperature_score = clamp(((record["temperature_2m"] - 10) / 20) * 100)
    wind_score = clamp((record["wind_speed_10m"] / 15) * 100)
    cloud_score = clamp(100 - record["cloud_cover"])

    # Small gap between temperature and dew point = nearly saturated air
    gap = record["temperature_2m"] - record["dew_point_2m"]
    dryness_score = clamp((gap / 10) * 100)

    final_score = (
        0.25 * humidity_score
        + 0.25 * dryness_score
        + 0.20 * rain_score
        + 0.10 * temperature_score
        + 0.10 * wind_score
        + 0.10 * cloud_score
    )

    if record["visibility"] < HAZE_VISIBILITY_M:
        final_score *= 0.6

    return round(final_score, 2)


def verdict(score, thick=False):
    good, ok = (70, 50) if thick else (60, 40)
    if score >= good:
        return "Good: hang outside"
    if score >= ok:
        return "Slow: will dry, but takes longer"
    return "Poor: dry indoors with a fan"


def find_drying_windows(hourly_records, window_hours=3, top_n=3):
    """Up to top_n non-overlapping windows of consecutive usable daylight
    hours, best first. Times come back as ISO strings, ready for a
    Lambda JSON response."""
    scored = []
    for record in hourly_records:
        score = calculate_hour_score(record)
        if score is not None:
            scored.append({
                "time": datetime.fromisoformat(record["time"]),
                "score": score,
                "humidity": record["relative_humidity_2m"],
                "rain_probability": record["precipitation_probability"],
                "wind_speed": record["wind_speed_10m"],
                "cloud_cover": record["cloud_cover"],
                "visibility": record["visibility"],
            })

    candidates = []
    for i in range(len(scored) - window_hours + 1):
        window = scored[i:i + window_hours]

        if not all(
            window[j + 1]["time"] - window[j]["time"] == timedelta(hours=1)
            for j in range(window_hours - 1)
        ):
            continue

        def avg(key, digits=1):
            return round(sum(x[key] for x in window) / window_hours, digits)

        candidates.append({
            "start": window[0]["time"],
            "end": window[-1]["time"] + timedelta(hours=1),
            "score": avg("score", 2),
            "humidity": avg("humidity"),
            "rain_probability": avg("rain_probability"),
            "wind_speed": avg("wind_speed"),
            "cloud_cover": avg("cloud_cover"),
            "visibility": avg("visibility", 0),
        })

    candidates.sort(key=lambda c: c["score"], reverse=True)

    selected = []
    for c in candidates:
        overlaps = any(
            c["start"] < s["end"] and c["end"] > s["start"] for s in selected
        )
        if not overlaps:
            selected.append(c)
        if len(selected) == top_n:
            break

    for s in selected:
        s["verdict"] = verdict(s["score"])
        s["verdict_thick"] = verdict(s["score"], thick=True)
        s["start"] = s["start"].isoformat()
        s["end"] = s["end"].isoformat()

    return selected


def fog_summary(hourly_records):
    """First run of fog hours (visibility under 1 km), or None.
    Gives you 'Fog until about 11:00' for the UI."""
    fog = [
        datetime.fromisoformat(r["time"])
        for r in hourly_records
        if r.get("visibility") is not None and r["visibility"] < FOG_VISIBILITY_M
    ]
    if not fog:
        return None

    start = end = fog[0]
    for t in fog[1:]:
        if t - end == timedelta(hours=1):
            end = t
        else:
            break
    return {"from": start.isoformat(), "until": (end + timedelta(hours=1)).isoformat()}