# Data notes

Where the data comes from, what was decided and why, and which issues are still
open. Raw material for the README.

Definitions are applied in code in `utils/metrics.py`, and the cleaning is in
`notebooks/01_data_exploration_and_cleaning.ipynb`. Numbers marked *(live
check)* come from other sources, read once on 2026-12-23, and will drift as those
are updated.

## 1. Datasets

All four files come from UNHCR through the Humanitarian Data Exchange,
[HDX](https://data.humdata.org/dataset/unhcr-population-data-for-tur), licence
CC BY-IGO.

| Measure | Raw file in `data/raw/` | Rows | Rows after cleaning | Years |
|---|---|---|---|---|
| Applications to Turkey | `asylum_applications_residing_tur.csv` | 943 | 717 | 2000-2025 |
| Applications from Turkey | `asylum_applications_originating_tur.csv` | 1,875 | 1,322 | 2000-2025 |
| Decisions by Turkey | `asylum_decisions_residing_tur.csv` | 901 | 901 | 2000-2023 |
| Decisions by other countries | `asylum_decisions_originating_tur.csv` | 1,766 | 1,703 | 2000-2025 |

Downloaded on 2026-12-23. HDX had last updated them on 2026-11-24. Some downloads
have a row of HXL tags, not data, below the header. These files do not, but older
ones did, so `utils/raw_data.py` skips that row only when it is there.

## 2. Coverage

- **Applications:** every year from 2000 to 2025. The raw files also hold part of
  2026, which is left out (see D7).
- **Decisions by Turkey:** nothing for 2024 and 2025.
- **Small numbers:** the smallest count in every file is 5, so very small groups
  are missing or rounded.
- **Countries:** Turkey received applications from 72 origins, including
  "Stateless" and "Various / unknown". People from Turkey applied in 112
  countries.

## 3. Decisions

### D1. Applications = first-time applications
Appeals, court reviews and repeat applications count the same person again, so
they are left out:

| Application type | To Turkey | From Turkey | Kept? |
|---|---|---|---|
| New | 825,497 | 516,546 | Yes |
| Various | 26,260 | 199,283 | Yes |
| New and repeat | - | 7,675 | Yes |
| New and appeal | - | 2,309 | Yes |
| First and appeal | - | 185 | Yes |
| Appeal | 11,264 | 155,294 | No |
| Repeat | 1,728 | 30,054 | No |
| Judiciary | - | 15,839 | No |
| Repeat/reopened | - | 7,795 | No |
| **Kept / all** | **851,757 / 864,749** | **725,998 / 934,980** | |

The three mixed types are kept because they contain first applications. They
are 1.4% of the kept applications from Turkey. "Various" is explained in L6.

The filter matters most in recent years. In 2025 it keeps 34,021 of 94,965
applications from Turkey.

### D2. Recognition rate = recognized / all decisions
`Recognized / Total Decided * 100`, summed over all years first.

"Total Decided" includes rejected and otherwise closed cases, and decisions at
every stage (first instance, appeal, review). Applications are not used as the
base, because a decision often comes in a later year and one application can
have several decisions.

### D3. "Otherwise closed" stays in the base
These cases ended without a yes or no, for example because the person withdrew
or left. Leaving them out would raise some rates a lot:

| Country | Used here | Without "otherwise closed" |
|---|---|---|
| Iraq (decided by Turkey) | 34.4% | 79.0% |
| Afghanistan (decided by Turkey) | 14.5% | 60.5% |
| Iran (decided by Turkey) | 46.8% | 71.8% |
| Germany | 13.4% | 19.2% |
| France | 14.6% | 15.0% |
| United States | 58.8% | 77.4% |
| Canada | 81.1% | 87.2% |

A low rate for Turkey therefore does not mean that most people were rejected
(see L4).

### D4. Complementary protection is not "recognized"
Some countries give a weaker status than refugee status. Other countries gave it
in 19,153 decisions on people from Turkey, next to 169,251 recognized refugees.
Turkey reports none. These decisions are in the base but not in the numerator.

### D5. Exact duplicate rows are dropped
Five rows (172 applications) from Turkey and one row (5 applications) to Turkey
repeat another row in every column. Nothing shows whether they are errors or
real separate records. The effect is below 0.03%.

### D6. The map of applications to Turkey stops at 2018
Later years are incomplete (see L2 and L3). The totals and charts still use all
years, so the map covers 667,019 of the 851,757 applications.

222 of the applications up to 2018 cannot be drawn, because they have no
country: 209 stateless and 13 of unknown origin. A note on the map says so.

### D7. 2026 is left out
The raw files hold figures for the first half of 2026 only. Next to full years
they would look like a sharp fall, so the clean files stop at 2025
(`LAST_FULL_YEAR` in `utils/config.py`). Move it to 2026 once UNHCR publishes
the full year.

2025 is a full year (see C1). Until 2026-12-23 the project used an older download
with only part of 2025: 15,637 applications from Turkey instead of 34,021.

## 4. Known issues (data not altered)

### L1. Belgium is missing in 2024
The file has no first-time applications to Belgium for that year, only appeals
and repeat applications. Eurostat counts 1,995 *(live check)*. The 2024 total
from Turkey (65,597) is therefore about 3% too low. Japan has a similar gap in
2020 and 2021.

### L2. Turkey's reporting changed after 2018
UNHCR announced that it would stop registering non-Syrian asylum seekers in Turkey on
10 September 2018, and the Turkish government took over
([ECRE](https://ecre.org/turkey-unhcr-ends-registration-of-non-syrian-asylum-seekers/),
read on 2026-12-27). The files show the same break: figures up to 2018 come from
UNHCR's own procedure, and figures from 2019 from the government's.

The later figures are less detailed. They name three or four origins a year, and put
the rest under "Various / unknown". In 2014-2018 there were 43 to 53 origins a year.
The fall after 2018 may partly reflect this change.

### L3. Most Syrians in Turkey are not in this data
They are under Temporary Protection and do not go through the asylum procedure.
Only 8,946 Syrian applications appear in 26 years, 8,366 of them in 2014.

The app, README and notebook 02 quote ~2.3 million Syrian refugees at the end of
2025. That number is not in this project's files. It comes from UNHCR's
population file on the same HDX page (`end_year_population_totals_residing_tur.csv`,
*live check*):

| | 2018 | 2020 | 2021 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|
| Syrian refugees in Turkey (millions) | 3.62 | 3.64 | 3.74 | 3.21 | 2.90 | 2.35 |

### L4. Most of Turkey's decisions are "otherwise closed"
402,341 of 679,411 decisions (59.2%). The share was highest in 2018 (93.5%),
2019 (80.2%), 2017 (74.6%) and 2023 (73.2%). The files do not give reasons.

### L5. Some countries count cases, not people
One case can cover a whole family. UNHCR's column for the average number of
people per case is 0 throughout, so cases cannot be converted. All of Turkey's
own figures are people.

| Counted as cases | Applications (first-time) | Decisions |
|---|---|---|
| United Kingdom | 10,525 | 34,503 |
| United States | 6,789 | 4,268 |
| Australia | 615 | 988 |
| Finland | 463 | 576 |
| All countries | 18,979 of 725,998 | 41,722 of 892,786 |

The UK and US are therefore somewhat undercounted compared with Germany or
France. For applications this affects 2000-2020, and mostly 2000-2002.

### L6. 2000-2005 is mostly one type, "Various"
UNHCR does not split it, so it may include appeals and repeat applications. It
is all of the applications to Turkey in those years, and nearly all of those
from Turkey. It makes up 27% of the total from Turkey and 3% of the total to
Turkey. Comparisons between years before and after 2006 are rough.

### L7. Six decision rows do not add up
The parts and "Total Decided" differ. The total is used as reported:

| Country and year | Stage | Sum of the parts | Total Decided |
|---|---|---|---|
| United Kingdom 2006 | AR | 615 | 650 |
| Japan 2006 | JR | 0 | 5 |
| Japan 2011 | FI | 249 | 244 |
| Switzerland 2012 | AR | 0 | 322 |
| Canada 2020 | AR | 37 | 63 |
| Canada 2020 | FI | 647 | 668 |

### L8. The code `NA` is read as missing
UNHCR uses `NA` for "New and appeal", which pandas treats as an empty value.
Application types are therefore matched by name, not by code. The decision files
have no name column. There, 21 rows have the code `NA`, all for Germany. They
count towards the rates like any other row.

### L9. Some countries have decisions but no first-time applications
Romania, Israel and Western Sahara as origins, and Mozambique as a destination.
They do not appear on the maps.

## 5. Checks

**C1. 2025 is complete.** First-time applications from Turkey match Eurostat's
full-year figures, which are rounded to 5 (`migr_asyappctza`, `citizen=TR`,
`applicant=FRST`, *live check*):

| 2025 | This project | Eurostat |
|---|---|---|
| Germany | 11,919 | 11,920 |
| Belgium | 2,104 | 2,105 |
| Switzerland | 2,092 | 2,090 |
| Greece | 1,471 | 1,475 |
| Netherlands | 1,468 | 1,480 |
| Italy | 1,236 | 1,245 |
| Austria | 594 | 595 |
| France | 4,054 | 4,420 |

France is also lower than Eurostat in other years (2023: 8,457 and 9,805), so
this is not a sign of missing months. Countries outside Eurostat, such as the UK
and Canada, cannot be checked this way, but their 2025 figures are about twice
the half-year figures in the older download.

**C2. Automatic checks** (`uv run pytest`, also on GitHub): every row of the raw files
is loaded, the clean files match the raw files, the definitions in D1 and D2 are applied,
the maps show the data, and the main figures quoted in the app, README and notebook 02
match the data.

**C3. Errors found and corrected on 2026-12-23:**
- **Appeals and repeat applications were counted as new.** This gave 150,996
  applications from Turkey in 2023 instead of 125,464.
- **Two different recognition rates were used.** The charts divided by
  applications, which gave 20.4% for the United States instead of 62.5% (58.8% with
  the current data).
- **The 2015 peak was linked to Syrians.** It came mostly from Afghanistan
  (63,443) and Iraq (55,574). No Syrian applications are recorded for that year.
- **The years when more people left than arrived were wrong.** They are
  2000-2007, 2009, and every year since 2022.
- **Greece was named as a top 3 destination.** The top three are Germany
  (255,269), France (124,332) and the United States (41,394).
- **The Syrian refugee figure was out of date.** The text said ~3.6 million.

**C4. Error found and corrected on 2026-12-27:** the first data row of each file was
lost. The code always skipped the line below the header, but the files downloaded on
2026-12-23 have no tag row there. This left out 81 applications to Turkey (Afghanistan,
2000), 34 from Turkey (Albania, 2000), and 102 and 40 decisions for the same countries
and year. No rounded figure or rate quoted in the text changed.

**C5. Explanation corrected on 2026-12-27:** the text said the data after 2018 was
incomplete because Turkey moved refugees to Temporary Protection. That status dates from
2014, and Syrians were already mostly missing before 2018 (see L3). What changed in 2018
is who registers asylum seekers (see L2).
