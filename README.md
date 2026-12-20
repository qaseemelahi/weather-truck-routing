# Weather-Aware Truck Routing

A React and Django app that finds up to three truck routes between two US cities, scores each one by the forecast along the way at the time the truck gets there, and recommends the safest.

## Try it

- Live app: http://weathertruckrouting-app-jkfooz-cff2bd-57-131-31-212.sslip.io
- Walkthrough video: https://www.loom.com/share/a641325f3a32411abcb08979ac6d96bf
- Chicago to Milwaukee (about 90 road miles): a short trip, where the app has to force detours to get three distinct routes. The heatmap uses fine 0.25 degree cells.
- Chicago to Denver (about 1,020 road miles, 918 in a straight line): a long trip, where arrival times can run into the next day and the heatmap covers a wide band in 0.5 degree cells.

Both trips are one click under the form. The app plans trips up to about 930 miles in a straight line, arrival times are drive time only, and forecasts can be up to 3 hours old.

| Desktop | Phone |
|---|---|
| ![Denver to Casper with a 45,000 lb load](docs/img/denver-casper-45000-lb-desktop.png) | ![The same plan at phone width](docs/img/denver-casper-45000-lb-phone.png) |

Denver to Casper with a 45,000 lb load, on the forecast for 21 Dec 2026. Wind of 35 to 45 mph is High, and the load rule makes it Severe for a load over 40,000 lb. The fastest route (I-25) has 15.2 Severe miles near Casper and the US 287 route has 75 through Laramie, so the US 85 route, with none, is recommended although it takes about half an hour longer than I-25.

## What the brief asks for, and where it is

| The brief asks for | What the app does | Where |
|---|---|---|
| Origin and destination | Two search boxes for US cities. The search runs through the backend. | `frontend/src/features/form/PlaceInput.tsx`, `backend/routing/providers/photon.py` |
| Departure date and time | A date and time field in your local time, from now to 14 days ahead. | `frontend/src/features/form/TripForm.tsx`, `backend/routing/api/serializers.py` |
| Load weight | Pounds of cargo, 0 to 80,000, with quick picks. | same two files |
| 3 route options from a routing API | Truck routes from Valhalla. When it returns fewer than three distinct ones, detours are forced until there are three. Fewer than three is shown with a note. | `backend/routing/providers/valhalla.py`, `backend/routing/services/alternatives.py` |
| Weather every 10 / 25 / 50 miles at the truck's arrival time | A checkpoint at the start, every 10, 25 or 50 miles, and the end. Each one reads the Open-Meteo forecast for the time the truck gets there: the wind at that minute, the rain and snow of that clock hour. | `backend/routing/domain/sampling.py`, `backend/routing/domain/weather.py`, `backend/routing/services/scoring.py` |
| Risk from the risk and load rules | One function, tested on both sides of every edge. | `backend/routing/domain/risk.py`, `backend/tests/test_risk.py` |
| Recommend the best route | The brief's keys in its order, with the deciding key written on the card. | `backend/routing/domain/ranking.py`, `backend/tests/test_ranking.py` |
| Routes, checkpoints, risk levels, ETAs and summaries on a map | Route lines coloured by risk, checkpoint dots for every route, a popup with the arrival time and readings, a route summary on hover or tap. The same numbers are in cards and a table beside the map. | `frontend/src/features/map/`, `frontend/src/features/routes/` |
| Heatmap along the corridor with a 0 to 48 hour slider | Risk level near the routes for each of 49 hours, sent with the plan. The slider and its play button redraw it without a request. | `backend/routing/domain/corridor.py`, `backend/routing/domain/heat.py`, `frontend/src/lib/heatmap.ts`, `frontend/src/features/timeline/ForecastPanel.tsx` |

## Risk levels and route ranking

Levels, as I read the brief's table. The lower edge of a band belongs to that band.

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | under 25 | 25 to under 35 | 35 to under 45 | 45 to under 55 | 55 and over |
| Rain (in/hr) | under 0.10 | 0.10 to under 0.25 | 0.25 to under 0.50 | 0.50 to 1.00 | over 1.00 |
| Snow (in/hr) | under 0.5 | 0.5 to under 1.0 | 1.0 to under 2.0 | 2.0 to 3.0 | over 3.0 |

Load rules, applied to the wind level:

- 55 mph and over: No Travel for any load.
- 45 to under 55 mph with a load over 30,000 lb: No Travel.
- 35 to under 45 mph with a load over 40,000 lb: Severe.

The worst of wind, rain and snow sets the level of a checkpoint. A load rule can raise it and never lowers it. Both weights are strict: 40,000 lb does not trigger the rule, 40,001 lb does.

Each checkpoint stands for the miles nearer to it than to its neighbours, so a route's miles at each level add up to its length. Routes are sorted by, in this order:

1. Routes without No Travel miles first. Among routes that have them, fewer No Travel miles first.
2. Routes with a forecast for every mile before routes with miles that have none.
3. Fewest Severe miles.
4. Fewest High miles.
5. Lowest average risk: the mean level number, Low 0 to No Travel 4, weighted by miles.
6. Shortest drive.

