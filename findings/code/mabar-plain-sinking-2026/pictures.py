"""Draw the two maps, from the tables in data/ and one free Sentinel-2 picture (a few MB, no login).

    python pictures.py

Writes sinking-speed.webp and height-change.webp into pictures/.
"""
import csv
import io
import os
from pathlib import Path

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", MPLBACKEND="Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm
from PIL import Image
from rasterio.transform import from_bounds
from rasterio.warp import reproject

from quick import table

HERE = Path(__file__).resolve().parent
SENTINEL2 = ("https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/38/P/MB/2026/12/"
             "S2A_38PMB_20261207_1_L2A/TCI.tif")
SHAPE = 1 / np.cos(np.radians(14.84))     # makes a kilometre the same length both ways
MAX_BYTES = 148_000


def background(west, east, south, north, width=1100):
    """Sentinel-2 picture of 7 December 2026, turned pale grey so the colours on top can be read."""
    height = round(width * (north - south) / (east - west) * SHAPE)
    out = np.zeros((3, height, width), "u1")
    with rasterio.open("/vsicurl/" + SENTINEL2) as src:
        for band in range(3):
            reproject(rasterio.band(src, band + 1), out[band], dst_crs="EPSG:4326", resampling=rasterio.enums.Resampling.average,
                      dst_transform=from_bounds(west, south, east, north, width, height))
    grey = out.mean(0)
    low, high = np.percentile(grey, (1, 99))
    return 0.35 + 0.6 * np.clip((grey - low) / (high - low), 0, 1)


def frame(west, east, south, north, title):
    fig, ax = plt.subplots(figsize=(8, 8 * (north - south) / (east - west) * SHAPE + .9), dpi=125)
    ax.imshow(background(west, east, south, north), cmap="gray", vmin=0, vmax=1, extent=(west, east, south, north), aspect=SHAPE)
    ax.set_xlim(west, east)
    ax.set_ylim(south, north)
    ax.set_title(title, fontsize=12, loc="left")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.2f} E")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.2f} N")
    ax.set_xticks(np.arange(np.ceil(west / .05) * .05, east, .05))
    ax.set_yticks(np.arange(np.ceil(south / .05) * .05, north, .05))
    ax.tick_params(labelsize=9)
    x, y, km = east - .012 - 5 / 107.6, south + .006, 1 / 107.6
    ax.plot([x, x + 5 * km], [y, y], color="black", lw=5, solid_capstyle="butt")
    ax.plot([x, x + 5 * km], [y, y], color="white", lw=2.5, solid_capstyle="butt")
    ax.text(x + 2.5 * km, y + .002, "5 km", ha="center", fontsize=10, bbox=dict(fc="white", ec="none", pad=1.5, alpha=.85))
    return fig, ax


def save(fig, name):
    buffer = io.BytesIO()
    fig.savefig(buffer, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    picture = Image.open(buffer).convert("RGB")
    for quality in range(88, 30, -4):
        out = io.BytesIO()
        picture.save(out, "WEBP", quality=quality, method=6, exif=b"")
        if out.tell() < MAX_BYTES:
            break
    (HERE / "pictures" / f"{name}.webp").write_bytes(out.getvalue())
    print(name, picture.size, f"{out.tell() / 1000:.0f} KB")


def speed_map():
    """Average of the two east views, 24-day pairs."""
    m = table("map_mabar")
    grid = {}
    for v in ("east A", "east B"):
        use = m["view"] == v
        z = np.full((int(m["row"].max()) + 1, int(m["col"].max()) + 1), np.nan)
        z[m["row"][use].astype(int), m["col"][use].astype(int)] = m["speed_24day"][use] / 10
        grid[v] = z
    use = m["view"] == "east A"
    lat, lon = np.unique(m["lat"][use])[::-1], np.unique(m["lon"][use])
    z = np.mean(list(grid.values()), 0)
    fig, ax = frame(44.215, 44.395, 14.755, 14.945, "Ma'bar plain, Yemen: speed away from the satellite, 2023 to 2026")
    levels = [3, 6, 9, 12, 15, 18, 21, 24, 27, 30]
    cmap = plt.get_cmap("YlGnBu", len(levels) - 1)
    layer = ax.pcolormesh(lon, lat, np.where(z >= levels[0], z, np.nan), cmap=cmap, norm=BoundaryNorm(levels, cmap.N), alpha=.82, lw=0)
    ax.contour(lon, lat, np.nan_to_num(z), levels=[6, 12, 18, 24], colors="black", linewidths=.7)
    bar = fig.colorbar(layer, ax=ax, shrink=.7, pad=.02)
    bar.set_label("cm a year, seen from the east", fontsize=10)
    save(fig, "sinking-speed")


def height_map():
    with open(HERE / "data" / "copernicus_minus_nasadem.csv") as f:
        grid = list(csv.reader(f))
    lon, lat = np.array(grid[0][1:], float), np.array([r[0] for r in grid[1:]], float)
    z = np.array([[float(v) if v else np.nan for v in r[1:]] for r in grid[1:]]) / 100
    fig, ax = frame(44.14, 44.40, 14.735, 14.945, "Height change on flat ground, from 2000 to 2011-2013")
    levels = [-5, -4, -3, -2, -1, 1, 2, 3, 4, 5]
    cmap = plt.get_cmap("PuOr", len(levels) - 1)
    layer = ax.pcolormesh(lon, lat, np.where(np.abs(z) >= 1, z, np.nan), cmap=cmap, norm=BoundaryNorm(levels, cmap.N), alpha=.88, lw=0)
    for x, y, text in ((44.305, 14.916, "Ma'bar plain"), (44.190, 14.805, "Small basin")):
        ax.text(x, y, text, ha="center", fontsize=11, bbox=dict(fc="white", ec="none", pad=2, alpha=.85))
    bar = fig.colorbar(layer, ax=ax, shrink=.7, pad=.02, ticks=levels)
    bar.set_label("metres (orange = lower than in 2000)", fontsize=10)
    save(fig, "height-change")


if __name__ == "__main__":
    (HERE / "pictures").mkdir(exist_ok=True)
    height_map()
    speed_map()
