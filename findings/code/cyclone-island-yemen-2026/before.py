"""Was there an island or a bar here before the 2018 storm? Landsat pictures from 1984 to 13 October 2018.

  python before.py          quick: prints the count of pictures and the farthest land for every year, from before.csv
  python before.py --full   full: reads up to 8 clear pictures a year (no login, a few hundred MB, 15 minutes or more)
                            and also makes before_sheet.jpg in the cache folder, to check the pictures by eye

The old shore is the 2018 line used everywhere else, so older years also show how far the ordinary beach has moved.
"Farthest land" is what the program marks. Thin cloud, foam and sun glint can pass as land, so each picture was also looked at.
A sandbar smaller than about 100 m, or one that lasted only a few weeks between two pictures, would be missed.
"""
import os, sys
import numpy as np
from scipy import ndimage
from island import *

PER_YEAR, CLOUD = 8, 20
LAST = "2018-10-13"
# What the marked "land" more than 100 m out turned out to be when each picture was looked at
SEEN = {"1988-02-27": "cloud", "1988-03-06": "thin cloud", "1990-03-04": "haze at the beach", "1991-05-26": "haze at the beach",
        "1993-10-06": "faulty pixels", "1994-02-27": "cloud", "1995-01-13": "faulty pixels", "1995-04-19": "cloud", "1997-07-13": "surf or cloud",
        "1998-02-22": "cloud", "1999-02-09": "cloud", "2003-05-03": "haze at the beach", "2004-04-19": "haze at the beach",
        "2010-06-23": "surf", "2011-01-17": "cloud", "2016-01-15": "cloud", "2016-09-03": "cloud", "2017-01-09": "cloud"}


def in_place(a, distance):
    """False if the picture is of the wrong spot, which happens with some old Landsat files: the old land must still be land."""
    inland = (ndimage.distance_transform_edt(distance == 0) > 15) & (a[0] > -1)
    return is_land(a)[inland].mean() > 0.8


def spread(items, n):
    """n passes spread evenly over the year's list."""
    if len(items) <= n:
        return list(range(len(items)))
    return sorted({round(i * (len(items) - 1) / (n - 1)) for i in range(n)})


def full():
    from PIL import Image, ImageDraw
    from measure_island import old_shore
    sea, distance = old_shore()
    rows, tiles = [], []
    for year in range(1984, 2019):
        passes = search("landsat-c2-l2", f"{year}-01-01", f"{year}-12-31" if year < 2018 else LAST, CLOUD)
        passes = [p for p in passes if p[0].id[:4] in ("LT04", "LT05", "LE07", "LC08")]
        order = spread(passes, PER_YEAR)
        order += [i for i in range(len(passes)) if i not in order]       # spare ones, if some don't work
        good = 0
        for i in order:
            if good >= PER_YEAR:
                break
            item = passes[i][0]
            stripes = item.id.startswith("LE07") and f"{item.datetime:%Y-%m-%d}" > "2003-05-31"
            a = read(passes[i], most_missing=0.45 if stripes else 0.02)
            if a is None:
                continue
            land = new_land(a, sea, distance, everywhere=True)
            far = farthest_m(land, distance)
            placed = in_place(a, distance)
            usable = placed and far <= FAR_M
            day = f"{item.datetime:%Y-%m-%d}"
            good += usable
            rows.append(dict(time_utc=f"{item.datetime:%Y-%m-%d %H:%M}", satellite=item.id[:4], striped=int(stripes),
                             farthest_land_m=round(far), land_beyond_100m_ha=round(area_ha(land & (distance > 100)), 1), used=int(usable),
                             why_not="" if usable else "cloud, glint or faulty pixels" if placed else "wrong place or cloud over land",
                             seen_by_eye=(SEEN.get(day, "not looked at") if far > 100 else "nothing there") if usable else ""))
            a[:, ndimage.distance_transform_edt(distance == 0) > 30] = 0.2         # only the beach and the sea are shown
            c = np.clip(np.stack([a[0], a[1], a[2]], -1) * 2.4, 0, 1) ** 0.7
            tile = Image.fromarray((c * 255).astype("u1")).resize((220, 220))
            ImageDraw.Draw(tile).text((4, 4), f"{item.datetime:%Y-%m-%d} {round(far)}", fill="yellow")
            tiles.append((f"{item.datetime:%Y-%m-%d}", tile))
        print(year, len(passes), "passes,", good, "used", flush=True)
        if rows:
            write_table("before.csv", sorted(rows, key=lambda r: r["time_utc"]))
    tiles.sort(key=lambda t: t[0])
    for part in range(0, len(tiles), 56):
        block = tiles[part:part + 56]
        sheet = Image.new("RGB", (8 * 222, (len(block) + 7) // 8 * 222), "white")
        for j, (_, t) in enumerate(block):
            sheet.paste(t, (j % 8 * 222, j // 8 * 222))
        sheet.save(os.path.join(CACHE, f"before_sheet_{part // 56}.jpg"), quality=88)


if __name__ == "__main__":
    if "--full" in sys.argv:
        full()
    rows = read_table("before.csv")
    used = [r for r in rows if r["used"] == "1"]
    print(f"{len(used)} clear Landsat pictures from {used[0]['time_utc'][:10]} to {used[-1]['time_utc'][:10]}")
    print("Year  pictures (striped)  farthest land beyond the 2018 shore, m: middle, highest")
    for year in range(1984, 2019):
        k = [r for r in used if r["time_utc"].startswith(str(year))]
        f = [int(r["farthest_land_m"]) for r in k]
        print(f"{year}  {len(k)} ({sum(int(r['striped']) for r in k)})" + (f"  {np.median(f):.0f}, {max(f)}" if k else "  no usable picture"))
    print("Pictures with land marked more than 100 m out, and what it was when looked at:")
    for r in used:
        if int(r["farthest_land_m"]) > 100:
            print(f"  {r['time_utc'][:10]}  {r['farthest_land_m']} m  {r['seen_by_eye']}")
