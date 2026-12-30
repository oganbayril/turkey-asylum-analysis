"""Build the web page in site/ from the cleaned data and the saved charts.

    uv run python build_site.py

Run it after changing the data, the notebooks' charts, or anything in page/ or
utils/, then upload the result with deploy/upload.sh. To look at the page first:

    uv run python -m http.server -d site

Written by this script:
- site/index.html     the page: page/page.html with the totals, maps, styles and scripts filled in
- site/charts/        the static charts from visualizations/, made smaller to download
- site/og-image.png   the picture in link previews (needs Edge or Chrome)

Copied in by hand, so the page needs nothing from other sites:
- site/plotly-geo-*.min.js   the map library, from https://cdn.plot.ly/
- site/topojson/             the country outlines, from https://cdn.plot.ly/un/
- site/fonts/, site/favicon.svg
"""
import base64
import hashlib
import html
import io
import json
import re

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from plotly.offline import get_plotlyjs_version

from utils import data_palette as dp
from utils.config import CLEAN_DATA_DIR, CLEAN_DATASETS, LAST_FULL_YEAR, PROJECT_ROOT, VISUALIZATIONS_DIR
from utils.map_functions import create_applications_from_turkey_map, create_applications_to_turkey_map
from utils.metrics import accepted
from utils.plot_theme import FONT_DIR, phone_layout, static_chart_name, theme_patch, wide_layout

PAGE_DIR = PROJECT_ROOT / 'page'
SITE_DIR = PROJECT_ROOT / 'site'
CHARTS_DIR = SITE_DIR / 'charts'
OG_IMAGE = SITE_DIR / 'og-image.png'
# The maps-only version of the library that Python's plotly was made for.
PLOTLY_FILE = SITE_DIR / f'plotly-geo-{get_plotlyjs_version()}.min.js'

SITE_URL = 'https://turkey-asylum.oganbayril.com/'
TITLE = 'Turkey Migration Analysis'
DESCRIPTION = ('Asylum applications to and from Turkey, 2000-2025, on interactive maps: '
               'a major refugee host country and a source of asylum seekers.')

MAPS = {'to': create_applications_to_turkey_map, 'from': create_applications_from_turkey_map}

MAP_CONFIG = {
    'displaylogo': False,
    'responsive': True,
    'topojsonURL': 'topojson/',
    'modeBarButtonsToRemove': ['select2d', 'lasso2d'],
}

# The static charts, with a description for people who cannot see them.
CHARTS = {
    'to_turkey_analysis':
        'Four charts on asylum in Turkey: applications and people accepted for the top 10 countries of origin, '
        'their recognition rates, applications per year, and the top 5 countries over time.',
    'from_turkey_analysis':
        'Four charts on asylum seekers from Turkey: applications and people accepted for the top 10 destination '
        'countries, their recognition rates, applications per year, and the top 5 countries over time.',
    'comparison_analysis':
        'Two line charts for 2000 to 2025: applications to Turkey and from Turkey, and people accepted by Turkey '
        'and accepted abroad.',
    'refugee_population':
        'Two bar charts of refugees at the end of each year: those living in Turkey, split into Syrians and other '
        'nationalities, and those from Turkey living abroad since 2013.',
}


# --- parts of the page ---------------------------------------------------------

def totals():
    """The six totals under Quick Stats: to Turkey, then from Turkey, in pairs."""
    data = {key: pd.read_csv(CLEAN_DATA_DIR / name) for key, name in CLEAN_DATASETS.items()}

    def applications(key):
        return data[key]['Number of Applications'].sum()

    def refugees(key):
        return data[key].loc[data[key]['Year'] == LAST_FULL_YEAR, 'Refugees'].sum()

    return {
        'First-Time Applications TO Turkey': applications('apps_to_turkey'),
        'First-Time Applications FROM Turkey': applications('apps_from_turkey'),
        'Accepted BY Turkey': accepted(data['decisions_turkey']).sum(),
        'From Turkey, Accepted ABROAD': accepted(data['decisions_others']).sum(),
        f'Refugees Living IN Turkey, End of {LAST_FULL_YEAR}': refugees('refugees_in_turkey'),
        f'Refugees FROM Turkey Living Abroad, End of {LAST_FULL_YEAR}': refugees('refugees_from_turkey'),
    }


