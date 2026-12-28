"""
Location leak checks for findings marked `location: withheld`.

Messages name the file, the line and the kind of leak. They never repeat the matched
text, because CI logs are public.

Passing findings merge without a person looking at them, so when unsure this blocks. It
cannot recognise a place from its name, a photo or a drawing.
"""
from __future__ import annotations

import json
import math
import pathlib
import re

# Kinds of find that are looted, poached or damaged once their location is public.
SENSITIVE_RE = re.compile(
    r"\b(?:archa?eolog\w*|artifacts?|artefacts?|antiquit(?:y|ies)|burials?|graves?|cemeter(?:y|ies)|"
    r"tombs?|necropol\w*|tumul(?:us|i)|barrows?|kurgans?|geoglyphs?|petroglyphs?|pictographs?|"
    r"rock[\s_-]?art|megalith\w*|temples?|ruins?|hill[\s_-]?forts?|earthworks?|"
    r"(?:ancient|buried|lost|prehistoric|medieval|roman|maya|inca)[\s_-](?:\w+[\s_-])?"
    r"(?:sites?|settlements?|cit(?:y|ies)|villages?|roads?|structures?)|"
    r"(?:sacred|heritage)[\s_-]sites?|human[\s_-]remains|"
    r"(?:ship)?wrecks?|shipwrecks?|"
    r"fossils?|(?:pal|palae|pale)ontolog\w*|dinosaurs?|bone[\s_-]?beds?|"
    r"caves?|caverns?|speleo\w*|"
    r"meteorites?|"
    r"(?:rare|endangered|threatened|protected)[\s_-](?:species|plants?|animals?|orchids?)|"
    r"nest(?:s|ing)?[\s_-]sites?)\b",
    re.IGNORECASE,
)

_LAT = r"[+-]?(?:[0-8]?\d|90)\.\d{3,}"
_LON = r"[+-]?(?:1[0-7]\d|0?\d?\d|180)\.\d{3,}"
_KEY = r"(?:lat|lats|latitude|lat_deg|lon|lons|lng|longitude|lon_deg|easting|northing|bbox)"

