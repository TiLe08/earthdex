# Air pressure and wind test: main results

Copied from the full run on 28 December 2026 (348 files, 1996 and 1998 to 2025, August to October). `air_pressure.py` holds the same tests with the same sea data. One part was cut before publishing, a comparison with 2018 pressure gauges, so its random shuffles, and p-values, will differ slightly. The published version was then run on 2019 only, as a check that it works.

| | Karumba, river | Karumba Bar, sea |
|---|---|---|
| Mornings | 913 (2015-2025) | 1,803 (1996-2025) |
| Mornings with a wave of 5 cm or more, from the smallest fifth of pressure steps to the largest | 22, 27, 32, 47, 56% | 7, 14, 16, 20, 27% |
| The same for wind steps | 21, 24, 33, 45, 60% | 7, 8, 20, 20, 29% |
| Rank correlation, wave and pressure step | 0.26 (p=0.0002) | 0.15 (p=0.0002) |
| Rank correlation, wave and wind step | 0.25 (p=0.0002) | 0.19 (p=0.0002) |
| Pressure step, once wind is allowed for | 0.13 (p=0.0005) | 0.04 (p=0.06) |
| Wind step, once pressure is allowed for | 0.10 (p=0.002) | 0.13 (p=0.0005) |
| Wave comes after the pressure step by (median) | 2.2 h | 1.5 h |
| A pressure step crossing the area in a steady direction: wave mornings, calm mornings | 30%, 17% (p=0.002) | 39%, 23% (p=0.0002) |
| Afternoons, as a control: correlation with pressure step | 0.08 (p=0.008) | 0.01 (p=0.28) |
| Air from 7 or 14 days earlier or later | nothing | nothing |

p=0.0002 is the smallest value 5,000 shuffles can give. The steady steps mostly move west to south-west, at about 11 m/s.

A smaller test with real pressure gauges, on 82 mornings in 2018, missed the line set for it beforehand (p=0.15, line 0.01).
