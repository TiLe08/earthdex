# Dawn waves at Karumba, Gulf of Carpentaria: code and data

Two tide gauges, one in the river at Karumba and one 14 km away in the sea at Karumba Bar, often record a wave a few centimetres high around dawn from August to October. These programs find and count the waves.

## Run it

```bash
python3 -m pip install -r requirements.txt

python3 dawn_waves.py              # every tide-gauge number, from the small saved tables, a few seconds
python3 dawn_waves.py --full       # rebuilds the tables from the tide records, about 50 MB
python3 air_pressure.py            # see the top of the file: sea, fetch, run
python3 picture.py                 # the example morning, after --full
```

The tide site sometimes refuses automatic downloads. If it does, save the 10-minute yearly files from the two pages below by hand into `DIR/karumba` and `DIR/karumba-bar`, and add `--raw DIR`. On 29 December 2026 the downloads worked and gave the same tables. They go in a `cache` folder here, which you can delete.

- https://www.data.qld.gov.au/dataset/karumba-tide-gauge-archived-interval-recordings
- https://www.data.qld.gov.au/dataset/karumba-bar-tide-gauge-archived-interval-recordings

## Files

| File | What it is |
|---|---|
| `dawn_waves.py` | Finds and counts the waves |
| `air_pressure.py`, `tide.py` | Compares wave size with pressure and wind steps |
| `pressure_results.md` | Main results of that comparison |
| `picture.py` | Makes the example picture |
| `windows.csv` | Highest wave (cm) at 3-7 am and 3-7 pm for every day. 0 means none of 2 cm or more, blank means too few readings |
| `hours.csv` | Days of data, and waves of 5 cm or more, by month and hour |
| `roll_clouds.csv` | The 220 satellite mornings scored for roll clouds: 0 none, 1 unclear, 2 roll cloud, X can't tell |
| `expected_output.txt` | What `dawn_waves.py --full` printed on 29 December 2026 |

## Limits

- **A test that failed.** The daily tide here shifts by 12 hours of clock time in half a year, so 3-7 pm in February to April has the same stage of it as 3-7 am in August to October. We had asked for three times as many waves at dawn as in that window. We got 25.2% against 19.5% in the river. February to April is stormy, with waves at every hour. Measured against each season's own average, the dawn window is 2.6 times normal and the February to April one is 0.9. That second comparison was worked out after seeing the results.
- The river records we used start in 2015. Older ones exist but the site would not give them to us. Karumba Bar has gaps, with no usable August to October data for 1997, 2009, 2013, 2016 or 2018.
- The pattern was found in the river gauge. The first method we tried, a filter, showed no dawn pattern at the sea gauge. The bump fit used here was chosen by a separate check, before it looked at any tide values, and shows it at both.
- Roll clouds were scored by Claude with the dates hidden, one picture a morning at 7 am, not by a person. The Himawari pictures are not included.
- The pressure and wind are from a computer model fed with observations, not from instruments at Karumba.

## Credits

Tide records: State of Queensland (Maritime Safety Queensland), CC BY 4.0. Pressure and wind: BARRA-C2, Bureau of Meteorology, through NCI Australia. Cloud pictures looked at: Himawari-8 and 9, Japan Meteorological Agency, through NICT. Code: MIT. Tables and text: CC BY 4.0.
