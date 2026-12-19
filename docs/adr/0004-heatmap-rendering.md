# 4. Weather heatmap along the corridor

## Context

The map shows the weather near the routes for each of the 48 hours after departure, and a slider moves through those hours. Dragging the slider has to stay smooth, the plan response has to stay small, and Open-Meteo counts every place asked for against its limits (ADR 5).

Two things shaped the design. On a calm day almost every place is Low, so a map coloured by level alone is one flat colour. And the same six colours already mean a level on the route lines, the checkpoint dots, the cards and the key, so the heatmap must not invent in-between colours that read as another level.

## Decision

Grid

- The corridor is a grid of square cells whose centre lies near a route. "Near" is half the length of the longest route, at least 8 and at most 45 miles, so a trip across town gets a small patch and a long trip a wide band.
- The cell size is the finest of 0.05, 0.1, 0.25, 0.5 and 1.0 degrees that gives at most 200 cells. Chicago to Milwaukee gets about 70 cells of 0.25 degrees, Chicago to Denver about 120 cells of 0.5 degrees, a 6-mile trip about 30 cells of 0.05 degrees.
- The cell centres ride in the same Open-Meteo request as the checkpoints (ADR 3).

Values

- Each cell-hour holds a heat value: the risk level from the same tables and load rules as the checkpoints, plus how far the worst reading has moved towards the next level. 20 mph of wind is Low and 0.8, 25 mph is Moderate and 1.0. Rain of exactly 1.00 in/hr and snow of exactly 3.0 in/hr are the top of Severe.
- Hour 0 is the whole clock hour that contains the departure. Each hour is read at its middle: the wind at half past, and the rain and snow that fall during that hour.
- Heat is sent as one byte per cell-hour (50 steps per level, 255 for no forecast), hour by hour, as base64. A long trip is about 6,000 bytes before base64.

Drawing

- The page draws the cells onto a small canvas and gives it to the map as a picture that lies under the place names. For every pixel the heat of the four cell centres around it is blended, so the surface has no cell edges.
- The blended heat then picks a level, and the pixel gets that level's colour, the same one the lines, dots, cards and key use. How close the heat is to the next level only changes how solid the colour is. Low starts almost clear, so calm land leaves the map readable.
- A cell without a forecast never enters the blend as a number. Where such cells outweigh the others the pixel is grey.
- The picture fades out over one cell beyond the outermost cells.
- The neighbours and weights of each pixel are worked out once per plan. Moving the slider runs one pass over those arrays and copies the canvas to the map, once per animation frame. Nothing is fetched while dragging. The picture has at most 160,000 pixels; a step costs about 2 ms of work for Chicago to Denver.
- The slider hour lives in a small store that the map reads outside React, so a drag does not re-render the page.

## Consequences

- The edge between two levels is a visible line on the map, like a contour. That is wanted: it is where the level changes.
- On a calm day the heatmap is a faint green wash. It gets strong only where the weather does.
- Over a few miles the weather hardly differs, so a trip across town shows an almost even tint that changes with the hour.
- The colour at a checkpoint and the checkpoint's own level can differ, because the heatmap shows the clock hour everywhere and the checkpoint shows the weather when the truck gets there.
- The corridor can lie over open water, where no route runs.
- The grid adds up to 200 places to the weather request. See ADR 5 for what that does to the rate limit.
