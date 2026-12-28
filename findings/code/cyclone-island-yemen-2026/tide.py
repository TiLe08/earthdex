"""Height of the tide at the time of a picture, from the tide gauge at Salalah, Oman, about 200 km along the coast.

  python tide.py           quick: prints how good the fit is, from the saved table
  python tide.py --full    full: downloads the gauge's hourly record (about 6 MB, no login) and fits the tide again

There is no open gauge at the island, so these heights are a guide to which pictures were taken at a similar tide. They aren't
the true water level there. Ten regular tide waves are fitted to the hourly heights from 2017 on. Storm surges aren't included.
"""
import io, ssl, sys, urllib.request
from datetime import datetime, timedelta
import numpy as np
from island import read_table, write_table

RECORD = "https://uhslc.soest.hawaii.edu/data/csv/fast/hourly/h114.csv"
SPEED = {"M2": 28.9841042, "S2": 30.0, "N2": 28.4397295, "K2": 30.0821373, "K1": 15.0410686, "O1": 13.9430356,
         "P1": 14.9589314, "Q1": 13.3986609, "Sa": 0.0410686, "Ssa": 0.0821373}      # degrees an hour
START = datetime(2020, 1, 1)
_saved = {}


def waves(hours):
    hours = np.atleast_1d(np.asarray(hours, float))
    return np.column_stack([f(np.radians(s * hours)) for s in SPEED.values() for f in (np.cos, np.sin)])


def tide(t):
    """Metres above the mean level at Salalah. t is a datetime in UTC."""
    if not _saved:
        for r in read_table("tide_waves.csv"):
            _saved[r["wave"]] = (float(r["cos_mm"]), float(r["sin_mm"]))
    c = np.array([v for k in SPEED for v in _saved[k]])
    return float((waves((t.replace(tzinfo=None) - START).total_seconds() / 3600) @ c)[0]) / 1000


def fit():
    import certifi                            # some Python installs have no certificates of their own
    with urllib.request.urlopen(RECORD, timeout=120, context=ssl.create_default_context(cafile=certifi.where())) as r:
        a = np.genfromtxt(io.BytesIO(r.read()), delimiter=",")
    a = a[(a[:, 0] >= 2017) & (a[:, 4] > -1000)]
    hours = np.array([(datetime(int(y), int(m), int(d), int(h)) - START).total_seconds() / 3600 for y, m, d, h, _ in a])
    d = np.column_stack([np.ones(len(a)), waves(hours)])
    c = np.linalg.lstsq(d, a[:, 4], rcond=None)[0]
    miss = a[:, 4] - d @ c
    last = START + timedelta(hours=float(hours.max()))
    write_table("tide_waves.csv", [dict(wave=k, cos_mm=round(c[1 + 2 * i], 2), sin_mm=round(c[2 + 2 * i], 2), hours_used=len(a),
                last_hour=f"{last:%Y-%m-%d}", spread_of_tide_mm=round(a[:, 4].std()), typical_miss_mm=round(miss.std()))
                for i, k in enumerate(SPEED)])
    _saved.clear()


if __name__ == "__main__":
    if "--full" in sys.argv:
        fit()
    rows = read_table("tide_waves.csv")
    r = rows[0]
    print(f"Salalah gauge, {int(r['hours_used']):,} hourly heights from 2017 to {r['last_hour']}")
    print(f"Typical size of the tide {int(r['spread_of_tide_mm']) / 1000:.2f} m, typical miss of the fit {int(r['typical_miss_mm']) / 1000:.2f} m")
    print("Biggest waves:", ", ".join(f"{q['wave']} {np.hypot(float(q['cos_mm']), float(q['sin_mm'])) / 1000:.2f} m" for q in rows[:7]))
