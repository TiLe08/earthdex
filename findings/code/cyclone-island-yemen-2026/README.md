# A sand island after cyclone Luban, Yemen: code and data

In October 2018 cyclone Luban flooded the coast of Al Mahrah in eastern Yemen. Soon afterwards a sandbar rose from the sea off a river mouth near Al Ghaydah, at 16.190 N 52.247 E. It was an island for most of 2019, then joined the beach. These programs measure it on free satellite pictures. Nothing needs a login.

## Run it

Python 3.11 or later.

```bash
python -m pip install -r requirements.txt

# quick: every number from the small saved tables, no downloads, a few seconds in all
python measure_island.py
python joining.py
python before.py
python tide.py

# full: from the original pictures
python tide.py --full             # under a minute, about 6 MB
python measure_island.py --full   # about 15 minutes
python joining.py --full          # about 5 minutes
python before.py --full           # about 30 minutes
python pictures.py                # the two pictures, about 2 minutes
```

The times depend on how busy the free picture service is. Small cut-outs are kept in a `cache` folder beside the code (about 300 MB), or in the folder named by `ISLAND_CACHE`. Delete it when you're done. The full runs write over the saved tables.

## Files

| File | What it is |
|---|---|
| `island.py` | Finding and reading the pictures, and the rules for land, old shore, area and distance |
| `measure_island.py` | Size of the new land and its distance from the old shore |
| `joining.py` | Width of the water between the island and the beach |
| `before.py` | Search for an earlier island in Landsat pictures from 1986 to 2018 |
| `tide.py` | Tide at the time of each picture |
| `pictures.py` | Makes the two pictures |
| `graph.csv` | The series for a graph: distance and area in pictures taken at a similar tide, with the tide for each |
| `left_out.csv` | Every other Sentinel-2 pass of those years, and why it isn't in the graph |
| `first_year.csv` | Every clear picture from 9 October 2018 to 31 October 2019, at any tide |
| `joining.csv`, `before.csv` | Results of those two programs, picture by picture |
| `old_shore.csv` | How much the shoreline differed between single pictures before the storm |
| `tide_waves.csv` | The tide fitted to the Salalah gauge |
| `expected_output.txt` | What the four quick runs printed on 28 December 2026 |

## Results

| Date | What the pictures show | Tide |
|---|---|---|
| 9 and 11 October 2018 | Open sea | +0.2, +0.4 m |
| 14 October 2018 | Cyclone Luban comes ashore | |
| 19 October 2018 | A mud plume, and waves breaking on a new bar (seen by eye) | +0.1 m |
| 18 November 2018 | First wet sand (seen by eye) | -0.2 m |
| 15 January 2019 | About 5 ha of sand at low tide, 1.4 km from the old shore | -0.5 m |
| 21 February 2019 | About 1 ha stays dry near high tide: the first time | +0.4 m |
| 27 May 2019 | An island of about 10 ha (7 to 17) | -0.1 m |
| 6 July 2019 | About 1 ha left near high tide | +0.4 m |
| 9 October 2019 | About 60 m of water still to cross | +0.1 m |
| 24 October 2019 | Only very shallow water, 70 m wide at most | -0.2 m |
| 8 November 2019 | Joined to the beach, and in every clear picture measured after that | -0.1 m |

So "island" fits from about February to early November 2019. Before that it was a sandbar that showed at lower tides. After that it was a spit, then a barrier along the beach.

**How cut off was it?** In every clear picture with sand showing before 8 November 2019 there was water between it and the beach. At the lowest tides, in February and March 2019, that water was so shallow that it looks like wet sand in near-infrared light. It may have been possible to wade across, and it may have dried at still lower tides.

**Since then.** The sand has moved towards the land. Middle of each year's pictures at a similar tide, with the lowest and highest in brackets:

| Year | Farthest new land from the old shore, m | New land, ha |
|---|---|---|
| 2020 | 731 (458 to 972) | 30 (15 to 42) |
| 2021 | 630 (575 to 689) | 40 (26 to 50) |
| 2022 | 596 (561 to 634) | 42 (24 to 49) |
| 2023 | 542 (309 to 586) | 38 (21 to 46) |
| 2024 | 309 (269 to 340) | 29 (17 to 41) |
| 2025 | 320 (294 to 349) | 36 (25 to 43) |
| 2026 | 309 (288 to 371) | 35 (21 to 40) |

