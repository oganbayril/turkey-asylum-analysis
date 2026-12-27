"""Loading the raw UNHCR files, for notebook 01 and the tests."""
import pandas as pd

from .config import RAW_DATA_DIR, RAW_DATASETS


def read_raw(path):
    """One raw file, without the row of HXL tags that some downloads have.

    HDX has published these files both with and without that row (tags such as
    '#date+year', on the line below the header), so it is skipped only if it is
    there. Skipping it also lets pandas read the number columns as integers.
    """
    with open(path, encoding='utf-8') as file:
        file.readline()
        has_tags = file.readline().startswith('#')
    return pd.read_csv(path, skiprows=[1] if has_tags else None)


def load_raw(key):
    """One raw dataset, by its key in RAW_DATASETS."""
    return read_raw(RAW_DATA_DIR / RAW_DATASETS[key])
