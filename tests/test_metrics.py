"""The two definitions every published figure depends on."""
import pandas as pd
import pytest

from utils.metrics import accepted, count_decisions_once, first_time_applications, recognition_rate


@pytest.mark.parametrize('kind, kept', [
    ('New', True),
    ('New and repeat', True),
    ('New and appeal', True),
    ('First and appeal', True),
    ('Various', True),
    ('Appeal', False),
    ('Repeat', False),
    ('Repeat/reopened', False),
    ('Judiciary', False),
])
def test_first_time_applications(kind, kept):
    rows = pd.DataFrame({'Application Type': [kind], 'Stage of Procedure': ['FI'], 'Number of Applications': [10]})
    assert len(first_time_applications(rows)) == kept


@pytest.mark.parametrize('stage, kept', [
    ('FI', True), ('NA', True), ('FA', True), ('IN', True), ('EO', True),
    ('AR', False), ('JR', False), ('RA', False),
])
def test_later_stages_are_not_first_time(stage, kept):
    """UNHCR files some appeals and repeat applications under 'Various' and 'New'."""
    rows = pd.DataFrame({'Application Type': ['Various', 'New'], 'Stage of Procedure': stage})
    assert len(first_time_applications(rows)) == (2 if kept else 0)


def test_new_us_applications_filed_as_appeals_are_first_time():
    rows = pd.DataFrame({'Application Type': 'Appeal', 'Stage of Procedure': ['EO', 'AR', 'JR', 'FI']})
    assert first_time_applications(rows)['Stage of Procedure'].tolist() == ['EO']


def test_only_the_repeated_french_rows_are_left_out():
    decisions = pd.DataFrame({
        'Country of Asylum Code': ['FRA', 'FRA', 'FRA', 'DEU'],
        'Decision Type Code': ['RA', 'AR', 'RA', 'RA'],
        'Year': [2004, 2004, 2009, 2004],
    })
    assert count_decisions_once(decisions).index.tolist() == [1, 2, 3]


def test_accepted_includes_the_weaker_status():
    decisions = pd.DataFrame({'Recognized': [3, 0], 'Complementary Protection': [1, 2], 'Total Decided': [9, 9]})
    assert accepted(decisions).tolist() == [4, 2]


def test_recognition_rate_sums_before_dividing():
    decisions = pd.DataFrame({
        'Country': ['A', 'A', 'B'],
        'Recognized': [1, 0, 3],
        'Total Decided': [1, 9, 4],
    })
    rate = recognition_rate(decisions, 'Country')
    assert rate['A'] == pytest.approx(10)  # 1 of 10, not the average of 100% and 0%
    assert rate['B'] == pytest.approx(75)


def test_recognition_rate_without_decisions_is_missing():
    decisions = pd.DataFrame({'Country': ['A'], 'Recognized': [0], 'Total Decided': [0]})
    assert recognition_rate(decisions, 'Country').isna().all()