The brackets hold both the change within the year and the uncertainty of the measuring. The new land is still there. The island isn't: the place where it first stood is open sea again.

The drop at the end of 2023 follows another cyclone, Tej, in October 2023, when the river cut a new gap through the sand. No second island showed in the pictures after it.

**Had it happened before?** No island or bar shows in 208 clear Landsat pictures from April 1986 to May 2018. Every year from 1986 has at least one. 1984 and 1985 have none. 1986 has only one, 2003 has two, and 2004 to 2011 have three to five each, nearly all with stripes missing. Where the program marked something more than 100 m out, a look at the picture showed cloud, haze, surf or faulty pixels. A bar smaller than about 100 m, or one that lasted a few weeks, could have been missed.

## How sure are the numbers?

- **One old shore.** All areas and distances use one line: the middle shoreline of 20 clear Sentinel-2 pictures from 7 January to 4 October 2018. Single pictures lie from 22 m landward to 30 m seaward of it, mostly because of the tide.
- **Low and high.** Each value was measured again with the shore as it was at low tide and at high tide, and with a stricter and a looser rule for wet sand. For most pictures that gives about 10 to 25 m either way in distance and about 3 to 5 ha in area.
- **What counts as sand matters most.** The figures count wet sand. Counting only drier sand gives the low values.
- **Only one side of the river.** The figures leave out the new land north-east of today's river gap, because it runs out of the measured square. Beach that has grown wider is included.
- **Separate check.** Another measurement, with its own rules and made without seeing these results, found the same dates, 6 to 7 ha on 27 May 2019, and about 36 ha (30 to 40) reaching 380 m (give or take 30 m) in late 2026. It counts drier sand and uses the shore of a single picture. "About 35 hectares, reaching 300 to 400 m" fits both.
- **The graph** uses only pictures taken when the tide was 0.05 to 0.35 m above the mean. 554 other passes were left out: 399 at other tides, 134 cloudy, 12 with cloud over the sea, and 9 with cloud or sun glint that looks like sand. Clear pictures at that tide are scarce, so there are gaps of up to seven months, mostly around the stormy season. On 24 October 2018 the first-year table marks 0.3 ha, but by eye that is surf.
- **The tide** comes from Salalah in Oman, about 200 km away. It is a guide to which pictures can be compared, not the water level at the island. The gauge has no readings for part of 2018 and 2019, so those tides are worked out from the other years.

## What this can't show

- **That the cyclone made it.** The timing, the mud plume and the place fit sand from the flood very well, but nobody checked on the ground.
- **How high the island stood,** or what lived on it.
- **The exact day** it rose or joined the beach. There are gaps of days to weeks between clear pictures.
- **That it is the first of its kind.** Sandbars that come ashore after floods are well known. We found no earlier report of this one, which isn't proof that there is none.

## Sources and credits

| Data | Used for | Terms and credit |
|---|---|---|
| Sentinel-2 level 2A | All measurements from 2018 on, and the pictures | [Free, full and open](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice). Contains modified Copernicus Sentinel data 2018-2026 |
| Landsat 4, 5, 7 and 8, Collection 2 level 2 | The years before the storm, and extra dates in the first year | Public domain. Landsat images courtesy of the U.S. Geological Survey |
| Tide gauge at Salalah, station 114, fast delivery | Tides | University of Hawaii Sea Level Center. Caldwell, P. C., M. A. Merrifield, P. R. Thompson (2015), Sea level measured by tide gauges from global oceans: the Joint Archive for Sea Level holdings (NCEI Accession 0019568), Version 5.5, NOAA National Centers for Environmental Information, https://doi.org/10.7289/V5V40S7W. Data to 31 October 2026, downloaded 28 December 2026 |

The satellite pictures are read through the open catalogue of the [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/).

The code is under the MIT License. The pictures, tables and text are under CC BY 4.0. Anyone who reuses the pictures must also keep the Copernicus notice.