TEXT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"(?<![\w.]){_LAT}(?:\s*[,;|/]\s*|[ \t]+|\s*\n\s*-\s+){_LON}(?!\w|\.\d)"),
     "two decimal numbers that could be a latitude and longitude (round plot values to 2 decimals)"),
    (re.compile(rf"(?<![\w.]){_LON}(?:\s*[,;|/]\s*|[ \t]+|\s*\n\s*-\s+){_LAT}(?!\w|\.\d)"),
     "two decimal numbers that could be a longitude and latitude (round plot values to 2 decimals)"),
    (re.compile(rf"(?<![A-Za-z]){_KEY}[\"'`]?\s*(?:[:=]|\bis\b|\bof\b)?\s*[\[(\"']?\s*[+-]?\d", re.IGNORECASE),
     "a latitude, longitude, easting, northing or bounding box value"),
    (re.compile(r"\d{1,3}\s*(?:°|º|deg)\s*\d{1,2}(?:\.\d+)?\s*(?:'|′|’|min)", re.IGNORECASE),
     "a degrees and minutes coordinate"),
    (re.compile(r"\d(?:\.\d+)?\s*°?\s*[NS]\b[\s,;/]+\d+(?:\.\d+)?\s*°?\s*[EW]\b"), "a N/S and E/W coordinate"),
    (re.compile(r"\b[NS]\s?\d+(?:\.\d+)?\s*°?[\s,;/]+[EW]\s?\d+(?:\.\d+)?"), "a N/S and E/W coordinate"),
    (re.compile(r"\b\d{1,2}\s?[C-HJ-NP-X]\s+\d{6}(?:\.\d+)?\s*m?E?[\s,]+\d{6,7}\b"), "a UTM coordinate"),
    (re.compile(r"\b\d{1,2}[C-HJ-NP-X]\s?[A-HJ-NP-Z]{2}\s?\d{2,5}\s?\d{2,5}\b"), "an MGRS grid reference"),
    (re.compile(r"\bPOINT\s*Z?\s*\(|\bPOLYGON\s*Z?\s*\(\(|\"coordinates\"\s*:", re.IGNORECASE),
     "map geometry (WKT or GeoJSON)"),
    (re.compile(r"\d\.\d+\s*(?:°|º|deg(?:rees?)?(?![a-z]))\s*(?:north|south|east|west|[NSEW])\b", re.IGNORECASE),
     "a latitude or longitude in degrees"),
    (re.compile(r"\d\.\d+\s*(?:north|south)\b\W+(?:and\s+)?\d+\.\d+\s*(?:east|west)\b", re.IGNORECASE),
     "a north/south and east/west coordinate"),
    (re.compile(r"\b(?:lat|lon|latitude|longitude|easting|northing)\b[^\n\d]{0,40}\d{1,3}\.\d", re.IGNORECASE),
     "a latitude, longitude, easting or northing value"),
    (re.compile(r"\b\d{1,3}d\s?\d{1,2}m\s?\d{1,2}", re.IGNORECASE), "a degrees, minutes and seconds coordinate"),
    (re.compile(r"(?<![\d,.])-?\d{1,3},\d{4,}\s*[;/|]\s*-?\d{1,3},\d{4,}"), "two decimal-comma numbers that could be a coordinate"),
    (re.compile(r"\b\d{6}(?:\.\d+)?\s*m?\s*E?\s*[,;/ ]\s*\d{7}(?:\.\d+)?(?!\d)"), "a UTM coordinate"),
    (re.compile(r"\bgeohash\W{0,3}(?=[a-z]*\d)[0-9b-hjkmnp-z]{5,12}\b", re.IGNORECASE), "a geohash"),
    (re.compile(r"\bgeo:-?\d"), "a geo link"),
    (re.compile(r"\b(?:tile|MGRS)\W{0,3}\d{2}[C-HJ-NP-X][A-Z]{2}\b"), "a satellite tile ID"),
    (re.compile(r"https?://\S*[/#?&@=,]-?\d{1,3}\.\d+(?:,|/|%2C|&\w+=)-?\d{1,3}\.\d", re.IGNORECASE), "a link that contains coordinates"),
    (re.compile(r"(?<![A-Z0-9])[2-9CFGHJMPQRVWX]{4,8}\+[2-9CFGHJMPQRVWX]{2,3}(?![A-Z0-9])"), "a Plus Code"),
    (re.compile(r"///[^\W\d_]+\.[^\W\d_]+\.[^\W\d_]+|what3words\.com|w3w\.co", re.IGNORECASE),
     "a what3words address"),
    (re.compile(
        r"google\.[a-z.]+/maps|maps\.google|maps\.app\.goo\.gl|goo\.gl/maps|earth\.google|bing\.com/maps|"
        r"maps\.apple|geohack|openstreetmap\.org/(?:#|\?|node|way|relation|search|export)|"
        r"apps\.sentinel-hub|browser\.dataspace|zoom\.earth/|yandex\.[a-z.]+/maps|livingatlas\.arcgis\.com/wayback|"
        r"caltopo\.com|wikimapia\.org|gaiagps\.com|mapcarta\.com", re.IGNORECASE), "a map link"),
    (re.compile(r"(?<![A-Z0-9])T\d{2}[C-HJ-NP-X][A-Z]{2}(?![A-Z0-9])"), "a Sentinel-2 tile ID"),
    (re.compile(r"\bL[COTEM]0?\d_L\w{3}_\d{6}_"), "a Landsat scene ID"),
    (re.compile(r"\bS1[A-D]_[A-Z0-9]{2}_|\bS2[A-D]_MSI"), "a Sentinel product ID"),
    (re.compile(r"\bpath\W{0,3}\d{1,3}\W+(?:and\s+)?row\W{0,3}\d{1,3}\b", re.IGNORECASE), "a Landsat path and row"),
]

# Only for written text. In data files, two numbers like these are usually measurements.
_ROUGH = r"-?\d{1,3}\.\d{2}"
PROSE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # At least one is negative or 10 and over, and they are not part of a longer list or a plot's [x, y] points.
    (re.compile(rf"(?<![\w.,\[-])(?<!\d, )(?<!\], )(?=-|\d\d|\d\.\d\d\s*[,;]\s*(?:-|\d\d)){_ROUGH}\s*[,;]\s*{_ROUGH}(?![\w%]|\.\d|\s*,\s*-?\d)"),
     "two numbers that could be a rough latitude and longitude (add units or reword if they are not)"),
]
# Only for withheld places. Entries that are not about a place can say where something happened.
PLACE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(
        r"\d\s*(?i:km|kilomet(?:re|er)s?|mi|miles?|m|met(?:re|er)s?)\s+(?i:due\s+|to\s+the\s+)?"
        r"(?:(?i:north|south|east|west)[\w-]*(?:\s+(?i:east|west))?|[NSEW]{1,3})\s+(?i:of|from)\s+(?i:the\s+)?(?:\w+\s+of\s+)?[A-Z]"),
     "a distance and direction from a named place"),
    (re.compile(r"!\[[^\]\n]*\]\(|<img\b|data:image/|https?://\S+\.(?:png|jpe?g|webp|gif|tiff?|svg|avif)\b", re.IGNORECASE),
     "a picture (withheld finds use `sketch:` instead, because a real picture can be matched to the place)"),
]

