"""Makes the two pictures and the height profiles from the Copernicus map.

  python pictures.py          downloads the heights if they aren't in the cache yet

heights.webp      height map of the five domes and the volcano
fine-relief.webp  the same heights with the broad shape taken out, so shallow gullies and stream beds show
profiles.csv      height along three straight lines over the domes, for a graph
"""
import csv, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.ndimage import map_coordinates
from PIL import Image
from heights import *

OUT = os.environ.get("DOMES_PICTURES", os.path.join(HERE, "..", "..", "assets", "libya-smooth-domes-2026"))
INK = "#1a1a1a"
CREDIT = ("Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018\n"
          "provided under COPERNICUS by the European Union and ESA; all rights reserved")
LIMIT = 150 * 1000            # bytes


def save(fig, name):
    """Save as WebP with no hidden data, lowering the quality until the file is small enough."""
    fig.canvas.draw()
    im = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())).convert("RGB")
    plt.close(fig)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    for quality in range(90, 30, -3):
        im.save(path, quality=quality, method=6)
        if os.path.getsize(path) < LIMIT:
            break
    print(f"{name}: {im.width} x {im.height}, {os.path.getsize(path) / 1000:.0f} KB, quality {quality}")


def base(m, image, side_room=0, **kw):
    """A north-up picture with latitude and longitude on the edges."""
    east, south = m.west + m.z.shape[1] / m.n, m.north - m.z.shape[0] / m.n
    left, right, top, bottom, wide = .75, .15 + side_room, .15, .85, 10           # inches
    map_w = wide - left - right
    map_h = map_w * (m.north - south) * KM_LAT / ((east - m.west) * KM_LON)
    tall = map_h + top + bottom
    fig = plt.figure(figsize=(wide, tall), dpi=100)
    ax = fig.add_axes([left / wide, bottom / tall, map_w / wide, map_h / tall])
    ax.imshow(image, extent=[m.west, east, south, m.north], aspect="auto", interpolation="lanczos", **kw)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.1f}° E")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}° N")
    ax.tick_params(labelsize=11, colors=INK)
    ax.set_xticks(np.arange(np.ceil(m.west * 5) / 5, east + .001, .2))
    ax.set_yticks(np.arange(np.ceil(south * 5) / 5, m.north + .001, .2))
    fig.text(left / wide, .09 / tall, CREDIT, fontsize=8, color="#444444", va="bottom", linespacing=1.3)
    return fig, ax


def tag(ax, lon, lat, text, size=13):
    ax.text(lon, lat, text, fontsize=size, color=INK, ha="center", va="center", linespacing=1.1,
            bbox=dict(fc="white", ec="none", pad=2.5))


def scale_bar(ax, lon, lat, km=10):
    ax.plot([lon, lon + km / KM_LON], [lat, lat], color=INK, lw=5, solid_capstyle="butt")
    tag(ax, lon + km / KM_LON / 2, lat + .02, f"{km} km")


def height_picture(full):
    m = full.cut(17.55, 24.20, 18.45, 25.00).coarser(3)
    lo, hi = 390, 480
    # Pale is low and dark is high. The colours differ in lightness, so they work with any kind of colour vision.
    colours = LinearSegmentedColormap.from_list("sand", ["#fbf6ea", "#dcc9a6", "#ad875d", "#6d452a", "#271208"])
    z = m.smooth(.05)
    dy, dx = np.gradient(z, m.dy * 1000, m.dx * 1000)
    shade = np.clip(1 + 6 * (dx - dy), .75, 1)    # slopes facing away from the north-west are a little darker
    image = colours(plt.Normalize(lo, hi)(z))[..., :3] * shade[..., None]
    fig, ax = base(m, image, side_room=.75)
    lines = np.arange(400, 481, 10)
    ax.contour(m.lon, m.lat, m.smooth(.4), lines, colors=INK, linewidths=.5, alpha=.55)
    tag(ax, 18.063, 24.685, "North dome")
    tag(ax, 18.255, 24.258, "South-east dome")
    tag(ax, 18.02, 24.495, "Chain of three")
    tag(ax, 17.80, 24.972, "Waw an Namus volcano")
    tag(ax, 17.82, 24.750, "a wider rise, not one of the five", 10)
    scale_bar(ax, 17.58, 24.225)
    side = fig.add_axes([.925, .3, .016, .4])
    bar = fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(lo, hi), colours), cax=side, extend="both")
    bar.set_label("Height above the sea, m", fontsize=11, color=INK)
    side.tick_params(labelsize=10, colors=INK)
    save(fig, "heights.webp")


def relief_picture(full):
    m = full.cut(17.80, 24.23, 18.36, 24.69)
    fine = m.smooth(.02) - m.smooth(.25)          # what is left after taking out everything wider than about 1 km
    fig, ax = base(m, fine, cmap="gray", vmin=-1.6, vmax=1.6)
    tag(ax, 18.063, 24.672, "North dome")
    tag(ax, 18.255, 24.268, "South-east dome")
    tag(ax, 18.055, 24.483, "Chain of three")
    scale_bar(ax, 17.815, 24.245)
    save(fig, "fine-relief.webp")


def profiles(full):
    """Heights every 250 m along a straight line over the tops, averaged over a strip 500 m wide.

    The lines over the two single domes run west to east. The line over the chain runs through its
    western and eastern tops, so it goes from south-west to north-east.
    """
    m = full.coarser(3)
    place = {name: np.array(to_km(lat, lon)) for name, (lat, lon, _) in DOMES.items()}
    along = place["chain east"] - place["chain west"]
    lines = [("north dome", place["north"], np.array([1., 0.]), 12),
             ("south-east dome", place["south-east"], np.array([1., 0.]), 12),
             ("chain of three", (place["chain east"] + place["chain west"]) / 2, along / np.hypot(*along), 16)]
    rows = []
    for name, middle, way, reach in lines:
        d = np.arange(-reach, reach + .01, .25)
        across = np.array([-way[1], way[0]])
        strips = []
        for s in np.arange(-.25, .26, .05):
            x, y = (middle + s * across)[:, None] + way[:, None] * d
            strips.append(map_coordinates(m.z, [(m.north - LAT0 - y / KM_LAT) * m.n - .5,
                                                (LON0 + x / KM_LON - m.west) * m.n - .5], order=1))
        rows += [(name, f"{a:.2f}", f"{h:.1f}") for a, h in zip(d, np.mean(strips, 0))]
    with open(os.path.join(HERE, "profiles.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["line", "km_from_middle", "height_m"])
        w.writerows(rows)
    print("profiles.csv:", len(rows), "points")


if __name__ == "__main__":
    full = download("copernicus")
    height_picture(full)
    relief_picture(full)
    profiles(full)
