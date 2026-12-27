"""Figures quoted in the text must match the data.

If one of these fails, the data or a definition has changed: update the text
(or fix the data), not the test.
"""
import json
from itertools import groupby

import pytest

from utils.config import PROJECT_ROOT
from utils.metrics import recognition_rate

COUNT = 'Number of Applications'
SHORT_NAMES = {
    'Iran (Islamic Republic of)': 'Iran',
    'Syrian Arab Republic': 'Syria',
    'United States of America': 'the United States',
}


def squash(text):
    return ' '.join(text.split())


@pytest.fixture(scope='module')
def dashboard():
    return squash((PROJECT_ROOT / 'dashboard.py').read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def readme():
    return squash((PROJECT_ROOT / 'README.md').read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def analysis():
    """The text cells of notebook 02."""
    notebook = json.loads((PROJECT_ROOT / 'notebooks' / '02_analysis.ipynb').read_text(encoding='utf-8'))
    return squash(' '.join(''.join(c['source']) for c in notebook['cells'] if c['cell_type'] == 'markdown'))


def ranking(applications, side):
    totals = applications.groupby(f'{side} Name')[COUNT].sum().sort_values(ascending=False)
    return totals.rename(index=SHORT_NAMES)


def peak(applications):
    by_year = applications.groupby('Year')[COUNT].sum()
    return by_year.idxmax(), round(by_year.max() / 1000)


def test_peak_to_turkey(clean, dashboard, readme, analysis):
    apps = clean['apps_to_turkey']
    year, thousands = peak(apps)
    first, second = ranking(apps[apps['Year'] == year], 'Country of Origin').index[:2]
    origins = f'mostly from {first} and {second}'
    assert f'peaked at ~{thousands}k in {year}, {origins}' in dashboard
    assert f'peaked at ~{thousands},000 in {year}, {origins}' in readme
    assert f'peaking at ~{thousands},000 in {year}, {origins}' in analysis


def test_peak_from_turkey(clean, dashboard, readme, analysis):
    year, thousands = peak(clean['apps_from_turkey'])
    assert f'peaked at ~{thousands}k in {year}' in dashboard
    assert f'peaked at ~{thousands},000 in {year}' in readme
    assert f'peaked at ~{thousands},000 in {year}' in analysis


def test_top_origins(clean, dashboard, readme):
    totals = ranking(clean['apps_to_turkey'], 'Country of Origin')
    a, b, c = totals.index[:3]
    assert f'mainly from {a}, {b}, {c}' in dashboard
    assert f'{a}, {b}, and {c} were top origin countries' in readme
    assert (f'{a} sent the most applications overall (~{totals.iloc[0] / 1000:.0f}k), '
            f'followed by {b} (~{totals.iloc[1] / 1000:.0f}k)') in dashboard
    assert f"~{round(totals['Syria'], -3):,} applications in total" in readme


def test_top_destinations(clean, dashboard, readme):
    totals = ranking(clean['apps_from_turkey'], 'Country of Asylum')
    a, b, c = totals.index[:3]
    assert f'{a}, {b}, and {c} were top destination countries' in readme
    assert f'{a} received the most Turkish asylum applications (~{totals.iloc[0] / 1000:.0f}k), followed by {b}' in dashboard


@pytest.mark.parametrize('apps_key, decisions_key, side, sentence', [
    ('apps_to_turkey', 'decisions_turkey', 'Country of Origin',
     '{country} has the highest recognition rate among top applicant countries (~{rate:.0f}% of decisions)'),
    ('apps_from_turkey', 'decisions_others', 'Country of Asylum',
     '{country} showing the highest among the top 10 (~{rate:.0f}% of decisions)'),
])
def test_highest_recognition_rate(clean, dashboard, apps_key, decisions_key, side, sentence):
    top10 = ranking(clean[apps_key], side).index[:10]
    rates = recognition_rate(clean[decisions_key], f'{side} Name').rename(index=SHORT_NAMES)[top10]
    assert sentence.format(country=rates.idxmax(), rate=rates.max()) in dashboard


def test_years_when_more_left_than_arrived(clean, dashboard, analysis):
    to_turkey = clean['apps_to_turkey'].groupby('Year')[COUNT].sum()
    from_turkey = clean['apps_from_turkey'].groupby('Year')[COUNT].sum()
    runs = [(more, [year for year, _ in group])
            for more, group in groupby((from_turkey > to_turkey).items(), key=lambda item: item[1])]
    earlier = ' and '.join(f'{years[0]}-{years[-1]}' if len(years) > 1 else str(years[0])
                           for more, years in runs[:-1] if more)
    (gap_more, gap), (latest_more, latest) = runs[-2:]
    assert latest_more and not gap_more

    assert f'have exceeded those to Turkey every year since {latest[0]}' in dashboard
    assert f'This also happened in {earlier}; from {gap[0]} to {gap[-1]}, Turkey received more' in dashboard
    assert f'every year since {latest[0]} (as they also did in {earlier})' in analysis


def test_reporting_change_after_2018(clean, dashboard, readme, analysis):
    apps = clean['apps_to_turkey']
    before, after = apps[apps['Year'] <= 2018], apps[apps['Year'] > 2018]
    assert set(before['Procedure Name']) == {'UNHCR'}
    assert set(after['Procedure Name']) == {'Government'}
    named = after[after['Country of Origin Name'] != 'Various / unknown']
    assert set(named.groupby('Year')['Country of Origin Name'].nunique()) == {3, 4}
    assert 'Somalia' not in set(named['Country of Origin Name'])
    for text in (dashboard, readme, analysis):
        assert 'name only three or four countries of origin a year' in text
