"""Radar part, full mode only: how fast is the ground moving away from the satellite?

Each LiCSAR file compares two passes of the Sentinel-1 satellites, 12 or 24 days apart.
The signal is a phase, like the hand of a clock: one full turn means 27.7 mm of movement.
In the middle of this plain the ground can move more than half a turn between passes, so
the phase alone is ambiguous there. We follow it in from the edge of the plain instead.

Throughout: positive numbers mean movement AWAY from the satellite.
"""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import rasterio
from rasterio.windows import Window
from scipy.ndimage import uniform_filter
from skimage.restoration import unwrap_phase

PORTAL = "https://gws-access.jasmin.ac.uk/public/nceo_geohazards/LiCSAR_products"
FRAMES = {"108D_07418_131313": "east A", "108D_07617_131313": "east B", "043A_07419_131313": "west"}
PLAIN = (14.80, 14.90, 44.285, 44.332)          # the sinking plain: south, north, west, east
SMALL_BASIN = (14.76, 14.80, 44.172, 44.208)    # a second, smaller sinking place to the west
BASIN_CENTRE = (14.780, 44.190)
# Known sinking ground, never used as still ground.
SINKING = ((14.76, 14.94, 44.25, 44.36), (14.74, 14.83, 44.14, 44.225))
# Same-sized boxes on other farm plains, where little sinking is expected. No single plain is
# inside all three frames, so east B uses one near Dhamar and the others use one near Amran.
CONTROL = {"108D_07418_131313": (15.66, 15.76, 43.937, 43.984),
           "043A_07419_131313": (15.66, 15.76, 43.937, 43.984),
           "108D_07617_131313": (14.52, 14.62, 44.385, 44.432)}
TURN_MM = 55.465763 / 2        # movement for one full turn of phase (half the radar wavelength)
MM = TURN_MM / (2 * np.pi)     # mm per radian
STEP = 0.001                   # pixel size of the files, degrees (about 100 m)
CELL = 3                       # pixels per side of the cells we report (about 300 m)
RIM = 42                       # pixels kept round the box; its outer half is the starting edge
WIDE = 90                      # pixels read round the box; the still ground is out here
MAX_DAYS = 25
PLANTED_BOWL = (300.0, 2.6, 1.1)  # made-up bowl: peak mm a year, half-widths north and east in km


def day(text):
    return date(int(text[:4]), int(text[4:6]), int(text[6:])).toordinal()


def days_between(pair):
    return day(pair[9:]) - day(pair[:8])


def web_page(url):
    done = subprocess.run(["curl", "-sfL", "--retry", "3", "-m", "120", url], capture_output=True, text=True)
    return done.stdout


def list_pairs(frame):
    page = web_page(f"{PORTAL}/{int(frame[:3])}/{frame}/interferograms/")
    pairs = sorted(set(re.findall(r"20\d{6}_20\d{6}", page)))
    if not pairs:
        raise RuntimeError(f"The portal listed no pairs for {frame}. Try again later.")
    return [p for p in pairs if 1 <= days_between(p) <= MAX_DAYS]


def file_links(frame, pair):
    """Older pairs have moved to the CEDA archive, so read the links on each pair's own page."""
    page = web_page(f"{PORTAL}/{int(frame[:3])}/{frame}/interferograms/{pair}")
    links = {}
    for kind in ("diff_unfiltered_pha", "unw", "cc"):
        found = re.search(rf"https?://[^'\"<> ]+/{pair}\.geo\.{kind}\.tif", page)
        links[kind] = found[0] if found else \
            f"{PORTAL}.public/{int(frame[:3])}/{frame}/interferograms/{pair}/{pair}.geo.{kind}.tif"
    return links


