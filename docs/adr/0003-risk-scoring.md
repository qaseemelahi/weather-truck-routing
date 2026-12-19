# 3. Scoring weather risk along a route

## Context

The brief gives a table of risk levels for wind, rain and snow, three load rules and four ranking keys. It leaves open what happens on a shared edge, which weather reading belongs to a truck that passes a place at 13:20, and what to do when a reading is missing.

Open-Meteo gives hourly values. Wind speed is the value on the hour. Rain, showers, snowfall and gusts are totals (or the maximum) for the hour that ends at the timestamp. A request that reaches past the last forecast day is refused whole.

## Decision

Levels

- A value on a shared edge belongs to the higher level: 25 mph is Moderate, 0.25 in/hr of rain is High. The top rows are read as written: rain of exactly 1.00 in/hr and snow of exactly 3.0 in/hr are Severe, anything above is No Travel.
- Wind is the sustained 10 m speed. Gusts are returned for display and never scored. Rain is `rain + showers`.
- The worst of the three conditions sets the level. The load rules can then raise it and never lower it. Both weights are strict: 30,000 lb and 40,000 lb do not trigger a rule, one pound more does.
- The exact interpolated wind is scored. The number sent to the page is cut to one decimal, not rounded, so 24.96 mph reads 24.9 next to Low and never 25.0.

Weather at a checkpoint

- A checkpoint's time is the departure plus the router's drive time to it. Wind is interpolated between the two hours around that time. Rain, snow and gust come from the hour that contains it, which is the value stamped at the end of that hour.
- The last interval checkpoint is left out when it falls within a tenth of the spacing from the end, where the end checkpoint already stands.
- Each checkpoint stands for the miles nearer to it than to its neighbours, so the miles at each level add up to the route length.

Missing readings

- When one of the three readings is missing, the checkpoint keeps the worst level the known readings give if that is High or worse, with its cause. A known 50 mph wind is Severe whatever the rain is. Otherwise the checkpoint is `unknown`: the missing reading could still be the worst one.
- Unknown miles are counted apart and left out of the average.

Ranking

- The average risk is the mean level number (Low 0 to No Travel 4) weighted by miles.
- Routes are ordered by the brief's keys: fewest Severe miles, fewest High miles, lowest average, shortest drive. Miles are compared to a tenth and the average to two decimals, the same numbers the page shows.
- Before those keys: a route with any No Travel miles ranks below every route without them (fewer No Travel miles first), and a route with unknown miles ranks below every fully known route.
- No route is recommended when the best one still has No Travel miles or miles without a forecast. A gap on a lower-ranked route does not withhold the recommendation. The response then carries a warning instead.

Requests and caching

- All checkpoints of all routes go to Open-Meteo in one request, together with the heatmap cells of ADR 4. Checkpoints are moved to a 0.1 degree grid first (about 7 miles), so routes that share a road ask for its forecast once.
- How long forecasts are kept, which hours a request covers and what happens at Open-Meteo's limits are in ADR 5.
- A weather request that gets no answer (a dropped connection or a timeout) is sent once more. The first try may wait as long as the plan's time allows, less 6 seconds kept for the second; a cold request for a long trip was seen to take one to four seconds. A refusal or a "busy" answer is not sent again.
- A weather call that still fails then fails the plan with a message to try again. It is not turned into unknown levels: three routes that are all unknown compare nothing. The daily limit is the one exception (ADR 5), because trying again cannot help that day.
- Routes are cached for 10 minutes on the coordinates and load, and the finished plan on the same plus the departure and the checkpoint spacing. A retry after a weather failure, or a change of spacing or departure, does not ask the router again. A set of fewer than three routes is not cached when the deadline cut the search short or a detour call failed.

## Consequences

- The weather at a checkpoint can come from a grid point up to about 5 miles away.
- A truck that reaches a place at 13:59 is scored on the rain that fell from 13:00 to 14:00.
- When even the best route has a gap in the forecast, the page shows the routes and their known miles, but picks none.
- The longest gap between two checkpoints is 1.1 times the chosen spacing.
