#!/usr/bin/env python3
"""
Make a withheld finding presentable without giving its location away. Runs offline and changes no files.

    python3 scripts/protect.py sketch --shape ring --size 67 --height 0.7 --setting forest
    python3 scripts/protect.py chart profile.csv          # or a finding's .md file
    python3 scripts/protect.py seal lidar.png notes.pdf   # add --verify to check one later

sketch  Rounds a few facts. The site draws a picture from them and labels it as an illustration.
chart   Turns precise measurements into a coarse chart. Precise ones can be matched to open data.
seal    Makes a fingerprint of files you keep private, to prove later that you had them.

Cropping, blurring or turning a real picture does not make it safe. It can still be matched.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import pathlib
import secrets
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import location_guard as guard  # noqa: E402


def seal(data: bytes, secret: str) -> str:
    """The secret stops anyone from remaking the file from open data and matching the fingerprint."""
    return hmac.new(secret.strip().encode(), data, hashlib.sha256).hexdigest()


def read_series(path: pathlib.Path) -> tuple[dict, list[dict]]:
    """Return (axis labels, series) from a finding, or from a CSV with x, y and an optional label column."""
    if path.suffix.lower() == ".md":
        import yaml

        meta = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1]) or {}
        plot = (meta.get("viewer_data") or {}).get("plot") or meta.get("plot")
        if not plot:
            raise ValueError("that finding has no chart")
        return {k: v for k, v in plot.items() if k != "series"}, plot["series"]
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    series: dict[str, list[list[float]]] = {}
    for row in rows[1:]:
        if len(row) >= 2:
            series.setdefault(row[2] if len(row) > 2 else rows[0][1], []).append([float(row[0]), float(row[1])])
    return {"x_label": rows[0][0], "y_label": rows[0][1]}, [{"label": k, "points": v} for k, v in series.items()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sketch", help="Round the facts for the site's illustration")
    s.add_argument("--shape", required=True, choices=list(guard.SKETCH["shapes"]))
    s.add_argument("--setting", required=True, choices=list(guard.SKETCH["settings"]))
    s.add_argument("--size", required=True, type=float, help="Metres across")
    s.add_argument("--height", required=True, type=float, help="Height or depth in metres")
    c = sub.add_parser("chart", help="Make measurements coarse enough to publish")
    c.add_argument("file", type=pathlib.Path)
    e = sub.add_parser("seal", help="Fingerprint private files")
    e.add_argument("files", nargs="+", type=pathlib.Path)
    e.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    try:
        if args.command == "sketch":
            print("Put this in the finding:\n\nsketch:")
            print(f"  shape: {args.shape}\n  size_m: {guard.round_size(args.size):g}")
            print(f"  height_m: {guard.round_height(args.height):g}\n  setting: {args.setting}")
        elif args.command == "chart":
            labels, series = read_series(args.file)
            print("Use this chart in place of the precise one:\n\nviewer_data:\n  plot:")
            for key, value in labels.items():
                print(f"    {key}: {quoted(value)}")
            print("    series:")
            for item in guard.coarse_series(series):
                print(f"      - label: {quoted(item['label'])}")
                print(f"        points: [{', '.join(f'[{x:g}, {y:g}]' for x, y in item['points'])}]")
        elif args.verify:
            secret = input("Secret: ")
            wanted, good = input("Fingerprint: ").strip().lower(), False
            for f in args.files:
                match = hmac.compare_digest(seal(f.read_bytes(), secret), wanted)
                good |= match
                print(f"{'MATCH' if match else 'NO MATCH'}  {f.name}")
            return 0 if good else 1
        else:
            secret = secrets.token_hex(32)
            data = [f.read_bytes() for f in args.files]
            print("Publish this:\n  evidence_commitment:")
            for raw in data:
                print(f"    - {seal(raw, secret)}")
            print(f"\nKeep this private, with the unchanged files, in this order:\n  {secret}")
            for f in args.files:
                print(f"  {f.name}")
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def quoted(value: object) -> str:
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


if __name__ == "__main__":
    sys.exit(main())
