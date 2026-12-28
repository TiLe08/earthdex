"""Shared parts: where the domes are, and how the open height maps are read.

Three height maps are used, all free and without a login:
  copernicus  Copernicus GLO-30 (satellite radar, 2011 to 2015), from the AWS open data store
  srtm        SRTM GL1 version 3 (shuttle radar, February 2000), from OpenTopography's open store
  alos        ALOS World 3D 30 m (satellite photographs, 2006 to 2011), from OpenTopography's open store
"""
import os
import numpy as np
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("DOMES_CACHE", os.path.join(HERE, "cache"))     # downloads are kept here

# Name: latitude, longitude, radius in km of the circle that holds the whole dome.
# The positions were first picked by eye on the height map.
DOMES = {
    "north":        (24.6005, 18.0633, 8.0),
    "south-east":   (24.3165, 18.2554, 6.5),
    "chain east":   (24.4266, 18.0071, 7.0),
    "chain middle": (24.4022, 17.9480, 7.0),
    "chain west":   (24.3750, 17.8900, 6.0),
}
CHAIN = ("chain east", "chain middle", "chain west")

# Other ground that is not plain. It is left out when the level of the plain is worked out.
NOT_PLAIN = {
    "wide high ground by the volcano": (24.830, 17.810, 16.0),
    "hollow":                          (24.518, 17.860, 5.0),
    "low rise 17 km west of the north dome": (24.600, 17.890, 7.0),
}
VOLCANO = (24.917, 17.762)                     # middle of the Waw an Namus crater

LAT0, LON0 = 24.5, 18.0                        # zero point of the km grid
KM_LAT = 110.76                                # km in one degree of latitude here
KM_LON = 111.32 * np.cos(np.radians(LAT0))     # km in one degree of longitude here
WEST, SOUTH, EAST, NORTH = 17.3, 23.8, 18.8, 25.1


def to_km(lat, lon):
    """Kilometres east and north of 24.5 N, 18.0 E."""
    return (np.asarray(lon) - LON0) * KM_LON, (np.asarray(lat) - LAT0) * KM_LAT


class HeightMap:
    """A grid of heights in metres. Row 0 is the northern edge."""

    def __init__(self, z, west, north, cells_per_degree):
        self.z, self.west, self.north, self.n = z, west, north, cells_per_degree
        rows, cols = z.shape
        self.lat = north - (np.arange(rows) + .5) / cells_per_degree
        self.lon = west + (np.arange(cols) + .5) / cells_per_degree
        self.x, self.y = np.meshgrid(*to_km(self.lat, self.lon))
        self.dy, self.dx = KM_LAT / cells_per_degree, KM_LON / cells_per_degree      # cell size in km

    def smooth(self, km):
        """Blur with a bell curve whose standard deviation is this many km."""
        return gaussian_filter(self.z, (km / self.dy, km / self.dx)) if km else self.z

    def coarser(self, k):
        """Average blocks of k by k cells."""
        r, c = (s // k * k for s in self.z.shape)
        z = self.z[:r, :c].reshape(r // k, k, c // k, k).mean((1, 3))
        return HeightMap(z, self.west, self.north, self.n / k)

    def cut(self, west, south, east, north):
        """The part inside a box, on whole cells."""
        r0, r1 = round((self.north - north) * self.n), round((self.north - south) * self.n)
        c0, c1 = round((west - self.west) * self.n), round((east - self.west) * self.n)
        return HeightMap(self.z[r0:r1, c0:c1], west, north, self.n)


def sources(name):
    if name == "copernicus":
        for lat in (23, 24, 25):
            for lon in (17, 18):
                t = f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM"
                yield f"https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif"
    else:
        path = {"srtm": "SRTM_GL1/SRTM_GL1_srtm.vrt", "alos": "AW3D30/AW3D30_global.vrt"}[name]
        yield "https://opentopography.s3.sdsc.edu/raster/" + path


def download(name):
    """One height map at 1 arcsecond (about 30 m) for the whole box, kept in the cache folder."""
    path = os.path.join(CACHE, name + ".npz")
    if not os.path.exists(path):
        import rasterio
        from rasterio.merge import merge
        os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5",
                          GDAL_HTTP_RETRY_DELAY="2", AWS_NO_SIGN_REQUEST="YES")
        print(f"downloading {name} heights ...", flush=True)
        files = [rasterio.open("/vsicurl/" + u) for u in sources(name)]
        z, _ = merge(files, bounds=(WEST, SOUTH, EAST, NORTH), res=1 / 3600, nodata=-9999)
        z = z[0].astype("f4")
        empty = z < -500
        if empty.mean() > .001:
            raise RuntimeError(f"{name}: {empty.mean():.1%} of the box has no heights")
        z[empty] = np.median(z[~empty])
        os.makedirs(CACHE, exist_ok=True)
        np.savez_compressed(path, z=z)
    return HeightMap(np.load(path)["z"], WEST, NORTH, 3600)


def save_csv(path, hmap, note):
    """A small height grid as plain text: comment lines, then one line of heights per row of cells."""
    with open(path, "w") as f:
        f.write(f"# {note}\n# west,north,cells per degree\n# {hmap.west},{hmap.north},{hmap.n:g}\n")
        np.savetxt(f, hmap.z, fmt="%.1f", delimiter=",")


def load_csv(path):
    with open(path) as f:
        lines = [next(f) for _ in range(3)]
    west, north, n = map(float, lines[2].strip("# \n").split(","))
    return HeightMap(np.loadtxt(path, delimiter=",", dtype="f4"), west, north, n)
