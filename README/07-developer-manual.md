# 7. Developer manual

## Ground rules

1. **`trip.json` is the source.** Never hand-edit the finished HTML or files in `build/`.
2. **Do not edit the engine or template for one trip.** Changes there affect every trip.
3. **Be gentle with the public services.** Keep the pauses and the saved downloads.
4. **Do not invent facts in a trip.** People may drive on what the page says. If something is reported but not confirmed, write it that way.
5. **`trip-map-skill/` is a copy of someone else's project.** It is unmodified today. See [Changing the copied skill](#changing-the-copied-skill) before you edit it.

## Coding conventions

No linter or style guide is configured. These are the habits visible in the code. Follow them so changes fit in.

### Python (`tripmap.py`)

- Standard library only. "No packages to install" is a promise the project makes.
- One file. Commands are named `cmd_<name>` and take `ctx`.
- Print with `log()`. Stop with `die("what is wrong and what to do")`. Error messages always say how to fix the problem.
- Call services through `api()` or `overpass()`, never directly.
- Positions are `[longitude, latitude]`. Distances are in km, altitudes in metres.
- Double quotes, four spaces, long lines allowed, no type hints. Comments are rare and explain *why*.

### JavaScript, HTML and CSS (`template.html`)

- Plain JavaScript in one function. No framework, no build step.
- Two spaces, single quotes, semicolons.
- **Put every piece of data through `esc()`** when building HTML.
- Colours come from the variables in `:root`. Use `var(--accent)`, not a fixed colour.
- Show and hide panels with classes on `<body>`.
- Move the camera with `fly()`, not MapLibre's `flyTo`.
- Call `stopPlay()` before anything that takes over the camera.

### Trip text

`SKILL.md` has the writing rules, under "Writing for the page". In short: short, concrete and honest.

## How to add things

The recipes for a field, a place category and a command were tested on a throwaway copy of the project.

### Add a trip

