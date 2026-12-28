"""When did the island join the beach? Width of the water gap between them, from the sharpest Sentinel-2 colours.

  python joining.py          quick: prints the gap in every clear picture, from joining.csv
  python joining.py --full   full: reads the pictures again (no login, about 100 MB, 5 minutes or more)

The gap is the shortest way over water from the beach to the patch of sand that reaches more than 300 m beyond the old shore.
0 means that land, or wet sand, runs all the way. It is measured in two ways, because each has a weakness:

  sharp    from near-infrared and green light, recorded at 10 m. Shows narrow gaps, but water about ankle deep can pass as sand.
  strict   from short-wave infrared, recorded at 20 m. Even a film of water looks dark, so shallow water never passes as sand,
           but a gap narrower than about 20 m can be lost.

So the two are truly joined when both are 0. If only the sharp gap is 0, there was very shallow water in between.
"""
import sys
import numpy as np
from scipy import ndimage
from island import *
from tide import tide

DATES = ("2018-12-01", "2020-02-15")


def fine(items):
    """Green, red and near-infrared at 10 m, or None."""
    import planetary_computer, rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.vrt import WarpedVRT
    path = os.path.join(CACHE, f"fine_{items[0].datetime:%Y%m%d}_{items[0].id[:3]}.npz")
    if os.path.exists(path):
        a = np.load(path)["a"]
        return None if a.size == 1 else a / 1e4
    x, y = Transformer.from_crs(4326, UTM, always_xy=True).transform(LON, LAT)
    grid = from_origin(x - HALF_M, y + HALF_M, PIXEL_M, PIXEL_M)
    a = None
    for item in items:
        layers = []
        for band in ("B03", "B04", "B08"):
            for attempt in range(5):
                try:
                    with rasterio.open(planetary_computer.sign(item.assets[band].href)) as f:
                        with WarpedVRT(f, crs=UTM, transform=grid, width=SIZE, height=SIZE) as v:
                            layers.append(v.read(1).astype("f4"))
                    break
                except Exception:
                    if attempt == 4:
                        raise
                    time.sleep(3 * (attempt + 1))
        raw = np.stack(layers)
        if (raw == 0).any(0).mean() < 0.02:
            a = raw - (1000 if float(item.properties["s2:processing_baseline"]) >= 4 else 0)
            break
    np.savez_compressed(path, a=np.zeros(1) if a is None else a.astype("i2"))
    return None if a is None else a / 1e4


def gap(land, sea, distance):
    """Metres of water between the beach and the far sand, or None if there is no far sand."""
    patches, _ = ndimage.label(land, np.ones((3, 3)))
    sizes = np.bincount(patches.ravel())
    sizes[0] = 0
    old = patches[~sea & land]
    beach = patches == np.bincount(old).argmax()
    names = np.unique(patches[land & sea & (distance > 300) & (sizes[patches] >= SMALLEST)])
    if not len(names):
        return ""
    if beach[np.isin(patches, names)].any():
        return 0
    to_beach = ndimage.distance_transform_edt(~beach)
    return round(float((to_beach[np.isin(patches, names)].min() - 1) * PIXEL_M))


def sharp_land(a):
    green, _, near = a
    return ((green - near) / np.maximum(green + near, 0.01) < 0) & (near > np.median(near[:, -SIZE // 3:]) + 0.04)


def full():
    from measure_island import old_shore
    sea, distance = old_shore()
    rows = []
    for p in search("sentinel-2-l2a", *DATES, 40):
        coarse, a, t = read(p), fine(p), p[0].datetime
        if a is None or coarse is None or cloud_share(coarse, distance) > 0.005 or farthest_m(new_land(coarse, sea, distance, everywhere=True), distance) > FAR_M:
            continue
        sharp, strict = gap(sharp_land(a), sea, distance), gap(is_land(coarse), sea, distance)
        if sharp == "" and strict == "":
            continue
        rows.append(dict(time_utc=f"{t:%Y-%m-%d %H:%M}", tide_m=round(tide(t), 2), sharp_gap_m=sharp, strict_gap_m=strict))
        print(rows[-1], flush=True)
    write_table("joining.csv", rows)


if __name__ == "__main__":
    if "--full" in sys.argv:
        full()
    print("Water between the beach and the new sand (- means no sand far out was found)\nDate        tide m   sharp gap m   strict gap m")
    for r in read_table("joining.csv"):
        print(f"{r['time_utc'][:10]}  {float(r['tide_m']):+.2f}   {r['sharp_gap_m'] or '-':>8}   {r['strict_gap_m'] or '-':>8}")
