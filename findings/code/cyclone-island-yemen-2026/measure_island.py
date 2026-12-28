"""How big was the new land, and how far from the old shore? 2018 to 2026.

  python measure_island.py          quick: prints every number from the saved tables (a second)
  python measure_island.py --full   full: reads the pictures again (no login, several hundred MB, 20 minutes or more)

Makes four tables.
  first_year.csv   every clear picture from 9 October 2018 to 31 October 2019, at any tide: how the island was born
  graph.csv        9 October 2018 to December 2026, only Sentinel-2 pictures taken at a similar tide, for the graph
  left_out.csv     every other Sentinel-2 pass of those years, and why it isn't in graph.csv
  old_shore.csv    how far the shoreline of each single picture from before the storm lies from the middle one

A picture is left out when it is cloudy, has gaps, or has sun glint or cloud that passes as sand. That is taken to be so when
"land" shows more than 1.7 km out, or when the looser limit below adds more than 10 hectares.

Low and high in the tables: each measurement is done again with the shore as it was at low and at high tide before the storm
in place of the middle one, and with a stricter and a looser limit between water and land (drier sand only, or wetter sand too).
"""
import sys
import numpy as np
from scipy import ndimage
from island import *
from tide import tide

BEFORE = ("2018-01-01", "2018-10-13")
SIMILAR = (0.05, 0.35)                        # metres above mean sea level at Salalah, for the graph
START, BORN, END = "2018-10-09", "2019-10-31", "2026-12-20"
GLINT_HA = 10
CLOUD = 20                                    # percent of the whole tile, from the catalogue


def clear_before():
    out = []
    for p in search("sentinel-2-l2a", *BEFORE, 10):
        a = read(p)
        if a is None:
            continue
        sea, d = old_sea([a])
        if cloud_share(a, d) < 0.002 and farthest_m(new_land(a, sea, d, everywhere=True), d) < 300:
            out.append((p[0].datetime, a))
    return out


def old_shore():
    return old_sea([a for _, a in clear_before()])


def measure(a, shores):
    """Area and distance with the middle shore, then the lowest and highest of all variants."""
    sea, d = shores[0]
    land = new_land(a, sea, d)
    area, far = [area_ha(land)], [farthest_m(land, d)]
    for s, e in shores[1:]:
        k = new_land(a, s, e)
        area.append(area_ha(k)); far.append(farthest_m(k, e))
    for limit in (DRIER, WETTER):
        k = new_land(a, sea, d, limit)
        area.append(area_ha(k)); far.append(farthest_m(k, d))
    ok = [i for i in range(len(far)) if far[i] <= FAR_M]              # a looser limit can let glint in far out
    area, far = [area[0]] + [area[i] for i in ok], [far[0]] + [far[i] for i in ok]
    return dict(distance_m=round(far[0]), distance_low=round(min(far)), distance_high=round(max(far)),
                area_ha=round(area[0], 1), area_low=round(min(area), 1), area_high=round(max(area), 1))


def look(p, shores):
    """Measurement of one satellite pass, or the reason it can't be used."""
    if p[0].properties["eo:cloud_cover"] > CLOUD:
        return None, "cloudy"
    a = read(p)
    if a is None:
        return None, "gaps in the picture"
    if cloud_share(a, shores[0][1]) > 0.005:
        return None, "cloud over the sea"
    r = measure(a, shores)
    if farthest_m(new_land(a, *shores[0], everywhere=True), shores[0][1]) > FAR_M or r["area_high"] - r["area_ha"] > GLINT_HA:
        return None, "cloud or sun glint"
    return r, ""


