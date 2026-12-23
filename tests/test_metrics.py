"""The two definitions every published figure depends on."""
import pandas as pd
import pytest

from utils.metrics import first_time_applications, recognition_rate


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
    rows = pd.DataFrame({'Application Type': [kind], 'Number of Applications': [10]})
    assert len(first_time_applications(rows)) == kept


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
