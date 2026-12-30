"""The raw files are read in full, and the cleaned files are what notebook 01 makes from them."""
import pandas as pd
import pytest

from utils.config import FIRST_YEAR, LAST_FULL_YEAR, RAW_DATA_DIR, RAW_DATASETS, RAW_STAGES
from utils.metrics import FRANCE_REPEATED_YEARS, accepted, count_decisions_once, first_time_applications
from utils.raw_data import STAGE, add_stage, load_applications, load_raw, read_raw


@pytest.mark.parametrize('raw_key', RAW_DATASETS)
def test_every_raw_row_is_loaded(raw_key):
    """Counted from the text itself, so a mistake in load_raw cannot hide here."""
    lines = (RAW_DATA_DIR / RAW_DATASETS[raw_key]).read_text(encoding='utf-8').splitlines()
    rows = [line for line in lines[1:] if line and not line.startswith('#')]
    loaded = load_raw(raw_key)
    assert len(loaded) == len(rows)
    assert pd.api.types.is_integer_dtype(loaded['Year'])


@pytest.mark.parametrize('tags', ['', '#date+year,#country+code+origin\n'])
def test_only_a_tag_row_is_skipped(tmp_path, tags):
    path = tmp_path / 'raw.csv'
    path.write_text(f'Year,Country of Origin Code\n{tags}2000,AFG\n2001,IRQ\n', encoding='utf-8')
    expected = pd.DataFrame({'Year': [2000, 2001], 'Country of Origin Code': ['AFG', 'IRQ']})
    pd.testing.assert_frame_equal(read_raw(path), expected)


def test_code_na_is_not_missing(clean):
    """'NA' is a UNHCR code (new applications), which pandas reads as missing by default."""
    assert (load_raw('decisions_originating')['Decision Type Code'] == 'NA').any()
    for data in clean.values():
        assert not data.isna().any().any()


@pytest.mark.parametrize('raw_key', RAW_STAGES)
def test_stage_only_adds_a_column(raw_key):
    applications = load_applications(raw_key)
    pd.testing.assert_frame_equal(applications.drop(columns=STAGE), load_raw(raw_key))
    assert applications.loc[applications['Year'] <= LAST_FULL_YEAR, STAGE].notna().all()


def test_stage_needs_the_same_rows_in_both_files():
    applications = load_raw('apps_originating')
    stages = read_raw(RAW_DATA_DIR / RAW_STAGES['apps_originating'])
    with pytest.raises(ValueError, match='1 applications rows have no stage'):
        add_stage(applications, stages.iloc[1:])
    with pytest.raises(ValueError, match='1 stage rows have no applications'):
        add_stage(applications.iloc[1:], stages)


def test_french_rows_left_out_repeat_the_appeals():
    """The reason for leaving them out must hold in the raw data, and for no other year."""
    decisions = load_raw('decisions_originating')
    france = decisions[decisions['Country of Asylum Code'] == 'FRA'].assign(Accepted=accepted)
    appeals, repeats = (france[france['Decision Type Code'] == stage].set_index('Year') for stage in ('AR', 'RA'))
    only_accepted = repeats[repeats['Accepted'] == repeats['Total Decided']]
    in_both = only_accepted.index.intersection(appeals.index)
    assert in_both.tolist() == list(FRANCE_REPEATED_YEARS)
    ratio = only_accepted.loc[in_both, 'Accepted'] / appeals.loc[in_both, 'Accepted']
    assert ratio.between(0.9, 1).all()


# Eurostat's first-time applicants from Turkey, rounded to 5. Read on 2026-12-29 from
# migr_asyctz (to 2007) and migr_asyappctza (from 2008, applicant=FRST).
EUROSTAT = {
    'Germany': {2000: 8970, 2001: 10870, 2002: 9575, 2003: 6300, 2004: 4150, 2005: 2960, 2006: 1950, 2007: 1435,
                2009: 1430, 2010: 1340, 2011: 1580, 2012: 1455, 2013: 1520, 2014: 1565, 2015: 1500, 2016: 5385,
                2017: 8025, 2018: 10160, 2019: 10785, 2020: 5780, 2021: 7065, 2022: 23940, 2023: 61180, 2024: 29175,
                2025: 11920},
    'France': {2003: 7190, 2004: 4740, 2005: 3865, 2006: 2760, 2009: 2050, 2010: 1415, 2011: 1740},
}


@pytest.mark.parametrize('country', EUROSTAT)
def test_first_time_applications_match_eurostat(clean, country):
    """A second source, so a wrong definition cannot hide behind text and data that agree."""
    applications = clean['apps_from_turkey']
    ours = applications[applications['Country of Asylum Name'] == country].groupby('Year')['Number of Applications'].sum()
    for year, theirs in EUROSTAT[country].items():
        assert abs(ours[year] - theirs) <= 5, year


@pytest.mark.parametrize('raw_key, clean_key', [
    ('apps_residing', 'apps_to_turkey'),
    ('apps_originating', 'apps_from_turkey'),
    ('decisions_residing', 'decisions_turkey'),
    ('decisions_originating', 'decisions_others'),
    ('refugees_residing', 'refugees_in_turkey'),
    ('refugees_originating', 'refugees_from_turkey'),
])
def test_clean_matches_raw(clean, raw_key, clean_key):
    load = load_applications if raw_key in RAW_STAGES else load_raw
    expected = load(raw_key).drop_duplicates()
    expected = expected[expected['Year'].between(FIRST_YEAR, LAST_FULL_YEAR)]
    if clean_key.startswith('apps'):
        expected = first_time_applications(expected)
    if clean_key.startswith('decisions'):
        expected = count_decisions_once(expected)
    pd.testing.assert_frame_equal(clean[clean_key], expected.reset_index(drop=True))
