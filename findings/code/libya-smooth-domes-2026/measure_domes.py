"""Size of the five domes: height, width, top level, slope, and level of the plain under each one.

  python measure_domes.py          quick: from the small saved height grid (a few seconds)
  python measure_domes.py --full   full: downloads three height maps and measures in all of them

How each number is found
  Plain level   A smooth surface is fitted to the plain round a dome and carried on underneath it.
                Domes, the hollow and other raised ground are left out of the fit. This is done four ways:
                a tilted flat surface fitted to a ring 6, 8 or 10 km wide outside the dome, and a gently
                curved surface fitted to all plain within 30 km.
  Top level     Highest point within 3 km of the dome's middle, on heights blurred by 150 m.
  Height        Top level minus the plain level at the same spot.
  Width         The outline halfway up the dome. Widths are the long and short axis of the ellipse
                with the same spread as that outline.
  Slope         Steepness of the ground between half and 1.4 times the half-height outline's radius.
"""
import csv, os, sys
import numpy as np
from scipy.ndimage import label
from heights import *

PLAIN_FITS = ("ring 6 km", "ring 8 km", "ring 10 km", "curve 30 km")
BLUR_KM = 0.15


def plain_mask(m):
    """True where the ground counts as plain."""
    ok = np.ones(m.z.shape, bool)
    for lat, lon, radius in list(DOMES.values()) + list(NOT_PLAIN.values()):
        x, y = to_km(lat, lon)
        ok &= np.hypot(m.x - x, m.y - y) > radius
    return ok


def fit_plain(m, z, lat, lon, radius, way):
    """Height of the plain everywhere, carried on under the dome."""
    x0, y0 = to_km(lat, lon)
    x, y = (m.x - x0) / 10, (m.y - y0) / 10
    far = np.hypot(m.x - x0, m.y - y0)
    terms = [np.ones_like(x), x, y]
    if way.startswith("curve"):
        use, terms = far < 30, terms + [x * x, x * y, y * y]
    else:
        use = far < radius + float(way.split()[1])
    use &= plain_mask(m)
    a, v = np.stack([t[use] for t in terms], 1), z[use]
    keep = np.ones(len(v), bool)
    for _ in range(6):                          # fit, drop ground that stands out (channels, low swells), repeat
        p = np.linalg.lstsq(a[keep], v[keep], rcond=None)[0]
        off = v - a @ p
        off -= np.median(off)
        keep = np.abs(off) < 2.5 * 1.4826 * np.median(np.abs(off))
    return sum(t * q for t, q in zip(terms, p))


def outline(m, up, spot, level):
    """Connected ground round `spot` that stands higher than `level` above the plain."""
    parts, _ = label(up > level)
    return parts == parts[spot]


def ellipse(m, area):
    """Middle, half axes (km) and direction of the ellipse with the same spread as this patch of ground."""
    x, y = m.x[area], m.y[area]
    size, axes = np.linalg.eigh(np.cov(x, y))
    return x.mean(), y.mean(), 2 * np.sqrt(size[1]), 2 * np.sqrt(size[0]), axes[:, 1]


def ellipse_distance(m, e):
    """0 at the middle of the ellipse, 1 on its edge."""
    x0, y0, a, b, d = e
    x, y = m.x - x0, m.y - y0
    return np.hypot((x * d[0] + y * d[1]) / a, (-x * d[1] + y * d[0]) / b)


def contains_other(m, area, name):
    for other, (lat, lon, _) in DOMES.items():
        x, y = to_km(lat, lon)
        if other != name and area[np.argmin(np.abs(m.lat - lat)), np.argmin(np.abs(m.lon - lon))]:
            return True
    return False


def measure(m, name, way):
    lat, lon, radius = DOMES[name]
    z = m.smooth(BLUR_KM)
    plain = fit_plain(m, z, lat, lon, radius, way)
    x0, y0 = to_km(lat, lon)
    near = np.hypot(m.x - x0, m.y - y0) < 3
    spot = np.unravel_index(np.argmax(np.where(near, z, -1e9)), z.shape)
    up = z - plain
    out = dict(dome=name, plain_fit=way, top_m=z[spot], plain_m=plain[spot], height_m=up[spot],
               top_lat=m.lat[spot[0]], top_lon=m.lon[spot[1]])
    half = outline(m, up, spot, up[spot] / 2)
    if contains_other(m, half, name):           # joined to its neighbour at half height: no width of its own
        return out
    e = ellipse(m, half)
    dy, dx = np.gradient(m.smooth(.2), m.dy * 1000, m.dx * 1000)
    steep = np.degrees(np.arctan(np.hypot(dx, dy)))
    d = ellipse_distance(m, e)
    side = steep[(d > .5) & (d < 1.4)]
    out.update(long_km=2 * e[2], short_km=2 * e[3], slope_median_deg=np.median(side),
               slope_under_1_deg_pct=100 * np.mean(side < 1), slope_steepest_deg=np.percentile(side, 99))
    return out


