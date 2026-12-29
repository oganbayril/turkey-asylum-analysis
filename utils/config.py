from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

RAW_DATA_DIR = PROJECT_ROOT / 'data' / 'raw'
CLEAN_DATA_DIR = PROJECT_ROOT / 'data' / 'clean'
VISUALIZATIONS_DIR = PROJECT_ROOT / 'visualizations'

FIRST_YEAR = 2000

# The last year with full figures. UNHCR's files also hold the first half of
# 2026, which would look like a sharp fall next to full years.
LAST_FULL_YEAR = 2025

# Refugees from Turkey abroad can only be compared from this year on: UNHCR has no
# figure for Germany before 2002, and changed how it counts refugees there in 2013.
FIRST_COMPARABLE_YEAR_ABROAD = 2013

RAW_DATASETS = {
    'apps_originating': 'asylum_applications_originating_tur.csv',
    'apps_residing': 'asylum_applications_residing_tur.csv',
    'decisions_residing': 'asylum_decisions_residing_tur.csv',
    'decisions_originating': 'asylum_decisions_originating_tur.csv',
    'refugees_originating': 'end_year_population_totals_originating_tur.csv',
    'refugees_residing': 'end_year_population_totals_residing_tur.csv',
}

# The same applications from UNHCR's own export, which adds the stage of the
# procedure. Update these together with the two files above.
RAW_STAGES = {
    'apps_originating': 'asylum_application_stages_originating_tur.csv',
    'apps_residing': 'asylum_application_stages_residing_tur.csv',
}

CLEAN_DATASETS = {
    'apps_to_turkey': 'applications_to_turkey_clean.csv',
    'apps_from_turkey': 'applications_from_turkey_clean.csv',
    'decisions_turkey': 'decisions_from_turkey_clean.csv',
    'decisions_others': 'decisions_from_other_countries_clean.csv',
    'refugees_in_turkey': 'refugees_in_turkey_clean.csv',
    'refugees_from_turkey': 'refugees_from_turkey_clean.csv',
}