Steps 3 to 6 are the brief's keys. Miles are compared to a tenth and the average to two decimals, the same numbers the page shows. The code is `sort_key` in `backend/routing/domain/ranking.py`.

## Choices the brief leaves open

| Question | What I chose | Why |
|---|---|---|
| Which band does an edge value belong to? | The band it starts: 25 mph is Moderate, 0.25 in/hr of rain is High. The top rows are read as written, so rain of exactly 1.00 and snow of exactly 3.0 are Severe. | Every reading then falls in exactly one band. The Severe rows end at 1.00 and 3.0, and No Travel starts above them. |
| Which wind? | The sustained speed at 10 m. Gusts are shown in the table and the popup and are never scored. | The brief gives one wind speed per band, and 10 m is the standard height for it. |
| Which rain and snow? | Rain is Open-Meteo's `rain` plus `showers`. Snow is its `snowfall`. | `rain` covers large weather systems and `showers` the local ones. `snowfall` is the depth of new snow in the hour before the timestamp, in inches when inches are asked for, so it reads as in/hr of snow, not as melted water. |
| Is the load the cargo or the whole truck? | The cargo. The rules use the number you type. The router is told cargo plus 33,000 lb for the empty truck, capped at 80,000 lb. | The form asks for the load, and the router's weight limits need the gross weight. |
| What if a reading is missing? | The checkpoint is Unknown, unless a known reading already makes it High or worse. Unknown is never treated as calm. | Calling a gap calm could recommend a route nobody checked. |
| What if a route has No Travel miles? | It is marked and ranks last. When even the best route has No Travel miles, no route is recommended. | No Travel means the truck should not go. |
| What if the best route has miles with no forecast? | No route is recommended. Average risk covers only the miles with a forecast, and unknown miles are shown on the card. | The app cannot call a route the safest without knowing all of it. |
| When does the truck reach a checkpoint? | The departure plus the router's drive time to it. No rest breaks, no traffic. | The brief asks for the estimated arrival time and does not mention driver hours. On a long trip real arrival times would be later. |
| Which hour does the heatmap show? | One clock hour everywhere, read at half past: the wind at :30, the rain and snow of that hour. Hour 0 is the hour that contains the departure. | The slider moves by hours. A checkpoint shows the weather when the truck gets there, so the two can differ at the same place. |
| Which days are asked for? | Forecasts for whole UTC days: the departure's day and the three after it, or up to the last arrival day when that is later. | Every departure on the same UTC day then reads the same cached forecasts. |
| What does the heatmap draw? | The risk level, with the same colours and load rules as the routes. The page blends the four nearest cells, so the surface is smooth rather than a grid of squares. | A blend reads as weather. Where Severe meets Moderate it passes through High, so a thin orange rim lines that edge. |
| Which time zone? | Your browser's, with the zone name, also for routes that cross zones. | The departure is typed in that zone too. |

Grid sizes, corridor width and how the heatmap is drawn are in [ADR 4](docs/adr/0004-heatmap-rendering.md). Checkpoint placement and times are in [ADR 3](docs/adr/0003-risk-scoring.md).

## Limits

