"""The maps: right numbers, right colour bins, and the parts the page recolours."""
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from utils import data_palette as dp
from utils.map_functions import (
    UNMAPPED_CODES,
    create_applications_from_turkey_map,
    create_applications_to_turkey_map,
)
from utils.metrics import recognition_rate
from utils.plot_theme import BIN_LABELS, apply_binned_scale, phone_layout, theme_patch, wide_layout

LAST_YEAR_TO_TURKEY = 2018
MAPS = {
    'to': (create_applications_to_turkey_map, 'apps_to_turkey', 'decisions_turkey', 'Country of Origin'),
    'from': (create_applications_from_turkey_map, 'apps_from_turkey', 'decisions_others', 'Country of Asylum'),
}


@pytest.mark.parametrize('count, label', [
    (5, 'Under 10'), (9, 'Under 10'),
    (10, '10–99'), (99, '10–99'),
    (100, '100–999'), (999, '100–999'),
    (1_000, '1,000–9,999'), (9_999, '1,000–9,999'),
    (10_000, '10,000+'), (150_000, '10,000+'),
])
def test_bin_edges(count, label):
    trace = go.Choropleth(z=[count], customdata=[['x']], hovertemplate='%{z:,}')
    fig = apply_binned_scale(go.Figure(trace))
    assert BIN_LABELS[fig.data[0].z[0]] == label
    assert fig.data[0].customdata[0][-1] == count  # hover still shows the real count


def test_bins_need_a_count_in_the_hover_text():
    trace = go.Choropleth(z=[1], customdata=[['x']], hovertemplate='no count')
    with pytest.raises(ValueError, match='no count'):
        apply_binned_scale(go.Figure(trace))


@pytest.mark.parametrize('name', MAPS)
def test_map_shows_the_data(clean, name):
    build, apps_key, decisions_key, side = MAPS[name]
    apps = clean[apps_key]
    if name == 'to':
        apps = apps[apps['Year'] <= LAST_YEAR_TO_TURKEY]
    counts = apps.groupby([f'{side} Name', 'Year'])['Number of Applications'].sum()
    rates = recognition_rate(clean[decisions_key], [f'{side} Name', 'Year'])

    shown = {}
    for frame in build().frames:
        trace = frame.data[0]
        count_column = int(re.search(r'customdata\[(\d+)\]:,', trace.hovertemplate)[1])
        rate_column = int(re.search(r'Recognition Rate=%\{customdata\[(\d+)\]', trace.hovertemplate)[1])
        for country, custom in zip(trace.hovertext, trace.customdata):
            shown[country, int(frame.name)] = (custom[count_column], custom[rate_column])

    assert {key: count for key, (count, _) in shown.items()} == counts.to_dict()
    for key, (_, text) in shown.items():
        rate = rates.get(key, np.nan)
        if pd.isna(rate):
            assert text.lower() == 'no data', key
        else:
            assert float(text.rstrip('%')) == pytest.approx(rate, abs=0.051), key


def test_note_counts_applications_the_map_cannot_show(clean):
    apps = clean['apps_to_turkey']
    hidden = apps[apps['Country of Origin Code'].isin(UNMAPPED_CODES) & (apps['Year'] <= LAST_YEAR_TO_TURKEY)]
    note = create_applications_to_turkey_map().layout.annotations[0].text
    assert f"Not shown: {hidden['Number of Applications'].sum():,} applications" in note


@pytest.mark.parametrize('theme', dp.THEMES)
@pytest.mark.parametrize('name', MAPS)
def test_theme_patch_fits_the_map(name, theme):
    """The page recolours trace 1 and annotation 0 by position (page/page.js)."""
    fig = MAPS[name][0](theme)
    patch = theme_patch(theme)
    assert list(fig.data[1].locations) == ['TUR']
    assert fig.data[1].marker.line.color == patch['outline']['marker.line.color']
    assert fig.layout.annotations[0].font.color == patch['layout']['annotations[0].font.color']
    assert fig.layout.paper_bgcolor == patch['layout']['paper_bgcolor']


@pytest.mark.parametrize('layout', [wide_layout, phone_layout])
@pytest.mark.parametrize('name', MAPS)
def test_page_layouts_leave_the_original_alone(name, layout):
    fig = MAPS[name][0]()
    before = fig.to_json()
    changed = layout(fig)
    assert fig.to_json() == before
    assert len(changed.frames) == len(fig.frames)
    assert fig.layout.title.text and not changed.layout.title.text  # a heading on the page instead


def test_palette_contrast():
    dp.check()


@pytest.mark.parametrize('name', MAPS)
def test_map_sets_its_own_view(name):
    """Left unset, the view is up to the map library, and its default has changed before.
    Fitted to the countries, it would jump from year to year."""
    fig = MAPS[name][0]()
    for figure in (fig, wide_layout(fig), phone_layout(fig)):
        assert figure.layout.geo.fitbounds is False


@pytest.mark.parametrize('name, last_year', [('to', LAST_YEAR_TO_TURKEY), ('from', 2025)])
def test_map_opens_on_its_last_year(name, last_year):
    fig = MAPS[name][0]()
    for figure in (fig, wide_layout(fig), phone_layout(fig)):
        [slider] = figure.layout.sliders
        assert slider.steps[slider.active].label == figure.frames[-1].name == str(last_year)
        opening, last = figure.data[0], figure.frames[-1].data[0]
        assert list(opening.locations) == list(last.locations)
        assert list(opening.z) == list(last.z)
        assert opening.customdata.tolist() == last.customdata.tolist()
        assert not figure.layout.updatemenus  # the page has its own Play button
