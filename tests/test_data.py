"""The raw files are read in full, and the cleaned files are what notebook 01 makes from them."""
import pandas as pd
import pytest

from utils.config import LAST_FULL_YEAR, RAW_DATA_DIR, RAW_DATASETS
from utils.metrics import first_time_applications
from utils.raw_data import load_raw, read_raw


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


@pytest.mark.parametrize('raw_key, clean_key', [
    ('apps_residing', 'apps_to_turkey'),
    ('apps_originating', 'apps_from_turkey'),
    ('decisions_residing', 'decisions_turkey'),
    ('decisions_originating', 'decisions_others'),
])
def test_clean_matches_raw(clean, raw_key, clean_key):
    expected = load_raw(raw_key).drop_duplicates()
    expected = expected[expected['Year'] <= LAST_FULL_YEAR]
    if clean_key.startswith('apps'):
        expected = first_time_applications(expected)
    pd.testing.assert_frame_equal(clean[clean_key], expected.reset_index(drop=True))