- Trips over about 932 miles in a straight line are refused. The public Valhalla server refuses a trip whose straight-line legs add up to more than 1,500 km. The app checks this before calling it and says so (`MAX_STRAIGHT_LINE_MI` in `backend/routing/providers/valhalla.py`). I have no key for a router without that cap. Chicago to Denver (918 miles) works, Chicago to Los Angeles does not.
- Drive times have no traffic, and the router is not told the departure time.
- Place search finds US cities, not street addresses.
- [Open-Meteo's free service](https://open-meteo.com/en/terms) allows 600 calls a minute, 5,000 an hour and 10,000 a day from one IP address, and counts every place in a request as a call. A new Chicago to Denver plan at 25-mile spacing asked for 229 places on 20 Dec. The count changes with the routes the router returns.
- Forecasts can be up to 3 hours old. They are cached until the end of the 3-hour block they were fetched in, so repeated and similar plans cost no calls.
- When the daily limit is reached, plans still come back with distance, drive time and arrival. Places without a cached forecast are Unknown and drawn grey, a banner says why, and no route is recommended. The minute and hour limits fail the plan with a message to try again.
- 20 plans a minute per IP address, and 120 place searches. One plan can make up to 13 router calls.
- A plan with nothing cached took 6 to 9 seconds in my runs. It can take up to about 26 seconds when the router and the weather service are both slow. It aims for 20.
- The map chunk is 264 kB gzipped. It loads after the form, so the form is usable first.

In production I would change: a paid or self-hosted router (no distance cap, traffic, departure time), a paid Open-Meteo plan or a cap on weather calls across all visitors, a shared cache such as Redis if there were more than one server, the forecast's age shown on the page, and driver-hours rules in the arrival times.

## How a plan is made

```mermaid
flowchart LR
  Page[React page] -->|GET /api/places| Django
  Page -->|POST /api/plan| Django
  Django --> Photon[Photon place search]
  Django --> Valhalla[Valhalla truck routes]
  Django --> OpenMeteo[Open-Meteo forecasts]
  Django <--> Cache[(file cache)]
```

One request makes a plan: routes, then checkpoints and corridor cells, then one weather request for all of them, then scoring, ranking and the heatmap (`backend/routing/services/plan.py`). The rules live in `backend/routing/domain/`, plain Python with no Django and no network. The heatmap travels inside the plan response as one byte per cell and hour.

Decisions and their reasons:

1. [Routing and place search providers](docs/adr/0001-routing-provider.md)
2. [Returning three distinct routes](docs/adr/0002-three-distinct-routes.md)
3. [Scoring weather risk along a route](docs/adr/0003-risk-scoring.md)
4. [Weather heatmap along the corridor](docs/adr/0004-heatmap-rendering.md)
5. [Staying inside the weather service's limits](docs/adr/0005-weather-service-limits.md)

## Performance

Moving the slider one hour costs about 4 ms of main-thread work, 9.4 ms with the CPU slowed 4 times, and fetches nothing. I measured it on the Chicago to Denver plan in headless Chrome 159, moving the slider one hour on every animation frame for 294 frames:

| | Normal CPU | CPU slowed 4 times |
|---|---|---|
| Frame time, median and worst | 16.7 ms and 16.8 ms | 16.7 ms and 16.8 ms |
| Frames over 20 ms | 0 | 0 |
| Main-thread work per step | 4.0 ms | 9.4 ms |
| Long tasks, network requests | 0, 0 | 0, 0 |

16.7 ms is one frame at 60 Hz, so every step was drawn in the frame it was asked for, even on the slowed CPU. Frame times come from `requestAnimationFrame`, long tasks from a `PerformanceObserver`, the work per step from Chrome's `TaskDuration` metric before and after, and the slowdown from DevTools CPU throttling.

Plans, measured on 20 Dec 2026 with curl against the Docker setup on my laptop (Apple M4):

| What | Chicago to Milwaukee | Chicago to Denver |
|---|---|---|
| Response, gzipped (raw) | 7.0 kB (20.7 kB) | 32.6 kB (108 kB) |
| The same plan again | 3 ms | 7 ms |
| Same trip, new departure, after a container restart | 0.14 s | |
| Click to routes drawn in Chrome, routes and forecasts cached | | 0.65 s |
| Routes, checkpoints, heatmap cells | 3, 16, 69 | 3, 128, 123 |
| Places asked of Open-Meteo | 78 | 229 |

Checkpoints are moved to a 0.1 degree grid (about 7 miles) before the weather request, so routes that share a road ask for it once. Chicago to Denver's 128 checkpoints become 106 places, plus 123 heatmap cells: 229. Sizes and counts change with the forecast and the routes returned.

Bundle sizes from `pnpm build`, gzipped with `gzip -9`:

| File | Gzipped | Raw |
|---|---|---|
| Page and form (`index-*.js`) | 112 kB | 371 kB |
| Map, loaded after the form (`MapView-*.js`) | 264 kB | 1,006 kB |
| MapLibre worker | 144 kB | 506 kB |
| CSS (two files) | 15 kB | 88 kB |

## Running locally

Needs [uv](https://docs.astral.sh/uv/), Node 24 and pnpm 10.

Backend, on port 8000:

```bash
cd backend
DJANGO_DEBUG=1 uv run python manage.py runserver
```

Frontend, on port 5173. It forwards `/api` to the backend; `API_URL` points it at another backend URL:

```bash
cd frontend
pnpm install
pnpm dev
```

Or both in one container, on http://localhost:8080:

```bash
cp .env.example .env
docker compose up --build
```

`docker-compose.yml` publishes no host port: on the server the reverse proxy (Traefik under Dokploy) reaches the container over a Docker network. `docker-compose.override.yml` adds the loopback port for local runs, and Compose reads it only when no `-f` is given, so a deploy that runs `docker compose -f docker-compose.yml` leaves it out.

In the container Django serves the built page itself (WhiteNoise), so the page and the API share one origin and need no CORS setup and no API URL in the build. I chose that over a separate nginx or Caddy container because it is one container less, and with only the host's reverse proxy in front (`NUM_PROXIES=1`) the throttle still sees each visitor's own IP address. Forecasts are cached on a volume and survive a redeploy.

## Tests

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest          # 309 tests
```

```bash
cd frontend
pnpm lint
pnpm unused
pnpm test              # 48 tests
pnpm build             # type-checks with tsc -b first
```

The backend tests never call a real service. `TEST_NOW=2027-01-05T23:30:00+00:00 uv run pytest` runs them at another moment, to show none depends on the time of day. On pushes to `main` and on pull requests, `.github/workflows/ci.yml` runs these commands and `docker build .`.
