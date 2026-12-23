# 1. Project overview

## What this project is

This repository holds interactive road-trip maps and the tool that builds them.

You describe a trip in one JSON file: the stops, the days and some short advice. A Python script then finds the real road, measures distance and altitude, collects petrol pumps, food and hotels from OpenStreetMap, fetches photo candidates, and writes **one HTML file**. Anyone can open that file in a browser. There is nothing to install, no account and no API key.

The repository contains:

| Part | What it is |
|---|---|
| `trip-map-skill/` | The tool: a Python script (the "engine") and an HTML page template. It is packaged as a [Claude skill](https://claude.com/claude-code), but the engine also runs on its own from a terminal. |
| `delhi-leh/` | A finished trip: Delhi to Leh by motorcycle. 963.1 km, 5 days, 23 stops, 1,185 mapped places. |
| `noida-gurugram/` | A finished trip: Noida to Gurugram by car. 45.9 km, 1 day, 6 stops, 390 mapped places. |

![The finished page: route, stops and altitude strip](../trip-map-skill/docs/overview.png)

## Features

Every feature below exists in the code and was seen working, unless the notes say otherwise.

### In the finished page

| Feature | How to reach it |
|---|---|
| Title screen with trip summary and warnings | Shown when the page opens |
| 3D satellite map with the road route | **Begin route** |
| Stop list grouped by day | Left panel (on phones, the **Stops** button) |
| Stop card: photos, why to stop, one tip, nearby places, distance to fuel | Click a stop in the list or on the map |
| Fuel, Food and Stay lists | Buttons along the top |
| Longest stretch without a petrol pump | **Fuel** button, and the altitude strip on long gaps |
| Altitude profile linked to the map | Bottom strip. Hover to read a value, click to fly there |
| Play Trip: a fly-through at 1×, 2× or 4× | **Play trip** button or the space bar |
| Photo viewer with author and licence | Click a photo on a card |
| Route colour: white, gold or green | Colour dots at the top right (hidden on phones) |
| Links to Google Maps, for the whole route or one leg | Bottom of the stop list, and on each card |

### In the engine

| Feature | Command |
|---|---|
| Find stops, route by road, measure distance and altitude | `route` |
| Collect pumps, food, stays, ATMs, medical, repair shops and sights | `places` |
| Collect Wikipedia notes and photo candidates | `photos` |
| Write the HTML page | `build` |
| Open the page in a hidden browser and take two screenshots | `check` |
| Run `route`, `places`, `photos` and `build` in one go | `all` |

## Architecture in one picture

There is no server. The engine runs on your computer when you build a trip, and the page runs in the reader's browser.

```mermaid
flowchart LR
    subgraph build["Build time: your computer"]
        TJ["trip.json<br/>(written by a person or by Claude)"] --> E["tripmap.py"]
        TPL["template.html"] --> E
        E <--> C[(".cache/<br/>saved downloads")]
        E --> B["build/<br/>route.json, places.json, photos.json"]
        B --> E
        E --> H["one HTML file"]
    end
    subgraph net1["Services the engine calls"]
        N["Nominatim: place lookup"]
        O["OSRM: road route"]
        D["AWS terrain tiles: altitude"]
        V["Overpass: pumps, food, stays"]
        W["Wikipedia and Wikimedia Commons"]
    end
    E --> net1
    subgraph view["View time: the reader's browser"]
        H --> M["MapLibre map"]
        M --> S["Esri imagery, terrain tiles,<br/>OpenFreeMap labels, fonts, photos"]
    end
```

More detail: [4. Architecture and code guide](04-architecture-and-code-guide.md).

## Tech stack

| Layer | Technology | Version | Where it is set |
|---|---|---|---|
| Engine | Python, standard library only | 3.12 or newer ([why](02-installation-and-setup.md#python-version)) | `trip-map-skill/trip-map/scripts/tripmap.py` |
| Page | Plain HTML, CSS and JavaScript in one file. No framework, no bundler | – | `trip-map-skill/trip-map/assets/template.html` |
| Map library | MapLibre GL JS, loaded from unpkg | 5.24.1 | `<link>` and `<script>` tags in `template.html` |
| Fonts | Barlow and Barlow Semi Condensed, from Google Fonts | – | `<link>` tag in `template.html` |
| Data storage | JSON files on disk | – | Each trip's `trip.json` and `build/` |
| Optional | A Chrome-family browser, for contact sheets and screenshots | Any recent | Found by `chrome()` in `tripmap.py` |
| Optional | Claude Code, to have an AI plan the trip and write `trip.json` | – | `trip-map-skill/trip-map/SKILL.md` |

There is no `requirements.txt`, `package.json` or lock file in the repository because there are no packages to install.

## What this project does not have

New developers often look for these. They do not exist here, so no document describes how to set them up:

| Not present | What happens instead |
|---|---|
| Backend or API server | The engine is a command-line script. The page is a static file. |
| API routes | None. The engine and page only *call* public services. |
| Database, migrations | JSON files. See [5. Data reference](05-data-reference.md). |
| Login, users, permissions | None. Anyone with the HTML file can view it. |
| Mobile app | The same page adapts to screens narrower than 860 px. |
| `.env` file or secrets | None are read. One optional variable exists: `CHROME_PATH`. |
| Package manager, bundler | Nothing to install or compile. |
| Linter, formatter, type checker | Not configured. |
| Automated tests, CI/CD | None. One AI-graded evaluation case exists. See [6. Testing and deployment](06-testing-and-deployment.md). |

## Repository structure

```text
tripmap/
├── .gitignore                    Keeps .cache/ and system files out of git
├── README/                       This documentation
├── trip-map-skill/               The tool. An unmodified copy of ashmitmittal/trip-map-skill
│   ├── README.md                 The original author's introduction
│   ├── LICENSE                   MIT
│   ├── docs/                     Two screenshots
│   └── trip-map/                 The skill itself: this folder is what gets installed
│       ├── SKILL.md              Instructions Claude follows to plan and build a trip
│       ├── scripts/tripmap.py    The engine (883 lines)
│       ├── assets/template.html  The page (1,342 lines: CSS, HTML and JavaScript)
│       ├── references/trip-format.md   Every field of trip.json
│       ├── examples/delhi-leh.json     A full 23-stop example
│       └── evals/                One AI-graded test case
├── delhi-leh/                    A trip
│   ├── trip.json                 SOURCE: the file you edit
│   ├── delhi-to-leh.html         OUTPUT: the finished page
│   ├── build/                    OUTPUT of each step
│   │   ├── route.json            Road line, distances, altitude
│   │   ├── places.json           Pumps, food, stays and so on
│   │   ├── photos.json           Photo candidates and Wikipedia notes
│   │   ├── wiki.md               The Wikipedia notes, readable
│   │   ├── contact-N.html        Sheets of numbered photo candidates
│   │   └── thumbs/               Small copies of the candidates
│   └── .cache/                   Saved downloads. Not in git; created when you run a step
└── noida-gurugram/               A second trip, same layout
```

**The rule to remember:** in a trip folder, `trip.json` is the source. Everything else is generated from it. Never edit the finished HTML by hand, because the next `build` overwrites it.

## Credits and licences

- `trip-map-skill/` is by Ashmit Mittal, MIT licence ([LICENSE](../trip-map-skill/LICENSE)). The copy here matches upstream commit `0ceca06` of 21 November 2026.
- The rest of this repository has no licence file yet. That is a decision for the repository owner.
- Map data © OpenStreetMap contributors. Imagery © Esri, Maxar, Earthstar Geographics. Terrain: Mapzen, on AWS Open Data.
- Photos come from Wikimedia Commons. Each keeps its own licence, shown on the page.