def chain_length(m, way="curve 30 km"):
    """Longest distance across the ground that stands 10 m or more above the plain and holds all three tops."""
    lat, lon, radius = DOMES["chain middle"]
    z = m.smooth(BLUR_KM)
    up = z - fit_plain(m, z, lat, lon, 12, way)
    spot = np.argmin(np.abs(m.lat - lat)), np.argmin(np.abs(m.lon - lon))
    result = {}
    for level in (10, 13, 16):
        area = outline(m, up, spot, level)
        turn = np.radians(np.arange(180))
        x, y = m.x[area], m.y[area]
        across = [np.ptp(x * np.sin(t) + y * np.cos(t)) for t in turn]
        joined = all(area[np.argmin(np.abs(m.lat - DOMES[n][0])), np.argmin(np.abs(m.lon - DOMES[n][1]))] for n in CHAIN)
        result[level] = (max(across), int(np.argmax(across)), joined)
    return result


def spread(rows, key, digits=1):
    v = [r[key] for r in rows if r.get(key) is not None]
    if not v:
        return "joined"
    lo, hi = min(v), max(v)
    return f"{np.median(v):.{digits}f} ({lo:.{digits}f} to {hi:.{digits}f})"


def report(rows, maps):
    print("\nMiddle value, with the lowest and highest over all plain fits" + (" and height maps" if len(maps) > 1 else ""))
    print(f"{'dome':13s}{'height m':21s}{'long width km':21s}{'short width km':21s}{'side slope deg':19s}km to volcano")
    vx, vy = to_km(*VOLCANO)
    for n in DOMES:
        r = [q for q in rows if q["dome"] == n]
        x, y = to_km(*DOMES[n][:2])
        print(f"{n:13s}{spread(r, 'height_m'):21s}{spread(r, 'long_km'):21s}{spread(r, 'short_km'):21s}"
              f"{spread(r, 'slope_median_deg', 2):19s}{np.hypot(x - vx, y - vy):.0f}")
    print("\nLevels in metres above the sea, Copernicus map only (the other two maps have a different zero level)")
    print(f"{'dome':13s}{'top':10s}plain underneath")
    c = [q for q in rows if q["map"].startswith("copernicus")]
    tops, bases = [], []
    for n in DOMES:
        r = [q for q in c if q["dome"] == n]
        tops.append(r[0]["top_m"]); bases.append(np.median([q["plain_m"] for q in r]))
        print(f"{n:13s}{tops[-1]:<10.1f}{spread(r, 'plain_m')}")
    print(f"The five tops lie within {np.ptp(tops):.1f} m of each other; the plain under them differs by {np.ptp(bases):.0f} m.")
    for n in ("north", "south-east"):
        r = [q for q in c if q["dome"] == n]
        print(f"{n}: {spread(r, 'slope_under_1_deg_pct', 0)}% of the side is gentler than 1 degree; "
              f"steepest hundredth {spread(r, 'slope_steepest_deg', 2)} degrees or more")


def main():
    full = "--full" in sys.argv
    if full:
        maps = {n: download(n).coarser(3) for n in ("copernicus", "srtm", "alos")}
    else:
        maps = {"copernicus (saved grid)": load_csv(os.path.join(HERE, "heights_460m.csv"))}
    rows = []
    for map_name, m in maps.items():
        for way in PLAIN_FITS:
            rows += [dict(map=map_name, **measure(m, d, way)) for d in DOMES]
    report(rows, maps)
    for map_name, m in maps.items():
        for level, (km, bearing, joined) in chain_length(m).items():
            print(f"chain, {map_name}: ground more than {level} m above the plain is {km:.1f} km long, "
                  f"direction {bearing} degrees from north, holds all three tops: {'yes' if joined else 'no'}")
    m = next(iter(maps.values()))
    lat, lon, _ = NOT_PLAIN["wide high ground by the volcano"]
    x, y = to_km(lat, lon)
    print(f"Not counted as a dome: the wider rise {np.hypot(*(np.array(to_km(*VOLCANO)) - (x, y))):.0f} km from the volcano. "
          f"Its top is at {m.smooth(BLUR_KM)[np.hypot(m.x - x, m.y - y) < 7].max():.0f} m, close to the five.")
    if full:
        keys = ["map", "dome", "plain_fit", "height_m", "top_m", "plain_m", "top_lat", "top_lon", "long_km", "short_km",
                "slope_median_deg", "slope_under_1_deg_pct", "slope_steepest_deg"]
        with open(os.path.join(HERE, "sizes.csv"), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(keys)
            for r in rows:
                w.writerow([r.get(k) if isinstance(r.get(k, ""), str) else f"{r[k]:.4f}" if "lat" in k or "lon" in k else f"{r[k]:.2f}" for k in keys])


if __name__ == "__main__":
    main()
