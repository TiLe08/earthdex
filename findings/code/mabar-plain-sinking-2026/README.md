# How fast is the Ma'bar plain sinking?

Code and small tables for a check on sinking farmland in western Yemen (14.80-14.90 N, 44.285-44.332 E). The sinking itself was already published for 2006-2011. This measures it for later years, in three separate ways: radar, laser and height maps.

## Run it

**Quick (a few seconds, no downloads, needs only numpy).** Recalculates every number from the small tables in `data/`:

```
pip install numpy
python quick.py
```

The output should match `expected_output.txt`. Tables go to `results/`, including `viewer_data.yml`, the points for the main graph.

**Full (30 to 60 minutes).** Rebuilds the tables from the open downloads. No login needed. Also needs `curl`:

```
pip install -r requirements.txt
python full.py
python quick.py
python pictures.py
```

`python full.py heights`, `python full.py laser` and `python full.py radar` run one part each. New satellite passes are added all the time, so a later full run will differ slightly. The laser files (about 100 MB) are kept in `downloads/`, which you can delete.

## What each part does

| File | Measures | How it is checked |
|---|---|---|
| `radar.py` | Speed away from the Sentinel-1 satellites, from pairs of passes 12 and 24 days apart | Still ground left out of the correction, a same-sized box on another farm plain, a made-up bowl planted in that plain's real data, and a second method that doesn't need the phase to be followed |
| `laser.py` | Height change between dates on the same ground (ICESat-2) | The same sum on flat ground elsewhere, and leaving out one date at a time |
| `heights.py` | Height change from February 2000 to about 2012, between two height maps | Same-sized discs of flat ground elsewhere |
| `quick.py` | All the numbers | |
| `pictures.py` | The two maps | |

**Signs:** radar speeds are positive when the ground moves away from the satellite. Height changes are negative when the ground is lower.

**"Middle"** is the fastest quarter of the box. It was chosen once, from the 12-day pairs of the two east views, and then used for every view. For the small basin it is a disc 1.2 km across.

**Errors** are about 95% ranges (two standard deviations).

## What it can't show

- **The cause.** There are no well levels here.
- **The speed between 2012 and 2018, year by year.** Only the total over those years.
- **North-south movement.** These satellites barely see it. The straight-down figures assume there is none.
- **That the west radar view is right by itself.** Its raw signal shows only about a tenth of the movement until the phase is followed in from the edge of the plain, and its still ground wobbles about three times as much as in the east views. The second method ("steady-speed check") is also not reliable in the west view: it reports movement on the control plain, where there is none.
- **Two fully separate east views.** Both come from the same satellite passes, processed separately.
- **Agreement from every height map.** Copernicus minus NASADEM shows both drops clearly. Copernicus minus SRTM shows them more weakly. A third map, AW3D30 minus SRTM, is too noisy to confirm either one (Ma'bar lowest disc -1.5 +/- 2.2 m, small basin -0.6 +/- 2.2 m).
- **Exact dates for the 2012 map.** The Copernicus map mixes passes from October 2011 to December 2013. It is plotted at mid-2012.
- **A truly new height result for 2000 to 2012.** A 2015 conference poster compared similar maps here.
- **What happens after the last laser date.** The figure for the end of 2026 carries the line on.

- **That every radar pair length agrees.** In the middle of the plain, 12-day pairs give speeds 5 to 20% higher than 24-day pairs, depending on the view. Both are printed.

**Chosen after looking:** the position of the small basin's disc, the two laser spots (where tracks cross again and again), and the rules for leaving out laser passes. Two dates near the Ma'bar spot are not in the main line: 28 January 2022 (its heights were off by about 3 m everywhere, likely cloud) and 24 July 2024 (it saw only the south end of the spot). `quick.py` also prints the result with the 2024 date put back in.

## Data and credits

| Data | Terms | Credit |
|---|---|---|
| LiCSAR radar pairs, 2022-2026 | Portal: use conditions of Copernicus Sentinel data (free to share and adapt, with a source notice). Copies at the CEDA archive: Open Government Licence v3 | LiCSAR contains modified Copernicus Sentinel data 2022-2026 analysed by the Centre for the Observation and Modelling of Earthquakes, Volcanoes and Tectonics (COMET). LiCSAR uses JASMIN, the UK's collaborative data analysis environment (http://jasmin.ac.uk). Lazecky et al. 2020, doi:10.3390/rs12152430; Morishita et al. 2020, doi:10.3390/rs12030424; Gonzalez et al. 2016, AGU Fall Meeting; Lawrence et al. 2013, IEEE Big Data |
| ICESat-2 ATL06 laser heights, through OpenAltimetry | NASA, openly shared | Smith, B. et al., ATLAS/ICESat-2 L3A Land Ice Height, NASA NSIDC DAAC, doi:10.5067/ATLAS/ATL06.007 |
| NASADEM and SRTM heights, February 2000 | NASA, openly shared without restriction | NASA JPL, doi:10.5067/MEaSUREs/NASADEM/NASADEM_HGT.001 and doi:10.5067/MEaSUREs/SRTM/SRTMGL1.003 (SRTM copy from OpenTopography) |
| Copernicus DEM GLO-30, 2011-2013 here | Free for any use, with this notice | Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved |
| Sentinel-2 picture, 7 December 2026 | Free to share and adapt, with a source notice | Contains modified Copernicus Sentinel data 2026 |
| EGM2008 sea-level grid (full mode) | US government, public domain | National Geospatial-Intelligence Agency, copy from the PROJ project |
| AW3D30 heights (full mode only, no table included) | Free, with credit; JAXA asks to be told before commercial use | ALOS World 3D-30m, (c) JAXA |

The code is under the MIT licence. The tables and pictures are under CC BY 4.0, with the credits above.
