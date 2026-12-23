#!/usr/bin/env python3
import argparse, base64, hashlib, html, json, math, os, re, shutil, socket, struct, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor

UA = "trip-map-skill/0.1 (+https://github.com/ashmitmittal/trip-map-skill)"
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OVERPASS = ["https://overpass.openstreetmap.fr/api/interpreter", "https://overpass-api.de/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
FAILS = {}
TYPES = ("start", "finish", "stay", "fuel", "food", "view", "pass")
KIND = {
    ("amenity", "fuel"): ("fuel", "Petrol pump"), ("amenity", "restaurant"): ("food", "Restaurant"),
    ("amenity", "fast_food"): ("food", "Fast food"), ("amenity", "cafe"): ("food", "Cafe"),
    ("amenity", "atm"): ("atm", "ATM"), ("amenity", "bank"): ("atm", "Bank"),
    ("amenity", "hospital"): ("medical", "Hospital"), ("amenity", "clinic"): ("medical", "Clinic"),
    ("amenity", "pharmacy"): ("medical", "Pharmacy"), ("tourism", "hotel"): ("stay", "Hotel"),
    ("tourism", "guest_house"): ("stay", "Guest house"), ("tourism", "hostel"): ("stay", "Hostel"),
    ("tourism", "camp_site"): ("stay", "Camp"), ("tourism", "motel"): ("stay", "Motel"),
    ("tourism", "viewpoint"): ("sight", "Viewpoint"), ("tourism", "attraction"): ("sight", "Attraction"),
    ("shop", "motorcycle"): ("repair", "Motorcycle shop"), ("shop", "motorcycle_repair"): ("repair", "Motorcycle repair"),
    ("shop", "car_repair"): ("repair", "Repair shop"),
}
NEAR_Q = ('["amenity"~"^(fuel|restaurant|fast_food|cafe|atm|bank|hospital|clinic|pharmacy)$"]',
          '["tourism"~"^(hotel|guest_house|hostel|camp_site|motel|viewpoint|attraction)$"]',
          '["shop"~"^(motorcycle|motorcycle_repair|car_repair)$"]')
PER_STOP = 60


def log(*a):
    print(*a, flush=True)


def die(msg):
    log("ERROR:", msg)
    sys.exit(1)


class Ctx:
    def __init__(self, trip_path):
        self.path = os.path.abspath(trip_path)
        if not os.path.exists(self.path):
            die(f"{self.path} not found")
        self.dir = os.path.dirname(self.path)
        self.cache = os.path.join(self.dir, ".cache")
        self.build = os.path.join(self.dir, "build")
        os.makedirs(self.cache, exist_ok=True)
        os.makedirs(self.build, exist_ok=True)
        try:
            self.trip = json.load(open(self.path))
        except json.JSONDecodeError as e:
            die(f"trip.json is not valid JSON: {e}")
        self.check()

    def check(self):
        t = self.trip
        for k in ("meta", "days", "stops"):
            if k not in t:
                die(f'trip.json needs a "{k}" section')
        if not t["meta"].get("title"):
            die("meta.title is required")
        if len(t["stops"]) < 2:
            die("at least two stops are required (a start and a finish)")
        day_ns = {d.get("n") for d in t["days"]}
        for i, s in enumerate(t["stops"]):
            if not s.get("name"):
                die(f"stop {i + 1} has no name")
            if s.get("type") not in TYPES:
                die(f'stop "{s["name"]}" has type {s.get("type")!r}; use one of {", ".join(TYPES)}')
            if s.get("day") not in day_ns:
                die(f'stop "{s["name"]}" has day {s.get("day")!r}, which is not in days[]')
            s.setdefault("has", [])
        for d in t["days"]:
            if not d.get("pace_kmh"):
                die(f'day {d.get("n")} needs pace_kmh (average moving speed)')
            if not any(s["day"] == d["n"] for s in t["stops"]):
                die(f'day {d["n"]} has no stops')

    def file(self, name):
        return os.path.join(self.build, name)

    def load(self, name):
        p = self.file(name)
        return json.load(open(p)) if os.path.exists(p) else None

    def save(self, name, obj):
        json.dump(obj, open(self.file(name), "w"), separators=(",", ":"), ensure_ascii=False)


def fetch(url, data=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def api(ctx, name, url, data=None, pause=1.2, timeout=60, tries=5, binary=False):
    path = os.path.join(ctx.cache, name)
    if os.path.exists(path):
        raw = open(path, "rb").read()
        return raw if binary else json.loads(raw)
    host = urllib.parse.urlparse(url).netloc
    for attempt in range(tries):
        try:
            raw = fetch(url, data, timeout)
            out = raw if binary else json.loads(raw)
            open(path, "wb").write(raw)
            time.sleep(pause)
            return out
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                log(f"  {host} answered {e.code} for {name}")
                return None
            wait = min(90, int(e.headers.get("Retry-After") or 0) or 12 * (attempt + 1))
            log(f"  {host} answered {e.code}; waiting {wait}s")
            time.sleep(wait)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            log(f"  {host} failed ({str(e)[:60]}); retrying")
            time.sleep(6 * (attempt + 1))
    return None


def overpass(ctx, label, query, timeout=90):
    name = "ovp_" + hashlib.sha1(query.encode()).hexdigest()[:16] + ".json"
    path = os.path.join(ctx.cache, name)
    if os.path.exists(path):
        return json.load(open(path))
    body = urllib.parse.urlencode({"data": query}).encode()
    for attempt in range(2):
        for host in [h for h in OVERPASS if FAILS.get(h, 0) < 2]:
            short = urllib.parse.urlparse(host).netloc
            try:
                t0 = time.time()
                d = json.loads(fetch(host, body, timeout + 15))
                if "elements" not in d or d.get("remark", "").startswith("runtime error"):
                    raise ValueError(d.get("remark", "no data")[:50])
                json.dump(d, open(path, "w"))
                log(f"  {label}: {len(d['elements'])} map objects from {short} in {time.time() - t0:.0f}s")
                return d
            except Exception as e:
                FAILS[host] = FAILS.get(host, 0) + 1
                log(f"  {label}: {short} failed ({str(e)[:50]})")
        time.sleep(8)
    log(f"  {label}: every OpenStreetMap server failed; continuing without it")
    return None


def hav(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def plain(s):
    return bool(s) and all(ord(c) < 128 for c in s)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "trip"


class Line:
    def __init__(self, pts):
        self.pts = pts
        self.cum = [0.0]
        for i in range(1, len(pts)):
            self.cum.append(self.cum[-1] + hav(pts[i - 1], pts[i]))
        self.total = self.cum[-1]
        self.boxes = [(min(a[0], b[0]) - .03, max(a[0], b[0]) + .03, min(a[1], b[1]) - .03, max(a[1], b[1]) + .03) for a, b in zip(pts, pts[1:])]

    def project(self, pt, wide=False):
        best, bk, bp = 1e9, 0.0, self.pts[0]
        for i, (x0, x1, y0, y1) in enumerate(self.boxes):
            if not wide and not (x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1):
                continue
            ax, ay = self.pts[i]
            bx, by = self.pts[i + 1]
            k = math.cos(math.radians(ay))
            dx, dy = (bx - ax) * k, by - ay
            L2 = dx * dx + dy * dy
            t = 0 if L2 == 0 else max(0, min(1, (((pt[0] - ax) * k) * dx + (pt[1] - ay) * dy) / L2))
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            d = math.hypot((pt[0] - px) * k, pt[1] - py)
            if d < best:
                best, bk, bp = d, self.cum[i] + (self.cum[i + 1] - self.cum[i]) * t, [px, py]
        if best > 1e8 and not wide:
            return self.project(pt, True)
        return bk, best * 111.2, bp

    def at(self, km):
        km = max(0, min(self.total, km))
        lo, hi = 0, len(self.cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= km:
                lo = mid
            else:
                hi = mid
        seg = self.cum[lo + 1] - self.cum[lo]
        t = 0 if seg == 0 else (km - self.cum[lo]) / seg
        return [self.pts[lo][0] + (self.pts[lo + 1][0] - self.pts[lo][0]) * t, self.pts[lo][1] + (self.pts[lo + 1][1] - self.pts[lo][1]) * t]

    def chunks(self, lo, hi, step=30, pad=.02):
        out, k = [], lo
        while k < hi:
            pts = [p for p, c in zip(self.pts, self.cum) if k <= c <= k + step]
            if pts:
                out.append(f"({min(p[1] for p in pts) - pad:.3f},{min(p[0] for p in pts) - pad:.3f},{max(p[1] for p in pts) + pad:.3f},{max(p[0] for p in pts) + pad:.3f})")
            k += step
        return out


def decode_png(data):
    pos, idat, w, h, ctype = 8, [], 0, 0, 2
    while pos < len(data):
        ln, tag = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        if tag == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or interlace or ctype not in (2, 6):
                raise ValueError("unexpected terrain tile format")
        elif tag == b"IDAT":
            idat.append(body)
        pos += 12 + ln
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(b"".join(idat))
    stride = w * bpp
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if (pa <= pb and pa <= pc) else (b if pb <= pc else c))) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, bpp, out


class Dem:
    Z = 12

    def __init__(self, ctx):
        self.ctx, self.tiles = ctx, {}

    def frac(self, pt):
        n = 2 ** self.Z
        x = (pt[0] + 180) / 360 * n * 256 - .5
        y = (1 - math.asinh(math.tan(math.radians(pt[1]))) / math.pi) / 2 * n * 256 - .5
        return x, y

    def need(self, pt):
        x, y = self.frac(pt)
        ix, iy = math.floor(x), math.floor(y)
        return {((ix + dx) // 256, (iy + dy) // 256) for dx in (0, 1) for dy in (0, 1)}

    def load(self, pts):
        keys = set()
        for p in pts:
            keys |= self.need(p)
        keys -= set(self.tiles)

        def get(key):
            raw = api(self.ctx, f"dem_{self.Z}_{key[0]}_{key[1]}.png", f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{self.Z}/{key[0]}/{key[1]}.png", pause=0, binary=True)
            return key, decode_png(raw) if raw else None

        with ThreadPoolExecutor(8) as ex:
            for key, tile in ex.map(get, sorted(keys)):
                self.tiles[key] = tile
        return len(keys)

    def px(self, ix, iy):
        tile = self.tiles.get((ix // 256, iy // 256))
        if not tile:
            return 0.0
        w, bpp, buf = tile
        i = ((iy % 256) * w + (ix % 256)) * bpp
        return buf[i] * 256 + buf[i + 1] + buf[i + 2] / 256 - 32768

    def at(self, pt):
        x, y = self.frac(pt)
        ix, iy = math.floor(x), math.floor(y)
        ax, ay = x - ix, y - iy
        return (self.px(ix, iy) * (1 - ax) + self.px(ix + 1, iy) * ax) * (1 - ay) + (self.px(ix, iy + 1) * (1 - ax) + self.px(ix + 1, iy + 1) * ax) * ay


def simplify(pts, tol_km):
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        ax, ay = pts[a]
        bx, by = pts[b]
        k = math.cos(math.radians((ay + by) / 2))
        dx, dy = (bx - ax) * k, by - ay
        L2 = dx * dx + dy * dy
        best, bi = -1, -1
        for i in range(a + 1, b):
            px, py = (pts[i][0] - ax) * k, pts[i][1] - ay
            t = 0 if L2 == 0 else max(0, min(1, (px * dx + py * dy) / L2))
            d = math.hypot(px - t * dx, py - t * dy)
            if d > best:
                best, bi = d, i
        if best * 111.2 > tol_km:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [pts[i] for i, k in enumerate(keep) if k]


def geocode(ctx, stop):
    if "lat" in stop and "lng" in stop:
        return [float(stop["lng"]), float(stop["lat"])], "given"
    region, tries = ctx.trip["meta"].get("region"), []
    if stop.get("q"):
        parts = [x.strip() for x in stop["q"].split(",") if x.strip()]
        tries += [stop["q"]] + [", ".join(parts[:k]) for k in range(len(parts) - 1, 0, -1)]
    if region:
        tries.append(f'{stop["name"]}, {region}')
    tries.append(stop["name"])
    tries = list(dict.fromkeys(tries))
    for q in tries:
        params = {"q": q, "format": "jsonv2", "limit": 1, "accept-language": "en"}
        if ctx.trip["meta"].get("country"):
            params["countrycodes"] = ctx.trip["meta"]["country"].lower()
        d = api(ctx, "geo_" + hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16] + ".json",
                "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(params), pause=1.1)
        if d:
            return [float(d[0]["lon"]), float(d[0]["lat"])], d[0].get("display_name", "")[:60] + ("" if q == tries[0] else f'  [searched "{q}"]')
    return None, tries[0]


def cmd_route(ctx):
    trip = ctx.trip
    stops = trip["stops"]
    log("Locating stops")
    lost = []
    for s in stops:
        s["_at"], s["_found"] = geocode(ctx, s)
        if s["_at"] is None:
            lost.append(f'"{s["name"]}" (searched "{s["_found"]}")')
    if lost:
        die("could not find these stops on the map: " + "; ".join(lost) + '. Give each a simpler "q" such as "name, city", or "lat" and "lng".')
    if trip.get("route_anchors"):
        anchors = [[float(a["lng"]), float(a["lat"])] for a in trip["route_anchors"]]
    else:
        anchors = [s["_at"] for i, s in enumerate(stops) if "km_hint" not in s and (i in (0, len(stops) - 1) or s.get("via", True))]
    coords = ";".join(f"{a[0]:.5f},{a[1]:.5f}" for a in anchors)
    log(f"Routing through {len(anchors)} anchor points")
    osrm = api(ctx, "osrm_" + hashlib.sha1(coords.encode()).hexdigest()[:16] + ".json",
               f"https://router.project-osrm.org/route/v1/driving/{coords}?overview=full&geometries=geojson", pause=0, timeout=90)
    if not osrm or osrm.get("code") != "Ok":
        die("the routing server did not return a road route. Check the stop locations, or try again in a minute.")
    line = Line(osrm["routes"][0]["geometry"]["coordinates"])
    total = line.total
    step = .25 if total > 300 else .1 if total > 60 else .05
    samples = [line.at(min(total, k * step)) for k in range(int(total / step) + 2)]
    dem = Dem(ctx)
    n = dem.load(samples)
    log(f"Road distance {total:.0f} km; read {n} terrain tiles")
    prof = [dem.at(p) for p in samples]
    tunnels = []
    if max(prof) - min(prof) > 400:
        boxes = line.chunks(0, total)
        ov = overpass(ctx, "tunnels", "[out:json][timeout:60];(" + "".join(f'way["tunnel"="yes"]["highway"~"^(motorway|trunk|primary|secondary)$"]{b};' for b in boxes) + ");out geom;", 60)
        if ov:
            nodes = {(round(g["lon"], 5), round(g["lat"], 5)) for w in ov["elements"] for g in w.get("geometry", [])}
            inside = [(round(p[0], 5), round(p[1], 5)) in nodes for p in line.pts]
            i = 0
            while i < len(inside):
                if inside[i]:
                    j = i
                    while j + 1 < len(inside) and inside[j + 1]:
                        j += 1
                    if line.cum[j] - line.cum[i] > .3:
                        tunnels.append([line.cum[i], line.cum[j]])
                    i = j + 1
                else:
                    i += 1
            # the terrain data reads the mountain above a tunnel, not the road inside it
            for a, b in tunnels:
                ia, ib = int(a / step), min(int(b / step) + 1, len(prof) - 1)
                for k in range(ia, ib + 1):
                    prof[k] = prof[ia] + (prof[ib] - prof[ia]) * (k - ia) / max(1, ib - ia)
        else:
            log("  Tunnel data unavailable: altitude may spike where the road goes through a tunnel")
    prof = [sum(prof[max(0, k - 2):k + 3]) / len(prof[max(0, k - 2):k + 3]) for k in range(len(prof))]

    def alt_at(km):
        f = max(0, min(len(prof) - 1.001, km / step))
        i = int(f)
        return prof[i] + (prof[i + 1] - prof[i]) * (f - i)

    log("\n #  stop                      km     alt  off-road  found as")
    last, problems = -1, []
    for i, s in enumerate(stops):
        km, off, pos = line.project(s["_at"], True)
        if "km_hint" in s:
            km, off = float(s["km_hint"]), 0.0
            pos = line.at(km)
        if s.get("refine") == "peak":
            lo, hi = max(0, km - 5), min(total, km + 5)
            km = max((lo + j * step for j in range(int((hi - lo) / step) + 1)), key=alt_at)
            pos = line.at(km)
        flag = ""
        if off > 1.5 and s.get("via", True):
            flag = "  <-- far from the route"
            problems.append(f'"{s["name"]}" is {off:.1f} km from the routed road')
        if km < last - .2:
            flag += "  <-- out of order"
            problems.append(f'"{s["name"]}" comes before the previous stop along the road')
        last = max(last, km)
        s["km"], s["alt"], s["pos"] = round(km, 1), int(round(alt_at(km) / 10.0) * 10), [round(pos[0], 5), round(pos[1], 5)]
        log(f"{i + 1:2d}  {s['name'][:24]:<24} {km:6.1f} {s['alt']:6d}  {off:6.1f}    {s['_found']}{flag}")
    slim = simplify(line.pts, .012)
    enc, px, py = [], 0, 0
    for lng, lat in slim:
        x, y = round(lng * 1e5), round(lat * 1e5)
        enc += [x - px, y - py]
        px, py = x, y
    keep = [{k: v for k, v in s.items() if k in ("name", "km", "alt", "pos")} for s in stops]
    ctx.save("route.json", {"stops": keep, "total_km": round(total, 1), "line": enc, "profile": [int(round(prof[k])) for k in range(0, len(prof), 2)],
                            "profile_step_km": step * 2, "tunnels": [[round(a, 1), round(b, 1)] for a, b in tunnels if b - a > .8]})
    log(f"\nHighest point on the road: {max(prof):.0f} m. Lowest: {min(prof):.0f} m.")
    if problems:
        log("\nCHECK THESE before going on:")
        for p in problems:
            log("  - " + p)
        log('  The route passes through every stop unless it has "via": false. A stop that is far from the road is either not reachable by car at that point or was found in the wrong place: check its "found as" text.')
    else:
        log("All stops sit on the routed road, in order.")


def need_route(ctx):
    r = ctx.load("route.json")
    if not r:
        die("run the route step first")
    names = [s["name"] for s in ctx.trip["stops"]]
    if [s["name"] for s in r["stops"]] != names:
        die("the stop list changed since the route step; run route again")
    line, x, y = [], 0, 0
    for i in range(0, len(r["line"]), 2):
        x += r["line"][i]
        y += r["line"][i + 1]
        line.append([x / 1e5, y / 1e5])
    return r, Line(line)


def cmd_places(ctx):
    r, line = need_route(ctx)
    stops, total, scale = r["stops"], r["total_km"], r["total_km"] / line.total
    days = {d["n"]: d for d in ctx.trip["days"]}
    explicit = any("remote" in d for d in ctx.trip["days"])
    step = r["profile_step_km"]

    def remote_at(km, day=None):
        if explicit:
            return bool(days.get(day, {}).get("remote")) if day is not None else False
        return r["profile"][min(len(r["profile"]) - 1, int(km / step))] >= 1500

    radius = []
    for i, s in enumerate(stops):
        far = remote_at(s["km"], ctx.trip["stops"][i]["day"])
        radius.append(2500 if far else 1000 if total < 150 else 1500)
    log("Fetching places from OpenStreetMap (this can take a few minutes when the public servers are busy)")
    got, missing = [], []
    for k in range(0, len(stops), 6):
        q = "[out:json][timeout:75];(" + "".join(
            f"nwr(around:{radius[i]},{s['pos'][1]},{s['pos'][0]}){f};" for i, s in list(enumerate(stops))[k:k + 6] for f in NEAR_Q) + ");out center tags;"
        d = overpass(ctx, f"places near stops {k + 1}-{min(len(stops), k + 6)}", q, 75)
        (got if d else missing).append(d or f"places near stops {k + 1}-{min(len(stops), k + 6)}")
    boxes = line.chunks(0, line.total)
    for k in range(0, len(boxes), 12):
        d = overpass(ctx, "petrol pumps along the road", "[out:json][timeout:75];(" + "".join(f'nwr["amenity"="fuel"]{b};' for b in boxes[k:k + 12]) + ");out center tags;", 75)
        (got if d else missing).append(d or "petrol pumps along the road")
    spans, start = [], None
    if explicit:
        for d in ctx.trip["days"]:
            if d.get("remote"):
                ks = [s["km"] for s, t in zip(stops, ctx.trip["stops"]) if t["day"] == d["n"]]
                prev = [s["km"] for s, t in zip(stops, ctx.trip["stops"]) if t["day"] == d["n"] - 1]
                spans.append([prev[-1] if prev else 0, max(ks)])
    else:
        for j, a in enumerate(r["profile"]):
            if a >= 1500 and start is None:
                start = j * step
            if (a < 1500 or j == len(r["profile"]) - 1) and start is not None:
                if j * step - start > 5:
                    spans.append([max(0, start - 3), j * step])
                start = None
    for a, b in spans:
        rb = line.chunks(a / scale, b / scale)
        for k in range(0, len(rb), 8):
            d = overpass(ctx, f"places along the remote stretch km {a:.0f}-{b:.0f}", "[out:json][timeout:75];(" + "".join(f"nwr{f}{bx};" for bx in rb[k:k + 8] for f in NEAR_Q[:2]) + ");out center tags;", 75)
            (got if d else missing).append(d or "places along remote stretches")

    def in_span(km):
        return any(a <= km <= b for a, b in spans)

    seen, items = set(), []
    for d in got:
        for e in d.get("elements", []):
            key, tags = (e["type"], e["id"]), e.get("tags", {})
            lat = e.get("lat") or (e.get("center") or {}).get("lat")
            lng = e.get("lon") or (e.get("center") or {}).get("lon")
            hit = next((KIND[(k, tags[k])] for k in ("amenity", "tourism", "shop") if (k, tags.get(k)) in KIND), None)
            if key in seen or lat is None or not hit:
                continue
            seen.add(key)
            cat, kind = hit
            if cat == "sight" and tags.get("tourism") != "viewpoint" and not (tags.get("wikidata") or tags.get("wikipedia")):
                continue
            name = (tags.get("name:en") or tags.get("name") or "").strip()
            brand = tags.get("brand") or tags.get("operator") or ""
            if cat == "fuel":
                both = (name + " " + brand).lower()
                if any(w in both for w in ("indraprastha", "cng", "gas limited")) or (tags.get("fuel:cng") == "yes" and "petrol" not in both and tags.get("fuel:octane_91") != "yes" and tags.get("fuel:diesel") != "yes"):
                    continue
                if name and not plain(name):
                    continue
            if name and not plain(name):
                name = ""
            km, off, _ = line.project([lng, lat])
            km *= scale
            near = min(range(len(stops)), key=lambda i: hav(stops[i]["pos"], [lng, lat]))
            dstop = hav(stops[near]["pos"], [lng, lat])
            on_road = off <= (1.5 if cat == "fuel" else 1.2) and (cat == "fuel" or in_span(km))
            if dstop > radius[near] / 1000 and not on_road:
                continue
            it = {"c": cat, "n": name or (brand if cat == "fuel" and plain(brand) else ""), "k": kind, "p": [round(lng, 5), round(lat, 5)],
                  "km": round(km, 1), "off": round(off, 1), "s": near if dstop <= max(4, radius[near] / 1000) else -1, "d": round(dstop, 1)}
            for src, dst in (("opening_hours", "h"), ("phone", "t"), ("contact:phone", "t"), ("website", "w"), ("contact:website", "w")):
                v = tags.get(src, "")
                if v and plain(v) and dst not in it:
                    it[dst] = v[:80]
            if plain(brand) and brand.lower() != it["n"].lower():
                it["b"] = brand[:40]
            items.append(it)
    kept, count, totals = [], {}, {}
    for it in sorted(items, key=lambda q: (q["s"], q["c"], q["d"])):
        if it["s"] >= 0:
            k = (it["s"], it["c"])
            totals[f'{it["s"]}:{it["c"]}'] = totals.get(f'{it["s"]}:{it["c"]}', 0) + 1
            count[k] = count.get(k, 0) + 1
            if count[k] > PER_STOP:
                continue
        kept.append(it)
    loose = [it for it in kept if it["s"] < 0 and it["c"] in ("fuel", "stay", "food") and (in_span(it["km"]) or it["c"] == "fuel" and remote_at(it["km"]))][:70]
    if loose:
        log(f"Naming {len(loose)} places between stops")
    for it in loose:
        d = api(ctx, f"rev_{it['p'][1]:.4f}_{it['p'][0]:.4f}.json", "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
            {"format": "jsonv2", "lat": it["p"][1], "lon": it["p"][0], "zoom": 14, "accept-language": "en"}), pause=1.1, tries=2) or {}
        for k in ("village", "hamlet", "town", "suburb", "locality", "city"):
            if plain(d.get("address", {}).get(k, "")):
                it["a"] = d["address"][k]
                break
    kept.sort(key=lambda q: q["km"])
    ctx.save("places.json", {"items": kept, "totals": totals, "missing": sorted(set(missing))})
    by = {}
    for it in kept:
        by[it["c"]] = by.get(it["c"], 0) + 1
    log(f"Places kept: {len(kept)} {by}")
    pumps = sorted(it["km"] for it in kept if it["c"] == "fuel")
    if len(pumps) > 1:
        gaps = sorted(((b - a, a, b) for a, b in zip(pumps, pumps[1:])), reverse=True)[:3]
        log("Longest stretches between mapped pumps: " + "; ".join(f"{g:.0f} km (km {a:.0f} to {b:.0f})" for g, a, b in gaps))
    if missing:
        log("MISSING (the servers did not answer): " + ", ".join(sorted(set(missing))) + ". Run places again later to fill these in; the map still builds without them.")


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def chrome():
    env = os.environ.get("CHROME_PATH")
    cands = [env] if env else []
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
    cands += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome")]
    return next((c for c in cands if c and os.path.exists(c)), None)


class Browser:
    def __init__(self, width=1440, height=900):
        self.exe, self.proc, self.sock = chrome(), None, None
        if not self.exe:
            return
        self.tmp = tempfile.mkdtemp(prefix="tripmap-")
        self.proc = subprocess.Popen([self.exe, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.tmp}", "--no-first-run", "--hide-scrollbars",
                                      "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", f"--window-size={width},{height}", "about:blank"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port_file, t0 = os.path.join(self.tmp, "DevToolsActivePort"), time.time()
            while not os.path.exists(port_file) or not open(port_file).read().strip():
                if time.time() - t0 > 20:
                    raise TimeoutError("browser did not start")
                time.sleep(.2)
            port = int(open(port_file).read().split()[0])
            page = next(t for t in json.loads(fetch(f"http://127.0.0.1:{port}/json/list", timeout=10)) if t["type"] == "page")
            u = urllib.parse.urlparse(page["webSocketDebuggerUrl"])
            self.sock = socket.create_connection((u.hostname, u.port), timeout=60)
            key = base64.b64encode(os.urandom(16)).decode()
            self.sock.sendall(f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
            self.buf = b""
            while b"\r\n\r\n" not in self.buf:
                self.buf += self.sock.recv(4096)
            self.buf, self.n = self.buf.split(b"\r\n\r\n", 1)[1], 0
            self.call("Page.enable")
            self.size(width, height)
        except Exception as e:
            log(f"  browser automation unavailable ({str(e)[:60]})")
            self.close()

    def ok(self):
        return self.sock is not None

    def take(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(1 << 16)
            if not chunk:
                raise ConnectionError("browser closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def call(self, method, **params):
        self.n += 1
        data, mask = json.dumps({"id": self.n, "method": method, "params": params}).encode(), os.urandom(4)
        head = bytes([0x81, 0x80 | len(data)]) if len(data) < 126 else bytes([0x81, 0xFE]) + struct.pack(">H", len(data)) if len(data) < 65536 else bytes([0x81, 0xFF]) + struct.pack(">Q", len(data))
        self.sock.sendall(head + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))
        msg = b""
        while True:
            b1, b2 = self.take(2)
            ln = b2 & 127
            if ln == 126:
                ln = struct.unpack(">H", self.take(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self.take(8))[0]
            payload = self.take(ln)
            if b1 & 15 == 8:
                raise ConnectionError("browser closed")
            if b1 & 15 in (0, 1, 2):
                msg += payload
                if b1 & 0x80:
                    m, msg = json.loads(msg), b""
                    if m.get("id") == self.n:
                        return m.get("result", {})

    def size(self, w, h):
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)

    def js(self, expr):
        return self.call("Runtime.evaluate", expression=expr, returnByValue=True).get("result", {}).get("value")

    def shot(self, url, out, ready="document.readyState === 'complete'", settle=1.0, limit=45, full=False):
        self.call("Page.navigate", url=url)
        t0 = time.time()
        time.sleep(.5)
        while not self.js(ready):
            if time.time() - t0 > limit:
                return False
            time.sleep(.4)
        if full:
            self.size(1640, int(self.js("document.documentElement.scrollHeight") or 900))
        time.sleep(settle)
        open(out, "wb").write(base64.b64decode(self.call("Page.captureScreenshot", format="png")["data"]))
        return True

    def close(self):
        try:
            if self.sock:
                self.sock.close()
            if self.proc:
                self.proc.terminate()
                self.proc.wait(timeout=5)
        except Exception:
            pass
        self.sock = None
        shutil.rmtree(getattr(self, "tmp", ""), ignore_errors=True)


def commons(ctx, name, **gen):
    base = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 960,
            "iiextmetadatafilter": "Artist|LicenseShortName|ImageDescription"}
    base.update(gen)
    d = api(ctx, name, "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(base), pause=1.6) or {}
    out = []
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < 900 or not ii.get("thumburl"):
            continue
        if not .62 <= ii["width"] / max(1, ii["height"]) <= 2.6:
            continue
        em = ii.get("extmetadata", {})
        by = re.sub(r"^This Photo was taken by\s+", "", text(em.get("Artist", {}).get("value")))
        by = "" if by.lower().startswith("no machine-readable") else re.split(r"\. (?:Please|Feel|If)\b", by)[0].strip(" .")[:44]
        out.append({"file": p["title"], "u": ii["thumburl"], "p": ii.get("descriptionurl"), "w": ii["width"], "by": by,
                    "lic": text(em.get("LicenseShortName", {}).get("value")), "cap": text(em.get("ImageDescription", {}).get("value"))[:160]})
    return out


def cmd_photos(ctx):
    stops = ctx.trip["stops"]
    r = ctx.load("route.json") or {"stops": []}
    pos = {s["name"]: s["pos"] for s in r["stops"]}
    log("Reading Wikipedia")
    titles = [s.get("wiki") or s["name"] for s in stops]
    wiki = {}
    for k in range(0, len(titles), 20):
        chunk = titles[k:k + 20]
        q = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1, "prop": "extracts|info", "exintro": 1, "explaintext": 1,
                                    "exsentences": 3, "exlimit": 20, "inprop": "url", "titles": "|".join(chunk)})
        d = (api(ctx, "wiki_" + hashlib.sha1(q.encode()).hexdigest()[:16] + ".json", "https://en.wikipedia.org/w/api.php?" + q, pause=1.6) or {}).get("query", {})
        alias = {m["from"]: m["to"] for kind in ("normalized", "redirects") for m in d.get(kind, [])}
        pages = {p["title"]: p for p in d.get("pages", {}).values()}
        for t in chunk:
            end = t
            for _ in range(4):
                end = alias.get(end, end)
            p = pages.get(end, {})
            if p.get("extract") and "may refer to" not in p["extract"][:80]:
                wiki[t] = {"title": p["title"], "text": p["extract"].strip(), "url": p.get("fullurl")}
    log("Collecting photo candidates from Wikimedia Commons (slow on purpose: the service limits request speed)")
    thumbs = os.path.join(ctx.build, "thumbs")
    os.makedirs(thumbs, exist_ok=True)
    out, notes, old, stale = {}, ["# Wikipedia notes for writing each stop's \"about\" line\n"], ctx.load("photos.json") or {}, []
    for s, t in zip(stops, titles):
        sl = slug(s["name"])
        queries = s.get("photo_query") or s["name"]
        cands = []
        for q in ([queries] if isinstance(queries, str) else queries):
            have = {c["file"] for c in cands}
            got = commons(ctx, f"cm_s_{hashlib.sha1(q.encode()).hexdigest()[:12]}.json", generator="search", gsrsearch=q + " filetype:bitmap", gsrnamespace=6, gsrlimit=10)
            cands += [c for c in got if c["file"] not in have][:10 if isinstance(queries, str) else 6]
        if len(cands) < 4 and s["name"] in pos:
            have = {c["file"] for c in cands}
            p = pos[s["name"]]
            cands += [c for c in commons(ctx, f"cm_g_{p[1]:.4f}_{p[0]:.4f}.json", generator="geosearch", ggscoord=f"{p[1]}|{p[0]}", ggsradius=3000, ggslimit=12, ggsnamespace=6) if c["file"] not in have]
        cands = cands[:10]
        before = [c["file"] for c in (old.get(s["name"], {}).get("photos") or [])]
        if s.get("photo_picks") and before and before != [c["file"] for c in cands]:
            stale.append(s["name"])
        for i, c in enumerate(cands):
            small = c["u"].replace("/960px-", "/330px-")
            raw = api(ctx, f"th_{hashlib.sha1(small.encode()).hexdigest()[:16]}.jpg", small, pause=.25, binary=True, tries=3)
            c["t"] = f"thumbs/{sl}-{i}.jpg" if raw else ""
            if raw:
                open(os.path.join(thumbs, f"{sl}-{i}.jpg"), "wb").write(raw)
        w = wiki.get(t)
        out[s["name"]] = {"wiki": w, "photos": cands}
        notes.append(f"## {s['name']}\n{w['text'] if w else 'No Wikipedia article found under this title. Set \"wiki\" to the exact article title, or write the about line from your research.'}\n")
        log(f"  {s['name'][:24]:<24} wikipedia {'yes' if w else 'no '}  photos {len(cands)}")
    ctx.save("photos.json", out)
    open(ctx.file("wiki.md"), "w").write("\n".join(notes))
    names, sheets, br = list(out), [], Browser()
    for n, k in enumerate(range(0, len(names), 3)):
        rows = []
        for name in names[k:k + 3]:
            cells = "".join(f'<figure><img src="{html.escape(c["t"])}"><figcaption>{i} · {html.escape(c["file"][5:38])}</figcaption></figure>' for i, c in enumerate(out[name]["photos"]) if c["t"])
            rows.append(f"<h2>{html.escape(name)}</h2><div class=r>{cells or 'no candidates'}</div>")
        page = ctx.file(f"contact-{n + 1}.html")
        open(page, "w").write('<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#111;color:#fff;font:14px Arial;padding:10px;width:1620px}h2{font-size:17px;margin:10px 0 5px}.r{display:flex;flex-wrap:wrap;gap:6px}figure{margin:0;width:316px}img{width:316px;height:206px;object-fit:cover;display:block;background:#333}figcaption{font-size:12px;color:#ccc;white-space:nowrap;overflow:hidden;padding:2px 0 4px}</style>' + "".join(rows))
        png = ctx.file(f"contact-{n + 1}.png")
        sheets.append(png if br.ok() and br.shot("file://" + page, png, "[...document.images].every(i => i.complete)", .3, 30, True) else page)
    br.close()
    log("\nWikipedia notes: " + ctx.file("wiki.md"))
    if sheets and sheets[0].endswith(".png"):
        log("Contact sheets to LOOK AT before choosing photos (three stops per image, candidates numbered from 0):")
    else:
        log("No Chrome-family browser found for contact sheets. Look at the thumbnails directly in " + thumbs + " (named <stop>-<number>.jpg):")
    for sh in sheets:
        log("  " + sh)
    log('Then set "photo_picks": [numbers] on each stop in trip.json (best first, up to three). For a closer look, open build/thumbs/<stop>-<number>.jpg.')
    if stale:
        log("CANDIDATES CHANGED for: " + ", ".join(stale) + ". Their photo_picks still hold the old numbers. Look again and re-pick.")


def cmd_build(ctx, out=None):
    r, _ = need_route(ctx)
    trip = json.loads(json.dumps(ctx.trip))
    photos = ctx.load("photos.json") or {}
    places = ctx.load("places.json") or {"items": [], "totals": {}, "missing": ["all places (the places step has not run)"]}
    unreviewed = []
    for s, geo in zip(trip["stops"], r["stops"]):
        s.update(geo)
        info = photos.get(s["name"], {})
        cands = info.get("photos", [])
        picks = s.pop("photo_picks", None)
        if picks is None and cands:
            picks = [0]
            unreviewed.append(s["name"])
        s["img"] = [{k: cands[i][k] for k in ("u", "p", "by", "lic", "cap", "w")} for i in (picks or []) if isinstance(i, int) and 0 <= i < len(cands)]
        if info.get("wiki") and info["wiki"].get("url"):
            s["more"] = info["wiki"]["url"]
        for k in ("lat", "lng", "q", "wiki", "photo_query", "refine", "km_hint", "via", "_at", "_found"):
            s.pop(k, None)
    trip.pop("route_anchors", None)
    trip.update({k: r[k] for k in ("total_km", "line", "profile", "profile_step_km", "tunnels")})
    trip["places"], trip["place_totals"] = places["items"], places["totals"]
    trip["meta"].setdefault("checked", time.strftime("%d %b %Y").lstrip("0"))
    page = open(os.path.join(SKILL, "assets", "template.html")).read()
    data = json.dumps(trip, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    page = page.replace("__TITLE__", html.escape(trip["meta"]["title"])).replace("__TRIP__", data)
    out = os.path.abspath(out) if out else os.path.join(ctx.dir, slug(trip["meta"]["title"]) + ".html")
    open(out, "w").write(page)
    log(f"Wrote {out} ({os.path.getsize(out) // 1024} KB): {len(trip['stops'])} stops, {sum(1 for s in trip['stops'] if s['img'])} with photos, {len(trip['places'])} places")
    if unreviewed:
        log("Photos NOT reviewed (first candidate used) for: " + ", ".join(unreviewed) + '. Look at the contact sheets and set "photo_picks".')
    no_about = [s["name"] for s in trip["stops"] if not s.get("about")]
    if no_about:
        log('No "about" line for: ' + ", ".join(no_about))
    if places.get("missing"):
        log("Place data missing: " + ", ".join(places["missing"]))
    return out


def cmd_check(ctx, out=None):
    page = out or os.path.join(ctx.dir, slug(ctx.trip["meta"]["title"]) + ".html")
    if not os.path.exists(page):
        die("build the page first")
    br = Browser()
    if not br.ok():
        log("Could not take screenshots (no Chrome-family browser found). Open the page yourself to check it.")
        return
    url, mid = "file://" + os.path.abspath(page), max(2, len(ctx.trip["stops"]) // 2)
    shots = [("check-overview.png", "?skip&still", "window.__ready === true && window.__map.areTilesLoaded()", 2.5),
             ("check-stop.png", f"?stop={mid}&still", "window.__landed === true && window.__map.areTilesLoaded() && !!document.querySelector('#card h2')", 2.5)]
    done = [ctx.file(n) for n, q, ready, settle in shots if br.shot(url + q, ctx.file(n), ready, settle)]
    errors = br.js("window.__errors ? window.__errors.join(' | ') : ''")
    br.close()
    if len(done) < len(shots):
        log("The page did not finish loading in the test browser within 45 s. Run check again; if it keeps failing, something in the page is broken.")
    if errors:
        log("PAGE ERRORS: " + errors)
    if done:
        log("Screenshots to LOOK AT:")
        for d in done:
            log("  " + d)
        log("The first should show satellite imagery, the route line with numbered stops, the stop list with photos and the altitude strip. The second should show a stop close up with its photo card.")


def main():
    ap = argparse.ArgumentParser(description="Build an interactive trip map from a trip.json")
    ap.add_argument("command", choices=["route", "places", "photos", "build", "check", "all"])
    ap.add_argument("trip", help="path to trip.json")
    ap.add_argument("--out", help="output HTML path (default: next to trip.json)")
    a = ap.parse_args()
    ctx = Ctx(a.trip)
    if a.command in ("route", "all"):
        cmd_route(ctx)
    if a.command in ("places", "all"):
        cmd_places(ctx)
    if a.command in ("photos", "all"):
        cmd_photos(ctx)
    if a.command in ("build", "all"):
        cmd_build(ctx, a.out)
    if a.command == "check":
        cmd_check(ctx, a.out)


if __name__ == "__main__":
    main()
