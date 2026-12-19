# 5. Staying inside the weather service's limits

## Context

Open-Meteo's free service allows 600 calls a minute, 5,000 an hour and 10,000 a day from one address. Its rate-limit page counts every place in a request as one call, as long as the request asks for at most 10 variables over at most 14 days. A plan asks for 5 variables.

Places a plan needs when nothing is kept yet:

| Trip | Checkpoint places (10 / 25 / 50 mi) | Heatmap cells | Total |
|---|---|---|---|
| Chicago to Denver, 3 routes | 221 / 106 / 54 | 123 | 344 / 229 / 177 |
| Chicago to Milwaukee, 3 routes | 19 / 9 / 5 | 69 | 88 / 78 / 74 |

Forecasts used to be kept for 30 minutes under the departure hour, in the memory of each server process. The form proposes a departure one hour from now, so every new hour started from nothing, and so did every restart and every second worker. 10,000 a day is then 43 long plans at 25-mile spacing (10,000 / 229), whoever asks and however often the same trip is asked. One day of testing from one address reached the daily limit, and every new plan failed until the next day.

## Decision

Asking less often

- A plan asks for whole UTC days: the day of the departure and the three days after it. The heatmap of a departure at 23:59 reaches into the third day after, so every departure on a day asks for the same days and reads the same forecasts. A trip that arrives later than that asks up to the day it arrives. Four days are still one call per place, and hours past Open-Meteo's last forecast day are not asked for.
- Forecasts are kept until the end of the three-hour block of the clock they were fetched in (00:00, 03:00, ... UTC), so all of them are replaced together and none is older than three hours. The models behind them are run again every one to six hours.
- They are kept in files, not in memory, so they outlive a restart and both workers read the same ones.
- Django's file cache lists its folder on every write, and 350 writes into a folder of 5,000 files took 1.4 seconds. Forecasts are therefore filed by one-degree square, each file holding the places inside it: about 40 files for Chicago to Denver. A file is named after its square and its days, not the block, so the next block writes over it.
- Routes are kept under the two places and the load, without the departure. The router is not told the departure, so another departure time does not ask it again.
- The corridor grid and the checkpoint places stay as they are (ADR 3, ADR 4). The cells lie on one fixed grid, so trips through the same region share them, and a coarser grid would cost more on the map than it saves here.

When a limit is reached

- Open-Meteo answers 429 and names the limit that ran out in the `X-RateLimit-Window` header (60, 3600 or 86400 seconds) and in its sentence. Both are read.
- The minute limit and the hour limit fail the plan with their own sentence and a way to try again: waiting helps.
- The daily limit does not fail the plan. The routes are returned with the forecasts that are still kept; every other place has no forecast, which the scoring already treats as unknown miles. The plan carries a `weather_limit` warning, recommends no route whatever is still kept, and is not cached. Open-Meteo is then left alone for ten minutes.

## Consequences

- The two example trips need 368 and 89 places when all three spacings are asked (the spacings share few checkpoint places). For departures on one day that is at most 457 calls per three-hour block, however often they are asked. A departure on another day reads another set of days and costs the same again in each block it is asked in. The form proposes a departure one hour ahead, so over a day the examples are asked for today in eight blocks and, in the last hour before midnight UTC, for tomorrow in one: 9 x 457 = 4,113 calls.
- That leaves about 5,900 calls a day: 25 other long trips at 25-mile spacing, or 75 short ones, each free to repeat until its block ends. Before, the whole day held 43 long plans.
- A plan that has nothing kept costs what it did before: 229 places for a long trip at 25-mile spacing. Only how often that happens was cut.
- In one hour 21 new long trips fit (5,000 / 229), and in one minute two (600 / 229). A third new long trip in the same minute is told to try again in a minute.
- A forecast on the page can be up to three hours old.
- Forecasts kept when the daily limit is reached still end with their block. After that the routes have no weather until the count starts again.
- Files for departure days that have passed are not written over. They stay, expired, until Django's file cache reaches 2,000 files and deletes a random third of them, which can take a live forecast, a throttle count or the ten-minute pause with it. At about 50 files per region and departure day that is weeks of use away.
- `/api/health` writes to the cache, so a host whose cache folder cannot be written reports unhealthy instead of failing every plan.
- With the daily limit reached the page still shows distance, drive time and arrival for each route, grey lines where the weather is not known, and says why.
- Two workers that fetch places in the same square at the same moment can overwrite each other's file. The loser's places are fetched again on the next plan.
- When the daily count starts again is not documented. On the one day it was reached, the `X-RateLimit-Reset` header named a time a few minutes after midnight UTC.
- Not confirmed: whether a public demo falls under Open-Meteo's non-commercial terms. The page has no accounts, advertising or payment.
