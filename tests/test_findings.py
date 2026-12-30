"""Figures quoted in the text must match the data.

If one of these fails, the data or a definition has changed: update the text
(or fix the data), not the test.
"""
import html
import json
import re
from itertools import groupby

import pytest

from build_site import SITE_DIR
from utils.config import FIRST_COMPARABLE_YEAR_ABROAD, LAST_FULL_YEAR, PROJECT_ROOT
from utils.map_functions import UNMAPPED_CODES
from utils.metrics import LATER_STAGES, accepted, recognition_rate

COUNT = 'Number of Applications'
SHORT_NAMES = {
    'Iran (Islamic Republic of)': 'Iran',
    'Syrian Arab Republic': 'Syria',
    'United States of America': 'the United States',
}


def squash(text):
    return ' '.join(text.split())


@pytest.fixture(scope='module')
def page():
    """The text of the web page, as a visitor reads it."""
    source = (SITE_DIR / 'index.html').read_text(encoding='utf-8')
    source = re.sub(r'<(script|style)\b.*?</\1>', ' ', source, flags=re.DOTALL)
    return squash(html.unescape(re.sub(r'<[^>]+>', '', source)))


@pytest.fixture(scope='module')
def readme():
    return squash((PROJECT_ROOT / 'README.md').read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def analysis():
    """The text cells of notebook 02."""
    notebook = json.loads((PROJECT_ROOT / 'notebooks' / '02_analysis.ipynb').read_text(encoding='utf-8'))
    return squash(' '.join(''.join(c['source']) for c in notebook['cells'] if c['cell_type'] == 'markdown'))


def ranking(applications, side):
    """Applications by country. Stateless people and unknown origins are not a country."""
    has_country = ~applications[f'{side} Code'].isin(UNMAPPED_CODES)
    totals = applications[has_country].groupby(f'{side} Name')[COUNT].sum().sort_values(ascending=False)
    return totals.rename(index=SHORT_NAMES)


def peak(applications):
    by_year = applications.groupby('Year')[COUNT].sum()
    return by_year.idxmax(), round(by_year.max() / 1000)


def test_peak_to_turkey(clean, page, readme, analysis):
    apps = clean['apps_to_turkey']
    year, thousands = peak(apps)
    first, second = ranking(apps[apps['Year'] == year], 'Country of Origin').index[:2]
    origins = f'mostly from {first} and {second}'
    assert f'peaked at ~{thousands}k in {year}, {origins}' in page
    assert f'peaked at ~{thousands},000 in {year}, {origins}' in readme
    assert f'peaking at ~{thousands},000 in {year}, {origins}' in analysis


def test_peak_from_turkey(clean, page, readme, analysis):
    year, thousands = peak(clean['apps_from_turkey'])
    assert f'peaked at ~{thousands}k in {year}' in page
    assert f'peaked at ~{thousands},000 in {year}' in readme
    assert f'peaked at ~{thousands},000 in {year}' in analysis


def test_top_origins(clean, page, readme):
    totals = ranking(clean['apps_to_turkey'], 'Country of Origin')
    a, b, c = totals.index[:3]
    assert f'mainly from {a}, {b}, {c}' in page
    assert f'{a}, {b}, and {c} were top origin countries' in readme
    assert (f'{a} sent the most applications overall (~{totals.iloc[0] / 1000:.0f}k), '
            f'followed by {b} (~{totals.iloc[1] / 1000:.0f}k)') in page
    assert f"~{round(totals['Syria'], -3):,} applications in total" in readme


def test_origins_that_are_not_ranked(clean, page, analysis):
    apps = clean['apps_to_turkey']
    total = apps.loc[apps['Country of Origin Code'].isin(UNMAPPED_CODES), COUNT].sum()
    assert f'The ~{total / 1000:.0f}k applications without a named country of origin' in page
    assert f'The ~{total / 1000:.0f},000 applications without a named country of origin' in analysis


def test_top_destinations(clean, page, readme):
    totals = ranking(clean['apps_from_turkey'], 'Country of Asylum')
    a, b, c = totals.index[:3]
    assert f'{a}, {b}, and {c} were top destination countries' in readme
    assert f'{a} received the most Turkish asylum applications (~{totals.iloc[0] / 1000:.0f}k), followed by {b}' in page


@pytest.mark.parametrize('apps_key, decisions_key, side, sentence', [
    ('apps_to_turkey', 'decisions_turkey', 'Country of Origin',
     '{country} has the highest recognition rate among top applicant countries (~{rate:.0f}% of decisions)'),
    ('apps_from_turkey', 'decisions_others', 'Country of Asylum',
     '{country} showing the highest among the top 10 (~{rate:.0f}% of decisions)'),
])
def test_highest_recognition_rate(clean, page, apps_key, decisions_key, side, sentence):
    top10 = ranking(clean[apps_key], side).index[:10]
    rates = recognition_rate(clean[decisions_key], f'{side} Name').rename(index=SHORT_NAMES)[top10]
    assert sentence.format(country=rates.idxmax(), rate=rates.max()) in page


def test_appeals_change_the_order_of_the_uk_and_germany(clean, page, readme, analysis):
    decisions = clean['decisions_others']
    first = decisions[~decisions['Decision Type Code'].isin(LATER_STAGES)]
    every_stage, without = (recognition_rate(data, 'Country of Asylum Name') for data in (decisions, first))
    uk = 'United Kingdom of Great Britain and Northern Ireland'
    assert every_stage[uk] > every_stage['Germany'] and without[uk] < without['Germany']
    sentence = (f"the United Kingdom is above Germany ({every_stage[uk]:.1f}% and {every_stage['Germany']:.1f}%), but below it "
                f"without appeals and repeat applications ({without[uk]:.1f}% and {without['Germany']:.1f}%)")
    for text in (page, readme, analysis):
        assert sentence in text


def test_years_when_more_left_than_arrived(clean, page, analysis):
    to_turkey = clean['apps_to_turkey'].groupby('Year')[COUNT].sum()
    from_turkey = clean['apps_from_turkey'].groupby('Year')[COUNT].sum()
    # Some countries mix appeals into their figures, so a gap this small says nothing.
    too_close = (from_turkey / to_turkey - 1).abs() < 0.02
    [close] = too_close.index[too_close]
    runs = [(more, [year for year, _ in group])
            for more, group in groupby((from_turkey > to_turkey)[~too_close].items(), key=lambda item: item[1])]
    earlier = ' and '.join(f'{years[0]}-{years[-1]}' if len(years) > 1 else str(years[0])
                           for more, years in runs[:-1] if more)
    (gap_more, gap), (latest_more, latest) = runs[-2:]
    assert latest_more and not gap_more

    assert f'have exceeded those to Turkey every year since {latest[0]}' in page
    assert f'This also happened in {earlier}. In {close} the two numbers were almost the same.' in page
    assert f'From {gap[0]} to {gap[-1]}, Turkey received more' in page
    assert f'every year since {latest[0]} (as they also did in {earlier}; in {close} the two were almost the same)' in analysis


def test_us_figures_for_2025_are_incomplete(clean, page, readme, analysis):
    """If this fails because UNHCR has added the missing figure, remove the notes about it."""
    for key, stage in (('apps_from_turkey', 'Stage of Procedure'), ('decisions_others', 'Decision Type Code')):
        us = clean[key][clean[key]['Country of Asylum Code'] == 'USA']
        assert {'EO', 'IN'} <= set(us.loc[us['Year'] == 2024, stage])
        assert set(us.loc[us['Year'] == 2025, stage]) == {'EO'}
    apps = clean['apps_from_turkey']
    missing = apps[(apps['Country of Asylum Code'] == 'USA') & (apps['Year'] == 2024) & (apps['Stage of Procedure'] == 'IN')]
    assert f'{missing[COUNT].sum():,} applications in 2024' in page
    for text in (page, readme, analysis):
        assert 'only one of the two figures that the US normally reports' in text


def test_years_when_more_were_accepted_abroad(clean, analysis):
    by_turkey, abroad = (accepted(clean[key]).groupby(clean[key]['Year']).sum() for key in ('decisions_turkey', 'decisions_others'))
    last = by_turkey.index.max()
    years = [year for year in by_turkey.index if abroad[year] > by_turkey[year]]
    assert years == [*range(2000, 2007), *range(2018, last + 1)]
    assert f'2000-2006 (early period) and 2018-{last} (recent period)' in analysis
    assert f'no decision data after {last}' in analysis


def test_refugee_population(clean, page, readme, analysis):
    there, abroad = clean['refugees_in_turkey'], clean['refugees_from_turkey']
    in_turkey, from_turkey = (data.groupby('Year')['Refugees'].sum() for data in (there, abroad))
    now = in_turkey.index.max()
    assert now == from_turkey.index.max() == LAST_FULL_YEAR
    syrians = there[(there['Year'] == now) & (there['Country of Origin Name'] == 'Syrian Arab Republic')]['Refugees'].sum()
    total, peak_total = f'~{in_turkey[now] / 1e6:.1f} million', f'~{in_turkey.max() / 1e6:.1f} million'

    assert f'peaked at {peak_total} in {in_turkey.idxmax()} and fell to {total} by the end of {now}' in page
    assert f'About {syrians / in_turkey[now] * 100:.0f}% are Syrians' in page
    assert f'{total} refugees lived in Turkey at the end of {now}' in page
    assert f'{total} refugees lived in Turkey at the end of {now}' in readme
    assert f'At the end of {now}, {total} refugees lived in Turkey' in analysis
    for text in (page, readme, analysis):
        assert f'~{syrians / 1e6:.1f} million' in text

    comparable = from_turkey[from_turkey.index >= FIRST_COMPARABLE_YEAR_ABROAD]
    low = comparable.idxmin()
    assert f'from ~{comparable[low] / 1000:.0f}k in {low} to ~{from_turkey[now] / 1000:.0f}k in {now}' in page
    assert f'~{from_turkey[now] / 1000:.0f}k refugees from Turkey lived abroad at the end of {now}' in page
    assert f'~{from_turkey[now] / 1000:.0f},000 refugees from Turkey lived abroad at the end of {now}' in readme
    assert f'~{from_turkey[now] / 1000:.0f},000 refugees from Turkey lived abroad at the end of {now}, up from ~{comparable[low] / 1000:.0f},000 in {low}' in analysis
    hosts = abroad[abroad['Year'] == now].groupby('Country of Asylum Name')['Refugees'].sum()
    assert f'with the most in {hosts.idxmax()} (~{hosts.max() / 1000:.0f}k)' in page


def test_number_accepted(clean, readme):
    by_turkey, abroad = (accepted(clean[key]).sum() for key in ('decisions_turkey', 'decisions_others'))
    assert f"Turkey accepted ~{round(by_turkey, -3):,} people in 2000-{clean['decisions_turkey']['Year'].max()}" in readme
    assert f'~{round(abroad, -3):,} people from Turkey were accepted abroad in 2000-{LAST_FULL_YEAR}' in readme


def test_decisions_by_turkey_end_in_2023(clean, page, readme):
    last = clean['decisions_turkey']['Year'].max()
    assert f'decisions by Turkey end in {last}' in page
    assert f'none by Turkey after {last}' in readme


def test_reporting_change_after_2018(clean, page, readme, analysis):
    apps = clean['apps_to_turkey']
    before, after = apps[apps['Year'] <= 2018], apps[apps['Year'] > 2018]
    assert set(before['Procedure Name']) == {'UNHCR'}
    assert set(after['Procedure Name']) == {'Government'}
    named = after[after['Country of Origin Name'] != 'Various / unknown']
    assert set(named.groupby('Year')['Country of Origin Name'].nunique()) == {3, 4}
    assert 'Somalia' not in set(named['Country of Origin Name'])
    for text in (page, readme, analysis):
        assert 'name only three or four countries of origin a year' in text
