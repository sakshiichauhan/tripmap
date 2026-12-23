# 4. Architecture and code guide

## The two halves

| Half | File | Runs | Job |
|---|---|---|---|
| Engine | `trip-map-skill/trip-map/scripts/tripmap.py` | On your computer, when you build a trip | Turns `trip.json` into data files, then into a page |
| Page | `trip-map-skill/trip-map/assets/template.html` | In the reader's browser | Shows the map, stops, lists and fly-through |

They meet in one place. `cmd_build` replaces two markers in the template: `__TITLE__` with the trip title and `__TRIP__` with all trip data as JSON. The page reads that JSON when it opens. Nothing is sent back to the engine.

A third part, `SKILL.md`, contains no code. It tells Claude how to research a trip, write `trip.json` and run the engine.

## The engine: `tripmap.py`

One file, Python standard library only. It reads top to bottom, from helpers to commands.

### Shared parts

| Name | Purpose |
|---|---|
| Constants at the top | `UA` (how the engine names itself to services), `OVERPASS` (server list), `TYPES` (allowed stop types), `KIND` (map tags to categories), `NEAR_Q` (what to search for), `PER_STOP` (keep at most 60 places per category per stop) |
| `log`, `die` | Print a message. `die` also exits with code 1 |
| `Ctx` | One trip: its paths, its `trip.json`, and `load` and `save` for `build/` files. `Ctx.check` validates `trip.json` |
| `fetch` | One web request |
| `api` | A request with saving, waiting and retries. Use this for every new service |
| `overpass` | The same for Overpass, trying five servers in turn |

### Geometry and terrain

| Name | Purpose |
|---|---|
| `hav` | Straight-line distance in km between two points on the globe |
| `Line` | A road line. `project` finds the nearest point on the road, `at` gives the position at a distance, `chunks` cuts the road into boxes for searching |
| `decode_png` | Reads PNG images without any library. Terrain tiles are PNGs with altitude stored in the colours |
| `Dem` | Loads terrain tiles and returns the altitude at a point |
| `simplify` | Removes points that change the line by less than 12 m, to keep the page small |

### Commands

