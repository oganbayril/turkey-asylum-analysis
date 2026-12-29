"""The static charts saved by notebook 02, which the dashboard shows as images."""
import pytest
from PIL import Image

from utils import data_palette as dp
from utils.config import VISUALIZATIONS_DIR
from utils.plot_theme import CHART_LAYOUTS, static_chart_name

CHARTS = ('to_turkey_analysis', 'from_turkey_analysis', 'comparison_analysis', 'refugee_population')


def test_file_names_do_not_clash():
    names = {static_chart_name('chart', theme, layout) for theme in dp.THEMES for layout in CHART_LAYOUTS}
    assert names == {'chart.png', 'chart_dark.png', 'chart_phone.png', 'chart_phone_dark.png'}


@pytest.mark.parametrize('theme', dp.THEMES)
@pytest.mark.parametrize('stem', CHARTS)
def test_phone_chart_is_one_narrow_column(stem, theme):
    with Image.open(VISUALIZATIONS_DIR / static_chart_name(stem, theme, 'wide')) as wide:
        assert wide.width > wide.height
    with Image.open(VISUALIZATIONS_DIR / static_chart_name(stem, theme, 'phone')) as phone:
        assert phone.height > phone.width
        # Sharp on a phone: about three image pixels for each of its 325 or so.
        assert 900 <= phone.width <= 1200


@pytest.mark.parametrize('theme', dp.THEMES)
@pytest.mark.parametrize('stem', CHARTS)
def test_wide_chart_is_readable_on_a_laptop(stem, theme):
    """A 1280px wide laptop shows these charts 786px wide. Text of 10pt should be about 10px there."""
    with Image.open(VISUALIZATIONS_DIR / static_chart_name(stem, theme, 'wide')) as wide:
        width_in_inches = wide.width / wide.info['dpi'][0]
    assert 10 / 72 * 786 / width_in_inches >= 9.5
