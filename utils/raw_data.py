"""Loading the raw UNHCR files, for notebook 01 and the tests."""
import pandas as pd

from .config import LAST_FULL_YEAR, RAW_DATA_DIR, RAW_DATASETS, RAW_STAGES

# Only an empty cell is missing. By default pandas also reads UNHCR's code 'NA'
# (new applications) as missing.
MISSING = dict(keep_default_na=False, na_values=[''])

STAGE = 'Stage of Procedure'

# UNHCR's own export, with its column names on the left and those of the HDX files
# on the right. Together these columns identify a row.
_STAGE_FILE_COLUMNS = {
    'Year': 'Year',
    'Country of origin (ISO)': 'Country of Origin Code',
    'Country of asylum (ISO)': 'Country of Asylum Code',
    'Authority': 'Procedure Type',
    'Application type': 'Application Type Code',
    'Cases / Persons': 'Application Data Type',
    'applied': 'Number of Applications',
}
# Stateless and unknown origin have other codes there.
_STAGE_FILE_CODES = {'XXA': 'STA', 'UNK': 'UKN'}


def read_raw(path):
    """One raw file, without the row of HXL tags that some downloads have.

    HDX has published these files both with and without that row (tags such as
    '#date+year', on the line below the header), so it is skipped only if it is
    there. Skipping it also lets pandas read the number columns as integers.
    """
    with open(path, encoding='utf-8') as file:
        file.readline()
        has_tags = file.readline().startswith('#')
    return pd.read_csv(path, skiprows=[1] if has_tags else None, **MISSING)


def load_raw(key):
    """One raw dataset, by its key in RAW_DATASETS."""
    return read_raw(RAW_DATA_DIR / RAW_DATASETS[key])


def load_applications(key):
    """One raw applications dataset, with the stage of the procedure of each row."""
    return add_stage(load_raw(key), read_raw(RAW_DATA_DIR / RAW_STAGES[key]))


def add_stage(applications, stages):
    """Add the stage (first instance, appeal, repeat application...) to each row.

    The HDX files leave this column out, which hides appeals and repeat
    applications that UNHCR files under types such as 'Various' and 'New'. UNHCR's
    own export has the same rows with the stage, so each row is matched to its twin.
    Raises ValueError if the two files differ in any full year.
    """
    keys = list(_STAGE_FILE_COLUMNS.values())
    stages = stages.rename(columns={**_STAGE_FILE_COLUMNS, 'Stage of procedure': STAGE})[[*keys, STAGE]]
    stages = stages.replace({'Country of Origin Code': _STAGE_FILE_CODES, 'Country of Asylum Code': _STAGE_FILE_CODES})

    # Rows with the same keys are numbered, so that each is matched only once.
    numbered = [table.assign(copy=table.groupby(keys).cumcount()) for table in (applications, stages)]
    result = numbered[0].merge(numbered[1], on=[*keys, 'copy'], how='left', validate='one_to_one').drop(columns='copy')

    full_years = result[result['Year'] <= LAST_FULL_YEAR]
    unmatched = full_years[STAGE].isna().sum()
    extra = (stages['Year'] <= LAST_FULL_YEAR).sum() - (len(full_years) - unmatched)
    if unmatched or extra:
        raise ValueError(f'The two UNHCR files differ: {unmatched} applications rows have no stage, '
                         f'{extra} stage rows have no applications. Download both again on the same day.')

    result.insert(result.columns.get_loc('Application Type') + 1, STAGE, result.pop(STAGE))
    return result
