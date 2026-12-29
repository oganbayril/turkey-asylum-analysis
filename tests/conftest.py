import pandas as pd
import pytest

from utils.config import CLEAN_DATA_DIR, CLEAN_DATASETS
from utils.raw_data import MISSING


@pytest.fixture(scope='session')
def clean():
    """The cleaned datasets, by their key in CLEAN_DATASETS."""
    return {key: pd.read_csv(CLEAN_DATA_DIR / name, **MISSING) for key, name in CLEAN_DATASETS.items()}
