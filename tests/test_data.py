"""The cleaned files must be what notebook 01 makes from the raw files."""
import pandas as pd
import pytest

from utils.config import LAST_FULL_YEAR, RAW_DATA_DIR, RAW_DATASETS
from utils.metrics import first_time_applications


@pytest.mark.parametrize('raw_key, clean_key', [
    ('apps_residing', 'apps_to_turkey'),
    ('apps_originating', 'apps_from_turkey'),
    ('decisions_residing', 'decisions_turkey'),
    ('decisions_originating', 'decisions_others'),
])
def test_clean_matches_raw(clean, raw_key, clean_key):
    # Row 1 of the raw files holds HXL tags, not data.
    expected = pd.read_csv(RAW_DATA_DIR / RAW_DATASETS[raw_key], skiprows=[1]).drop_duplicates()
    expected = expected[expected['Year'] <= LAST_FULL_YEAR]
    if clean_key.startswith('apps'):
        expected = first_time_applications(expected)
    pd.testing.assert_frame_equal(clean[clean_key], expected.reset_index(drop=True))
