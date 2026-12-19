# 1. Routing and place search providers

## Context

The app needs truck routes with alternatives and a drive time for every point on the line, and a place search for the trip form. Both must sit behind the backend so that no key reaches the browser.

No TomTom key exists yet. The public Valhalla server (`valhalla1.openstreetmap.de`) needs no key and has a truck profile that takes the vehicle weight. It returns a time per maneuver, which is enough to work out a time per point. It has three limits that shape the code:

- It refuses a trip when the straight-line legs between its points add up to more than 1,500 km.
- It returns alternates only for a plain two-point request, never with a via point.
- It is a shared volunteer server. Most answers take about a second, some take 20.

For place search, Nominatim's usage policy forbids type-ahead. Photon allows it.

## Decision

- Routes come from the public Valhalla server, through `providers/valhalla.py`, which returns the shared `Route` dataclass and nothing Valhalla-specific.
- Place search comes from Photon, through `providers/photon.py`, limited to cities in the contiguous US and cached for a day.
- A provider failure is a `ProviderError` (try again, HTTP 502). The router can also raise `NoRouteError` (the trip cannot be routed, HTTP 422). Valhalla documents 4xx as a request it cannot carry out and 5xx as passing server trouble, so 429 and 5xx map to the first and other 4xx to the second.
- A trip over the 1,500 km limit is refused locally, before any call.
- The API throttles `/api/plan` to 20 a minute per client, because one plan can fan out to several upstream calls.

## Consequences

- Trips longer than about 930 miles in a straight line (Chicago to Los Angeles) cannot be planned until a provider without that cap is added.
- Drive times come without live traffic or a departure time, since Valhalla does not combine a departure time with alternates.
- Swapping in TomTom means one new module with the same `fetch_routes` signature and a change to the two calls in `services/plan.py`. Search is called from one place in `api/views.py`.
- Place search finds cities, not street addresses or zip codes.
