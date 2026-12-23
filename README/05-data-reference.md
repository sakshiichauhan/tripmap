# 5. Data reference

The project has no database. Each trip is a folder of JSON files. This page plays the part a schema document would play elsewhere.

## How the files relate

```mermaid
erDiagram
    TRIP_JSON ||--|| ROUTE_JSON : "route"
    TRIP_JSON ||--o| PHOTOS_JSON : "photos"
    ROUTE_JSON ||--o| PLACES_JSON : "places"
    TRIP_JSON ||--|{ DAY : has
    TRIP_JSON ||--|{ STOP : has
    DAY ||--|{ STOP : "stop.day = day.n"
    STOP ||--o{ PLACE : "place.s = stop position"
    STOP ||--o{ PHOTO : "matched by stop name"
    PLACES_JSON ||--o{ PLACE : contains
    PHOTOS_JSON ||--o{ PHOTO : contains
```

There are two kinds of link, and mixing them up causes most data bugs:

| Link | Uses | Breaks when |
|---|---|---|
| Place to stop | The stop's position in the list, counted from 0 (`place.s`) | You reorder stops without running `places` again |
| Photo to stop | The stop's name | You rename a stop, or two stops share a name |

The engine compares stop names to notice an outdated `route.json`. It does not check that `places.json` or `photos.json` are up to date.

## `trip.json`: the file you write

The full field list, with examples, is in [trip-format.md](../trip-map-skill/trip-map/references/trip-format.md). It is not repeated here. In short:

| Section | Contents |
|---|---|
| `meta` | Title, labels, region, summary, notices, colour |
| `days` | One entry per day, with an average speed |
| `stops` | Stops in travel order |
| `route_anchors` | Rarely needed: points the road must pass through |

### What is really checked

The engine refuses to run only when one of these is wrong:

- `meta`, `days` or `stops` is missing
- `meta.title` is missing
- There are fewer than two stops
- A stop has no `name`, has an unknown `type`, or has a `day` that is not in `days`
- A day has no `pace_kmh`, or no stops

Everything else passes without a warning. **If `eyebrow`, `note`, `why`, `tip`, `from` or `to` is missing, the page shows the word "undefined"**, although `trip-format.md` calls the first two optional. Always fill them in.

Fields the engine does not know are copied into the page data unchanged. That makes new fields easy to add. See [Add a field](07-developer-manual.md#add-a-field-to-stops).

## `build/route.json`

| Field | Type | Meaning |
|---|---|---|
| `stops` | list | For each stop: `name`, `km` from the start, `alt` in metres (nearest 10), `pos` as `[longitude, latitude]` |
| `total_km` | number | Road length |
| `line` | list of whole numbers | The road, packed small. See below |
| `profile` | list of whole numbers | Altitude in metres at regular steps |
| `profile_step_km` | number | Distance between profile values: 0.1, 0.2 or 0.5 |
| `tunnels` | list of pairs | Start and end km of tunnels longer than 0.8 km. The page does not use it |

**Unpacking `line`.** Values alternate longitude and latitude, multiplied by 100,000. Each pair is the *change* from the previous point:

```python
x = y = 0
points = []
for i in range(0, len(line), 2):
    x += line[i]
    y += line[i + 1]
    points.append([x / 1e5, y / 1e5])   # [longitude, latitude]
```

Positions are always `[longitude, latitude]`, except in `trip.json`, which uses named `lat` and `lng`.

## `build/places.json`

| Field | Meaning |
|---|---|
| `items` | The places, sorted by `km` |
| `totals` | How many were found before the limit of 60, keyed `"stop:category"`. `"4:food": 159` means 159 at the fifth stop |
| `missing` | Requests that failed. Empty means complete |

Each item uses short keys to keep the page small:

| Key | Meaning | Always there? |
|---|---|---|
| `c` | Category: `fuel`, `food`, `stay`, `atm`, `medical`, `repair`, `sight` | Yes |
| `n` | Name. Empty if the map has none, or it is not in Latin letters | Yes |
| `k` | Kind, such as `Hotel` or `Cafe` | Yes |
| `p` | Position `[longitude, latitude]` | Yes |
| `km` | Distance from the start | Yes |
| `off` | Distance from the road, km | Yes |
| `s` | Position of the nearest stop, or `-1` if it lies between stops | Yes |
| `d` | Distance to the nearest stop, km | Yes |
| `b` | Brand | No |
| `h`, `t`, `w` | Opening hours, phone, website | No |
| `a` | Village name, for places between stops | No |

## `build/photos.json`

One entry per stop, keyed by the stop's **name**:

| Field | Meaning |
|---|---|
| `wiki` | `title`, `text` and `url` of the Wikipedia article, or `null` |
| `photos` | Up to 10 candidates. `photo_picks` in `trip.json` are positions in this list, counted from 0 |

| Photo key | Meaning |
|---|---|
| `file` | File name on Commons |
| `u` | Image address, 960 px wide |
| `p` | Page on Commons |
| `w` | Original width |
| `by`, `lic` | Author and licence, shown on the page |
| `cap` | Description |
| `t` | Thumbnail in `build/thumbs/` |

## Data inside the finished page

`cmd_build` starts from `trip.json` and changes this:

| Change | Detail |
|---|---|
| Added to each stop | `km`, `alt`, `pos`, `img` (the picked photos), `more` (Wikipedia address) |
| Removed from each stop | `lat`, `lng`, `q`, `wiki`, `photo_query`, `photo_picks`, `refine`, `km_hint`, `via` |
| Added at the top level | `total_km`, `line`, `profile`, `profile_step_km`, `tunnels`, `places`, `place_totals` |
| Added to `meta` | `checked`: today's date, unless you set it |

Read it from any finished page:

```bash
$PY - <<'EOF'
import json, re
page = open("noida-gurugram/noida-to-gurugram.html").read()
trip = json.loads(re.search(r'<script id="trip" type="application/json">(.*?)</script>', page, re.S)[1])
print(trip["meta"]["title"], trip["total_km"], "km,", len(trip["places"]), "places")
EOF
```

```text
Noida to Gurugram 45.9 km, 390 places
```

## What is in git

| Path | In git? | Why |
|---|---|---|
| `trip.json` | Yes | The source |
| `<title>.html` | Yes | So people can open a trip without building it |
| `build/` | Yes | So `build` works right after cloning, and `photo_picks` keep matching |
| `.cache/` | No | Large, and downloaded again when needed |
| `build/check-*.png`, `build/contact-*.png` | Not ignored, but not added so far | They appear when you run `check` or `photos` with a browser installed. Leave them out of commits unless you want them |
