"""The built page (site/index.html): up to date, complete, and with the right totals."""
import json
import re

import pytest
from PIL import Image

import build_site
from build_site import CHARTS, MAPS, OG_IMAGE, SITE_DIR
from utils import data_palette as dp
from utils.config import VISUALIZATIONS_DIR
from utils.metrics import accepted
from utils.plot_theme import CHART_LAYOUTS, phone_layout, static_chart_name, wide_layout

REBUILD = 'run: uv run python build_site.py'


@pytest.fixture(scope='module')
def index():
    return (SITE_DIR / 'index.html').read_text(encoding='utf-8')


def test_page_is_up_to_date(index):
    assert build_site.build_page() == index, REBUILD


@pytest.mark.parametrize('stem', CHARTS)
def test_charts_are_up_to_date(stem):
    for theme in dp.THEMES:
        for layout in CHART_LAYOUTS:
            name = static_chart_name(stem, theme, layout)
            with Image.open(build_site.CHARTS_DIR / name) as built:
                assert built.convert('RGB').tobytes() == build_site.web_chart(name).convert('RGB').tobytes(), REBUILD


def test_quick_stats(clean, index):
    def refugees_in_2025(key):
        return clean[key][clean[key]['Year'] == 2025]['Refugees'].sum()

    assert dict(re.findall(r'<dt>(.*?)</dt><dd>(.*?)</dd>', index)) == {
        'First-Time Applications TO Turkey': f"{clean['apps_to_turkey']['Number of Applications'].sum():,}",
        'First-Time Applications FROM Turkey': f"{clean['apps_from_turkey']['Number of Applications'].sum():,}",
        'Accepted BY Turkey': f"{accepted(clean['decisions_turkey']).sum():,}",
        'From Turkey, Accepted ABROAD': f"{accepted(clean['decisions_others']).sum():,}",
        'Refugees Living IN Turkey, End of 2025': f"{refugees_in_2025('refugees_in_turkey'):,}",
        'Refugees FROM Turkey Living Abroad, End of 2025': f"{refugees_in_2025('refugees_from_turkey'):,}",
    }


def test_every_linked_file_exists(index):
    linked = re.findall(r'(?:src|href|srcset)="([^":]+)"', index) + re.findall(r'url\("([^"]+)"\)', index)
    assert len(linked) > 20
    for link in linked:
        assert (SITE_DIR / link.split('?')[0]).is_file(), link
    assert f'{build_site.SITE_URL}{OG_IMAGE.name}?v={build_site.file_version(OG_IMAGE)}' in index


def test_only_this_version_of_the_map_library():
    assert list(SITE_DIR.glob('plotly-*.js')) == [build_site.PLOTLY_FILE]


@pytest.mark.parametrize('name', MAPS)
def test_one_copy_of_the_map_data_fits_every_version(name):
    """The page has the data and frames once; only the outline's colour is changed (page.js)."""
    light, dark = (json.loads(wide_layout(MAPS[name](theme)).to_json()) for theme in dp.THEMES)
    phone = json.loads(phone_layout(MAPS[name]('light')).to_json())
    assert light['frames'] == dark['frames'] == phone['frames']
    assert light['data'] == phone['data']
    dark['data'][1]['marker']['line']['color'] = light['data'][1]['marker']['line']['color']
    assert light['data'] == dark['data']
