# 3. Development guide

All commands run from the repository's top folder and use the two shortcuts from [setup step 4](02-installation-and-setup.md#step-4-set-two-shortcuts-for-this-terminal-window):

```bash
PY=/opt/homebrew/bin/python3
```

```bash
ENGINE=trip-map-skill/trip-map/scripts/tripmap.py
```

✅ means the command was run in a fresh clone on 23 December 2026. ⚠️ means it was not.

## How the work flows

```mermaid
flowchart LR
    A["Edit trip.json"] --> R["route"] --> P["places"] --> B["build"] --> C["check"]
    R --> F["photos"] --> K["Look at the photos,<br/>set photo_picks"] --> B
```

`places` and `photos` both need `route` first, but not each other. Every step saves its downloads in the trip's `.cache/` folder, so running it again is quick.

## All commands

Usage: `$PY $ENGINE <command> <path to trip.json> [--out <file>]`

| Command | What it does | Needs | Writes | Time measured |
|---|---|---|---|---|
| `route` ✅ | Finds stops, routes by road, measures distance and altitude | Internet | `build/route.json` | 7–13 s |
| `places` ✅ | Collects pumps, food, stays, ATMs, medical, repair, sights | `route`, internet | `build/places.json` | 2 s (minutes if servers are busy) |
| `photos` ✅ | Collects Wikipedia notes and photo candidates | Internet. Run `route` first so it can also search by location | `build/photos.json`, `wiki.md`, `contact-N`, `thumbs/` | 53 s for 3 stops, 123 s for 6 |
| `build` ✅ | Writes the HTML page | `route`. Uses places and photos if present | `<title>.html` next to `trip.json` | Under 1 s, no internet |
| `check` ✅ | Opens the page in a hidden browser, takes two screenshots, reports page errors | `build`, a Chrome-family browser, internet | `build/check-overview.png`, `build/check-stop.png` | Seconds, up to 45 s per picture |
| `all` ✅ | `route`, `places`, `photos`, `build` in order. Does not run `check` | Internet | Everything above | Sum of the steps |

`--out` changes where `build` writes the page, and which page `check` opens. The other commands ignore it.

Times are for the two small city trips. The first run of a long trip takes much longer.

Exit codes: `0` for success, `1` for an error the engine explains, `2` for a mistyped command. Missing photos, missing places, page errors and a missing browser are reported in the output but still exit with `0`, so always read the output.

### Commands that do not exist

There is no install, dev server, lint, format, type-check or test command, because none is configured. The closest useful checks are:

