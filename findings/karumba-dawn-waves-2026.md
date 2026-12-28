---
id: karumba-dawn-waves-2026
name: "Small sea waves that arrive around dawn in northern Australia"
batch_count: null
short_description: "On about 1 in 4 late dry season mornings, a wave a few centimetres high reaches Karumba around dawn"
claim: >-
  From August to October, the river tide gauge at Karumba in the Gulf of Carpentaria records a wave of 5 cm or more, about an hour long,
  between 3 and 7 am on 25% of mornings, against 2.5% twelve hours later (2015 to 2025). A sea gauge 14 km away shows the same waves about
  10 minutes earlier, at a smaller size. They are bigger when the air pressure and wind change suddenly. The cause is only partly explained.
claim_type: new discovery
kind: recurring-small-sea-waves
topic: hydrology
unesco:
  - Ocean waves
  - Tides
  - Atmospheric pressure
  - Coastal waters
  - Australia
categories:
  - sensor-records
status: multi-source
vouched_by: null

location: public
region: "Karumba, Gulf of Carpentaria, Queensland, Australia"

discoverer: "Naelis (@NaelisSegal)"
discovered_date: "2026-12-28"

viewer: data-plot

images:
  cutout: "findings/assets/karumba-dawn-waves-2026/one-morning.webp"
  cutout_label: "One morning at both gauges, 28 September 2019. The wave is about 8 cm high in the river"
  before: null
  before_label: null
  after: null
  after_label: null
  width_m: null
  figure: null
  figure_caption: null

# The river gauge. The sea gauge, Karumba Bar, is at 17.42 S, 140.72 E
coords:
  lat_deg: -17.49
  lon_deg: 140.83
  uncertainty_m: 1000

observed_dates: []

identifiers: []

summary_rows:
  - label: "August to October mornings with a wave of 5 cm or more, in the river"
    value: "25%"
    dim: "(22 to 29)"
  - label: "The same, twelve hours later"
    value: "2.5%"
    dim: "(1.4 to 3.6)"
  - label: "At the sea gauge, dawn and twelve hours later"
    value: "9.6% and 0.8%"
    dim: null

viewer_data:
  plot:
    title: "When waves of 5 cm or more arrive"
    x_label: "Hour of the day (Queensland time)"
    y_label: "Waves per 100 days"
    series:
      - label: "River, August to October"
        points: [[0.5, 1.6], [1.5, 1.5], [2.5, 1.5], [3.5, 2.6], [4.5, 6.5], [5.5, 9.7], [6.5, 7.6], [7.5, 7.8], [8.5, 3.9], [9.5, 3.7], [10.5, 2.8], [11.5, 1.4], [12.5, 1.2], [13.5, 0.9], [14.5, 1.0], [15.5, 0.7], [16.5, 0.6], [17.5, 0.4], [18.5, 1.1], [19.5, 0.3], [20.5, 1.1], [21.5, 0.6], [22.5, 1.3], [23.5, 2.0]]
      - label: "Sea, August to October"
        points: [[0.5, 0.4], [1.5, 0.3], [2.5, 0.6], [3.5, 0.9], [4.5, 2.7], [5.5, 3.6], [6.5, 2.5], [7.5, 1.6], [8.5, 2.1], [9.5, 1.1], [10.5, 0.8], [11.5, 0.5], [12.5, 0.4], [13.5, 0.0], [14.5, 0.3], [15.5, 0.2], [16.5, 0.2], [17.5, 0.2], [18.5, 0.2], [19.5, 0.1], [20.5, 0.0], [21.5, 0.2], [22.5, 0.4], [23.5, 0.2]]
      - label: "River, February to April"
        points: [[0.5, 5.6], [1.5, 6.4], [2.5, 4.8], [3.5, 6.2], [4.5, 6.4], [5.5, 6.4], [6.5, 7.6], [7.5, 7.1], [8.5, 8.2], [9.5, 8.0], [10.5, 6.3], [11.5, 7.8], [12.5, 7.8], [13.5, 5.0], [14.5, 7.1], [15.5, 4.6], [16.5, 5.7], [17.5, 5.2], [18.5, 7.1], [19.5, 4.6], [20.5, 5.6], [21.5, 5.9], [22.5, 4.5], [23.5, 5.1]]

