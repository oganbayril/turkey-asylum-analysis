import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from .config import CLEAN_DATA_DIR, CLEAN_DATASETS
from . import data_palette as dp
from .metrics import recognition_rate
from .plot_theme import template, page_layout, apply_binned_scale, map_geo

# UNHCR codes for stateless people and unknown origin: no country to colour.
UNMAPPED_CODES = ('STA', 'UKN')


def create_applications_to_turkey_map(theme='light'):
    """Create the Applications TO Turkey choropleth map"""
    return _build_map(
        theme,
        apps_key='apps_to_turkey',
        decisions_key='decisions_turkey',
        side='Country of Origin',
        title='First-Time Asylum Applications to Turkey by Origin Country (2000-2018)',
        turkey_label='Turkey (Destination)',
        # From the Dominican Republic to East Asia: every country of origin, except
        # for the north and far east of Russia. Fitting the view to the countries
        # of each year would make the map jump while the years play.
        view=dict(fitbounds=False, projection_rotation_lon=36, lonaxis_range=[-75, 147], lataxis_range=[-36, 64]),
        # Later figures come from the Turkish government instead of UNHCR, and
        # name only three or four countries a year.
        last_year=2018,
    )


def create_applications_from_turkey_map(theme='light'):
    """Create the Applications FROM Turkey choropleth map"""
    return _build_map(
        theme,
        apps_key='apps_from_turkey',
        decisions_key='decisions_others',
        side='Country of Asylum',
        title='First-Time Asylum Applications from Turkey by Destination Country (2000-2025)',
        turkey_label='Turkey (Origin)',
        # A fixed world view. Unset, newer Plotly versions zoom to the coloured
        # countries, which centres the map on the Americas. 11 degrees east keeps
        # every country whole; the latitudes leave out Antarctica.
        view=dict(fitbounds=False, projection_rotation_lon=11, lataxis_range=[-57, 84]),
    )


def _map_data(apps_key, decisions_key, side, last_year=None):
    """Applications and recognition rate for each country and year.

    `side` names the country columns: 'Country of Origin' or 'Country of Asylum'.
    """
    apps = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS[apps_key])
    decisions = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS[decisions_key])
    name, code = f'{side} Name', f'{side} Code'

    data = apps.groupby([name, code, 'Year'])['Number of Applications'].sum().reset_index()
    rates = recognition_rate(decisions, [name, 'Year']).round(1).reset_index()
    # Left join, to keep applications that have no decision data.
    data = data.merge(rates, on=[name, 'Year'], how='left')
    data['Recognition Rate'] = data['Recognition Rate'].map(
        lambda rate: f'{rate:.1f}%' if pd.notna(rate) else 'No data'
    )
    data.columns = ['Country', 'ISO_Code', 'Year', 'Applications', 'Recognition Rate']
    if last_year is not None:
        data = data[data['Year'] <= last_year]
    # The slider follows row order, so sort by year first.
    return data.sort_values(['Year', 'Country']).reset_index(drop=True)


def _build_map(theme, *, apps_key, decisions_key, side, title, turkey_label, view, last_year=None):
    """A map of applications by country, with a year slider and Turkey outlined.

    It opens on the last year. The page has its own Play button instead of
    Plotly's, which turn white under the pointer, also in dark mode, and report
    an error in the browser when they are stopped.

    The page recolours trace 1 (the outline) and annotation 0 (the source note)
    by position: see theme_patch() in plot_theme.py.
    """
    data = _map_data(apps_key, decisions_key, side, last_year)

    fig = px.choropleth(
        data,
        locations='ISO_Code',
        color='Applications',
        hover_name='Country',
        animation_frame='Year',
        hover_data={'ISO_Code': False,
                    'Year': False,
                    'Applications': ':,',
                    'Recognition Rate': True},
        title=title,
    )
    fig.update_layout(height=600, template=template(theme), **page_layout(theme))
    # The colourbar stands beside the map, inside the figure, so that the slider gets the full width.
    fig.update_geos(visible=False, projection_type='natural earth', domain_x=[0, 0.87], **view, **map_geo(theme))
    fig.update_coloraxes(colorbar=dict(title='Number of<br>Applications', thickness=15, len=0.7, x=0.87))
    apply_binned_scale(fig, theme)

    fig.data[0].update(fig.frames[-1].data[0])
    fig.layout.updatemenus = ()
    fig.update_layout(sliders=[dict(active=len(fig.frames) - 1, currentvalue_prefix='Year: ', x=0, len=1)])

    fig.add_trace(
        go.Choropleth(
            locations=['TUR'],
            z=[0],
            colorscale=[[0, 'rgba(0,0,0,0)'], [1, 'rgba(0,0,0,0)']],  # Transparent fill
            showscale=False,
            marker_line_color=dp.highlight(theme),
            marker_line_width=2,
            text=[turkey_label],
            hoverinfo='text',
        )
    )

    note = 'Source: UNHCR Population Statistics Database'
    unmapped = data.loc[data['ISO_Code'].isin(UNMAPPED_CODES), 'Applications'].sum()
    if unmapped:
        # Short enough for one line on a phone.
        note += f'<br>Not shown: {unmapped:,} applications (stateless or unknown origin)'
    fig.add_annotation(
        text=note,
        align='left',
        xref='paper', yref='paper',
        x=0, y=0, yanchor='top', yshift=-12,
        showarrow=False,
        font=dict(size=10, color=dp.TOKENS[theme]['muted'])
    )

    return fig