class Area:
    """Pixel positions of one box in one frame, with its heights and look direction."""

    def __init__(self, frame, box):
        south, north, west, east = box
        base = f"{PORTAL}/{int(frame[:3])}/{frame}/metadata/{frame}.geo."
        with rasterio.open("/vsicurl/" + base + "hgt.tif") as src:
            t = src.transform
            top, bottom = round((t.f - north) / STEP), round((t.f - south) / STEP)
            left, right = round((west - t.c) / STEP), round((east - t.c) / STEP)
            self.window = Window(left - WIDE, top - WIDE, right - left + 2 * WIDE, bottom - top + 2 * WIDE)
            self.height = src.read(1, window=self.window).astype("f4")
            # Centre of the first 300 m cell
            self.lat0, self.lon0 = t.f - (top - RIM + 1.5) * STEP, t.c + (left - RIM + 1.5) * STEP
        self.height[self.height == 0] = np.nan
        self.look = {}
        for part in "ENU":
            with rasterio.open(f"/vsicurl/{base}{part}.tif") as src:
                values = src.read(1, window=self.window)[WIDE:-WIDE, WIDE:-WIDE]
                self.look[part] = float(values[values != 0].mean()) if (values != 0).any() else np.nan
        # Still ground is everything outside the plain (the box plus about 4 km).
        self.outside = np.ones(self.height.shape, bool)
        self.outside[WIDE - 40:-WIDE + 40, WIDE - 35:-WIDE + 28] = False
        y, x = np.mgrid[:self.height.shape[0], :self.height.shape[1]]
        lat, lon = t.f - (top - WIDE + y + .5) * STEP, t.c + (left - WIDE + x + .5) * STEP
        for a, b, c, d in SINKING:
            self.outside &= ~((lat > a) & (lat < b) & (lon > c) & (lon < d))
        self.trend = np.stack([np.ones_like(self.height), y / 100, x / 100, np.nan_to_num(self.height) / 1000], -1)
        self.block = (y // 20) * 100 + x // 20              # 2 km squares, for the still-ground check
        self.even = (y // 20 + x // 20) % 2 == 0            # every other square, like a chessboard
        mid = (np.array(self.height.shape) - 1) / 2
        self.north_km = -(y - mid[0]) * STEP * 110.6
        self.east_km = (x - mid[1]) * STEP * 107.6

    def bowl(self):
        """The made-up bowl, mm a year, on this area's pixels."""
        peak, north, east = PLANTED_BOWL
        return peak * np.exp(-0.5 * ((self.north_km / north) ** 2 + (self.east_km / east) ** 2))


def fit_trend(area, unwrapped, ground):
    """Tilt and height-linked weather, fitted on still ground, ignoring outliers."""
    use = ground.copy()
    for _ in range(5):
        fit = np.linalg.lstsq(area.trend[use], unwrapped[use], rcond=None)[0]
        left = unwrapped - area.trend @ fit
        spread = 1.4826 * np.median(np.abs(left[use]))
        use = ground & (np.abs(left) < max(1.0, 2.5 * spread))
    return area.trend @ fit, use


def flatten(raw, trend, ground):
    """Take the trend off the raw phase and set the still ground to zero."""
    z = np.where(raw != 0, np.exp(1j * (raw - trend)), 0)
    return z * np.exp(-1j * np.angle(z[ground].sum()))


def smooth(z, size=3):
    return uniform_filter(z.real, size) + 1j * uniform_filter(z.imag, size)


def follow(z):
    """Average to 300 m cells, then follow the phase across the plain from its edge. Radians."""
    cut = WIDE - RIM
    cells = smooth(smooth(z, CELL)[cut:-cut, cut:-cut][1::CELL, 1::CELL])
    phase = np.asarray(unwrap_phase(np.ma.array(np.angle(cells), mask=np.abs(cells) < 0.2), rng=1).filled(np.nan))
    edge = np.ones(phase.shape, bool)
    half = RIM // CELL // 2
    edge[half:-half, half:-half] = False
    return phase - 2 * np.pi * np.round(np.nanmedian(phase[edge]) / (2 * np.pi))


def read_pair(frame, pair, areas):
    """Everything we need from one pair of dates: phases in mm for each box, or None if unusable."""
    links = file_links(frame, pair)
    layers = {}
    for kind, url in links.items():
        for attempt in range(4):
            try:
                with rasterio.open("/vsicurl/" + url) as src:
                    layers[kind] = {b: np.nan_to_num(src.read(1, window=a.window).astype("f4")) for b, a in areas.items()}
                break
            except rasterio.errors.RasterioError:
                if attempt == 3:
                    print("  could not read", pair, kind, flush=True)
                    return None
    out = {}
    for name, a in areas.items():
        raw, unwrapped, quality = (layers[k][name] for k in ("diff_unfiltered_pha", "unw", "cc"))
        ground = a.outside & (unwrapped != 0) & (raw != 0) & (quality >= 128) & np.isfinite(a.height)
        inside = raw[WIDE:-WIDE, WIDE:-WIDE]
        if ground.sum() < 1500 or (inside != 0).mean() < 0.5:
            continue
        trend, used = fit_trend(a, unwrapped, ground)
        z = flatten(raw, trend, used)
        out[name] = follow(z) * MM
        if name == "mabar":
            # Still-ground check: fit on half the squares, measure the other half.
            trend, used = fit_trend(a, unwrapped, ground & a.even)
            z = flatten(raw, trend, used)
            test = ground & ~a.even
            out["still"] = {b: np.angle(z[test & (a.block == b)].sum()) * MM
                            for b in np.unique(a.block[test]) if (test & (a.block == b)).sum() >= 100}
        if name == "control":
            # Plant a made-up bowl in the real data of the control plain.
            bowl = a.bowl() * days_between(pair) / 365.25 / MM
            planted = np.where(raw != 0, np.angle(np.exp(1j * (raw + bowl))), 0)
            out["planted"] = follow(flatten(planted, trend, used)) * MM
    return out


def read_frame(frame):
    areas = {"mabar": Area(frame, PLAIN), "basin": Area(frame, SMALL_BASIN), "control": Area(frame, CONTROL[frame])}
    pairs = list_pairs(frame)
    print(frame, len(pairs), "pairs of", MAX_DAYS, "days or less", flush=True)
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda p: read_pair(frame, p, areas), pairs))
    return areas, {p: r for p, r in zip(pairs, results) if r}


