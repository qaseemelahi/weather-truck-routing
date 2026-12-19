# 2. Returning three distinct routes

## Context

The planner compares three routes. The router often returns one or two, and its alternates are sometimes the same road with a short variation. Two routes that share most of their miles also share their weather, so comparing them says nothing.

Valhalla gives no alternates for a request with a via point, so extra routes have to be forced one at a time through a point beside the direct line. Measured on real trips:

- A short trip (Chicago to Milwaukee, 80 miles) only leaves the main road when the via point is pushed far sideways, around 30% of the trip length.
- A long trip (Chicago to Denver) can only use a small push, because a wide one breaks the 1,500 km limit.
- A via point off the natural path makes the router drive out to it and straight back.

## Decision

- A route is kept when it is at most 1.6 times as slow as the fastest and shares at most 85% of its length with every route already kept. Sharing is measured at 40 points along the route, each counted as shared when it lies within a mile of the other route. 80% was tried first; the router's own second route for Chicago to Milwaukee sits right at that line and was kept on some runs and dropped on others.
- When fewer than three routes are kept, detours are requested through points at one third and two thirds of the straight line, left and right of it. The push is 8% of the trip length, then 15%, then 30%, four calls per round, and the rounds stop as soon as three routes are kept.
- Via points are snapped to highways, and a detour that returns to a place it left more than five miles earlier is rejected.
- A via point that would break the distance limit is skipped without a call.
- A plan aims to answer within 20 seconds. Routing may use 14 of them: the first call up to 10 and a detour call up to 6. When the 14 seconds pass, the routes kept so far are used and calls still running are abandoned. The weather call gets the time that is left, and at least 12 seconds, shared between two tries (ADR 3). So the slowest plan, with a router that used all its time and a weather service that never answers, fails after about 26 seconds.
- When fewer than three routes remain, the response carries a warning and the page shows it.

## Consequences

- A plan costs one call when the router returns three distinct routes, and at most thirteen otherwise.
- A short trip that needs the widest round takes four to eight seconds.
- The third route is a forced detour, so it is a real drivable road but not always one a dispatcher would choose. Slower detours are still limited by the 1.6 rule.
- The thresholds (85%, 1.6, the three pushes) were set from a handful of Midwest trips and are constants at the top of `services/alternatives.py`.
