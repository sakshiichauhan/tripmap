# 2. Installation and setup

Setup takes about five minutes. There are no packages to install and nothing to configure.

**How commands were checked.** The commands here were run in a fresh clone of this repository on 23 December 2026 (macOS 27.2, Python 3.15.2). Anything marked ⚠️ was not run, and the reason is given.

## What you need

| Tool | Needed for | Version | Required? |
|---|---|---|---|
| Git | Getting the code | Any recent (2.50.1 used) | Yes |
| Python | Running the engine | **3.12 or newer** (3.14.6 and 3.15.2 tested) | Yes, to build trips. Not needed to view them |
| A web browser with WebGL | Viewing a trip | Any modern browser | Yes |
| Internet access | Building trips, and loading map imagery | – | Yes |
| Chrome, Chromium, Edge or Brave | Photo contact sheets as images, and the `check` step | Brave tested | Optional |
| Node.js | Syntax-checking the page's JavaScript only | 24.11.1 used | Optional |
| Claude Code | Having an AI plan a trip for you | – | Optional |

The project was built and tested on macOS only. Linux and Windows are untested.

## Python version

Use Python 3.12 or newer. The original author's README says "Python 3.9 or newer", but that does not work with the code as it is:

1. **Syntax.** `cmd_photos` in `tripmap.py` uses a backslash inside an f-string expression. Python only allows that from version 3.12, so older versions stop with `SyntaxError: f-string expression part cannot include a backslash` before running anything, even `--help`. (Failure seen on 3.9.6. That 3.12 and 3.13 work follows from the language rule; they were not tested.)
2. **Security library.** The Python that ships with macOS (3.9.6 with LibreSSL 2.8.3) also cannot connect to the routing server. It fails with `SSLV3_ALERT_HANDSHAKE_FAILURE`.

## Step-by-step setup for a first-time clone

### Step 1. Get the code

```bash
git clone https://github.com/sakshiichauhan/tripmap.git
```

```bash
cd tripmap
```

Run every later command from this folder.

### Step 2. Look at a finished trip

You can do this before installing Python. Double-click `noida-gurugram/noida-to-gurugram.html` in your file manager, or on macOS:

```bash
open noida-gurugram/noida-to-gurugram.html
```