PLACES = ("mabar", "basin", "control", "planted")


def summarise(frames):
    """Turn every pair of every frame into the small tables that quick mode reads."""
    edge = RIM // CELL
    box = np.s_[edge:-edge, edge:-edge]
    speeds, tables = {}, {}
    for frame, (areas, pairs) in frames.items():
        for place in PLACES:
            names = [p for p in pairs if place in pairs[p]]
            phase = np.array([pairs[p][place] for p in names])
            days = np.array([days_between(p) for p in names], float)
            if not names:                      # this frame does not cover the place
                phase, days = np.full((2,) + frame_shape(areas[place]), np.nan), np.array([12.0, 24.0])
            speeds[frame, place] = dict(
                names=names, phase=phase, days=days,
                short=speed(phase[days <= 13], days[days <= 13]),
                long=speed(phase[days > 13], days[days > 13]),
                steady=steady_speed(phase, days))

    # The middle: the fastest quarter of the box, chosen once, from the 12-day pairs of the two east frames.
    east = np.mean([speeds[f, "mabar"]["short"][box] for f, v in FRAMES.items() if v != "west"], axis=0)
    middle = east >= np.nanpercentile(east, 75)
    first_frame = next(iter(frames))
    first = frames[first_frame][0]["control"]
    truth_map = smooth(smooth(first.bowl() + 0j, CELL)[WIDE - RIM:RIM - WIDE, WIDE - RIM:RIM - WIDE][1::CELL, 1::CELL]).real[box]
    truth_middle = truth_map >= np.percentile(truth_map, 75)

    basin = frames[first_frame][0]["basin"]
    i, j = np.indices(frame_shape(basin))
    basin_middle = np.hypot((basin.lat0 - i * CELL * STEP - BASIN_CENTRE[0]) * 110.6,
                            (basin.lon0 + j * CELL * STEP - BASIN_CENTRE[1]) * 107.6)[box] < 0.6      # 1.2 km across
    middles = {"mabar": middle, "basin": basin_middle, "control": middle, "planted": truth_middle}

    maps, pair_rows, still, look = {p: [] for p in PLACES}, [], [], []
    for frame, (areas, pairs) in frames.items():
        view = FRAMES[frame]
        look.append([view, frame] + [round(areas["mabar"].look[k], 4) for k in "ENU"])
        for place in maps:
            s, area = speeds[frame, place], areas["control" if place == "planted" else place]
            for (i, j), v in np.ndenumerate(s["short"]):
                inside = edge <= i < s["short"].shape[0] - edge and edge <= j < s["short"].shape[1] - edge
                if place != "mabar" and not inside:
                    continue
                k = (i - edge, j - edge)
                chosen = inside and bool(middles[place][k])
                row = [view, i, j, round(area.lat0 - i * CELL * STEP, 4), round(area.lon0 + j * CELL * STEP, 4),
                       int(inside), int(chosen)] + [whole(s[n][i, j]) for n in ("short", "long", "steady")]
                maps[place].append(row + ([whole(truth_map[k])] if place == "planted" else []))
        for name in sorted(pairs):
            row = [view, name[:8], name[9:], days_between(name)]
            for place, core in middles.items():
                p = pairs[name].get(place)
                if p is None:
                    row += [""] * (4 if place == "mabar" else 2)
                    continue
                p = p[box]
                row += [tenth(p), tenth(p[core])]
                if place == "mabar":
                    raw = (p + TURN_MM / 2) % TURN_MM - TURN_MM / 2
                    row += [tenth(raw), tenth(raw[core])]
            pair_rows.append(row)
        blocks = sorted({b for p in pairs.values() for b in p.get("still", {})})
        for b in blocks:
            seen = [(p["still"][b], days_between(n)) for n, p in pairs.items() if b in p.get("still", {})]
            if len(seen) >= len(pairs) / 2:
                mm, days = np.array(seen).T
                still.append([view, b, len(seen), round(mm.sum() / days.sum() * 365.25, 1)])
    cols = "view,row,col,lat,lon,in_box,in_middle,speed_12day,speed_24day,speed_steady".split(",")
    tables["map_mabar"] = (cols, maps["mabar"])
    tables["map_basin"] = (cols, maps["basin"])
    tables["map_control"] = (cols, maps["control"])
    tables["map_planted"] = (cols + ["true_speed"], maps["planted"])
    tables["pairs"] = ("view,start,end,days,box,middle,box_uncorrected,middle_uncorrected,basin_box,basin_middle,control_box,control_middle,"
                       "planted_box,planted_middle").split(","), pair_rows
    tables["still_ground"] = ("view,square,pairs,speed".split(","), still)
    tables["look_direction"] = ("view,frame,east,north,up".split(","), look)
    return tables


def frame_shape(area):
    """Rows and columns of 300 m cells that follow() gives for this area."""
    return tuple(len(range(1, n - 2 * (WIDE - RIM), CELL)) for n in area.height.shape)


def speed(phase, days):
    """Total movement divided by total time, mm a year, for each cell."""
    seen = np.isfinite(phase)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(seen, phase, 0).sum(0) / (seen * days[:, None, None]).sum(0) * 365.25


def steady_speed(phase, days):
    """A second way that needs no following: which one steady speed lines up all the raw phases best?"""
    z = np.where(np.isfinite(phase), np.exp(1j * phase / MM), 0).reshape(len(days), -1)
    trial = np.arange(-400.0, 420.0, 2.0)
    fit = np.abs(np.exp(-1j * np.outer(trial, days) / 365.25 / MM) @ z)
    best = trial[fit.argmax(0)]
    best[(z != 0).sum(0) < len(days) / 2] = np.nan
    return best.reshape(phase.shape[1:])


def whole(x):
    return "" if not np.isfinite(x) else int(round(float(x)))


def tenth(cells):
    return "" if np.isfinite(cells).mean() < 0.5 else round(float(np.nanmean(cells)), 1)
