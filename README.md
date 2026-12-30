# 🗺️ Turkey Asylum Analysis

An interactive data analysis project examining Turkey's dual role as both a major refugee host country and a source of asylum seekers (2000-2025).

![Preview of the web page](visualizations/page_screenshot.png)

## 📊 Project Overview

This project analyzes UNHCR asylum application and decision data to explore refugee and asylum seeker flows involving Turkey over 25 years. The analysis reveals Turkey's unique position in global migration patterns, serving simultaneously as:

- **A major refugee host** - Applications peaked in 2015, mostly from Afghanistan and Iraq
- **A source of asylum seekers** - With a dramatic surge following the 2016 coup attempt and subsequent political/economic developments

## ✨ Key Features

- **Interactive Choropleth Maps** - Year-by-year animated visualizations showing refugee movements with country-level detail
- **Statistical Analysis** - Application volumes, people accepted, recognition rates, refugee population, and temporal trends across 25+ years
- **Web Page** - The maps with year sliders and detailed breakdowns, as a static page that needs no server-side code
- **Comprehensive Documentation** - Fully documented Jupyter notebooks covering data cleaning, analysis, and visualization

## 🎯 Live Demo

**[turkey-asylum.oganbayril.com](https://turkey-asylum.oganbayril.com/)**

Explore the data yourself with interactive maps, year sliders, and detailed statistical breakdowns.

## 📈 Key Findings

**Definitions**
- **Applications** are first-time applications. Appeals, court reviews and repeat applications are left out because they count the same person again. A few countries, mainly Austria, report first applications and appeals together, and those are kept. Some countries, mainly the UK and US, report some years as cases, which can cover more than one person.
- **Accepted** is recognized refugees plus people given a weaker status (complementary protection), counted in the year of the decision.
- **Refugees** is the number living in a country at the end of a year, including people under Temporary Protection. It is a total, not a yearly flow, so it cannot be added to applications.
- **Recognition rate** is recognized refugees ÷ total decisions. Total decisions include rejected and otherwise closed cases, and decisions on appeal. Some countries report many more appeals than others, which can change their order: the United Kingdom is above Germany (19.3% and 13.4%), but below it without appeals and repeat applications (15.6% and 16.7%).

### Turkey as Refugee Host
- Applications peaked at ~133,000 in 2015, mostly from Afghanistan and Iraq
- Few Syrians appear in this data (~9,000 applications in total), as most are under Temporary Protection
- Afghanistan, Iraq, and Iran were top origin countries
- Recognition rates varied widely by nationality
- Turkey accepted ~205,000 people in 2000-2023
- ~2.4 million refugees lived in Turkey at the end of 2025, nearly all of them Syrians

### Turkey as Origin Country
- Initial surge after 2016 coup attempt
- Dramatic increase 2021-2023. This data does not show causes, but the EU's asylum agency [says](https://www.euaa.europa.eu/latest-asylum-trends-annual-analysis/applications) that repression, economic problems and weakening institutions contributed
- Applications peaked at ~125,000 in 2023
- Germany, France, and the United States were top destination countries
- ~185,000 people from Turkey were accepted abroad in 2000-2025
- ~149,000 refugees from Turkey lived abroad at the end of 2025

### Data Limitations
- **Change after 2018:** Until September 2018, UNHCR registered non-Syrian asylum seekers in Turkey. Later figures come from the Turkish government and name only three or four countries of origin a year, so the years before and after are hard to compare.
- **Syrians:** Most Syrians in Turkey do not appear among applications and decisions. They are under "Temporary Protection", outside the asylum procedure. Only the refugee population includes them: ~2.3 million at the end of 2025.
- **Decisions:** There are none by Turkey after 2023.
- **United States in 2025:** UNHCR has only one of the two figures that the US normally reports, so the totals from Turkey are too low for 2025. [DATA_NOTES.md](DATA_NOTES.md) lists the smaller gaps.

## 🗂️ Project Structure
```
turkey-asylum-analysis/
├── data/
│   ├── raw/                    # Original UNHCR CSV files
│   └── clean/                  # Processed datasets
├── notebooks/
│   ├── 01_data_exploration_and_cleaning.ipynb
│   ├── 02_analysis.ipynb
│   └── 03_interactive_visualization.ipynb
├── utils/
│   ├── config.py              # Centralized paths and configuration
│   ├── raw_data.py            # Loads the raw files
│   ├── metrics.py             # Shared definitions (first-time applications, accepted, recognition rate)
│   ├── map_functions.py       # Reusable map creation functions
│   ├── plot_theme.py          # Shared chart look, light and dark
│   ├── data_palette.py        # Colours for charts, maps and the page
│   └── fonts/                 # Fonts for the static charts
├── page/                      # Source of the web page: text, styles, script
├── site/                      # The built page, exactly as it is online
├── deploy/                    # Uploads site/ to the server
├── visualizations/
│   ├── applications_to_turkey_map.html
│   ├── applications_from_turkey_map.html
│   └── *.png                  # Static analysis figures
├── tests/                     # Checks on the data, maps, quoted figures and the page
├── build_site.py              # Builds site/ from the data, the charts and page/
├── pyproject.toml             # Dependencies (exact versions in uv.lock)
├── requirements.txt           # The same versions, for pip
├── DATA_NOTES.md              # Definitions, decisions and known data issues
└── README.md
```

## 🚀 Installation & Usage

### Prerequisites
- Python 3.11+
- uv package manager (or pip)

### Setup

1. **Clone the repository**
```bash
git clone https://github.com/oganbayril/turkey-asylum-analysis.git
cd turkey-asylum-analysis
```

2. **Install dependencies**
```bash
# Using uv
uv sync

# Or using pip
pip install -r requirements.txt
```

3. **Run Jupyter notebooks**
```bash
# Using uv
uv run --with notebook jupyter notebook

# Or using pip
pip install notebook
jupyter notebook
```

Navigate to `/notebooks` and run them in order (01 → 02 → 03)

4. **Open the web page locally**
```bash
# Using uv
uv run python -m http.server -d site

# Or using pip
python -m http.server -d site
```
Then open http://localhost:8000.

After changing the data, a chart or `page/`, build it again with `uv run python build_site.py` (needs Edge or Chrome for the link-preview picture).

5. **Run the tests** (needs uv)
```bash
uv run pytest
```
They check the definitions, the maps, that the figures quoted in the text match the data, and that `site/` is up to date. GitHub runs them on every pull request, except `tests/test_browser.py`, which opens the page in Edge or Chrome.

6. **Put the page online** (with access to the server)
```bash
bash deploy/upload.sh --check   # only list what differs
bash deploy/upload.sh
```

## 📊 Data Source

**UNHCR Population Statistics Database** (via Humanitarian Data Exchange)
- Asylum applications, asylum decisions and refugee population data (2000-2025)
- Covers 6 datasets: applications to/from Turkey, decisions by Turkey/other countries, refugees in/from Turkey
- The stage of each application (first instance, appeal, repeat) comes from UNHCR's [Refugee Statistics API](https://api.unhcr.org/docs/refugee-statistics.html)
- Available at: https://data.humdata.org/dataset/unhcr-population-data-for-tur

Definitions, decisions and known data issues: [DATA_NOTES.md](DATA_NOTES.md).

## 🛠️ Technologies Used

- **Python 3.11+** - Core language
- **Pandas** - Data manipulation and analysis
- **Plotly** - Interactive choropleth maps
- **Matplotlib & Seaborn** - Statistical visualizations
- **HTML, CSS and JavaScript** - The web page, without a framework
- **Jupyter** - Analysis notebooks

## 🔮 Future Enhancements

- Time series forecasting (ARIMA) for application trends
- Demographic breakdown analysis (if data becomes available)
- Comparison with other major refugee host countries
- Flow map visualizations showing migration routes

## 📝 License

The code is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

The data is not covered by that license. It comes from UNHCR, and the Humanitarian Data Exchange publishes it under [CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/), which asks you to credit UNHCR. The files in `data/clean/` are filtered versions of the original files.

## 🙏 Acknowledgments

- UNHCR for providing comprehensive refugee statistics
- Humanitarian Data Exchange for data accessibility

---

**Author:** [oganbayril](https://github.com/oganbayril)  
**Contact:** oganbayril.dev@gmail.com  
**Project Repository:** [turkey-asylum-analysis](https://github.com/oganbayril/turkey-asylum-analysis)