GEO_COLUMNS = {"lat", "latitude", "lat_deg", "lon", "long", "lng", "longitude", "lon_deg", "easting",
               "northing", "utm_e", "utm_n", "mgrs", "geometry", "wkt", "geohash", "pluscode"}
GEO_FILE_EXTS = {".kml", ".gpx", ".geojson", ".topojson", ".gml", ".osm", ".prj", ".tfw", ".jgw", ".pgw", ".wld"}
SAFE_IMAGE_EXTS = {".webp", ".jpg", ".jpeg", ".png"}
IMAGE_METADATA_MARKS = (b"Exif\x00", b"EXIF", b"eXIf", b"ns.adobe.com/xap")


TABLE_EXTS = {".csv", ".tsv", ".psv", ".json", ".xlsx", ".npy", ".npz", ".parquet"}
SKETCH = json.loads((pathlib.Path(__file__).resolve().parent / "sketch.json").read_text(encoding="utf-8"))
MAX_CHART_POINTS, MAX_CHART_SERIES = 12, 3


def round_size(size: float) -> float:
    """Two significant figures, and never finer than 10 m. The site uses the same rule."""
    if not (math.isfinite(size) and size > 0):
        raise ValueError("size must be a number of metres above 0")
    step = max(10, 10 ** (math.floor(math.log10(max(1, size))) - 1))
    return min(5000, max(10, math.floor(size / step + 0.5) * step))


def round_height(height: float) -> float:
    if not (math.isfinite(height) and height > 0):
        raise ValueError("height must be a number of metres above 0")
    return min(50, max(0.5, math.floor(height * 2 + 0.5) / 2))


def _steps(span: float):
    """Even steps (1, 2 or 5 times a power of ten), starting near a tenth of the span."""
    power = math.floor(math.log10(span)) - 2
    return (m * 10.0 ** p for p in range(power, power + 4) for m in (1, 2, 5))


def _snap(values: list[float]) -> list[float]:
    span = max(values) - min(values)
    if span <= 0:
        return [float(f"{v:.1g}") for v in values]
    step = next(s for s in _steps(span) if s >= span / 10 * (1 - 1e-9))
    return [float(f"{round(v / step) * step:.10g}") for v in values]


def _is_coarse(values: list[float]) -> bool:
    span = max(values) - min(values)
    if span <= 0:
        return all(math.isclose(v, float(f"{v:.1g}"), abs_tol=1e-9) for v in values)
    # Rounding can widen the span by one step, so allow a twelfth.
    return any(all(abs(v / s - round(v / s)) < 1e-6 for v in values) for s in _steps(span) if s >= span / 12)


