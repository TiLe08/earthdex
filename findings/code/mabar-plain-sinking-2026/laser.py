"""Laser part, full mode only: heights from NASA's ICESat-2 satellite, 2018 to now.

ICESat-2 measures ground height every 20 m along thin lines and comes back to nearly the same
lines every 91 days. We use its open ATL06 heights through OpenAltimetry (no login) in two ways:

1. Repeats: laser against laser, same track, two dates, points within 45 m of each other.
2. Timeline: laser against the Copernicus height map, at one spot the laser crosses again and again.

Every pass is levelled on flat ground outside the sinking places, so only extra sinking is left.
"""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from rasterio.windows import from_bounds
from scipy.ndimage import map_coordinates, uniform_filter
from scipy.spatial import cKDTree

import heights

API = "https://openaltimetry.earthdatacloud.nasa.gov/data/api"
GEOID = "https://cdn.proj.org/us_nga_egm08_25.tif"      # sea-level surface that Copernicus heights use
TRACKS = (113, 121, 555, 563, 1005, 1058)               # every track that crosses the area
AREA = "minx=44.12&miny=14.42&maxx=44.60&maxy=14.985"
MATCH_M = 45
SPOTS = {  # where the laser comes back to the same ground: south, north, west, east, least points
    "mabar": (14.82, 14.86, 44.312, 44.3185, 100),
    "basin": (14.775, 14.789, 44.178, 44.1825, 15),
}
REPEATS = {  # wider areas in which repeats are looked for: the middle of the bowl, and the small basin
    "mabar": (14.82, 14.86, 44.293, 44.325, 100),
    "basin": (14.773, 14.789, 44.176, 44.208, 15),
}


def ask(url, keep=None):
    if keep is not None and keep.exists():
        return json.loads(keep.read_text())
    done = subprocess.run(["curl", "-sfL", "--retry", "4", "-m", "120", url], capture_output=True, text=True)
    answer = json.loads(done.stdout)
    if keep is not None:
        keep.write_text(done.stdout)
    return answer


def year(d):
    return int(d[:4]) + (int(d[5:7]) - 1 + int(d[8:10]) / 30.4) / 12


def within(lat, lon, box):
    return (lat > box[0]) & (lat < box[1]) & (lon > box[2]) & (lon < box[3])


def passes(prepared, folder):
    """Each pass as arrays: position, laser minus Copernicus, flat or not, outside the sinking places or not."""
    lon, lat, z, _, _, slope, _ = prepared
    level = uniform_filter(slope, 7)
    at = lambda grid, y, x: map_coordinates(grid, [(lat[0, 0] - y) * 3600, (x - lon[0, 0]) * 3600], order=1, cval=np.nan)
    with rasterio.open("/vsicurl/" + GEOID) as src:
        window = from_bounds(43.9, 14.2, 44.8, 15.2, src.transform).round_offsets().round_lengths()
        geoid, t = src.read(1, window=window).astype(float), src.window_transform(window)
    folder.mkdir(exist_ok=True)
    jobs = [(track, d) for track in TRACKS for d in ask(f"{API}/v2/icesat2/collections/atl06/tracks/{track}/dates")["dates"]]

    def fetch(job):
        track, d = job
        try:
            return ask(f"{API}/icesat2/atl06?date={d}&{AREA}&trackId={track}&client=portal&outputFormat=json",
                       folder / f"atl06_{track}_{d}.json")
        except json.JSONDecodeError:
            print("  no answer for track", track, d)
            return {}

    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(fetch, jobs))
    out = []
    for (track, d), answer in zip(jobs, answers):
        points = [np.array(s["lat_lon_elev"], float).reshape(-1, 3) for s in answer.get("series", [])]
        points = np.concatenate(points) if points else np.zeros((0, 3))
        y, x, h = points[(points[:, 2] > 500) & (points[:, 2] < 4500)].T
        if len(y) < 50:
            continue
        n = map_coordinates(geoid, [(y - t.f) / t.e - .5, (x - t.c) / t.a - .5], order=1)
        gap = h - n - at(z["copernicus"], y, x)
        sinking = within(y, x, (14.76, 14.94, 44.25, 44.36)) | within(y, x, (14.74, 14.83, 44.14, 44.225))
        keep = np.isfinite(gap) & (np.abs(gap) < 15)
        out.append(dict(track=track, date=d, lat=y[keep], lon=x[keep], gap=gap[keep], slope=at(level, y, x)[keep],
                        outside=~sinking[keep]))
    return jobs, out


