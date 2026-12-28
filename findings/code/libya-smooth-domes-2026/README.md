# Five hidden domes in the Libyan Sahara: code and data

These programs measure five smooth domes on a gravel plain in southern Libya, near the Waw an Namus volcano, using free height maps. No login is needed.

## Run it

Python 3.11 or later.

```bash
python -m pip install -r requirements.txt
python measure_domes.py          # quick: seconds, from the small saved height grid, no downloads
python measure_domes.py --full   # full: downloads about 100 MB of heights, then measures in three maps
python pictures.py               # both pictures and the height profiles
```

Downloads are kept in a `cache` folder beside the code, or in the folder named by `DOMES_CACHE`. Delete it when you're done.

## Files

| File | What it is |
|---|---|
| `measure_domes.py` | Height, width, top level, slope and plain level of each dome. How each is worked out is written at the top |
| `heights.py` | Dome positions, and reading of the height maps |
| `pictures.py` | Makes the pictures and `profiles.csv` |
| `heights_460m.csv` | Copernicus heights averaged to about 460 m, for the quick run |
| `sizes.csv` | Every measurement from the full run: 5 domes, 3 maps, 4 ways of fitting the plain |
| `profiles.csv` | Height along three straight lines over the domes |
| `expected_output.txt` | What both runs printed on 28 December 2026 |

## Results

Middle value of 12 measurements (three height maps, four ways of fitting the plain), with the lowest and highest in brackets. The brackets show how much the answer depends on the map and the fit. They are not a statistical error.

| Dome | Height, m | Width at half height, km | Top, m above the sea | Plain underneath, m above the sea |
|---|---|---|---|---|
| North, 24.601 N 18.063 E | 51 (50 to 52) | 8.6 by 8.0 | 478 | 427 (426 to 427) |
| South-east, 24.317 N 18.255 E | 38 (37 to 39) | 6.6 by 4.1 | 478 | 441 |
| Chain, east, 24.427 N 18.007 E | 36 (34 to 38) | joined | 475 | 439 (438 to 439) |
| Chain, middle, 24.402 N 17.948 E | 36 (35 to 37) | joined | 478 | 443 (442 to 443) |
| Chain, west, 24.375 N 17.890 E | 27 (26 to 27) | joined | 473 | 446 |

- The widths vary by about 0.2 km between maps and fits.
- The chain is 20 to 22 km long, depending on where its edge is drawn.
- The five tops are within 6 m of each other. The plain beneath them differs by 19 m.
- The sides of the two single domes mostly slope by about 0.7 degrees. At least 95% of that ground is gentler than 1 degree in the Copernicus map.
- The middles of the domes are 46 to 83 km from the middle of the volcano's crater.

Levels above the sea are from the Copernicus map only. SRTM and ALOS read about 3 to 5 m higher here, so compare levels within one map.

## What this can't show

- **What made the domes.** These are shapes, not rocks.
- **That there are exactly five.** The five were picked by eye. A wider, lopsided rise 11 km from the volcano has its top at about the same level (477 m), and there are lower swells on the plain. They aren't counted.
- **That the shared top level means something.** We noticed it first and measured it afterwards.
- **A width for each dome in the chain.** They are joined at half height.

## Sources and credits

| Data | Used for | Terms and credit |
|---|---|---|
| Copernicus DEM GLO-30 | All measurements, the pictures, `heights_460m.csv`, `profiles.csv` | Free to use, share and adapt under the [Copernicus WorldDEM-30 licence](https://docs.sentinel-hub.com/api/latest/static/files/data/dem/resources/license/License-COPDEM-30.pdf). Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30 |
| SRTM GL1 version 3 | Second set of measurements (numbers only) | Open NASA data. NASA Shuttle Radar Topography Mission (SRTM) (2013). Shuttle Radar Topography Mission (SRTM) Global. Distributed by OpenTopography. https://doi.org/10.5069/G9445JDF. Accessed 2026-12-28 |
| ALOS World 3D 30 m, V3.2 | Third set of measurements (numbers only) | Free to use, change and share with credit under [JAXA's terms](https://earth.jaxa.jp/en/data/policy/). JAXA asks to be told before commercial use. Japan Aerospace Exploration Agency (2021). ALOS World 3D 30 meter DEM. V3.2, Jan 2021. Distributed by OpenTopography. https://doi.org/10.5069/G94M92HB. Accessed 2026-12-28. The original data used for this product have been supplied by JAXA's ALOS World 3D |

The code is under the MIT License. The pictures, tables and text are under CC BY 4.0, and anyone who reuses the pictures or height tables must also keep the Copernicus notice above.
