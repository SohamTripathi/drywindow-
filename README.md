# DryWindow

DryWindow tells you when to hang your laundry outside in winter, using hourly forecast data for your city.

- **Live app:** https://drywindow.amplify.app
- **Demo video:** https://www.youtube.com/watch?v=F9Nm5Xf2EUM
- **API endpoint:** https://oinxvwbfehghizmvjyagwoa6440fvrfv.lambda-url.ap-south-1.on.aws/

Built in 48 hours for the WeMakeDevs x AWS Builder Center Winter Hacks (17-20 December 2026).

## The problem

In winter, laundry stays damp all day. Weather apps show temperature and rain chance, but not what people actually want to know: will my clothes dry, and when should I put them out? Fog and humid air make it worse, especially for students and others who dry clothes on balconies and terraces.

## What it does

- Reads the next 24 hours of forecast data for a place and finds up to three three-hour drying windows.
- Gives each window a verdict: **Good** (hang outside), **Slow** (will dry, but takes longer) or **Poor** (dry indoors with a fan).
- Explains each result in a short line, such as "Dry air and a good breeze".
- Has a toggle for thick items (hoodies, jeans, blankets), which need better conditions.
- Excludes foggy hours and shows when fog is expected to clear.
- Suggests places with their state and country as you type, so cities with the same name can be told apart.
- Shows the hour the forecast starts from.

## Architecture

```
Browser (AWS Amplify Hosting: HTML, CSS, JavaScript)
   |
   |-- Open-Meteo Geocoding API   (place suggestions while typing)
   |
   |  GET /?lat=..&lon=..   or   /?city=..
   v
AWS Lambda (Function URL, Python 3.12)
   |
   |-- Open-Meteo Forecast API    (24 hourly records)
   v
scoring.py: score each hour, find windows, detect fog, return JSON
```

| Component | Service | Role |
|---|---|---|
| Backend | AWS Lambda with a Function URL | Fetches the forecast, scores hours, returns JSON |
| Frontend | AWS Amplify Hosting | Serves the static page, deployed from GitHub |
| Region | ap-south-1 (Mumbai) | Low latency for users in India |

There is no database and no login. Every request is computed from fresh forecast data.
The backend uses only the Python standard library, so there are no packages to install.

## How the score works

Each daytime hour gets a score from 0 to 100.

| Factor | Weight | Notes |
|---|---|---|
| Relative humidity | 25% | Lower is better |
| Temperature minus dew point | 25% | A small gap means nearly saturated air |
| Rain probability | 20% | Hours at 50% or above are excluded |
| Temperature | 10% | Warmer dries faster |
| Wind speed | 10% | Capped at 15 km/h |
| Cloud cover | 10% | Clearer is better |

Additional rules:

- Night hours are excluded.
- Visibility under 1 km counts as fog, and the hour is excluded.
- Visibility under 3 km counts as haze, and the score is multiplied by 0.6.
- A window is three consecutive usable hours. The three best non-overlapping windows by average score are returned.
- Verdict thresholds are 60 and 40 for normal items, and 70 and 50 for thick items.

The weights and thresholds are heuristics chosen by checking several cities. They are not derived from a physical drying model.

## API

`GET /?city=<name>` looks a place up by name and uses the first match.

`GET /?lat=<lat>&lon=<lon>&name=<name>&region=<state>&country=<country>` uses exact coordinates. The page sends this when the user picks a suggestion.

Example response (shortened):

```json
{
  "place": "Lucknow",
  "region": "Uttar Pradesh",
  "country": "India",
  "generated_at": "2026-12-20T16:00:00",
  "fog": null,
  "windows": [
    {
      "start": "2026-12-21T10:00:00",
      "end": "2026-12-21T13:00:00",
      "score": 64.2,
      "humidity": 53.0,
      "wind_speed": 4.5,
      "cloud_cover": 88.0,
      "visibility": 7000,
      "verdict": "Good: hang outside",
      "verdict_thick": "Slow: will dry, but takes longer"
    }
  ]
}
```

Times are in the location's local time. `generated_at` is the hour the forecast starts from.

| Status | Meaning |
|---|---|
| 200 | Success. `windows` can be empty if no hour qualifies |
| 400 | Missing or invalid parameters |
| 404 | Place not found |
| 502 | The weather data provider failed |

## Repository structure

```
backend/
  lambda_function.py   Lambda handler
  scoring.py           Scoring, window search, fog detection
  test_weather.py      Local script for checking the forecast and scoring
frontend/
  index.html
  styles.css
  app.js               Suggestions, API calls, rendering
  package.json         Build script used by Amplify
.gitignore
README.md
```

## Running locally

Requires Python 3.9 or newer. On Windows you may also need `pip install tzdata`.

```
cd backend
python test_weather.py
```

Enter a city to print the hourly records and the computed windows. To try the page, open `frontend/index.html` in a browser. The `API` constant at the top of `frontend/app.js` holds the Lambda Function URL.

## Deployment

**Backend (manual).** Create a Lambda function on Python 3.12 containing `lambda_function.py` and `scoring.py`. Set the timeout to 15 seconds and create a Function URL with auth type NONE and CORS enabled for GET. After changing backend code, paste it into the Lambda console and click Deploy.

**Frontend (automatic).** The repository is connected to AWS Amplify Hosting with the app root set to `frontend`. Every push to `main` redeploys the site. The `build` script in `frontend/package.json` copies the site into `dist/`, which Amplify publishes.

## Limitations

- Results come from forecast model data, not local sensors. Shade, microclimate and fog on a particular street are not captured.
- Forecast visibility is an estimate, so fog timing can be off by several hours.
- Only the next 24 hours are searched, so fewer windows appear late in the day or when rain or fog breaks up the daylight.
- If you type a city and don't pick a suggestion, the first geocoding match is used, which may be the wrong place for common names.
- The Function URL is public and unauthenticated, with no rate limiting. Nothing private sits behind it.
- The scoring has been checked by hand against several cities and has no automated test suite yet.

## Future work

- Automated tests for the scoring function.
- Saved cities and optional notifications.
- Inputs for balcony orientation and load size.
- Calibrating the weights against measured drying times.
- Automatic backend deployment from GitHub.

##