def stats_html():
    return '\n'.join(f'<div><dt>{label}</dt><dd>{total:,}</dd></div>' for label, total in totals().items())


def map_data():
    """Everything page.js needs to draw the maps.

    The data and frames are the same for both themes and both layouts, except for
    the colour of the outline around Turkey, which page.js takes from the patches.
    """
    maps = {}
    for name, create in MAPS.items():
        light = create('light')
        layouts = {}
        for theme in dp.THEMES:
            fig = create(theme)
            layouts[theme] = {'wide': wide_layout(fig).layout.to_plotly_json(),
                              'phone': phone_layout(fig).layout.to_plotly_json()}
        figure = json.loads(light.to_json())
        maps[name] = {'data': figure['data'], 'frames': figure['frames'], 'layouts': layouts}
    return {'maps': maps, 'patches': {theme: theme_patch(theme) for theme in dp.THEMES}, 'config': MAP_CONFIG}


def map_title(fig):
    """The figure's title as text for the page, with the years kept on one line."""
    return re.sub(r'\(\d{4}-\d{4}\)', r'<span class="years">\g<0></span>', html.escape(fig.layout.title.text))


def file_version(path):
    """Added to a link, so that browsers fetch a changed file instead of using the old one."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def chart_html(stem):
    """One static chart, light and dark. The browser picks the phone version on narrow screens."""
    pictures = []
    for theme in dp.THEMES:
        attributes = {}
        for layout in ('wide', 'phone'):
            path = CHARTS_DIR / static_chart_name(stem, theme, layout)
            with Image.open(path) as image:
                attributes[layout] = (f'charts/{path.name}?v={file_version(path)}',
                                      f'width="{image.width}" height="{image.height}"')
        (wide, wide_size), (phone, phone_size) = attributes['wide'], attributes['phone']
        pictures.append(
            f'<picture class="chart {theme}"><source media="(max-width: 480px)" srcset="{phone}" {phone_size}>'
            f'<img src="{wide}" {wide_size} loading="lazy" alt="{html.escape(CHARTS[stem])}"></picture>')
    return '\n'.join(pictures)


def share_tags():
    """What link previews show. Their addresses have to be complete ones."""
    with Image.open(OG_IMAGE) as image:
        width, height = image.size
    tags = [
        ('name', 'description', DESCRIPTION),
        ('property', 'og:type', 'website'),
        ('property', 'og:url', SITE_URL),
        ('property', 'og:title', TITLE),
        ('property', 'og:description', DESCRIPTION),
        ('property', 'og:image', f'{SITE_URL}{OG_IMAGE.name}?v={file_version(OG_IMAGE)}'),
        ('property', 'og:image:width', width),
        ('property', 'og:image:height', height),
        ('property', 'og:image:alt', OG_ALT),
        ('name', 'twitter:card', 'summary_large_image'),
    ]
    return '\n'.join(f'<meta {kind}="{key}" content="{html.escape(str(value))}">' for kind, key, value in tags)


def css():
    """page.css, with the colours of data_palette.py as variables."""
    rules = []
    for theme in dp.THEMES:
        selector = ':root' if theme == 'light' else ':root[data-theme="dark"]'
        colours = ' '.join(f'--{name}: {dp.TOKENS[theme][name]};'
                           for name in ('paper', 'wash', 'ink', 'body', 'muted', 'rule', 'accent'))
        rules.append(f'{selector} {{ {colours} color-scheme: {theme}; }}')
    return '\n'.join(rules + [read('page.css')])


def read(name):
    return (PAGE_DIR / name).read_text(encoding='utf-8').rstrip('\n')


# --- the page ------------------------------------------------------------------

def security_policy(page):
    """Only files from this site, and only the scripts written in this page (by their hash)."""
    scripts = re.findall(r'<script>(.*?)</script>', page, flags=re.DOTALL)
    hashes = ' '.join(f"'sha256-{base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()}'" for s in scripts)
    return (f"default-src 'none'; script-src 'self' {hashes}; style-src 'unsafe-inline'; img-src 'self' blob: data:; "
            "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'")


def build_page():
    """The finished index.html. The charts and the preview picture must exist already."""
    if not PLOTLY_FILE.exists():
        raise FileNotFoundError(f'Download https://cdn.plot.ly/{PLOTLY_FILE.name} to site/ and delete the old version')
    values = {
        '__TITLE__': TITLE,
        '__SHARE_TAGS__': share_tags(),
        '__EARLY_THEME__': read('early_theme.js'),
        '__PLOTLY__': PLOTLY_FILE.name,
        '__CSS__': css(),
        '__STATS__': stats_html(),
        **{f'__CHART_{stem}__': chart_html(stem) for stem in CHARTS},
        **{f'__MAP_TITLE_{name}__': map_title(create()) for name, create in MAPS.items()},
        # "</" would end the script element early.
        '__MAP_DATA__': json.dumps(map_data(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'),
        '__SCRIPT__': read('page.js'),
    }
    # In one pass, so that nothing inside a value is taken for a placeholder.
    page = re.sub(r'__[A-Z_]+?(?:_[a-z_]+)?__', lambda match: values[match[0]], read('page.html'))
    return page.replace(
        '<head>\n', f'<head>\n<meta http-equiv="Content-Security-Policy" content="{security_policy(page)}">\n', 1) + '\n'


# --- pictures ------------------------------------------------------------------

def web_chart(name):
    """A chart of notebook 02 with 256 colours: it looks the same and is smaller to download."""
    with Image.open(VISUALIZATIONS_DIR / name) as image:
        return image.convert('RGB').quantize(256, dither=Image.Dither.NONE)


def save_charts():
    CHARTS_DIR.mkdir(exist_ok=True)
    for stem in CHARTS:
        for theme in dp.THEMES:
            for layout in ('wide', 'phone'):
                name = static_chart_name(stem, theme, layout)
                web_chart(name).save(CHARTS_DIR / name, optimize=True)


OG_YEAR = '2023'
OG_ALT = f'World map of first-time asylum applications from Turkey in {OG_YEAR} by destination country.'


def save_og_image():
    """The map of applications from Turkey in the peak year, with a title above it."""
    width, height, top, scale = 1200, 630, 150, 2
    fig = create_applications_from_turkey_map('light')
    [frame] = [frame for frame in fig.frames if frame.name == OG_YEAR]
    fig.data[0].update(frame.data[0])
    fig.frames = ()
    fig.layout.sliders = fig.layout.annotations = ()
    fig.update_layout(title=None, margin=dict(l=0, r=0, t=0, b=0))
    fig.update_coloraxes(showscale=False)
    fig.update_geos(domain=dict(x=[0, 1], y=[0, 1]), lataxis_range=[-42, 78])
    picture = Image.open(io.BytesIO(fig.to_image('png', width=width, height=height - top, scale=scale)))

    colours = dp.TOKENS['light']
    card = Image.new('RGB', (width * scale, height * scale), colours['paper'])
    card.paste(picture.convert('RGB'), (0, top * scale))
    write = ImageDraw.Draw(card)
    title_font = ImageFont.truetype(FONT_DIR / 'Fraunces.ttf', 56 * scale)
    title_font.set_variation_by_axes([24, 500, 0, 0])  # optical size, weight, softness, wonkiness
    text_font = ImageFont.truetype(FONT_DIR / 'Inter.ttf', 26 * scale)
    write.text((40 * scale, 28 * scale), TITLE, colours['ink'], title_font)
    write.text((40 * scale, 104 * scale), f'First-time asylum applications from Turkey, {OG_YEAR}. Darker means more.',
               colours['body'], text_font)
    card.quantize(256, dither=Image.Dither.NONE).save(OG_IMAGE, optimize=True)


def main():
    dp.check()
    save_charts()
    save_og_image()
    (SITE_DIR / 'index.html').write_text(build_page(), encoding='utf-8', newline='\n')
    size = sum(path.stat().st_size for path in SITE_DIR.rglob('*') if path.is_file())
    print(f'Built site/ ({size / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