Follow [Your first trip](03-development-guide.md#your-first-trip). Use a new folder at the top level, named like the existing ones: `start-end`.

### Add a stop to a trip

1. Add it to `stops` in `trip.json`, in travel order, with all of `name`, `type`, `day`, `why`, `tip` and `has`.
2. Run `route` and check the "found as" column.
3. Run `places` and `photos`. Pick photos.
4. Run `build` and `check`.

If the stop is only seen from the road, or sits inside a tunnel, add `"via": false`.

### Add a field to stops

New fields in `trip.json` reach the page by themselves. You only need to show them. Example: a `parking` note on the stop card.

1. In `template.html`, find `renderCard`. After the "Good to know" line, add:

   ```js
   ${s.parking ? `<div class="sec"><div class="cap">Parking</div><p>${esc(s.parking)}</p></div>` : ''}
   ```

2. Add `"parking": "Paid lot beside the gate."` to a stop, and run `build`.
3. Describe the field in `references/trip-format.md`.

Always check that the field exists, as above. Otherwise older trips show "undefined".

### Add a place category

Example: electric car chargers. The word `charging` must be spelled the same everywhere.

In `tripmap.py`:

1. `KIND`: add `("amenity", "charging_station"): ("charging", "EV charger"),`
2. `NEAR_Q`: add `|charging_station` to the `amenity` list.

In `template.html`:

3. `CATS`: add `'charging'` at the **end**, and `'EV charging'` at the end of `PCAT`. The two lists must stay in the same order.
4. `HERE` and `NEAR`: add `['charging', 'Charging']`.

That puts the category on stop cards. To also give it a button and a list along the top, like Fuel:

5. `FAC`: add `charging: ['charger', 'chargers']`
6. `FILTERS`: add `['charging', 'Charging', s => stopHas(s, 'charging')],`
7. `FLAB`: add `charging: ['Charging stop', 'chargers']`
8. `TYPE`: add `charging: {label: 'Charging stop', icon: 'M9 1.5 3.5 9H8l-1 5.5L12.5 7H8z'}`. **Without this the page fails** with `Cannot read properties of undefined (reading 'icon')`.

Then run `places` and `build` for each trip. Categories from the `amenity` and `tourism` lists are collected near stops and along remote stretches. Those from the `shop` list are collected near stops only. Petrol pumps are the only thing collected along the whole road.

### Add a stop type

1. `TYPES` in `tripmap.py`
2. `TYPE` in `template.html`, with a label and an icon path drawn on a 16 × 16 grid
3. The `type` row in `trip-format.md`
4. Optional: a CSS rule `.mk.t-<type> .dot` for a different marker shape

### Add an engine command

1. Write `def cmd_info(ctx):` above `main`. Start with `r, line = need_route(ctx)` if it needs the route.
2. Add `"info"` to `choices` in `main`.
3. Add `if a.command == "info": cmd_info(ctx)`.
4. Add it to the table in [All commands](03-development-guide.md#all-commands), and to `SKILL.md` if Claude should use it.

### Add an outside service

1. Call it through `api(ctx, "<prefix>_<hash>.json", url, pause=…)`. Choose an unused file prefix, and a pause that respects the service's rules.
2. **Check the reply for an error before using it.** `api` saves any valid JSON, including error messages sent with a success code. This is the cause of the [`photos 0`](08-known-issues.md#engine) problem.
3. Handle `None`, which means the request failed.
4. Add it to [External services](02-installation-and-setup.md#external-services), and give credit in the page footer if its terms ask for it.

Avoid services that need a key. If the page itself used one, everyone could read it.

### Add a panel or screen to the page

There is only one page, so a "screen" is a panel that is shown or hidden.

1. Add an empty container next to the others, below `<body>`: `<section id="mypanel"></section>`
2. Style it with `position: fixed`. The existing layers run from 1 (map shading) to 20 (photo viewer).
3. Fill it with a function that sets `innerHTML`, using `esc()`.
4. Show it with a class: `body.mypanel #mypanel { ... }`
5. Add one click listener to the container, as `#rail`, `#bar` and `#card` do.
6. Close it on Esc, in the `keydown` listener.
7. Set its layout for phones in the `@media (max-width:860px)` block.

## Changing existing behaviour safely

1. **Commit first**, so you can go back.
2. **Find every use** before renaming or changing something:

   ```bash
   grep -n "place_totals" -r trip-map-skill/trip-map
   ```

3. **Think of both sides.** The engine writes what the page reads. If you rename a field in `route.json`, `places.json` or the page data, change both files and rebuild every trip.
4. **Save a "before" copy, then compare**:

   ```bash
   $PY $ENGINE build delhi-leh/trip.json --out /tmp/before.html
   ```

   Make your change, build again to `/tmp/after.html`, and compare the two in the browser.
5. **Test both trips.** They differ in useful ways: one is a long mountain trip with days and passes, the other a short flat city drive.
6. Run the [checks for your change](06-testing-and-deployment.md#which-checks-to-run).

Things that are easy to break:

| If you touch | Watch out for |
|---|---|
| The order of `stops` | `places.json` refers to stops by position. Run `places` again |
| A stop's `name` | `photos.json` refers to stops by name. Run `photos` again |
| `photos` or `photo_query` | The numbers in `photo_picks` may point at different pictures |
| Overpass or Commons queries | File names in `.cache/` depend on the query text, so everything downloads again |
| `CATS` | The map uses positions in this list. Only add at the end |
| `/960px-` in photo addresses | The page swaps it for 250 px and 1280 px versions, and the engine for 330 px |

## Changing the copied skill

`trip-map-skill/` matches [ashmitmittal/trip-map-skill](https://github.com/ashmitmittal/trip-map-skill) at commit `0ceca06`. It is a plain copy, not a git submodule, so updates do not arrive by themselves.

See whether the original has changed since:

```bash
git clone https://github.com/ashmitmittal/trip-map-skill.git /tmp/upstream
```

```bash
diff -rq trip-map-skill /tmp/upstream --exclude=.git --exclude=__pycache__
```

No output means they are the same.

The licence (MIT) allows changes, as long as the `LICENSE` file stays. Once you do change something here, note it in [Known issues](08-known-issues.md), because updating from the original will then need a careful merge. Consider offering fixes to the original project too.

## Git workflow

**Today:** one branch, `main`, with no branch rules, templates or contribution guide.

**Suggested** from here on. This is a proposal, not an existing rule:

1. Update your copy: `git pull`
2. Make a branch: `git switch -c trip/jaipur-udaipur`. Use `trip/`, `fix/`, `feature/` or `docs/`
3. Make one kind of change per branch. Keep trip content separate from engine changes
4. Run the checks
5. Look at what you are about to commit: `git status` and `git diff --stat`
6. Commit with a short message that says what changed and why
7. Push the branch and open a pull request into `main`

In the pull request, say what changed, which checks you ran, and include a `check` screenshot if the page looks different.

**Never commit** `.cache/`, private addresses or phone numbers, or keys of any kind. The repository is public, and git keeps history even after you delete a file.

## Keeping these documents correct

Update the documents in the same commit as the change:

| You changed | Update |
|---|---|
| A command, option or message | [3. Development guide](03-development-guide.md) |
| Python version, a tool, an environment variable, an outside service | [2. Installation and setup](02-installation-and-setup.md) |
| A function's job, a page container, the state variables | [4. Architecture](04-architecture-and-code-guide.md) |
| A field in any JSON file | [5. Data reference](05-data-reference.md), and `trip-format.md` for `trip.json` |
| Tests, CI, hosting | [6. Testing and deployment](06-testing-and-deployment.md) |
| Conventions, recipes, git workflow | This document |
| A bug found or fixed | [8. Known issues](08-known-issues.md) |
| A trip added or removed, folder layout | [1. Project overview](01-project-overview.md) |

If you re-run a command from the docs and it behaves differently, fix the document, and remove the ⚠️ from anything you have now verified.
