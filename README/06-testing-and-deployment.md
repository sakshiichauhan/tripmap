# 6. Testing and deployment

## What exists today

| Kind | Status |
|---|---|
| Unit tests | None |
| Integration tests | None |
| End-to-end tests | None automated. The `check` command takes screenshots for a person to look at |
| AI-graded evaluation | One case, in `trip-map-skill/trip-map/evals/` |
| CI/CD | None. There is no `.github/` folder |

Until real tests exist, use the checks below. Each one was run while writing this guide. They need no test framework.

Set the two shortcuts from [setup step 4](02-installation-and-setup.md#step-4-set-two-shortcuts-for-this-terminal-window) first.

## Test environment

A test environment is just a second clone, so your own trips stay untouched:

```bash
git clone https://github.com/sakshiichauhan/tripmap.git tripmap-test
```

Checks 1 to 4 need no internet and take seconds. Checks 5 and 6 call real public services, so run them only when you changed something they cover.

## Checks

### 1. Syntax checks

The engine:

```bash
$PY -m py_compile $ENGINE && echo "Python OK"
```

The page's JavaScript (needs Node.js):

```bash
$PY -c 'import re; print(re.findall(r"<script>(.*?)</script>", open("trip-map-skill/trip-map/assets/template.html").read(), re.S)[0])' > /tmp/template.js && node --check /tmp/template.js && echo "JavaScript OK"
```

### 2. Engine maths (unit level)

```bash
$PY - <<'EOF'
import importlib.util
s = importlib.util.spec_from_file_location("tripmap", "trip-map-skill/trip-map/scripts/tripmap.py")
tm = importlib.util.module_from_spec(s); s.loader.exec_module(tm)

assert abs(tm.hav([0, 0], [0, 1]) - 111.195) < 0.001          # one degree of latitude
assert 1140 < tm.hav([77.209, 28.6139], [72.8777, 19.076]) < 1160  # Delhi to Mumbai
line = tm.Line([[77, 28], [77.1, 28.05], [77.25, 28.2]])
assert abs(line.project(line.at(10))[0] - 10) < 0.001         # position -> distance -> position
assert tm.slug("Delhi to Leh") == "delhi-to-leh"
print("Engine maths OK")
EOF
```

### 3. Building without internet

```bash
$PY $ENGINE build noida-gurugram/trip.json --out /tmp/noida.html
```

```bash
$PY $ENGINE build delhi-leh/trip.json --out /tmp/delhi-leh.html
```

Expect `6 stops, 6 with photos, 390 places` and `23 stops, 22 with photos, 1185 places`. The Delhi to Leh page has one stop without a photo on purpose: no good picture of Nakee La was found.

### 4. All map servers down

This pretends every Overpass server fails, and checks that the engine carries on:

```bash
$PY - <<'EOF'
import importlib.util, os, shutil, tempfile, time, urllib.error
s = importlib.util.spec_from_file_location("tripmap", "trip-map-skill/trip-map/scripts/tripmap.py")
tm = importlib.util.module_from_spec(s); s.loader.exec_module(tm)
d = tempfile.mkdtemp(); os.mkdir(d + "/build")
shutil.copy("noida-gurugram/trip.json", d); shutil.copy("noida-gurugram/build/route.json", d + "/build")
def down(*a, **k): raise urllib.error.URLError("pretend outage")
tm.fetch, time.sleep = down, lambda s: None
ctx = tm.Ctx(d + "/trip.json"); tm.cmd_places(ctx)
assert ctx.load("places.json")["missing"], "should report missing data"
print("Outage handling OK")
EOF
```

### 5. The whole pipeline (integration)

Follow [Your first trip](03-development-guide.md#your-first-trip) in a new folder. Check that:

- every "found as" line is the right place
- the engine says `All stops sit on the routed road, in order.`
- `places` prints no `MISSING` line
- no well-known stop shows `photos 0`

### 6. The page (end to end)

```bash
$PY $ENGINE check noida-gurugram/trip.json
```

Look at both pictures in `noida-gurugram/build/`. The first should show the map, route, stops and altitude strip. The second should show a stop with its photo card. There should be no `PAGE ERRORS` line.

Then open the page and try each of these by hand:

- [ ] **Begin route** draws the line
- [ ] A stop opens its card, and the photo arrows work
- [ ] **Fuel**, **Food** and **Stay** open their lists
- [ ] **Play trip** starts, changes speed and stops
- [ ] Hovering over the altitude strip shows a value
- [ ] In a window narrower than 860 px, **Stops** opens the list

To test the page from a script, the engine can control the browser for you:

```bash
$PY - <<'EOF'
import importlib.util, os, time
s = importlib.util.spec_from_file_location("tripmap", "trip-map-skill/trip-map/scripts/tripmap.py")
tm = importlib.util.module_from_spec(s); s.loader.exec_module(tm)
b = tm.Browser()
assert b.ok(), "no Chrome-family browser found"
b.call("Page.navigate", url="file://" + os.path.abspath("noida-gurugram/noida-to-gurugram.html") + "?stop=4&still")
end = time.time() + 45
while time.time() < end and not b.js("window.__landed === true && !!document.querySelector('#card h2')"):
    time.sleep(.3)
title, errors = b.js("document.querySelector('#card h2').textContent"), b.js("window.__errors.length")
b.close()
assert title == "Hauz Khas Village" and errors == 0, (title, errors)
print("Page OK")
EOF
```

### 7. AI-graded evaluation

`evals/noida-gurugram-city-drive/` asks Claude to build a one-day trip and has seven graders that judge the result:

| Grader | Passes when |
|---|---|
| 01 Page exists | One HTML file was written with the trip data in it |
| 02 Real road | The route is 30 to 110 km |
| 03 Stops in order | 4 to 10 stops, Noida to Gurugram, distances increasing |
| 04 Every stop described | Each has `why`, `tip` and `about` |
| 05 Photos reviewed | Contact sheets were looked at before picking |
| 06 Pumps present | Petrol pumps are in the page |
| 07 Honest handover | The final message says what was checked and what is a suggestion |

It needs Claude Code, uses paid AI time, and allows up to 30 minutes. ⚠️ **It was not run for this guide**, because the `claude` command is not installed on the test machine. The case is tagged `skill-creator`; check the current Claude Code documentation for how to run it.

## Which checks to run

| You changed | Run |
|---|---|
| `trip.json` text | 6 |
| `tripmap.py` | 1, 2, 3, 4, then 5 or 6 for the part you changed |
| `template.html` | 1, 3, 6 |
| `SKILL.md` | 7, if you can |

## Building for release

There is nothing to compile. The release is the HTML file that `build` writes.

1. Run the steps for your change ([which ones](03-development-guide.md#which-step-to-re-run-after-a-change)).
2. Run `build`, and read its output for unreviewed photos and missing data.
3. Run `check` and look at the pictures.
4. Commit `trip.json`, the HTML file and `build/` together, so they always match.

## Deployment

**There is no deployment process today.** Pushing to GitHub stores the files and nothing more. GitHub Pages is switched off for the repository (checked 23 December 2026).

The page is one file of 115 to 300 KB with no server behind it, so there are simple ways to share it:

| Method | How | Status |
|---|---|---|
| Send the file | Attach the HTML file to an email or chat. The reader opens it in a browser | Opening from disk was tested. Some mail systems block HTML attachments |
| Any static web host | Upload the HTML file. Nothing else is needed: not `build/`, not `.cache/` | Tested on a local web server only |
| GitHub Pages | In the repository on GitHub: **Settings → Pages → Deploy from a branch → `main`, `/ (root)`** | ⚠️ Not tested |

With GitHub Pages on, the address would be `https://sakshiichauhan.github.io/tripmap/noida-gurugram/noida-to-gurugram.html`.

The repository is public, so its files can already be read by anyone.

### What the host needs

Nothing special: no environment variables, no database, no build step. If your host sets a Content Security Policy, it must allow inline scripts and styles, and the addresses under [External services](02-installation-and-setup.md#external-services).

### Going back to an earlier version

```bash
git log --oneline -- noida-gurugram/noida-to-gurugram.html
```

Then restore the commit you want, replacing `COMMIT` with its code:

```bash
git restore --source=COMMIT -- noida-gurugram
```

### Releasing the skill

There is no package or version number. People install it by copying the folder ([how](02-installation-and-setup.md#optional-install-the-claude-skill)). After changing `trip-map-skill/trip-map/`, tell them to copy it again.

## CI/CD

None is configured, and no settings or secrets are needed for one. If you add it, checks 1 to 4 are the right start, because they need no internet, no secrets and no browser. Use Python 3.12 or newer, plus Node.js for the JavaScript check. Do not run the live steps on every push: they would put needless load on free public services and fail whenever those are busy.

## Common deployment problems

| Problem | Cause | Fix |
|---|---|---|
| Title shows, but **Begin route** does nothing | `unpkg.com` is blocked, so the map library did not load | Allow the address, or host MapLibre yourself and change the two links in `template.html` |
| Black map | Imagery hosts are blocked, or the security policy forbids them | Allow the listed addresses |
| Old version still shows | The browser kept a copy | Reload with Shift held down, or rename the file with `--out` |
| Page is right on your computer, wrong online | You ran `build` but did not commit the HTML file | Commit the HTML file with `trip.json` |
| Photos missing after a rebuild | `photos` was re-run while the service was busy | See [`photos 0`](03-development-guide.md#photos-0-for-a-well-known-place) |
