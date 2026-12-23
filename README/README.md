# Trip maps: project documentation

This project turns a trip written in one JSON file into an interactive 3D road-trip map, as a single HTML file. It holds the tool that builds the maps and two finished trips: Delhi to Leh, and Noida to Gurugram.

**There is very little to set up.** No packages, no database, no server, no login and no secret keys. You need Python 3.12 or newer to build trips, and only a browser to view them.

## Quick start

```bash
git clone https://github.com/sakshiichauhan/tripmap.git
```

```bash
cd tripmap
```

**See a finished trip:** double-click `noida-gurugram/noida-to-gurugram.html`, then click **Begin route**.

**Check that you can build one.** `python3 --version` must say 3.12 or higher.

```bash
python3 trip-map-skill/trip-map/scripts/tripmap.py build noida-gurugram/trip.json
```

It should answer with `Wrote … 6 stops, 6 with photos, 390 places`. If you see a `SyntaxError`, your Python is too old: see [Python version](02-installation-and-setup.md#python-version).

## Documents

| Read this | To |
|---|---|
| [1. Project overview](01-project-overview.md) | Learn what the project does, its features, technology and folders |
| [2. Installation and setup](02-installation-and-setup.md) | Set up a computer, step by step |
| [3. Development guide](03-development-guide.md) | Build your first trip, look up every command, debug and troubleshoot |
| [4. Architecture and code guide](04-architecture-and-code-guide.md) | Understand how the engine and the page work |
| [5. Data reference](05-data-reference.md) | Look up the JSON files and their fields |
| [6. Testing and deployment](06-testing-and-deployment.md) | Test a change and share a page |
| [7. Developer manual](07-developer-manual.md) | Add features, change code safely, follow the conventions |
| [8. Known issues](08-known-issues.md) | See known bugs, limits and pending work |

**New here?** Read 1, do 2, then build the example trip in 3. That takes about 30 minutes.

**Fixing a bug?** Look in 8 first, then use the function tables in 4.

**Changing a trip's text or stops?** [Which step to re-run](03-development-guide.md#which-step-to-re-run-after-a-change) is all you need.

## Words used in these documents

| Word | Meaning |
|---|---|
| Engine | The Python script, `tripmap.py` |
| Template | The page before trip data is added, `template.html` |
| Page | The finished HTML file for one trip |
| Stop | A place on the trip that you chose |
| Place | A pump, hotel, café and so on, found in OpenStreetMap |
| Skill | A folder of instructions and scripts that Claude can use |
| Contact sheet | A page of numbered photo candidates to choose from |

## How far to trust this

Written on 23 December 2026 from the code itself, at commit `23c7fe4`. Commands were run in a fresh clone on macOS 27.2 with Python 3.15.2. **Anything marked ⚠️ was not run**, and the reason is given next to it.

If you change the project, change the documents in the same commit. [This table](07-developer-manual.md#keeping-these-documents-correct) shows which one.
