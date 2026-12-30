# Data notes

Where the data comes from, what was decided and why, and which issues are still
open. Raw material for the README.

Definitions are applied in code in `utils/metrics.py`, and the cleaning is in
`notebooks/01_data_exploration_and_cleaning.ipynb`. Numbers marked *(live
check)* come from other sources, read on 2026-12-23 or 2026-12-29, and will drift as those
are updated.

## 1. Datasets

These six files come from UNHCR through the Humanitarian Data Exchange,
[HDX](https://data.humdata.org/dataset/unhcr-population-data-for-tur), licence
CC BY-IGO.

| Measure | Raw file in `data/raw/` | Rows | Rows after cleaning | Years |
|---|---|---|---|---|
| Applications to Turkey | `asylum_applications_residing_tur.csv` | 943 | 684 | 2000-2025 |
| Applications from Turkey | `asylum_applications_originating_tur.csv` | 1,875 | 1,251 | 2000-2025 |
| Decisions by Turkey | `asylum_decisions_residing_tur.csv` | 901 | 901 | 2000-2023 |
| Decisions by other countries | `asylum_decisions_originating_tur.csv` | 1,766 | 1,695 | 2000-2025 |
| Refugees in Turkey | `end_year_population_totals_residing_tur.csv` | 999 | 822 | 2000-2025 |
| Refugees from Turkey | `end_year_population_totals_originating_tur.csv` | 1,793 | 1,552 | 2000-2025 |

Downloaded on 2026-12-23 (the refugee files on 2026-12-29). HDX had last updated them on 2026-11-24. Some downloads
have a row of HXL tags, not data, below the header. These files do not, but older
ones did, so `utils/raw_data.py` skips that row only when it is there.

**Stage of the procedure.** The HDX application files leave out one column that UNHCR
publishes: the stage (first instance, appeal, repeat application). It is needed for D1,
so it comes from UNHCR's own export of the same rows, downloaded on 2026-12-29:

- `asylum_application_stages_residing_tur.csv`:
  `https://api.unhcr.org/population/v1/asylum-applications/?limit=10000&yearFrom=2000&yearTo=2026&coa=TUR&coo_all=true&cf_type=ISO&download=true`
- `asylum_application_stages_originating_tur.csv`: the same with `coo=TUR&coa_all=true`

`load_applications` in `utils/raw_data.py` matches the two files row by row and stops if
any full year differs. **Update both files on the same day.**

## 2. Coverage

- **Applications and refugees:** every year from 2000 to 2025. The raw files also hold
  part of 2026, which is left out (see D7), and the refugee files start before 2000.
- **Decisions by Turkey:** nothing for 2024 and 2025.
- **Small numbers:** the smallest count in every file is 5, so very small groups
  are missing or rounded.
- **Countries:** Turkey received applications from 71 origins, including
  "Stateless" and "Various / unknown". People from Turkey applied in 112
  countries.

## 3. Decisions

### D1. Applications = first-time applications
Appeals, court reviews and repeat applications count the same person again, so
they are left out. A row is kept only if its type **and** its stage allow it:

| Application type | To Turkey: all | kept | From Turkey: all | kept |
|---|---|---|---|---|
| New | 825,497 | 823,723 | 516,712 | 513,477 |
| Various | 26,265 | 26,255 | 199,289 | 146,789 |
| New and repeat | - | - | 7,675 | 3,688 |
| New and appeal | - | - | 2,309 | 2,309 |
| First and appeal | - | - | 185 | 185 |
| Appeal | 11,264 | 0 | 155,294 | 130 |
| Repeat | 1,728 | 0 | 30,054 | 0 |
| Judiciary | - | - | 15,839 | 0 |
| Repeat/reopened | - | - | 7,795 | 0 |
| **Total** | **864,754** | **849,978** | **935,152** | **666,578** |

**Why the stage is needed.** UNHCR files some appeals and repeat applications under
"Various" and "New". For example, Germany in 2000 has two "Various" rows: 8,968 new
applications and 5,387 repeat applications. Three stages are left out: `AR`
(administrative review), `RA` (repeat or reopened) and `JR` (judicial review).
`AR` and `RA` are explained in the documentation of the R package
[refugees](https://rdrr.io/cran/refugees/man/asylum_decisions.html). No official
description of `JR` was found, but it is the stage of nearly all rows of the type "Judiciary".
Leaving these out brings the figures in line with Eurostat (see C1).

**One exception.** The US reports new applications at two stages, `IN` and `EO`. UNHCR files
those at `EO` as "New", but as "Appeal" in 2007 and 2010-2012 (130 applications). US appeals have
the stage `AR`, so these 130 are kept.

**What still mixes both.** Some countries report first applications and appeals
together (stage `FA`): 45,147 applications, of which 31,993 to Austria and 7,614 to
Italy. They are kept, because they contain first applications.

The filter matters most in recent years. In 2025 it keeps 34,021 of 94,965
applications from Turkey.

### D2. Recognition rate = recognized / all decisions
`Recognized / Total Decided * 100`, summed over all years first.

"Total Decided" includes rejected and otherwise closed cases, and decisions at
every stage (first instance, appeal, review). Applications are not used as the
base, because a decision often comes in a later year and one application can
have several decisions.

Some countries report many more appeals and repeat applications than others, and that can
change their order. The United Kingdom is above Germany, but below it without these stages (`AR`,
`JR` and `RA`, as in D1). France and Germany are close, but far apart without them:

| Destination | Decisions at these stages | Used here | Without them |
|---|---|---|---|
| Germany | 32.7% | 13.4% | 16.7% |
| France | 38.5% | 13.0% | 10.8% |
| United Kingdom | 33.8% | 19.3% | 15.6% |
| Netherlands | 17.4% | 30.4% | 36.4% |

For the other six of the top 10 destinations the difference is under 2 points. All stages stay in,
because many people are only recognized on appeal. Small differences between countries
therefore mean little.

### D3. "Otherwise closed" stays in the base
These cases ended without a yes or no, for example because the person withdrew
or left. Leaving them out would raise some rates a lot:

| Country | Used here | Without "otherwise closed" |
|---|---|---|
| Iraq (decided by Turkey) | 34.4% | 79.0% |
| Afghanistan (decided by Turkey) | 14.5% | 60.5% |
| Iran (decided by Turkey) | 46.8% | 71.8% |
| Germany | 13.4% | 19.2% |
| France | 13.0% | 13.4% |
| United States | 58.8% | 77.4% |
| Canada | 81.1% | 87.2% |

A low rate for Turkey therefore does not mean that most people were rejected
(see L4).

### D4. Complementary protection is not "recognized"
Some countries give a weaker status than refugee status. Other countries gave it
in 19,120 decisions on people from Turkey, next to 165,904 recognized refugees.
Turkey reports none. For the recognition rate, these decisions are in the base but not
in the numerator. They do count as accepted (see D8).

### D5. Rows that only look like duplicates are kept
Without the stage, six rows up to 2025 repeat another row in every column, and they were
dropped until 2026-12-29. The stage shows that they are different records: five are
appeals or repeat applications, which D1 leaves out anyway, and one (Russia 2014,
5 applications) is a separate first application. No exact duplicates are left.

### D6. The map of applications to Turkey stops at 2018
Later years are incomplete (see L2 and L3). The totals and charts still use all
years, so the map covers 665,240 of the 849,978 applications.

222 of the applications up to 2018 cannot be drawn, because they have no
country: 209 stateless and 13 of unknown origin. A note on the map says so.

### D7. 2026 is left out
The raw files hold figures for the first half of 2026 only. Next to full years
they would look like a sharp fall, so the clean files stop at 2025
(`LAST_FULL_YEAR` in `utils/config.py`). Move it to 2026 once UNHCR publishes
the full year.

2025 is a full year (see C1), except for the United States (see L1). Until 2026-12-23 the project used an older download
with only part of 2025: 15,637 applications from Turkey instead of 34,021.

### D8. Accepted = recognized + complementary protection
People given refugee status or a weaker one: 205,047 by Turkey (2000-2023) and 185,024
from Turkey in other countries (2000-2025). A person is normally accepted only once, so
appeals matter less here than for applications. D12 is an exception.

It is shown next to applications and does not replace them:
- It is counted in the year of the decision, often later than the application.
- It depends on how strict and how fast each country is, not only on how many people come.
- There is nothing from Turkey after 2023, and most of its decisions are "otherwise
  closed" (see L4).

UNHCR does not count people who enter a country, so that cannot be shown.

### D9. Refugee population: the number at the end of each year
The column "Refugees" of the population files. It includes people under Temporary
Protection, so it is the only figure here that covers the Syrians in Turkey. It is a
total and not a yearly flow: the same person is in it every year.

Refugees from Turkey abroad are shown from 2013 only (`FIRST_COMPARABLE_YEAR_ABROAD` in
`utils/config.py`), because of Germany:
- UNHCR has no figure for Germany before 2002. The total jumps from 47,085 to 193,697.
- In 2013 UNHCR changed how it counts refugees in Germany
  ([Statistical Yearbook 2013](https://www.cis.org/sites/default/files/2018-01/UNHCR_Yearbook_2013.pdf)).
  Refugees from Turkey there fall from 90,773 to 24,449.

### D10. Only countries are ranked
9,373 applications to Turkey have no country of origin: 9,164 are filed under "Various /
unknown" (nearly all after 2018, see L2) and 209 are from stateless people. They count in the totals and
the yearly figures. They are left out of the top 10 and top 5 charts, where "Various /
unknown" would otherwise be fifth.

### D11. The data does not show causes
It counts applications and decisions, not reasons. For the rise in 2021-2023 the text
cites the EU's asylum agency, the EUAA ([Latest Asylum Trends](https://www.euaa.europa.eu/latest-asylum-trends-annual-analysis/applications),
read on 2026-12-29): "Türkiye's domestic climate remained repressive, with economic challenges and
institutional decay continuing to shape outward mobility. These conditions contributed to
surging applications in earlier years." The page is updated every year, so the
wording may change.

### D12. France's successful appeals are counted once
In 2001-2007 and 2010, France has a row for appeals (`AR`) and one for repeat applications (`RA`).
The second repeats the people accepted in the first:

| Year | 2001 | 2002 | 2003 | 2004 | 2005 | 2006 | 2007 | 2010 |
|---|---|---|---|---|---|---|---|---|
| Accepted, `AR` | 288 | 262 | 397 | 566 | 789 | 298 | 480 | 375 |
| Accepted, `RA` | 272 | 248 | 368 | 563 | 786 | 296 | 476 | 371 |

The `RA` rows hold no rejected or closed cases at all, which real repeat applications would have. They are
left out (`count_decisions_once` in `utils/metrics.py`): 3,380 decisions, all of them positive.
The `RA` row of 2009 stays, because France has no appeals row that year.

**This is a conclusion from the numbers. UNHCR has not confirmed it.** With these rows, France would
be at 14.6% instead of 13.0%, above Germany (13.4%).

## 4. Known issues (data not altered)

### L1. Some countries are missing in some years
The totals from Turkey are too low in these years. Nothing was estimated to fill the gaps.

| Missing | Years | Nearest figures |
|---|---|---|
| United States, stage `IN`: applications | 2025 | 3,099 in 2024 |
| United States, stage `IN`: decisions | 2025 | 1,090 in 2024 |
| Belgium: applications | 2024 | 2,402 in 2023 and 2,104 in 2025 |
| Belgium: decisions | 2018 | 835 in 2017 and 587 in 2019 |
| Japan: applications | 2020-2021 | 1,331 in 2019 and 445 in 2022 |
| Japan: decisions | 2019-2021 | 1,160 in 2018 and 1,055 in 2022 |
| Austria: decisions | 2014 | 352 in 2013 and 178 in 2015 |
| Australia: applications | 2021 | 104 in 2020 and 130 in 2022 |
| Australia: applications | 2024 | 267 in 2023 and 265 in 2025 |

- **United States:** it normally reports two figures, `EO` and `IN`, and 2025 has only `EO`. If `IN` were
  as high as in 2024, the 2025 total from Turkey (34,021) would be about 9% higher. It would still be far
  below 2024.
- **Belgium:** for 2024 the file has only appeals and repeat applications. Eurostat counts 1,995
  first-time applications *(live check)*, so the 2024 total (65,597) is about 3% too low.
- Iraq and Hungary report irregularly and are not listed.

### L2. Turkey's reporting changed after 2018
UNHCR announced that it would stop registering non-Syrian asylum seekers in Turkey on
10 September 2018, and the Turkish government took over
([ECRE](https://ecre.org/turkey-unhcr-ends-registration-of-non-syrian-asylum-seekers/),
read on 2026-12-27). The files show the same break: figures up to 2018 come from
UNHCR's own procedure, and figures from 2019 from the government's.

The later figures are less detailed. They name three or four origins a year, and put
the rest under "Various / unknown". In 2014-2018 there were 43 to 53 origins a year.
The fall after 2018 may partly reflect this change.

### L3. Most Syrians in Turkey are not among the applications and decisions
They are under Temporary Protection and do not go through the asylum procedure.
Only 8,936 Syrian applications appear in 26 years, 8,366 of them in 2014.

The refugee population includes them:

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
| Finland | 463 | 576 |
| Australia | 249 | 988 |
| All countries | 18,608 of 666,578 | 41,722 of 889,406 |

The UK and US are therefore somewhat undercounted compared with Germany or
France. For applications this affects 2000-2020, and mostly 2000-2002.

### L6. 2000-2005 is less certain
UNHCR files nearly everything in these years under one type, "Various". The stage
separates most appeals and repeat applications (see D1), but 18,938 applications from
Turkey are first applications and appeals together (stage `FA`). "Various" makes up 22%
of the total from Turkey and 3% of the total to Turkey.

In 2007 the numbers to and from Turkey are almost the same (7,626 and 7,660), so which
one is higher says little. The text therefore does not count 2007 on either side.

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

### L8. The code `NA` is not a missing value
UNHCR uses `NA` as a code (new applications), which pandas treats as an empty value by
default. `utils/raw_data.py` turns that off. In code that reads the clean files, use
the same setting (`MISSING`) if the code columns matter.

### L9. Some countries have decisions but no first-time applications
Romania, Israel, Western Sahara and the United States as origins, and Mozambique as a destination.
They do not appear on the maps.

### L10. The refugee population is partly estimated
UNHCR's footnotes say that the Turkish government does not publish the number of
non-Syrian refugees by nationality for 2024 and 2025, so UNHCR estimated it. Syrian
figures for 2015-2018 are government estimates.

Some changes look like corrections and not like people moving, with no reason given:
non-Syrian refugees in Turkey fall from 59,322 to 3,161 in 2019, and refugees from
Turkey fall in 2022 in Germany (35,953 to 26,527) and Iraq (13,396 to 4,743).

## 5. Checks

**C1. First-time applications match Eurostat.** For Germany the two are within 5 in every
year from 2000 to 2025, except 2008 (1,408 and 1,320). For France they are within 5 in
2003-2006 and 2009-2011. Before the stage was used, Germany in 2000 was 14,355 instead of 8,968
(Eurostat 8,970), and France in 2004 was 12,189 instead of 4,741 (Eurostat 4,740). Source for
the years to 2007: `migr_asyctz`, *live check*.

**2025 is complete in Europe.** First-time applications from Turkey match Eurostat's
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
the half-year figures in the older download. The United States is not complete (see L1).

**C2. Automatic checks** (`uv run pytest`, also on GitHub): every row of the raw files
is loaded, the two application sources have the same rows, the clean files match the raw
files, the definitions in D1, D2, D8 and D12 are applied, Germany and France match Eurostat, the maps
show the data, and the main figures quoted in the app, README and notebook 02 match the data.

**C3. Errors found and corrected on 2026-12-23:**
- **Appeals and repeat applications were counted as new.** This gave 150,996
  applications from Turkey in 2023 instead of 125,464.
- **Two different recognition rates were used.** The charts divided by
  applications, which gave 20.4% for the United States instead of 62.5% (58.8% with
  the current data).
- **The 2015 peak was linked to Syrians.** It came mostly from Afghanistan
  (63,443) and Iraq (55,574). No Syrian applications are recorded for that year.
- **The years when more people left than arrived were wrong.** They are
  2000-2007, 2009, and every year since 2022. C8 corrects 2007.
- **Greece was named as a top 3 destination.** The top three are Germany
  (255,269), France (124,332) and the United States (41,394). C6 corrects these figures.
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

**C6. Error found and corrected on 2026-12-29: appeals and repeat applications were still
counted.** The filter used the type only, and these notes said that UNHCR does not split
"Various". It does, in a column that the HDX files leave out (see D1).

| First-time applications | Before | Now |
|---|---|---|
| From Turkey, 2000-2025 | 725,998 | 666,448 |
| From Turkey, 2000-2005 | 200,247 | 147,747 |
| To Germany | 255,269 | 231,417 |
| To France | 124,332 | 92,474 |
| To Turkey, 2000-2025 | 851,757 | 849,978 |

The peaks (2015 and 2023), the top three countries and the years when more people left
than arrived stay the same. Recognition rates do not use applications, so they did not change.
The tests had missed it because they compared the text only with the project's own
data. They now also compare it with Eurostat.

**C7. Corrected on 2026-12-29:**
- **Causes were stated as fact.** The README said the 2021-2023 rise was "driven by" economic
  crisis and repression, without a source (see D11).
- **"Various / unknown" was ranked as a country** in the charts of applications to Turkey (see D10).

**C8. Errors found and corrected on 2026-12-30**, in a check of the saved files:
- **France's successful appeals were very likely counted twice** (see D12). The text said that France recognizes
  a higher share than Germany. Counted once, it does not.
- **130 new applications to the United States were left out** as appeals (see D1).
- **2007 was counted as a year when more people left than arrived.** It is too close to call (see L6).
- **The notes said that 2025 was complete.** One of the two US figures is missing. Gaps in the
  decisions of Belgium, Austria and Japan were not mentioned either (see L1).

| | Before | Now |
|---|---|---|
| Recognition rate, France | 14.6% | 13.0% |
| Accepted abroad, 2000-2025 | 188,404 | 185,024 |
| First-time applications from Turkey, 2000-2025 | 666,448 | 666,578 |
| First-time applications to the United States | 41,394 | 41,524 |

The tests had missed these because they compared the text only with the project's own data. They now
also check that the French rows repeat the appeals, and that the US figure is still missing.