def spread(v):
    return 1.4826 * np.median(np.abs(v - np.median(v)))


def tables(prepared, folder):
    lon, lat, z, *_ = prepared
    jobs, all_passes = passes(prepared, folder)
    print(len(jobs), "laser passes listed,", len(all_passes), "with data")

    # Level each pass on flat outside ground. Cloudy or thin passes are left out by a fixed rule.
    good = []
    for p in all_passes:
        ref = p["outside"] & (p["slope"] < 0.045)
        near = ref & (np.abs(p["gap"] - (np.median(p["gap"][ref]) if ref.any() else 0)) < 2)
        p["points_outside"], p["scatter"] = near.sum(), spread(p["gap"][near]) if near.any() else 9
        p["offset"] = np.median(p["gap"][near]) if near.any() else np.nan
        p["ref"] = near
        if near.sum() >= 60 and p["scatter"] < 0.4:
            good.append(p)
    middle = np.median([p["offset"] for p in good])
    good = [p for p in good if abs(p["offset"] - middle) < 0.7]
    print(len(good), "passes kept")

    repeats, control = [], []
    for a in good:
        for b in good:
            if a["track"] != b["track"] or year(b["date"]) - year(a["date"]) < 0.4:
                continue
            tree = cKDTree(np.c_[a["lat"] * 110600, a["lon"] * 107600])
            far, nearest = tree.query(np.c_[b["lat"] * 110600, b["lon"] * 107600])
            hit = far < MATCH_M
            change = np.where(hit, b["gap"] - a["gap"][np.minimum(nearest, len(a["gap"]) - 1)], np.nan)
            ref = hit & b["ref"]
            if ref.sum() < 60:
                continue
            change = change - np.median(change[ref])
            for place, box in REPEATS.items():
                use = hit & within(b["lat"], b["lon"], box) & (b["slope"] < (0.05 if place == "mabar" else 0.09))
                if use.sum() >= box[4]:
                    repeats.append([place, a["track"], a["date"], b["date"], int(use.sum()), round(np.median(change[use]), 3),
                                    round(b["lat"][use].mean(), 4), round(b["lon"][use].mean(), 4)])
            # The same sum for 1.7 km stretches of flat outside ground.
            piece = np.floor(b["lat"] / 0.015).astype(int)
            for k in np.unique(piece[ref]):
                use = ref & (piece == k)
                if use.sum() >= 25:
                    control.append([a["track"], a["date"], b["date"], int(use.sum()), round(np.median(change[use]), 3)])

    # Timeline at the two spots: Copernicus minus NASADEM there, then laser minus Copernicus on each date.
    change = heights.tie_to(prepared, "copernicus", "nasadem")
    timeline = []
    for place, box in SPOTS.items():
        for p in good:
            use = within(p["lat"], p["lon"], box) & (p["slope"] < (0.05 if place == "mabar" else 0.09))
            if use.sum() < box[4]:
                continue
            # Mark a pass that only touches one end of the spot. Also note where its line crosses the middle.
            centre = (box[0] + box[1]) / 2
            north = (p["lat"][use] > centre).sum()
            whole = int(min(north, use.sum() - north) >= box[4] / 5)
            crossing = np.polyval(np.polyfit(p["lat"][use] - centre, p["lon"][use], 1), 0)
            row, col = ((lat[0, 0] - p["lat"][use]) * 3600).round().astype(int), ((p["lon"][use] - lon[0, 0]) * 3600).round().astype(int)
            timeline.append([place, p["track"], p["date"], int(use.sum()), round(np.median(p["gap"][use]) - p["offset"], 3),
                             round(np.nanmean(uniform_filter(np.nan_to_num(change), 11)[row, col]), 3), int(p["points_outside"]), round(p["scatter"], 2),
                             round(crossing, 4), whole])
    return {
        "laser_repeats": ("place,track,first,second,points,change_m,lat,lon".split(","), repeats),
        "laser_control": ("track,first,second,points,change_m".split(","), control),
        "laser_timeline": ("place,track,date,points,laser_minus_copernicus_m,copernicus_minus_nasadem_m,"
                           "outside_points,outside_scatter_m,line_lon,sees_whole_spot".split(","), timeline),
    }