You should see a title screen reading "Noida to Gurugram". Click **Begin route**. If the map stays black, see [Troubleshooting](03-development-guide.md#troubleshooting).

### Step 3. Check your Python

```bash
python3 --version
```

If it prints 3.12 or higher, go to step 4. If not, install a newer one:

- **macOS with [Homebrew](https://brew.sh)** ⚠️ (Python was already installed on the test machine):

  ```bash
  brew install python
  ```

- **Any system** ⚠️: download an installer from [python.org/downloads](https://www.python.org/downloads/).

On macOS, `python3` may still point to the old system version after installing. Check the Homebrew one directly:

```bash
/opt/homebrew/bin/python3 --version
```

That path is for Apple Silicon Macs. On Intel Macs, Homebrew normally uses `/usr/local/bin/python3` ⚠️.

### Step 4. Set two shortcuts for this terminal window

The rest of the documentation uses these, so that commands stay short. Use the Python path that worked in step 3.

```bash
PY=/opt/homebrew/bin/python3
```

```bash
ENGINE=trip-map-skill/trip-map/scripts/tripmap.py
```

They last until you close the window.

### Step 5. Check that the engine starts

```bash
$PY $ENGINE --help
```

Expected first line:

```text
usage: tripmap.py [-h] [--out OUT] {route,places,photos,build,check,all} trip
```

### Step 6. Rebuild a page from the data in the repository

This needs no internet and takes under a second:

```bash
$PY $ENGINE build noida-gurugram/trip.json
```

Expected output, with your own path:

```text
Wrote /your/path/tripmap/noida-gurugram/noida-to-gurugram.html (145 KB): 6 stops, 6 with photos, 390 places
```

Git will now show the HTML file as changed. Only the "Built on" date is different. To undo it:

```bash
git restore noida-gurugram/noida-to-gurugram.html
```

**Setup is complete.** To build your own trip, continue with [Your first trip](03-development-guide.md#your-first-trip).

## Optional: install the Claude skill

With [Claude Code](https://claude.com/claude-code), you can ask for a trip in plain words and Claude writes `trip.json` for you. Copy the skill into your Claude folder:

```bash
mkdir -p ~/.claude/skills
```

```bash
cp -r trip-map-skill/trip-map ~/.claude/skills/
```

Then start Claude Code and ask, for example, "Make me a trip map from Delhi to Leh by bike."

This makes a **second copy** of the engine. Later changes in the repository do not reach it until you copy it again. If you have edited the installed copy, back it up first, because this command overwrites it.

## Optional: a Chrome-family browser

The engine looks for a browser in this order (function `chrome()` in `tripmap.py`):

1. The path in the `CHROME_PATH` environment variable
2. Google Chrome, Chromium, Microsoft Edge, then Brave in the macOS `/Applications` folder
3. `google-chrome`, `google-chrome-stable`, `chromium`, `chromium-browser`, `microsoft-edge` or `chrome` on your `PATH`

Without one, everything still works except two things: contact sheets are written as `.html` instead of `.png`, and `check` cannot take screenshots.

## Environment variables

There is no `.env` file, and the code would not read one. The engine reads exactly one variable, and it is optional:

| Variable | Purpose | Example value | Default |
|---|---|---|---|
| `CHROME_PATH` | Path to a Chrome-family browser in an unusual place | `/path/to/your/browser` | Not set: searches the places above |

Use it for a single command like this:

⚠️ Not run with a custom path:

```bash
CHROME_PATH="/path/to/your/browser" $PY $ENGINE check noida-gurugram/trip.json
```

**Secrets:** the project has none. No service it uses needs an API key, password or token. If you add one that does, keep the key out of git and out of the HTML file, because anyone who opens the page can read everything in it.

## Setup by component

| Component | Setup needed |
|---|---|
| Frontend (the page) | None. It is one HTML file. Libraries load from the internet when it opens. |
| Backend | There is no backend. |
| Mobile | There is no mobile app. The same page works on phones. |
| Database and migrations | There is no database. Data is in JSON files. |

## External services

All are free and need no account. They are shared public services, so the engine calls them slowly and saves every answer in `.cache/`. Please keep it that way.

**Called by the engine when you build a trip**

| Service | Address | Used by | Provides |
|---|---|---|---|
| Nominatim | `nominatim.openstreetmap.org` | `route`, `places` | Finding a stop by name; naming places between stops |
| OSRM demo server | `router.project-osrm.org` | `route` | The road route |
| AWS Terrain Tiles | `s3.amazonaws.com/elevation-tiles-prod` | `route` | Altitude |
| Overpass, five servers | `overpass.openstreetmap.fr`, `overpass-api.de`, `maps.mail.ru`, `overpass.private.coffee`, `overpass.kumi.systems` | `route` (tunnels), `places` | Pumps, food, stays and so on. If one fails, the next is tried |
| Wikipedia | `en.wikipedia.org` | `photos` | Short notes on each stop |
| Wikimedia Commons | `commons.wikimedia.org`, `thumb.wikimedia.org`, `upload.wikimedia.org` | `photos` | Photo candidates and small copies of them |

**Loaded by the page in the reader's browser**

| Service | Address | Provides |
|---|---|---|
| unpkg | `unpkg.com` | The MapLibre library. **The map cannot start without it** |
| Esri World Imagery | `server.arcgisonline.com`, `services.arcgisonline.com` | Satellite pictures |
| AWS Terrain Tiles | `s3.amazonaws.com`, `elevation-tiles-prod.s3.amazonaws.com` | 3D terrain |
| OpenFreeMap | `tiles.openfreemap.org` | Place names, minor roads, map lettering |
| Wikimedia | `thumb.wikimedia.org`, `upload.wikimedia.org` | Photos |
| Google Fonts | `fonts.googleapis.com`, `fonts.gstatic.com` | Fonts. Falls back to system fonts |
| Google Maps | `www.google.com/maps` | Only opened when someone clicks a link |

If you work behind a company firewall, these are the addresses to allow. For commercial or heavy use, read Esri's terms first; the original author recommends getting your own ArcGIS key.