reproduce:
  command: "python3 findings/code/karumba-dawn-waves-2026/dawn_waves.py"
  files:
    - path: findings/code/karumba-dawn-waves-2026/README.md
      label: How to run it, limits and credits
    - path: findings/code/karumba-dawn-waves-2026/dawn_waves.py
      label: Finds and counts the waves
    - path: findings/code/karumba-dawn-waves-2026/air_pressure.py
      label: Compares wave size with pressure and wind changes
    - path: findings/code/karumba-dawn-waves-2026/tide.py
      label: Fits the ordinary tide, for the pressure comparison
    - path: findings/code/karumba-dawn-waves-2026/pressure_results.md
      label: Main results of the pressure and wind comparison
    - path: findings/code/karumba-dawn-waves-2026/picture.py
      label: Makes the picture
    - path: findings/code/karumba-dawn-waves-2026/requirements.txt
      label: Python packages needed
    - path: findings/code/karumba-dawn-waves-2026/windows.csv
      label: Highest wave at dawn and twelve hours later, for every day
    - path: findings/code/karumba-dawn-waves-2026/hours.csv
      label: Waves by month and hour
    - path: findings/code/karumba-dawn-waves-2026/roll_clouds.csv
      label: Satellite mornings scored for roll clouds
    - path: findings/code/karumba-dawn-waves-2026/expected_output.txt
      label: Output on 2026-12-29
  repo: null
  data_inputs: "Karumba and Karumba Bar tide gauges, 10-minute readings, from data.qld.gov.au, and the BARRA-C2 weather record from NCI Australia"

credit:
  observed_by: "Maritime Safety Queensland tide gauges, and the Bureau of Meteorology (BARRA-C2)"
  measured_by: "Claude (Anthropic AI model), directed by @NaelisSegal"
  found_by: "@NaelisSegal with Claude (Anthropic AI model)"

data:
  source: "Karumba and Karumba Bar tide gauge archived interval recordings, and BARRA-C2"
  release: "Accessed 2026-12-28"
  license: "Tide records are CC BY 4.0, State of Queensland. Tables, picture and text here are CC BY 4.0, and the code is MIT"
  usage_rules: "Credit the State of Queensland for the tide records and the Bureau of Meteorology for BARRA-C2"

known_check:
  date: "2026-12-29"
  sources:
    - "Crossref and web searches on the Morning Glory, meteotsunamis, seiches and the Gulf"
    - "Word searches of 11 full papers on the Gulf and its air waves, 1981 to 2012"
    - "Zemunik and others 2022, world study of short sea level waves"
    - "Wijeratne and others 2010, Sri Lanka (abstract only)"
  result: "No earlier report found of these waves. Several key papers could not be opened: Christie 1992 and Smith and others 2014 on the Morning Glory, Church and Forbes 1983 on Gulf currents, and Pattiaratchi and Wijeratne 2014 on Australian meteotsunamis. Local people may already know of them."

reported_to: "not yet"
community_contact: null
---

## Plain-language summary
In the late dry season, a small wave often reaches Karumba in northern Australia around dawn. It is only a few centimetres high and lasts about an hour, so nobody on the beach would notice, but the tide gauges have been recording it for years. The Gulf is famous for the Morning Glory, a long roll of cloud that also comes at dawn in this season, and the two may be linked.

## Introduction
The Morning Glory is the visible part of a wave travelling through the air. Moving air pressure can push up waves in shallow seas, so we looked for a sign of it in the water.

## Methods
We fitted a smooth tide curve plus one bump about 50 minutes wide to 10-minute readings from two gauges, and counted the bumps by hour. We compared dawn with the same hours twelve hours later. We then compared wave size with sudden pressure and wind changes in the Bureau of Meteorology's rebuilt weather record. The pattern was first found with a different method. The counts here come from a separate check, done by Claude with rules set before it looked at the tide readings.

## Results
- **In the river:** waves of 5 cm or more came between 3 and 7 am on 25% of August to October mornings, and on 2.5% of days twelve hours later. Dawn had more in all 11 years.
- **At sea:** 9.6% against 0.8%. Dawn had more in 22 of 23 years, and one year was a tie. When both gauges see a wave, the sea gauge has it about 10 minutes earlier, so it isn't a faulty gauge.
- **Air pressure:** waves of 5 cm or more came on 22% of mornings with the smallest pressure steps and 56% of those with the largest. Sudden wind changes predict them about as well, and we can't separate the two.
- **Roll clouds:** satellite pictures showed one on 43% of wave mornings and 26% of calm ones. Claude scored them with the dates hidden.

## Discussion
Air waves of the Morning Glory kind probably cause some of these waves, but that isn't proven. Only 30% of wave mornings had a clear pressure step crossing the area, against 17% of calm ones, so many have no known cause.

One of our own tests failed. The tide itself shifts through the day over the year, so we also checked 3 to 7 pm in February to April, when the daily tide is at the same stage. We wanted three times as many waves at dawn, but got 25% against 19.5%. Those months are stormy, and the graph shows their waves come at every hour.

Small waves that keep to a time of day are not new. On the west coast of Sri Lanka they are biggest around 10 am, which [Wijeratne and others (2010)](https://doi.org/10.1029/2009JC005673) put down to daily weather. An air wave has also been seen raising water before, [on Lake Michigan in 2019](https://doi.org/10.1029/2022JC018611). We found no earlier report of the Karumba waves, but we couldn't open several key papers.

**What would settle it:** water level, air pressure and wind measured every minute at Karumba through one dry season. If you live, fish or fly there and have noticed this, we'd love to hear from you.