def full():
    before = clear_before()
    sea, distance = old_sea([a for _, a in before])
    single = [old_sea([a])[0] for _, a in before]
    shores = [(sea, distance)] + [old_sea([a for t, a in before if test(tide(t))]) for test in (lambda h: h < -0.4, lambda h: h > 0.2)]
    signed = distance - ndimage.distance_transform_edt(~sea) * PIXEL_M
    rows = []
    for (t, _), s in zip(before, single):
        edge = s & ndimage.binary_dilation(~s)
        edge[[0, -1]] = edge[:, [0, -1]] = False
        rows.append(dict(time_utc=f"{t:%Y-%m-%d %H:%M}", tide_m=round(tide(t), 2), middle_m=round(float(np.median(signed[edge]))),
                         low_m=round(float(np.percentile(signed[edge], 5))), high_m=round(float(np.percentile(signed[edge], 95)))))
    write_table("old_shore.csv", rows)
    np.savez_compressed(os.path.join(CACHE, "old_shore.npz"), sea=sea, distance=distance)
    print(len(before), "clear pictures from before the storm", flush=True)

    born = [("S2", p) for p in search("sentinel-2-l2a", START, BORN, 60)] + [("LS", p) for p in search("landsat-c2-l2", START, BORN, 60) if p[0].id[:4] == "LC08"]
    rows = []
    for _, p in sorted(born, key=lambda b: b[1][0].datetime):
        a, t = read(p), p[0].datetime
        if a is None or cloud_share(a, distance) > 0.005:
            continue
        r = measure(a, shores)
        if farthest_m(new_land(a, sea, distance, everywhere=True), distance) <= FAR_M and r["area_high"] - r["area_ha"] <= GLINT_HA:
            rows.append(dict(time_utc=f"{t:%Y-%m-%d %H:%M}", satellite=p[0].id[:4].strip("_"), tide_m=round(tide(t), 2), **r))
    write_table("first_year.csv", rows)
    print(len(rows), "pictures in the first year", flush=True)

    rows, out = [], []
    for p in search("sentinel-2-l2a", START, END, 100):
        t = p[0].datetime
        h = tide(t)
        if not SIMILAR[0] <= h <= SIMILAR[1]:
            r, why = None, "other tide"
        else:
            r, why = look(p, shores)
        row = dict(time_utc=f"{t:%Y-%m-%d %H:%M}", tide_m=round(h, 2))
        if r:
            rows.append({**row, **r})
            print(rows[-1], flush=True)
        else:
            out.append({**row, "why": why})
    write_table("graph.csv", rows)
    write_table("left_out.csv", out)


def lines(rows):
    for r in rows:
        print(f"{r['time_utc'][:10]}  {float(r['tide_m']):+.2f}   {r['distance_m']:>5} ({r['distance_low']} to {r['distance_high']})   {r['area_ha']:>5} ({r['area_low']} to {r['area_high']})")


def middle(rows, what):
    """Middle value of several pictures, with the lowest low and the highest high."""
    n = [[float(r[k]) for r in rows] for k in what]
    return f"{np.median(n[0]):.0f} ({min(n[1]):.0f} to {max(n[2]):.0f})"


def show():
    shore, year, graph, out = (read_table(n) for n in ("old_shore.csv", "first_year.csv", "graph.csv", "left_out.csv"))
    head = "Date        tide m  distance m (low to high)  new land ha (low to high)"
    m = [float(r["middle_m"]) for r in shore]
    print(f"Old shore: middle of {len(shore)} pictures. Single pictures lie {min(m):+.0f} to {max(m):+.0f} m from it, depending on the tide\n")
    print(f"The first year, {len(year)} pictures at any tide\n{head}")
    lines(year)
    print(f"\nFor the graph, {len(graph)} pictures at a similar tide ({SIMILAR[0]:+.2f} to {SIMILAR[1]:+.2f} m)\n{head}")
    lines(graph)
    why = {}
    for r in out:
        why[r["why"]] = why.get(r["why"], 0) + 1
    print(f"\nLeft out of the graph: " + ", ".join(f"{why[k]} {k}" for k in sorted(why, key=why.get, reverse=True)))
    print("\nMiddle of each year's pictures\nYear  pictures  distance m (low to high)  new land ha (low to high)")
    for y in range(2020, 2027):
        k = [r for r in graph if r["time_utc"].startswith(str(y))]
        print(f"{y}  {len(k):>5}     {middle(k, ('distance_m', 'distance_low', 'distance_high'))}   {middle(k, ('area_ha', 'area_low', 'area_high'))}")


if __name__ == "__main__":
    if "--full" in sys.argv:
        full()
    show()