| Purpose | Command |
|---|---|
| Python syntax ✅ | `$PY -m py_compile $ENGINE` |
| JavaScript syntax ✅ | See [Syntax checks](06-testing-and-deployment.md#1-syntax-checks) |

## Your first trip

This was run from start to finish while writing this guide.

**1. Make a folder**

```bash
mkdir my-first-trip
```

**2. Create `my-first-trip/trip.json`** with this content:

```json
{
  "meta": {
    "title": "My first trip",
    "eyebrow": "City drive · Car",
    "verb": "driving",
    "region": "Delhi, India",
    "country": "in",
    "summary": "{km} km across south Delhi with {stops} stops."
  },
  "days": [
    {"n": 1, "from": "Noida", "to": "Gurugram", "pace_kmh": 24, "note": "Leave after the morning rush."}
  ],
  "stops": [
    {"name": "Noida Sector 18", "type": "start", "day": 1, "q": "Sector 18, Noida",
     "why": "Easy meeting point with parking.", "tip": "Check the traffic before you leave.", "has": ["fuel", "food"]},
    {"name": "Qutub Minar", "type": "view", "day": 1, "q": "Qutub Minar, Delhi",
     "why": "A medieval tower and the ruins around it.", "tip": "Check the opening hours.", "has": ["food"]},
    {"name": "DLF Cyber Hub", "type": "finish", "day": 1, "q": "DLF Cyber Hub, Gurugram",
     "why": "Many restaurants in one place.", "tip": "Look up parking first.", "has": ["food", "atm"]}
  ]
}
```

**3. Find the route**

```bash
$PY $ENGINE route my-first-trip/trip.json
```

```text
 #  stop                      km     alt  off-road  found as
 1  Noida Sector 18             0.0    200     0.0    Sector 18, Noida, Dadri, Gautam Buddha Nagar, Uttar Pradesh,
 2  Qutub Minar                19.4    250     0.1    Qutb Minar, Kalka Das Marg, Mehrauli, South, Delhi, South De
 3  DLF Cyber Hub              36.5    230     0.1    DLF Cyber Hub, Sector 25A, Gurgaon, Haryana, India
```

Read this table every time. "found as" is what the lookup matched, and a place with the same name in another town is a common mistake.

**4. Collect places**

```bash
$PY $ENGINE places my-first-trip/trip.json
```

**5. Collect photos**

```bash
$PY $ENGINE photos my-first-trip/trip.json
```

Open `my-first-trip/build/contact-1.png` (or `contact-1.html` if you have no Chrome-family browser). Choose good photos and add their numbers to each stop, best first: `"photo_picks": [3, 0]`. Use `[]` for no photo.

**6. Build the page**

```bash
$PY $ENGINE build my-first-trip/trip.json
```

It writes `my-first-trip/my-first-trip.html`. It also lists stops whose photos you have not reviewed and stops without an `about` line. The page works anyway.

**7. Check it**

```bash
$PY $ENGINE check my-first-trip/trip.json
```

Look at both screenshots in `my-first-trip/build/`. Then open the page itself.

Every field of `trip.json` is described in [trip-format.md](../trip-map-skill/trip-map/references/trip-format.md).

## Which step to re-run after a change

| You changed | Run |
|---|---|
| Text: `why`, `tip`, `about`, `has`, `meta`, `note`, `pace_kmh` | `build` |
| `photo_picks` | `build` |
| `photo_query` or `wiki` | `photos`, then look and re-pick, then `build` |
| Added, removed, renamed or reordered stops | `route`, `places`, `photos`, `build` |
| `lat`, `lng`, `q`, `via`, `refine`, `km_hint` or `route_anchors` | `route`, `places`, `build`. **The engine does not warn you if you forget `route`** |
| `template.html` | `build` for every trip |
| `tripmap.py` | The step you changed, then `build` |

## Running each part on its own

**The engine.** Each command above runs independently, using the files that earlier steps left in `build/`.

**The page.** Open the HTML file directly, or serve the folder ✅:

```bash
$PY -m http.server 8000 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8000/noida-gurugram/noida-to-gurugram.html`. Stop the server with Ctrl+C. A server is only needed for tools that refuse to open local files, or to test from a phone, which also needs a different `--bind` address.

**The skill.** Install it ([how](02-installation-and-setup.md#optional-install-the-claude-skill)) and ask Claude Code for a trip.

### Page address options

Add these to the end of the page's address. All were tested ✅.

| Option | Effect |
|---|---|
| `?skip` | Skip the title screen |
| `?stop=3` | Open at stop 3 (counted from 1) |
| `?play` | Start the fly-through |
| `?speed=4` | Set the fly-through speed. Use 1, 2 or 4 |
| `?accent=gold` | Route colour: `mono`, `gold`, `green`, or `theme` if the trip sets one |
| `?still` | Turn off the slow camera drift. Useful for screenshots |

Join several with `&`: `?skip&still&accent=gold`.

### Keyboard shortcuts

| Key | Action |
|---|---|
| Enter or Space on the title screen | Begin |
| → and ← | Next and previous stop, place or photo |
| Space | Play or pause |
| 1, 2, 4 | Speed |
| Esc | Close the photo, or go back to the overview |

## Debugging

### The page

Open the browser's developer tools (F12, or Option+Command+I on a Mac). The page leaves these values for you in the console:

| Value | Meaning |
|---|---|
| `__errors` | List of JavaScript errors since the page opened |
| `__map` | The MapLibre map. Try `__map.getZoom()` |
| `__ready` | `true` once the map has first finished drawing |
| `__landed` | `true` when the camera has finished flying |
| `__tiles()` | How many map tiles are saved, waiting and loading |

To see the trip data inside a page:

```js
JSON.parse(document.getElementById('trip').textContent)
```

`check` prints anything in `__errors` as `PAGE ERRORS:`.

### The engine

It prints what it is doing and has no debug mode. Useful places to look:

- **`build/*.json`**: the result of each step. Read one with `$PY -m json.tool my-first-trip/build/route.json`.
- **`.cache/`**: every raw reply from every service. The start of the file name tells you the source:

| File starts with | From |
|---|---|
| `geo_`, `rev_` | Nominatim: finding a place, naming a position |
| `osrm_` | Road route |
| `dem_` | Terrain tile |
| `ovp_` | Overpass |
| `wiki_` | Wikipedia |
| `cm_s_`, `cm_g_` | Wikimedia Commons: text search, search by location |
| `th_` | Photo thumbnail |

To call one engine function from Python ✅:

```bash
$PY - <<'EOF'
import importlib.util
s = importlib.util.spec_from_file_location("tripmap", "trip-map-skill/trip-map/scripts/tripmap.py")
tm = importlib.util.module_from_spec(s); s.loader.exec_module(tm)
print(tm.hav([0, 0], [0, 1]))   # one degree of latitude: about 111.195 km
EOF
```

## Troubleshooting

### Starting the engine

| What you see | Cause | Fix |
|---|---|---|
| `SyntaxError: f-string expression part cannot include a backslash` | Python older than 3.12 | Use a newer one. See [Python version](02-installation-and-setup.md#python-version) |
| `SSLV3_ALERT_HANDSHAKE_FAILURE` | macOS system Python | Use Homebrew Python |
| `command not found` or `permission denied` right after `$PY` | The shortcuts are not set in this window | Repeat [setup step 4](02-installation-and-setup.md#step-4-set-two-shortcuts-for-this-terminal-window) |

### Messages from the engine

| Message | Fix |
|---|---|
| `trip.json is not valid JSON` | Look at the line and column it names. Usually a missing or extra comma |
| `has type 'hotel'; use one of start, finish, ...` | Use a listed type. A hotel is `stay` |
| `has day 2, which is not in days[]` | Add that day, or correct the stop's `day` |
| `day 1 needs pace_kmh` | Add an average speed to the day |
| `run the route step first` | Run `route` |
| `the stop list changed since the route step` | Run `route` again |
| `could not find these stops on the map` | Give the stop a shorter `q`, such as `"Qutub Minar, Delhi"`, or `lat` and `lng` |
| `the routing server did not return a road route` | Wait a minute and retry. If it repeats, a stop may be away from any road |
| `<-- far from the route` | The stop was found in the wrong place, or cannot be reached by car. Use `"via": false` for something only seen from the road |
| `<-- out of order` | Reorder the stops. On a round trip, set `km_hint` on the finish |
| `MISSING (the servers did not answer)` | Run `places` again later |
| A Python error ending in `JSONDecodeError` | A saved download is damaged, usually because a run was interrupted. Delete that trip's `.cache/` folder and run the step again |
| `CANDIDATES CHANGED for: ...` | The photo numbers moved. Look at the contact sheets and re-pick |

### `photos 0` for a well-known place

The photo service was probably busy. It sends "too busy" as a normal reply, and the engine saves that reply as if it were an answer, so running `photos` again does not help. This happened while testing this guide.

Remove the saved errors, then retry ✅:

```bash
find my-first-trip/.cache -name '*.json' -exec grep -qE '^\{"error"' {} \; -print -delete
```

```bash
$PY $ENGINE photos my-first-trip/trip.json
```

This only deletes saved error replies. You may need to repeat it if the service is still busy.

### The page

| What you see | Cause | Fix |
|---|---|---|
| Black map, but the panels show | Map imagery is blocked or slow | Check your connection and firewall against the [service list](02-installation-and-setup.md#external-services) |
| **Begin route** does nothing, with no message | The MapLibre library did not load | Check that `unpkg.com` is reachable |
| Buttons stop working after an early click | **Play trip** was clicked before the map was ready | Reload the page |
| The word "undefined" | A text field is missing in `trip.json` | Always set `eyebrow`, `note`, `why`, `tip`, `from` and `to` |
| Altitude spike in the mountains | The road goes through a tunnel, and a stop sits inside it | Set `"via": false` on that stop, then run `route`, `places`, `build` |
| Stop list squeezed to a thin strip | Long `notice` texts on a short screen | Shorten the notices |
| Photos missing | Offline, or the photo was removed from Commons | Reconnect, or re-run `photos` and re-pick |

More causes and their status: [8. Known issues](08-known-issues.md).

### Start again from nothing

Everything except `trip.json` can be rebuilt. Keep a copy or a git commit first: photo candidates can come back in a different order, and then `photo_picks` point at the wrong pictures.

```bash
rm -rf my-first-trip/.cache my-first-trip/build
```

```bash
$PY $ENGINE all my-first-trip/trip.json
```