def coarse_series(series: list[dict]) -> list[dict]:
    """Average each series into at most 12 points and round both axes to about a tenth of their range."""
    if not 1 <= len(series) <= MAX_CHART_SERIES:
        raise ValueError(f"use 1 to {MAX_CHART_SERIES} series")
    thin = []
    for item in series:
        pts = sorted([float(p[0]), float(p[1])] for p in item["points"])
        n = min(MAX_CHART_POINTS, len(pts))
        groups = [pts[len(pts) * i // n:len(pts) * (i + 1) // n] for i in range(n)]
        thin.append([[sum(p[k] for p in g) / len(g) for k in (0, 1)] for g in groups])
    xs, ys = (_snap([p[k] for pts in thin for p in pts]) for k in (0, 1))
    out, at = [], 0
    for item, pts in zip(series, thin):
        merged: dict[float, float] = {}
        for x, y in zip(xs[at:at + len(pts)], ys[at:at + len(pts)]):
            merged.setdefault(x, y)
        out.append({"label": item.get("label", ""), "points": [[x, y] for x, y in merged.items()]})
        at += len(pts)
    return out


def check_chart(plot: object) -> list[str]:
    """Say why a withheld finding's chart is too precise to publish."""
    series = plot.get("series") if isinstance(plot, dict) else None
    if not isinstance(series, list):
        return []
    fix = "Run `python3 scripts/protect.py chart` on it"
    groups = [s.get("points") for s in series if isinstance(s, dict) and isinstance(s.get("points"), list)]
    if len(series) > MAX_CHART_SERIES or any(len(g) > MAX_CHART_POINTS for g in groups):
        return [f"the chart is too detailed for a withheld find (up to {MAX_CHART_SERIES} series of {MAX_CHART_POINTS} points). {fix}"]
    try:
        points = [[float(v) for v in p] for g in groups for p in g]
        if any(len(p) != 2 for p in points):
            return [f"chart points for a withheld find must be [x, y] with no error values. {fix}"]
        if points and not all(_is_coarse([p[k] for p in points]) for k in (0, 1)):
            return [f"the chart is too precise for a withheld find, so it could be matched to open data. {fix}"]
    except (TypeError, ValueError):
        return []  # The normal chart check reports these.
    return []


def check_sketch(sketch: object) -> list[str]:
    if sketch is None:
        return []
    if not isinstance(sketch, dict) or set(sketch) != {"shape", "size_m", "height_m", "setting"}:
        return ["`sketch` needs exactly `shape`, `size_m`, `height_m` and `setting`"]
    errs = [f"`sketch.{key}` must be one of: {', '.join(SKETCH[names])}"
            for key, names in (("shape", "shapes"), ("setting", "settings")) if str(sketch[key]) not in SKETCH[names]]
    for key, rounded in (("size_m", round_size), ("height_m", round_height)):
        value = sketch[key]
        try:
            if isinstance(value, bool) or not math.isclose(value, rounded(value)):
                errs.append(f"`sketch.{key}` must be rounded. Run `python3 scripts/protect.py sketch`")
        except (TypeError, ValueError):
            errs.append(f"`sketch.{key}` must be a number of metres above 0")
    return errs


def scan_text(text: str, prose: bool = False, place: bool = False) -> list[tuple[int, str]]:
    """Return (line number, kind of leak) for anything that looks like a precise location."""
    text = re.sub(r"[\u2010-\u2015\u2212]|\bminus (?=\d)", "-", text, flags=re.IGNORECASE)
    patterns = TEXT_PATTERNS + (PROSE_PATTERNS if prose else []) + (PLACE_PATTERNS if place else [])
    hits = {(text.count("\n", 0, m.start()) + 1, label) for rx, label in patterns for m in rx.finditer(text)}
    return sorted(hits)


def scan_file(path: pathlib.Path, shown_as: str, place: bool = True) -> list[str]:
    """Return messages for one file. The matched text is never included. `place` is off for `location: none`."""
    ext = path.suffix.lower()
    if scan_text(path.name):
        # The name itself is the leak, so do not print it.
        return [f"a `{ext or 'extensionless'}` file has a precise location in its name"]
    if ext in GEO_FILE_EXTS:
        return [f"`{shown_as}`: `{ext}` files carry coordinates and cannot be attached to a finding without a public location"]
    if place and ext in SAFE_IMAGE_EXTS | {".svg", ".gif", ".avif"}:
        return [f"`{shown_as}`: pictures cannot be attached to a withheld find, even cropped or blurred, because they can be "
                "matched to the place. Use `sketch:` instead (see `python3 scripts/protect.py sketch --help`)"]
    if place and ext in TABLE_EXTS:
        return [f"`{shown_as}`: data tables cannot be attached to a withheld find, because precise measurements can be matched "
                "to open data. Keep the file private and publish its fingerprint (`python3 scripts/protect.py seal`)"]
    if ext == ".svg":
        return [f"`{shown_as}`: use WebP, PNG or JPEG for findings without a public location (SVG can carry hidden map data)"]
    raw = path.read_bytes()
    if ext in SAFE_IMAGE_EXTS:
        if any(mark in raw for mark in IMAGE_METADATA_MARKS):
            return [f"`{shown_as}`: image still has EXIF or XMP metadata, which can include GPS (strip it and re-save)"]
        return []
    text = raw.decode("utf-8", errors="replace")
    errs = [f"`{shown_as}` line {line}: looks like {label}" for line, label in scan_text(text, prose=ext in {".md", ".txt"}, place=place)]
    if ext in {".csv", ".tsv", ".psv"} and text.strip():
        header = {re.sub(r"\W+", "_", c.strip().lower()).strip("_") for c in re.split(r"[,\t|;]", text.splitlines()[0])}
        if header & GEO_COLUMNS:
            errs.append(f"`{shown_as}`: the table has a coordinate column")
    return errs
