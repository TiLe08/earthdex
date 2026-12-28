"""Height part, full mode only: how much lower is the ground now than in February 2000?

NASADEM and SRTM are two versions of heights from one Space Shuttle flight in February 2000.
Copernicus GLO-30 comes from radar satellites, mostly 2011 to 2015. AW3D30 comes from photos
taken between 2006 and 2011. All are free and need no login.

Height models never line up exactly, so each pair is first tied together on ground outside
the plain: a constant, a tilt, a term for height, and a small sideways shift.
"""
import json
import subprocess

import numpy as np
import rasterio
from rasterio.windows import from_bounds
from scipy.ndimage import map_coordinates, uniform_filter

WEST, EAST, SOUTH, NORTH = 44.12, 44.60, 14.42, 14.985
PIXEL = 1 / 3600
BLOCK = 10   # pixels per side of the saved cells (about 300 m)
S3 = "https://opentopography.s3.sdsc.edu/raster/"
SOURCES = {
    "copernicus": "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N14_00_E044_00_DEM/"
                  "Copernicus_DSM_COG_10_N14_00_E044_00_DEM.tif",
    "srtm": S3 + "SRTM_GL1/SRTM_GL1_srtm/N14E044.tif",
    "aw3d30": S3 + "AW3D30/AW3D30_global/ALPSMLC30_N014E044_DSM.tif",
    "nasadem": "https://nasademeuwest.blob.core.windows.net/nasadem-cog/v001/NASADEM_HGT_n14e044.tif",
}
NASADEM_KEY = "https://planetarycomputer.microsoft.com/api/sas/v1/token/nasadem"  # open to anyone


def load(name, lat, lon):
    url = SOURCES[name]
    if name == "nasadem":
        reply = subprocess.run(["curl", "-sfL", "--retry", "3", "-m", "60", NASADEM_KEY], capture_output=True, check=True)
        url += "?" + json.loads(reply.stdout)["token"]
    with rasterio.open("/vsicurl/" + url) as src:
        window = from_bounds(WEST - .01, SOUTH - .01, EAST + .01, NORTH + .01, src.transform).round_offsets().round_lengths()
        z, t = src.read(1, window=window).astype("f8"), src.window_transform(window)
    z[z < -100] = np.nan
    return map_coordinates(z, [(lat - t.f) / t.e - .5, (lon - t.c) / t.a - .5], order=1, cval=np.nan)


def prepare():
    """All four height models on one grid, and the ground that counts as flat."""
    lon, lat = np.meshgrid(np.arange(WEST, EAST - 1e-9, PIXEL) + PIXEL / 2, np.arange(NORTH, SOUTH, -PIXEL) - PIXEL / 2)
    z = {name: load(name, lat, lon) for name in SOURCES}
    base = z["copernicus"]
    down, right = np.gradient(base, 30.8, 29.8)
    slope = np.hypot(down, right)
    flat = uniform_filter(slope, 9) < 0.04
    return lon, lat, z, down, right, slope, flat


def tie_to(prepared, new, old):
    """Height change, new minus old, with the two maps tied together on ground outside the plain. Metres."""
    lon, lat, z, down, right, slope, flat = prepared
    plain = (lat > 14.76) & (lat < 14.94) & (lon > 44.25) & (lon < 44.36)
    terms = np.stack([np.ones_like(lon), lon - 44.3, lat - 14.8, (z["copernicus"] - 2300) / 1000, right, down], -1)
    gap = z[new] - z[old]
    ground = ~plain & np.isfinite(gap) & (slope < 0.35)
    use = ground.copy()
    for _ in range(6):
        fit = np.linalg.lstsq(terms[use], gap[use], rcond=None)[0]
        left = gap - terms @ fit
        use = ground & (np.abs(left) < 3 * 1.4826 * np.median(np.abs(left[use])))
    level = use & flat                                       # then level once more on flat ground only
    return left - terms[..., :3] @ np.linalg.lstsq(terms[level][:, :3], left[level], rcond=None)[0]


def tables(prepared):
    lon, lat, z, *_, flat = prepared
    base = z["copernicus"]
    rows, cols = base.shape[0] // BLOCK, base.shape[1] // BLOCK
    cut = lambda a: a[:rows * BLOCK, :cols * BLOCK].reshape(rows, BLOCK, cols, BLOCK)
    out = {}
    for name, new, old in (("copernicus_minus_nasadem", "copernicus", "nasadem"),
                           ("copernicus_minus_srtm", "copernicus", "srtm"),
                           ("aw3d30_minus_srtm", "aw3d30", "srtm")):
        change = tie_to(prepared, new, old)
        good = flat & np.isfinite(change)
        count = cut(good.astype(float)).sum((1, 3))
        total = cut(np.where(good, np.clip(change, -15, 15), 0)).sum((1, 3))
        with np.errstate(invalid="ignore", divide="ignore"):
            cm = np.where(count >= BLOCK ** 2 / 2, 100 * total / count, np.nan)
        # One row per latitude, one column per longitude, centimetres, blank where the ground is not flat.
        header = ["lat"] + [f"{WEST + (j + .5) * BLOCK * PIXEL:.4f}" for j in range(cols)]
        body = [[f"{NORTH - (i + .5) * BLOCK * PIXEL:.4f}"] + ["" if np.isnan(v) else int(round(v)) for v in cm[i]]
                for i in range(rows)]
        out[name] = (header, body)
    return out
