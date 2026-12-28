"""Full mode: download the open inputs and rebuild every table in data/.

    python full.py            all three parts
    python full.py heights    only the height maps (about a minute, 40 MB)
    python full.py laser      the height maps and the laser (some minutes, 130 MB, kept in downloads/)
    python full.py radar      only the radar (several GB pass through, nothing big is kept)

Then run quick.py to get the numbers.
"""
import csv
import os
import sys
from pathlib import Path

# Read only the parts of each remote file that we need.
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_CHUNK_SIZE="524288",
                  GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="3")
DATA = Path(__file__).resolve().parent / "data"


def save(tables):
    DATA.mkdir(exist_ok=True)
    for name, (header, rows) in tables.items():
        with open(DATA / f"{name}.csv", "w", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(header)
            out.writerows(rows)
        print("wrote", name, len(rows), "rows", flush=True)


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part in ("all", "heights", "laser"):
        import heights
        prepared = heights.prepare()
        save(heights.tables(prepared))
    if part in ("all", "laser"):
        import laser
        save(laser.tables(prepared, DATA.parent / "downloads"))
    if part in ("all", "radar"):
        import radar
        frames = {}
        for frame in radar.FRAMES:
            frames[frame] = radar.read_frame(frame)
            print(frame, len(frames[frame][1]), "pairs used", flush=True)
        save(radar.summarise(frames))
