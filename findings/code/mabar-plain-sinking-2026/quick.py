"""Quick mode: every number in the post, from the small tables in data/. Takes a few seconds.

    python quick.py

Writes numbers.csv, yearly.csv, profile.csv, timeline.csv and viewer_data.yml in results/.
Positive speeds mean movement AWAY from the satellite. The +/- is about a 95% range.
"""
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
VIEWS = ("east A", "east B", "west")
PLAIN_BOX = (14.80, 14.90, 44.285, 44.332)
SMALL_BASIN = (14.780, 44.190)     # centre and radius chosen after looking at the height map
DISC_KM = 0.6
rng = np.random.default_rng(2026)
numbers = []


def note(name, value, error, unit, comment=""):
    text = "" if error is None else f"+/- {error:.4g}"
    print(f"{name:58s} {value:8.4g} {text:12s} {unit}  {comment}")
    numbers.append([name, f"{value:.4g}", "" if error is None else f"{error:.3g}", unit, comment])


def table(name):
    with open(HERE / "data" / f"{name}.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    columns = {}
    for key in rows[0]:
        values = [r[key] for r in rows]
        try:
            columns[key] = np.array([float(v) if v else np.nan for v in values])
        except ValueError:
            columns[key] = np.array(values)
    return columns


def rate(mm, days):
    ok = np.isfinite(mm)
    return mm[ok].sum() / days[ok].sum() * 365.25


def pair_error(pairs, use, column):
    """Redraw whole quarters of the year at random and see how much the speed changes (2 standard deviations)."""
    quarter = np.array([f"{int(s) // 10000}-{(int(s) // 100 % 100 - 1) // 3}" for s in pairs["start"][use]])
    mm, days = pairs[column][use], pairs["days"][use]
    ok = np.isfinite(mm)
    groups = [np.flatnonzero((quarter == q) & ok) for q in np.unique(quarter)]
    totals = np.array([[mm[g].sum(), days[g].sum()] for g in groups])
    draws = totals[rng.integers(0, len(totals), (4000, len(totals)))].sum(1)
    return 2 * np.std(draws[:, 0] / draws[:, 1]) * 365.25


def radar_numbers():
    pairs, ground = table("pairs"), table("still_ground")
    maps = {p: table(f"map_{p}") for p in ("mabar", "basin", "control", "planted")}
    look = table("look_direction")
    lengths = {"12-day pairs": ("speed_12day", pairs["days"] <= 13), "24-day pairs": ("speed_24day", pairs["days"] > 13)}

    print("\nStill ground outside the plain, 2 km squares not used in the correction")
    still_error = {}
    for v in VIEWS:
        s = ground["speed"][ground["view"] == v]
        still_error[v] = 2 * 1.4826 * np.median(np.abs(s - np.median(s)))
        note(f"still ground, {v}: average of {len(s)} squares", s.mean(), None, "mm/yr")
        note(f"still ground, {v}: usual spread of one square", still_error[v], None, "mm/yr", "2 standard deviations")

    found = {}
    for place, title in (("mabar", "Ma'bar plain"), ("basin", "Small basin (middle = 1.2 km disc)"), ("control", "Control farm plain"), ("planted", "Made-up bowl in the control plain")):
        print(f"\n{title}")
        m = maps[place]
        if place == "planted":
            t = m["view"] == VIEWS[0]
            note("made-up bowl: true speed, box", m["true_speed"][t].mean(), None, "mm/yr")
            note("made-up bowl: true speed, middle", m["true_speed"][t & (m["in_middle"] == 1)].mean(), None, "mm/yr")
        for v in VIEWS:
            here = (m["view"] == v) & (m["in_box"] == 1)
            if np.isfinite(m["speed_12day"][here]).mean() < 0.5:
                print(f"  ({v} does not cover this place)")
                continue
            core = here & (m["in_middle"] == 1)
            for name, (column, right_length) in lengths.items():
                use = (pairs["view"] == v) & right_length
                key = "" if place == "mabar" else place + "_"
                for area, cells in (("box", here), ("middle", core)):
                    value = np.nanmean(m[column][cells])
                    error = np.hypot(pair_error(pairs, use, key + area), still_error[v])
                    found[place, v, area, name] = value, error
                    n = int(np.isfinite(pairs[key + area][use]).sum())
                    note(f"{place}, {v}, {area}, {name}", value, error, "mm/yr", f"{n} pairs")
            for area, cells in (("box", here), ("middle", core)):
                note(f"{place}, {v}, {area}, steady-speed check", np.nanmean(m["speed_steady"][cells]), None, "mm/yr",
                     f"needs no following; {np.isfinite(m['speed_steady'][cells]).mean():.0%} of cells")

    print("\nHow much of the answer comes from following the phase in (middle, Ma'bar)")
    for v in VIEWS:
        for name, (_, right_length) in lengths.items():
            use = (pairs["view"] == v) & right_length
            note(f"uncorrected phase, {v}, middle, {name}", rate(pairs["middle_uncorrected"][use], pairs["days"][use]), None, "mm/yr")
        use = (pairs["view"] == v) & lengths["12-day pairs"][1] & np.isfinite(pairs["middle"])
        changed = np.abs(pairs["middle"] - pairs["middle_uncorrected"])[use] > 5
        note(f"12-day pairs changed by over 5 mm, {v}", changed.sum(), None, f"of {use.sum()}")

    print("\nIf nothing moves north or south: straight-down and east-west speeds")
    direction = {v: [look[k][look["view"] == v][0] for k in ("east", "up")] for v in VIEWS}
    for place in ("mabar", "basin"):
        views = [v for v in VIEWS if (place, v, "box", "12-day pairs") in found]
        away = -np.array([direction[v] for v in views])        # away = -(east part + up part)
        weight = np.array([1 if v == "west" else 1 / (len(views) - 1) for v in views])   # the east views share the same passes
        back = np.linalg.pinv(away * weight[:, None]) * weight
        for area in ("box", "middle"):
            for name in lengths:
                seen, errors = np.array([found[place, v, area, name] for v in views]).T
                east, up = back @ seen
                # The two east views share their errors, so add those together first.
                err = np.hypot(np.abs(back[:, :-1]) @ errors[:-1], back[:, -1] * errors[-1])
                note(f"{place}, straight down, {area}, {name}", -up, err[1], "mm/yr")
                note(f"{place}, eastward, {area}, {name}", east, err[0], "mm/yr", "negative = westward")
        if place == "mabar":
            straight_down = back

    with open(OUT / "yearly.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["view", "pair_length", "year", "middle_cm_per_yr", "error_cm_per_yr", "pairs"])
        print("\nMiddle, year by year, cm a year")
        for v in VIEWS:
            for name, (_, right_length) in lengths.items():
                line = []
                for year in (2023, 2024, 2025, 2026):
                    use = (pairs["view"] == v) & right_length & (pairs["start"] // 10000 == year) & np.isfinite(pairs["middle"])
                    value = rate(pairs["middle"][use], pairs["days"][use]) / 10
                    mm, days = pairs["middle"][use], pairs["days"][use]
                    pick = rng.integers(0, len(mm), (4000, len(mm)))
                    error = 2 * np.std(mm[pick].sum(1) / days[pick].sum(1)) * 36.525
                    out.writerow([v, name, year, round(value, 1), round(error, 1), use.sum()])
                    line.append(f"{year}: {value:.1f} +/- {error:.1f}")
                print(f"  {v:7s}{name}   " + "   ".join(line))

    m = maps["mabar"]
    with open(OUT / "profile.csv", "w", newline="") as f:     # west-east line across the bowl, 14.83-14.85 N
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["view", "km_east_of_44.285E", "cm_per_yr_away"])
        for v in VIEWS:
            row = (m["view"] == v) & (m["lat"] > 14.83) & (m["lat"] < 14.85)
            for col in np.unique(m["col"][row]):
                cells = row & (m["col"] == col)
                values = m["speed_24day"][cells]
                if np.isfinite(values).any():
                    out.writerow([v, round((m["lon"][cells].mean() - 44.285) * 107.6, 2), round(np.nanmean(values) / 10, 1)])
    return maps["mabar"], straight_down


def height_numbers(radar_map):
    print("\nHeight change since February 2000")
    errors = {}
    for name in ("copernicus_minus_nasadem", "copernicus_minus_srtm", "aw3d30_minus_srtm"):
        if not (HERE / "data" / f"{name}.csv").exists():
            print(f"{name}: table not here. Run 'python full.py heights' to make it.")
            continue
        with open(HERE / "data" / f"{name}.csv") as f:
            grid = [line.rstrip("\n").split(",") for line in f]
        lon = np.array(grid[0][1:], float)
        lat = np.array([r[0] for r in grid[1:]], float)
        metres = np.array([[float(v) if v else np.nan for v in r[1:]] for r in grid[1:]]) / 100
        LON, LAT = np.meshgrid(lon, lat)

        def disc(y, x):
            z = metres[np.hypot((LAT - y) * 110.6, (LON - x) * 107.6) < DISC_KM]
            return np.nanmean(z) if np.isfinite(z).sum() >= 0.6 * 12 else np.nan

        in_plain = (LAT > 14.76) & (LAT < 14.94) & (LON > 44.25) & (LON < 44.36)
        near_basin = (LAT > 14.74) & (LAT < 14.83) & (LON > 44.16) & (LON < 44.225)
        elsewhere = [(disc(lat[i], lon[j]), lat[i], lon[j], i % 4 == 2 and j % 4 == 2)
                     for i, j in np.argwhere(~(in_plain | near_basin))]
        elsewhere = [e for e in elsewhere if np.isfinite(e[0])]
        control = np.array([e[0] for e in elsewhere if e[3]])       # discs that do not overlap
        error = errors[name] = 2 * control.std()
        south, north, west, east = PLAIN_BOX
        box = (LAT > south) & (LAT < north) & (LON > west) & (LON < east)
        inside = [(disc(lat[i], lon[j]), lat[i], lon[j]) for i, j in np.argwhere(box)]
        lowest = min(v for v in inside if np.isfinite(v[0]))
        note(f"{name}: small basin, 1.2 km disc", disc(*SMALL_BASIN), error, "m")
        note(f"{name}: Ma'bar box average", np.nanmean(metres[box]), None, "m")
        note(f"{name}: Ma'bar lowest 1.2 km disc", lowest[0], error, "m", f"at {lowest[1]:.3f} N, {lowest[2]:.3f} E")
        note(f"{name}: control discs, average of {len(control)}", control.mean(), None, "m")
        low, high = min(elsewhere), max(elsewhere)
        note(f"{name}: lowest disc anywhere else", low[0], None, "m", f"of {len(elsewhere)} overlapping discs, at {low[1]:.3f} N, {low[2]:.3f} E")
        note(f"{name}: highest disc anywhere else", high[0], None, "m", f"at {high[1]:.3f} N, {high[2]:.3f} E")
        if radar_map is not None:
            # Does the ground that the radar says is fastest match the ground that dropped most?
            v = VIEWS[0]
            use = (radar_map["view"] == v) & (radar_map["in_box"] == 1) & np.isfinite(radar_map["speed_24day"])
            i = np.abs(lat[:, None] - radar_map["lat"][use]).argmin(0)
            j = np.abs(lon[:, None] - radar_map["lon"][use]).argmin(0)
            z, speed, middle = metres[i, j], radar_map["speed_24day"][use], radar_map["in_middle"][use] == 1
            ok = np.isfinite(z)
            note(f"{name}: Ma'bar middle (chosen by radar)", np.nanmean(z[middle]), error, "m")
            note(f"{name}: match with radar speed, {ok.sum()} cells", np.corrcoef(z[ok], -speed[ok])[0, 1], None, "correlation")
    return errors["copernicus_minus_nasadem"]


def year(text):
    """A date like 20190505 as a decimal year."""
    d = int(str(text).replace("-", ""))
    return d // 10000 + (d // 100 % 100 - 1 + d % 100 / 30.4) / 12


def one_speed(years, metres):
    """The single speed that best fits many repeat measurements of different lengths."""
    return (years * metres).sum() / (years ** 2).sum()


def laser_numbers(radar_map, straight_down, map_error):
    repeats, control, timeline = table("laser_repeats"), table("laser_control"), table("laser_timeline")
    for t in (repeats, control):
        t["years"] = np.array([year(b) - year(a) for a, b in zip(t["first"], t["second"])])
    # Radar cells of the main plain, straight down.
    down = {column: -sum(w * radar_map[column][radar_map["view"] == v] for w, v in zip(straight_down[1], VIEWS))
            for column in ("speed_12day", "speed_24day")}
    first = radar_map["view"] == VIEWS[0]
    cells = np.c_[radar_map["lat"][first] * 110.6, radar_map["lon"][first] * 107.6]

    print("\nLaser: same ground, two dates, laser against laser")
    note(f"laser, flat ground elsewhere: average change of {len(control['years'])} repeats", 100 * control["change_m"].mean(), None, "cm")
    spread = control["change_m"].std()
    note("laser, flat ground elsewhere: spread of one repeat", 100 * spread, None, "cm", "1 standard deviation")
    for place, title in (("mabar", "Ma'bar middle"), ("basin", "small basin")):
        use = repeats["place"] == place
        years, metres = repeats["years"][use], repeats["change_m"][use]
        a, b = repeats["first"][use], repeats["second"][use]
        dates = np.unique(np.r_[a, b])
        speed = one_speed(years, metres)
        without = [one_speed(years[k], metres[k]) for d in dates if (k := (a != d) & (b != d)).any()]
        # Every date shares one levelling error, so redraw those errors rather than treating repeats as separate.
        fake = []
        for _ in range(4000):
            slip = dict(zip(dates, rng.normal(0, spread / 2 ** .5, len(dates))))
            fake.append(one_speed(years, np.array([slip[j] - slip[i] for i, j in zip(a, b)])))
        note(f"laser, {title}: straight down", -100 * speed, 2 * 100 * np.std(fake), "cm/yr",
             f"{use.sum()} repeats between {len(dates)} dates, {years.min():.1f} to {years.max():.1f} years apart")
        note(f"laser, {title}: slowest if one date is left out", -100 * max(without), None, "cm/yr")
        note(f"laser, {title}: fastest if one date is left out", -100 * min(without), None, "cm/yr")
        if place == "mabar":
            near = [np.argmin(np.hypot(*(cells - [y * 110.6, x * 107.6]).T)) for y, x in zip(repeats["lat"][use], repeats["lon"][use])]
            for column, name in (("speed_12day", "12-day pairs"), ("speed_24day", "24-day pairs")):
                note(f"radar at the same points: straight down, {name}", np.nanmean(down[column][near]) / 10, None, "cm/yr", "2023-2026")

    print("\nTotal drop since February 2000, where the laser keeps coming back")
    graph = {}
    for place, title in (("mabar", "Ma'bar spot"), ("basin", "small basin spot")):
        everything = timeline["place"] == place
        use = everything & (timeline["sees_whole_spot"] == 1)
        dates = np.unique(timeline["date"][use])
        when = np.array([year(d) for d in dates])
        weigh = lambda column, d: np.average(timeline[column][use & (timeline["date"] == d)],
                                             weights=timeline["points"][use & (timeline["date"] == d)])
        since_map = np.array([weigh("laser_minus_copernicus_m", d) for d in dates])
        map_drop = np.mean([weigh("copernicus_minus_nasadem_m", d) for d in dates])
        total = map_drop + since_map
        error = np.hypot(map_error, 2 * spread)
        end = lambda k: np.polyval(np.polyfit(when[k] - 2020, total[k], 1), 2026.99 - 2020)
        every = np.ones(len(dates), bool)
        ends = [end(np.arange(len(dates)) != i) for i in range(len(dates))]
        slope = np.polyfit(when - 2020, total, 1)[0]
        note(f"{title}: drop 2000 to about 2012, from height maps", -map_drop, map_error, "m")
        note(f"{title}: drop 2000 to last laser date ({dates[-1]})", -total[-1], error, "m", f"{len(dates)} laser dates")
        note(f"{title}: laser line, speed", -100 * slope, None, "cm/yr")
        note(f"{title}: drop 2000 to the end of 2026, line carried on", -end(every), error, "m", "carried on from the last date")
        note(f"{title}: the same, smallest if one date is left out", -max(ends), None, "m")
        note(f"{title}: the same, largest if one date is left out", -min(ends), None, "m")
        partial = [d for d in np.unique(timeline["date"][everything]) if d not in dates]
        if partial:                                        # dates that see only one end of the spot, added back in
            at_all = lambda column, d: np.average(timeline[column][everything & (timeline["date"] == d)],
                                                  weights=timeline["points"][everything & (timeline["date"] == d)])
            more = [map_drop + at_all("laser_minus_copernicus_m", d) for d in partial]
            line = np.polyfit(np.r_[when, [year(d) for d in partial]] - 2020, np.r_[total, more], 1)
            note(f"{title}: the same, with the partial dates added", -np.polyval(line, 6.99), None, "m", "adds " + ", ".join(partial))
        if place == "mabar":
            line = np.array([weigh("line_lon", d) for d in dates])
            same = np.abs(line - 44.3145) < 0.0012            # dates whose line runs over the very same ground
            strict = np.mean([weigh("copernicus_minus_nasadem_m", d) for d in dates[same]]) - map_drop
            note(f"{title}: the same, only the {same.sum()} dates on one line", -(end(same) + strict), None, "m")
        graph[place] = [[2000.1, 0.0, 0.0], [2012.5, round(float(map_drop), 2), round(float(map_error), 2)]] + \
                       [[round(float(t), 2), round(float(z), 2), round(float(error), 2)] for t, z in zip(when, total)]
    with open(OUT / "timeline.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["place", "year", "metres_since_2000", "error_m", "source"])
        for place, points in graph.items():
            for i, p in enumerate(points):
                out.writerow([place] + p + [("Space Shuttle map", "Copernicus map")[i] if i < 2 else "ICESat-2 laser"])
    lines = ["viewer_data:", "  plot:", "    title: How far the ground has dropped since 2000", "    x_label: Year", "    y_label: Height change since February 2000 (m)", "    series:"]
    for place, label in (("mabar", "Ma'bar plain"), ("basin", "Small basin to the west")):
        lines += [f'      - label: "{label}"', "        points:"] + [f"          - {p}" for p in graph[place]]
    (OUT / "viewer_data.yml").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    radar_map, straight_down = radar_numbers()
    map_error = height_numbers(radar_map)
    laser_numbers(radar_map, straight_down, map_error)
    with open(OUT / "numbers.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["number", "value", "plus_or_minus", "unit", "note"])
        out.writerows(numbers)
    print("\nSaved in", OUT.name + "/")
