"""Shared parts: where the island was, how the free satellite pictures are found and read, and how new land is measured.

Pictures come from the open catalogue of the Microsoft Planetary Computer. No login is needed.
  Sentinel-2 level 2A              10 to 20 m, from 2017 here
  Landsat 4, 5, 7 and 8 level 2    30 m, from 1986 here

What counts as what
  Land        A pixel is land, or wet sand, where the water index (green minus short-wave infrared, divided by their sum) is
              below 0.1 and short-wave infrared is clearly brighter than in the open sea of the same picture. Deep water is
              near 1 and dry sand near -0.3. Foam and mud in the water don't pass.
              Patches smaller than 0.1 hectare are dropped.
  Old shore   The middle shoreline of all clear Sentinel-2 pictures from 1 January to 13 October 2018, before the storm:
              a pixel is old sea if it was water in more than half of them. Every distance and area here uses this one line.
  New land    Land in the old sea, at least 30 m from the old shore, on the south-west side of the river. The dividing line runs at
              right angles to the coast through the gap where the river reached the sea in 2026. New land also lies north-east
              of it, but that runs out of the square, so it isn't counted. Beach that has grown wider is counted.
  Distance    From the farthest pixel of new land to the nearest point of the old shore.
"""
import csv, os, time, warnings
from datetime import datetime
import numpy as np
from scipy import ndimage

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("ISLAND_CACHE", os.path.join(HERE, "cache"))      # small crops are kept here
LON, LAT, HALF_M, PIXEL_M = 52.2440, 16.1860, 2200, 10                   # middle, half width and pixel size of the square
SIZE = 2 * HALF_M // PIXEL_M
UTM = "EPSG:32639"
SEA_POINT = (52.249, 16.186)                  # the pictures must cover this
STORM = "2018-10-14"                          # cyclone Luban's landfall
ASIDE_M = 30                                  # new land closer to the old shore than this isn't counted
SMALLEST = 10                                 # pixels, 0.1 hectare
FAR_M = 1700                                  # "land" farther out than this is cloud or sun glint, so the picture is left out
DRIER, WET_SAND, WETTER = 0.0, 0.1, 0.15       # limits of the water index: only drier sand, sand in general, and very wet sand too
BANDS = {"S2": ("B11", "B04", "B03", "B02"), "LS": ("swir16", "red", "green", "blue")}


# ---------- finding and reading pictures (only for the full runs)

def search(collection, start, end, cloud):
    """Catalogue entries over the island, grouped into one list for each pass of a satellite."""
    import pystac_client
    lon, lat = SEA_POINT
    for attempt in range(6):
        try:
            catalogue = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
            found = list(catalogue.search(collections=[collection], datetime=f"{start}/{end}",
                         bbox=(lon - .001, lat - .001, lon + .001, lat + .001)).items())
            break
        except Exception:
            if attempt == 5:
                raise
            time.sleep(5 * (attempt + 1))
    passes = {}
    for item in found:
        if item.properties["eo:cloud_cover"] <= cloud and ("swir16" in item.assets or "B11" in item.assets):
            passes.setdefault((item.datetime.strftime("%Y-%m-%d"), item.id[:4].strip("_")), []).append(item)
    out = []
    for key in sorted(passes):                # fullest tile first
        out.append(sorted(passes[key], key=lambda i: i.properties.get("s2:nodata_pixel_percentage", 0)))
    return out


def read(items, most_missing=0.02):
    """Reflectance (short-wave infrared, red, green, blue) on the shared grid, or None if no tile covers the square."""
    import planetary_computer, rasterio
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.vrt import WarpedVRT
    first = items[0]
    kind = "S2" if first.id.startswith("S2") else "LS"
    path = os.path.join(CACHE, f"{first.datetime:%Y%m%d}_{first.id[:4].strip('_')}.npz")
    if os.path.exists(path):
        a = np.load(path)["a"]
        return None if a.size == 1 else a.astype("f4") / 1e4
    os.makedirs(CACHE, exist_ok=True)
    x, y = Transformer.from_crs(4326, UTM, always_xy=True).transform(LON, LAT)
    grid = from_origin(x - HALF_M, y + HALF_M, PIXEL_M, PIXEL_M)
    best = None
    for item in items:
        layers = []
        for band in BANDS[kind]:
            for attempt in range(5):
                try:
                    with rasterio.open(planetary_computer.sign(item.assets[band].href)) as f:
                        with WarpedVRT(f, crs=UTM, transform=grid, width=SIZE, height=SIZE, resampling=Resampling.bilinear) as v:
                            layers.append(v.read(1).astype("f4"))
                    break
                except Exception:
                    if attempt == 4:
                        raise
                    time.sleep(3 * (attempt + 1))
        raw = np.stack(layers)
        missing = (raw == 0).any(0)
        if missing.mean() > most_missing:
            continue
        if kind == "S2":                      # files processed with version 04.00 or later have 1000 added
            a = (raw - (1000 if float(item.properties["s2:processing_baseline"]) >= 4 else 0)) / 1e4
        else:
            a = raw * 2.75e-5 - 0.2
        a[:, missing] = -1                    # marks gaps
        best = np.clip(a, -1, 3)
        break
    np.savez_compressed(path, a=np.zeros(1) if best is None else np.round(best * 1e4).astype("i2"))
    return best


# ---------- measuring

def index(a):
    """Above 0 for water, below 0 for land."""
    return (a[2] - a[0]) / np.maximum(a[2] + a[0], 0.01)


def is_land(a, limit=WET_SAND, sea=None):
    """Land and wet sand. The brightness of the open sea is taken from the right-hand third of the square."""
    open_sea = a[0][:, -SIZE // 3:] if sea is None else a[0][sea]
    good = open_sea[open_sea > -1]
    return (index(a) <= limit) & (a[0] > np.median(good) + 0.04) & (a[0] > -1)


def old_sea(pictures, limit=WET_SAND):
    """Old sea (True) and the distance of each of its pixels from the old shore in metres."""
    water = np.mean([~is_land(a, limit) for a in pictures], 0) > 0.5
    patches, _ = ndimage.label(water)
    sea = patches == patches[-5, -5]          # the patch that holds the open sea, so ponds on land don't count
    return sea, ndimage.distance_transform_edt(sea) * PIXEL_M


def south_west():
    """True on the south-west side of the river: the dividing line starts at column 150, row 78 and heads out to sea."""
    row, col = np.indices((SIZE, SIZE))
    return 0.90 * (row - 78) - 0.43 * (col - 150) >= 0


def new_land(a, sea, distance, limit=WET_SAND, everywhere=False):
    """Mask of new land."""
    land = is_land(a, limit) & sea & (distance >= ASIDE_M)
    if not everywhere:
        land &= south_west()
    patches, n = ndimage.label(land)
    if n:
        sizes = np.bincount(patches.ravel())
        sizes[0] = 0
        land = sizes[patches] >= SMALLEST
    return land


def area_ha(land):
    return float(land.sum() * PIXEL_M ** 2 / 1e4)


def farthest_m(land, distance):
    return float(distance[land].max()) if land.any() else 0.0


def cloud_share(a, distance):
    """Share of the old sea that is white in every colour. Dry sand is much darker in blue than in red."""
    white = (a[3] > 0.28) & (a[0] > 0.20) & (a[3] > 0.8 * a[1])
    return float(white[distance > 50].mean())


# ---------- small tables

def write_table(name, rows):
    with open(os.path.join(HERE, name), "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_table(name):
    with open(os.path.join(HERE, name)) as f:
        return list(csv.DictReader(f))


def when(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M")