| Name | What it does |
|---|---|
| `geocode` | Finds a stop. Uses `lat`/`lng` if given, else tries `q`, shorter versions of `q`, then name and region |
| `cmd_route` | See [How the route step works](#how-the-route-step-works) |
| `need_route` | Loads `route.json`, and stops if the list of stop names changed |
| `cmd_places` | See [How the places step works](#how-the-places-step-works) |
| `commons` | One Wikimedia Commons search. Keeps JPEG and PNG at least 900 px wide with a usable shape |
| `cmd_photos` | Wikipedia notes, photo candidates, thumbnails, contact sheets |
| `chrome`, `Browser` | Finds a Chrome-family browser and controls it, for screenshots |
| `cmd_build` | Merges all data into the template and writes the page |
| `cmd_check` | Opens the page and takes two screenshots |
| `main` | Reads the command line and calls the commands |

### How the route step works

1. Find each stop (`geocode`).
2. Choose the points the road must pass through. That is every stop, except those with `"via": false` or `km_hint`. `route_anchors` replaces the whole list. The first and last stops are always used unless they have `km_hint`.
3. Ask OSRM for the driving route.
4. Add up the distance along the line. This is the engine's own sum, not OSRM's figure. On five test routes the two differed by less than 0.5%.
5. Read the altitude every 50 m, 100 m or 250 m, depending on trip length.
6. If the altitude range is over 400 m, look for tunnels and flatten the profile across them. Terrain data shows the mountain above a tunnel, not the road inside.
7. Place each stop on the line and print the table.
8. Simplify the line and save `route.json`.

### How the places step works

1. Choose a search radius for each stop: 2.5 km in remote areas, 1 km on trips under 150 km, otherwise 1.5 km. "Remote" means days marked `"remote": true`. If no day is marked, it means anywhere above 1,500 m.
2. Ask Overpass for all categories near the stops, six stops at a time.
3. Ask for petrol pumps in boxes along the whole road.
4. Ask for food, stays, fuel and services along remote stretches.
5. Sort each result into a category using `KIND`. Drop duplicates, CNG-only stations, and sights without a Wikipedia or Wikidata link (viewpoints are kept).
6. Drop anything too far from both the stops and the road.
7. Keep the nearest 60 per stop and category. The full count is kept in `totals`.
8. Look up a village name for up to 70 places between stops.

### Saving and retries

Every download is saved in the trip's `.cache/` under a name based on the request, and **never expires**. To get fresh data, delete the file.

| Function | On failure |
|---|---|
| `api` | Up to 5 tries with growing waits for "too busy" codes (429, 500, 502, 503, 504) and connection errors. Other error codes give up at once |
| `overpass` | Tries each server up to twice, then carries on without the data and reports it as MISSING |

Pauses between requests keep within the services' limits: 1.1 seconds for Nominatim, 1.6 seconds for Wikipedia and Commons. Do not lower them or send these requests in parallel.

## The page: `template.html`

One file with three sections: CSS (lines 11–298), HTML containers (lines 300–323), and JavaScript in a single function (lines 327–1340). There is no framework. Code writes HTML strings into fixed containers.

### Containers

| Element | What it shows | Filled by |
|---|---|---|
| `#intro` | Title screen | Start of the script |
| `#map` | The map | MapLibre |
| `#rail` | Left panel: numbers, notices, days, stops, place lists | Start of the script; `facHtml` for lists |
| `#bar` | Filter buttons, colours, Overview, Play | Start of the script |
| `#card` | Card for a stop or a place | `renderCard`, `renderPlace` |
| `#strip` | Altitude profile | `strip.draw` |
| `#hud` | Coordinates, heading, ground height | `hud` |
| `#title` | Day title during the fly-through | `dayTitle` |
| `#lb` | Large photo viewer | `lbPaint` |
| `#ctl` | North, zoom in, zoom out | Fixed HTML |

### JavaScript by topic

| Topic | Main functions |
|---|---|
| Helpers | `$` (find an element), `esc` (make text safe for HTML), `fmt`, `clamp` |
| Position on the road | `posAt`, `altAt`, `bearing`, `headingAt`, `slice` |
| Trip numbers | `days`, `pumps`, `gap`, `nextFuel`, `total`, `stopHas` |
| Loading map tiles | `grab`, `pump`, `warm`, `sharp` |
| Camera | `fly`, `orbit`, `sway`, `frame`, `stopCam`, `userTakes` |
| Route line | `grad`, `setProgress`, `reveal`, `drawRoute`, `setLeg` |
| Selecting things | `select` (stop), `pickPlace` (place), `overview`, `step`, `setFilter` |
| Fly-through | `startPlay`, `tick`, `stopPlay`, `playCam`, `setSpeed` |

**Tile loading** is the least obvious part. The page registers two address types, `sat://` and `dem://`, and fetches tiles itself in two queues: "needed now" and "probably needed soon". `warm` loads the tiles for a place before the camera gets there, so it arrives sharp.

**`fly` replaces MapLibre's own `flyTo`**, because `flyTo` can end up underground when the terrain at the target has not loaded yet. Use `fly` for any new camera movement.

## State

There is no state library. State is a few variables inside the main function, plus classes on `<body>` that CSS uses to show and hide panels.

| Variable | Meaning |
|---|---|
| `active` | Number of the open stop, or `null` |
| `place`, `facList` | The open place, and the list it belongs to |
| `filter` | The chosen filter button |
| `accent` | Route colour |
| `play` | Fly-through state, or `null` when stopped |
| `shot` | Which photo is showing |
| `progKm`, `drawn`, `speed` | Route progress, how much of the line is drawn, fly-through speed |

| On `<body>` | Meaning |
|---|---|
| `intro` | Title screen is showing |
| `sel` | A card is open |
| `list` | Stop list is open (phones) |
| `playing` | Fly-through is running |
| `wide` | The map area is wider than tall |
| `data-z` | Zoom level: `far`, `mid` or `near`. Controls label detail |

Nothing is remembered between visits. The page uses no cookies or browser storage.

## Navigation and workflows

```mermaid
stateDiagram-v2
    [*] --> Title
    Title --> Overview: Begin route
    Overview --> StopCard: click a stop, or an arrow key
    Overview --> PlaceList: Fuel, Food or Stay
    PlaceList --> PlaceCard: first place opens by itself
    PlaceCard --> StopCard: click a stop heading
    StopCard --> PlaceList: click a category on the card
    StopCard --> Overview: close, or Esc
    PlaceCard --> Overview: close, or Esc
    Overview --> Playing: Play trip
    StopCard --> Playing: Play trip, starts from this stop
    Playing --> StopCard: reaches the finish, or pause
```

There are no page addresses or routes. Everything happens in one page. The [address options](03-development-guide.md#page-address-options) only set the starting view.

**Phones:** below 860 px, the stop list becomes a full-screen panel, the card moves to the bottom, and the colour dots, coordinates and zoom buttons are hidden.

## APIs and integrations

The project has no API of its own. It calls these:

| Service | Request | Code |
|---|---|---|
| Nominatim search | `GET /search?q=…&format=jsonv2&limit=1` | `geocode` |
| Nominatim reverse | `GET /reverse?lat=…&lon=…&zoom=14` | `cmd_places` |
| OSRM | `GET /route/v1/driving/{points}?overview=full&geometries=geojson` | `cmd_route` |
| Terrain tiles | `GET /terrarium/12/{x}/{y}.png` | `Dem.load` |
| Overpass | `POST /api/interpreter` with a query | `overpass` |
| Wikipedia | `GET /w/api.php?action=query&prop=extracts\|info` | `cmd_photos` |
| Commons | `GET /w/api.php?action=query&generator=search` or `geosearch` | `commons` |

The full list, including what the page loads, is in [External services](02-installation-and-setup.md#external-services).

## Authentication and authorization

There is none, by design. No accounts, sessions, keys or roles. Whoever has the HTML file can see all of it. Do not put private information in `trip.json`: names, home addresses and phone numbers would all be readable in the page.

## Security notes

- **Text safety.** Names, descriptions and map data go through `esc` before they enter the page. `cmd_build` also changes `<` to `\u003c` in the data, so it cannot break out of its `<script>` tag. Do the same for any new field.
- **Two gaps.** `meta.verb` and `meta.theme.accent` are *not* escaped, so HTML in them would run in the page. Check these two fields before building a `trip.json` that someone else wrote. See [P6](08-known-issues.md#page).
- **Third-party code.** MapLibre comes from unpkg without an integrity check. If unpkg were compromised, the page would run the changed code.
- **Photo and place data** comes from public wikis that anyone can edit.

## Data

File formats, fields and how the files relate: [5. Data reference](05-data-reference.md).
