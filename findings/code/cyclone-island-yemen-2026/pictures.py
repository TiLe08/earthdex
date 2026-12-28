"""Makes the two pictures from the original Sentinel-2 data (no login, about 5 minutes).

  python pictures.py

island-years.webp    ten dates from 2018 to 2026
before-after.webp    9 October 2018 and 16 February 2019 side by side

Every panel shows the same place at the same scale. The colours are natural, but each panel is brightened by itself, so
brightness can't be compared between panels. The yellow line is the old shore that all distances are measured from.
"""
import os
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
from island import *
from measure_island import old_shore

OUT = os.environ.get("ISLAND_PICTURES", os.path.join(HERE, "..", "..", "assets", "cyclone-island-yemen-2026"))
LIMIT = 150 * 1000                            # bytes
EAST_M, NORTH_M, HALF = 428, 498, 1300        # the part shown: its middle, from the middle of the square, and its half width
CREDIT = "Contains modified Copernicus Sentinel data 2018-2026."
YEARS = [("2018-10-09", "before the storm"), ("2018-10-19", "mud, and waves breaking on a bar"), ("2018-12-03", "wet sand at low tide"),
         ("2019-02-16", "a crescent island, at low tide"), ("2019-05-27", "still an island"), ("2019-07-06", "worn down in the windy season"),
         ("2019-11-08", "joined to the beach"), ("2021-01-06", "moving towards the land"), ("2023-01-21", "closer still"),
         ("2026-01-05", "new land along the beach")]


def font(size, bold=False):
    import matplotlib                         # it brings a free font along
    return ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts/ttf", "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)


def crop(layer, side, order=3):
    step = 2 * HALF / side
    y, x = np.indices((side, side))
    rows = (HALF_M - NORTH_M - HALF + (y + .5) * step) / PIXEL_M - .5
    cols = (HALF_M + EAST_M - HALF + (x + .5) * step) / PIXEL_M - .5
    return ndimage.map_coordinates(layer.astype("f4"), [rows, cols], order=order, mode="nearest")


def panel(day, side, sea, line_width):
    for p in search("sentinel-2-l2a", day, day, 100):
        a = read(p)
        if a is not None:
            break
    else:
        raise SystemExit(f"no picture for {day}")
    a = np.where(a < -0.5, 0.02, a)           # single empty pixels in dark water
    c = np.stack([crop(a[k], side) for k in (1, 2, 3)])
    dark = np.percentile(c.reshape(3, -1), 8, axis=1)[:, None, None]
    c = np.clip((c - dark * .75) * 3.6, 0, 1) ** .7
    rgb = (np.moveaxis(c, 0, -1) * 255).astype("u1")
    old = ndimage.gaussian_filter(crop(~sea, side, 1), side / 220) > .5
    edge = old & ~ndimage.binary_erosion(old, border_value=1)
    if line_width > 1:
        edge = ndimage.binary_dilation(edge, iterations=line_width - 1)
    rgb[edge] = (255, 235, 0)
    return Image.fromarray(rgb)


def marks(draw, x, y, side, size):
    """Scale bar and north arrow."""
    f, m, long = font(size), side // 22, round(500 * side / (2 * HALF))
    draw.line((x + side - m - long, y + side - m, x + side - m, y + side - m), fill="white", width=max(3, side // 110))
    draw.text((x + side - m - long, y + side - m - size * 1.5), "500 m", fill="white", font=f)
    cx, top = x + side - m - size * .6, y + m
    draw.polygon([(cx, top), (cx - size * .4, top + size * 1.2), (cx + size * .4, top + size * 1.2)], fill="white")
    draw.text((cx - size * .4, top + size * 1.25), "N", fill="white", font=f)


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    for quality in range(88, 30, -3):
        im.save(path, quality=quality, method=6)
        if os.path.getsize(path) <= LIMIT:
            break
    print(name, im.size, os.path.getsize(path) // 1000, "KB, quality", quality)


def years(sea):
    side, gap, text = 400, 10, 62
    im = Image.new("RGB", (5 * side + 6 * gap, 2 * (side + text + gap) + gap + 34), "white")
    d = ImageDraw.Draw(im)
    for i, (day, words) in enumerate(YEARS):
        x, y = gap + i % 5 * (side + gap), gap + i // 5 * (side + text + gap)
        im.paste(panel(day, side, sea, 2), (x, y))
        date = np.datetime64(day).astype(object)
        d.text((x, y + side + 5), f"{date.day} {date:%b %Y}", fill="black", font=font(24, True))
        d.text((x, y + side + 35), words, fill="#444444", font=font(19))
        if i == 0:
            marks(d, x, y, side, 21)
    d.text((gap, im.size[1] - 32), "Yellow: shore before the storm. Each picture is brightened by itself. " + CREDIT, fill="#444444", font=font(19))
    save(im, "island-years.webp")


def pair(sea):
    side, gap = 780, 12
    im = Image.new("RGB", (2 * side + 3 * gap, side + 104), "white")
    d = ImageDraw.Draw(im)
    for i, (day, words) in enumerate((("2018-10-09", "9 October 2018, before the storm"), ("2019-02-16", "16 February 2019, at low tide"))):
        x = gap + i * (side + gap)
        im.paste(panel(day, side, sea, 2), (x, gap))
        d.text((x, side + gap + 8), words, fill="black", font=font(29, True))
        marks(d, x, gap, side, 28)
    d.text((gap, side + gap + 54), "Yellow: shore before the storm. Each picture is brightened by itself. " + CREDIT, fill="#444444", font=font(21))
    save(im, "before-after.webp")


if __name__ == "__main__":
    sea, _ = old_shore()
    years(sea)
    pair(sea)
