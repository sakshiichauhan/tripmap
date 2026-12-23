# 8. Known issues, limitations and pending work

Everything here was seen while testing or reading the code in November and December 2026. None of it has been fixed in the repository, unless the notes say so.

**Impact:** *High* means wrong or missing results that are easy to miss. *Medium* means it gets in the way, or misleads in some cases. *Low* means rare or cosmetic.

## Engine

| # | Problem | Impact | What to do for now |
|---|---|---|---|
| E1 | **Error replies are saved as answers.** Wikimedia sometimes sends "search is too busy" with a success code. `api` saves it, so the stop shows `photos 0` forever, even after re-running `photos` | High | [Delete the saved errors and retry](03-development-guide.md#photos-0-for-a-well-known-place) |
| E2 | **Changes to a stop's position go unnoticed.** Only stop *names* are compared. Changing `lat`, `lng`, `q`, `via` or `route_anchors` without running `route` gives a page with the old route and no warning | High | Always run `route` after changing these |
| E3 | **Some tunnels are missed.** A stop inside a tunnel hides that tunnel, and the altitude then shows the mountain above. On Delhi to Leh, 3 of 6 tunnels over 300 m are still missed, all under 1.3 km long | Medium | Add `"via": false` to the stop. Already done for the Atal Tunnel stop in `delhi-leh/trip.json` |
| E4 | **Needs Python 3.12**, although the original README says 3.9 | Medium | Use 3.12 or newer. To support older versions, the message on line 772 of `tripmap.py` would have to move out of the f-string |
| E5 | **Distances of places are slightly off.** Places are measured on the simplified road line, stops on the full one. The largest errors seen were 2.1 km on Delhi to Leh and 1.7 km on Noida to Gurugram | Medium | Treat "km" values of pumps and hotels as approximate |
| E6 | **`places` overwrites good data when servers are down.** If the saved downloads are also gone, `places.json` is replaced with an incomplete one | Medium | Commit `build/` before re-running. Restore it if you see `MISSING` |
| E7 | **A gas-only station can count as a petrol pump.** The filter looks at the brand or, only if that is empty, the operator. A station with the brand "IGL" slips through. One case: km 13.4 on Noida to Gurugram | Medium | Check pumps that matter before a long gap |
| E8 | **Misleading success message.** `All stops sit on the routed road` appears even when a `"via": false` stop is far away. Seen with one 173 km off | Low | Read the "off-road" column |
| E9 | **Round trips.** If start and finish are the same place, the finish lands at km 0. The engine does flag it as out of order | Low | Set `km_hint` on the finish |
| E10 | **Two stops with the same name** share one set of photos | Low | Give each stop a different name |
| E11 | **Names in other alphabets.** Place names not in Latin letters are dropped, and pumps with such names are left out completely. Stops named only in another alphabet all get the file name `trip`, so their thumbnails overwrite each other | Low | Use Latin letters for stop names |
| E12 | **Saved downloads never expire**, so old data stays until you delete it | Low | Delete the trip's `.cache/` to refresh |
| E13 | **Short pieces of road are never searched for pumps.** Search boxes are drawn from the simplified road line, and long straight parts can fall between them. On Delhi to Leh this left out about 14.5 of 963 km | High | Do not rely on the page alone for fuel in remote areas |
| E14 | **Most hotels between stops have no village name.** Only the first 70 places are named. On Delhi to Leh, 8 of 60 stays between stops were | Low | None |
| E15 | **A damaged saved download stops every later run** with `JSONDecodeError`. This can happen if you interrupt a run | Medium | Delete the trip's `.cache/` |
| E16 | **Some "too busy" replies crash the engine.** If a service gives its waiting time as a date instead of a number, `api` fails with `ValueError` | Low | Wait and run the step again |
| E17 | **`km_hint` still needs a lookup.** The format guide says it is for features that cannot be looked up, but the engine stops if the lookup fails | Low | Also give the stop `lat` and `lng` |
| E18 | **`"remote": false` has a side effect.** Setting it on any day turns off the automatic rule for roads above 1,500 m on all days | Low | Leave the field out, or mark every remote day `true` |
| E19 | **A terrain tile that fails to load counts as 0 m** without a warning | Low | Look for sudden drops to zero in the altitude strip |

## Page

| # | Problem | Impact | What to do for now |
|---|---|---|---|
| P1 | **The word "undefined" appears** when `eyebrow`, `note`, `why`, `tip`, `from` or `to` is missing. The format guide calls the first two optional | Medium | Always fill them in |
| P2 | **Long notices squeeze the stop list.** With the three notices on Noida to Gurugram, only 134 px of the 494 px list is visible in a 1440 × 900 window | Medium | Keep `notice` short |
| P3 | **Needs the internet.** The map library, imagery, fonts and photos all load from outside. There is no offline version | Medium | None |
| P4 | **MapLibre is loaded without an integrity check** | Low | Host the library yourself for sensitive use |
| P5 | **Photo picks can go out of date.** Search results on Commons change over time | Low | Heed the `CANDIDATES CHANGED` message and re-pick |
| P6 | **Two fields can inject code.** `meta.verb` and `meta.theme.accent` are put into the page without escaping | Medium | Check both before building a `trip.json` from someone else |
| P7 | **No message when the map library fails to load.** The title screen shows, but **Begin route** does nothing | High | Check the connection, then reload |
| P8 | **Clicking Play trip before the map is ready** causes an error and leaves the page stuck in fly-through mode | Medium | Reload |
| P9 | **The layout is chosen once, when the page opens.** Turning a phone or resizing across 860 px can break the top bar | Low | Reload |
| P10 | **Accessibility.** No labels for screen readers, empty photo descriptions, no reduced-motion setting, and small text | Medium | None |
| P11 | **Map credits are easy to miss.** They sit at the bottom of the stop list, not on the map. Some data providers ask for more visible credit | Medium | Check the providers' terms before publishing widely |

## Content of the two trips

- The **Noida to Gurugram** page was written for Saturday 28 November 2026. That date has passed, and its notices about vehicle rules and smog limits describe November 2026.
- The **Delhi to Leh** road is closed in winter, as the page says.
- Opening hours, fees and road rules came from web research. They have not been checked again since.
- Pumps, food and stays come from OpenStreetMap, which can be incomplete.

## Limitations by design

- Car roads only. Walking and off-road cycling routes are not supported.
- The engine does not suggest a better order of stops. It follows yours.
- Travel times are distance divided by the `pace_kmh` you typed. There is no live traffic.
- It depends on free public servers with no guarantee of being available.

## Never tested

- Linux and Windows
- Python 3.12 and 3.13
- The AI-graded evaluation case
- GitHub Pages or any other public host
- Google Chrome, Chromium and Edge for `check` (Brave was used)

## Pending work

Suggested order. Nothing here has been agreed with the owner.

| Priority | Task | Solves |
|---|---|---|
| 1 | Do not save replies that contain an `error` | E1 |
| 2 | Compare positions and route settings, not only names | E2 |
| 3 | Escape `meta.verb` and `meta.theme.accent` | P6 |
| 4 | Show a message when the map library does not load, and ignore clicks until the map is ready | P7, P8 |
| 5 | Draw pump search boxes without gaps | E13 |
| 6 | Turn checks 1 to 4 in [Testing](06-testing-and-deployment.md) into automated tests, and run them in CI | No tests today |
| 7 | Move the message out of the f-string on line 772, or state Python 3.12 as the minimum | E4 |
| 8 | Show nothing, not "undefined", for missing text | P1 |
| 9 | Match tunnels by position, not by exact points | E3 |
| 10 | Measure places on the full road line | E5 |
| 11 | Check brand and operator together when filtering gas stations | E7 |
| 12 | Let the left panel scroll as a whole | P2 |
| 13 | Choose a licence for the repository, and add a short `README.md` at the top level so GitHub shows an introduction | Housekeeping |

Items 1 to 5 and 7 to 12 change files in `trip-map-skill/`. Read [Changing the copied skill](07-developer-manual.md#changing-the-copied-skill) first.
