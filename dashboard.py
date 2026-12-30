import streamlit as st
import pandas as pd
import io
from pathlib import Path

from PIL import Image

from utils.map_functions import create_applications_to_turkey_map, create_applications_from_turkey_map
from utils.config import VISUALIZATIONS_DIR, CLEAN_DATA_DIR, CLEAN_DATASETS, LAST_FULL_YEAR
from utils import data_palette as dp
from utils.metrics import accepted
from utils.plot_theme import CHART_LAYOUTS, static_chart_name, phone_layout, theme_patch

st.set_page_config(
    page_title='Turkey Migration Analysis',
    page_icon=str(Path(__file__).parent / 'static' / 'favicon.png'),  # project icon (source: static/favicon.svg)
    layout='wide'
)

# Light or dark, as chosen in the app settings. `theme` is the server's guess
# for the first paint; after that the watcher below keeps the charts in step
# with the page in the browser, without a rerun.
theme = st.context.theme.type or 'light'
THEMES = ('light', 'dark')

# Invisible watcher (no network, no rerun, no visible output). When the page
# changes, it reads the page background before the next frame is drawn and
#  - marks <html data-chart-theme="light|dark"> for the CSS rules below, and
#  - recolours any map whose colours do not match, with Plotly.update, so the
#    map keeps its year, zoom and position. The page cannot be drawn while a map
#    is recoloured, so hidden maps (other tab, other layout) wait their turn.
# Streamlit switches theme by changing CSS classes, and new maps add elements,
# so watching those two is enough. The background then fades, so it checks every
# frame for a second after each change. An idle page costs nothing.
_THEME_WATCH_JS = """
export default function(component) {
    const patches = component.data.patches;
    const root = document.documentElement;
    const page = () => document.querySelector('.stApp') || document.body;
    const pageTheme = () => {
        const rgb = (getComputedStyle(page()).backgroundColor.match(/[\\d.]+/g) || []).map(Number);
        if (rgb.length < 3) return null;
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2] < 128 ? 'dark' : 'light';
    };
    const needsColour = (gd, theme) => gd._fullLayout && !gd._themeBusy && gd._themeFailed !== theme
        && gd._fullLayout.paper_bgcolor !== patches[theme].layout.paper_bgcolor;
    const recolour = (gd, theme) => {
        const patch = structuredClone(patches[theme]);
        gd._themeBusy = true;
        Promise.resolve(window.Plotly.update(gd, patch.outline, patch.layout, [1]))
            .then(() => { gd._themeFailed = null; })
            .catch(error => {
                gd._themeFailed = theme;  // do not retry the same change forever
                console.warn('Could not recolour a map for the', theme, 'theme:', error);
            })
            .finally(() => { gd._themeBusy = false; schedule(); });
    };
    let frame = 0;
    let hiddenTimer = 0;
    let watchUntil = 0;
    const update = () => {
        frame = performance.now() < watchUntil ? requestAnimationFrame(update) : 0;
        const theme = pageTheme();
        if (!theme) return;
        if (root.dataset.chartTheme !== theme) root.dataset.chartTheme = theme;
        if (!window.Plotly) return;
        const maps = [...document.querySelectorAll('.js-plotly-plot')].filter(gd => needsColour(gd, theme));
        const isVisible = gd => gd.offsetParent !== null;
        maps.filter(isVisible).forEach(gd => recolour(gd, theme));
        if (!hiddenTimer && maps.some(gd => !isVisible(gd))) hiddenTimer = setTimeout(recolourOneHidden, 400);
    };
    const recolourOneHidden = () => {
        hiddenTimer = 0;
        const theme = pageTheme();
        const gd = [...document.querySelectorAll('.js-plotly-plot')].find(gd => theme && needsColour(gd, theme));
        if (gd) recolour(gd, theme);  // schedule() then queues the next one
    };
    const schedule = () => {
        watchUntil = performance.now() + 1000;
        if (!frame) frame = requestAnimationFrame(update);
    };

    const observer = new MutationObserver(schedule);
    observer.observe(root, {subtree: true, childList: true, attributes: true, attributeFilter: ['class']});
    schedule();
    return () => {
        observer.disconnect();
        cancelAnimationFrame(frame);
        clearTimeout(hiddenTimer);
    };
}
"""
_theme_watch = st.components.v2.component('theme_watch', js=_THEME_WATCH_JS)

# - Big numbers in the heading font (Fraunces), as on oganbayril.com.
# - Maps (map_<layout>_*) and static charts (chart_<theme>_<layout>_*) come in
#   a desktop (wide) and a phone layout, chosen by screen width.
# - Static charts also come in both palettes; the page theme chooses (before
#   the watcher has run, the server's guess does).
# - Captions hold the key insights, so they are darker than Streamlit's default
#   (60% opacity), which has too little contrast on the light page.
# - The sidebar's About box takes its colours from the sidebar itself:
#   Streamlit recolours info boxes a few hundred ms after the rest of the page.
other = 'dark' if theme == 'light' else 'light'
st.markdown(
    f"""<style>
    [data-testid='stMetricValue'] {{ font-family: Fraunces, serif; }}
    [data-testid='stCaptionContainer'] {{ opacity: 0.8 !important; }}
    @media (max-width: 480px) {{ [class*='st-key-map_wide_'], [class*='st-key-chart_'][class*='_wide_'] {{ display: none; }} }}
    @media (min-width: 481px) {{ [class*='st-key-map_phone_'], [class*='st-key-chart_'][class*='_phone_'] {{ display: none; }} }}
    html[data-chart-theme='dark'] [class*='st-key-chart_light_'],
    html[data-chart-theme='light'] [class*='st-key-chart_dark_'],
    html:not([data-chart-theme]) [class*='st-key-chart_{other}_'] {{ display: none; }}
    html[data-chart-theme='light'] [data-testid='stSidebar'] [data-testid='stAlertContainer'] {{ background-color: {dp.TOKENS['light']['wash']} !important; transition: none !important; }}
    html[data-chart-theme='dark'] [data-testid='stSidebar'] [data-testid='stAlertContainer'] {{ background-color: {dp.TOKENS['dark']['wash']} !important; transition: none !important; }}
    [data-testid='stSidebar'] [data-testid='stAlertContainer'],
    [data-testid='stSidebar'] [data-testid='stAlertContainer'] * {{ color: inherit !important; transition: none !important; }}
    </style>""",
    unsafe_allow_html=True,
)


MAPS = {'to': create_applications_to_turkey_map, 'from': create_applications_from_turkey_map}


# cache_resource shares one copy between visitors; cache_data would rebuild the
# figures on every run. Nothing may change the returned figures.
@st.cache_resource(show_spinner=False)
def map_figures(name, t):
    """One map in its desktop and phone layouts, built once per theme."""
    fig = MAPS[name](t)
    return fig, phone_layout(fig)


def show_map(name):
    """One map, in a desktop and a phone layout."""
    wide, phone = map_figures(name, theme)
    with st.container(key=f'map_wide_{name}'):
        st.plotly_chart(wide, width='stretch', theme=None)
    with st.container(key=f'map_phone_{name}'):
        st.plotly_chart(phone, width='stretch', theme=None)


# st.image shrinks anything wider than this on every run, so do it once here.
MAX_IMAGE_WIDTH = 1460


@st.cache_data(show_spinner=False)
def web_chart(stem, t, layout):
    """A static chart at the widest size Streamlit serves."""
    with Image.open(VISUALIZATIONS_DIR / static_chart_name(stem, t, layout)) as im:
        im = im.convert('RGB')
        im.thumbnail((MAX_IMAGE_WIDTH, im.height), Image.LANCZOS)
    # 256 colours look the same on these flat charts and take 60% less to download.
    im = im.quantize(256, dither=Image.Dither.NONE)
    buffer = io.BytesIO()
    im.save(buffer, format='PNG')
    return buffer.getvalue()


def show_static_chart(stem, alt):
    """One static chart, in both palettes and both layouts. CSS shows one of the four.

    `alt` describes the chart for people who cannot see it.
    """
    with st.container(gap=None):  # no empty space for the three hidden ones
        for t in THEMES:
            for layout in CHART_LAYOUTS:
                with st.container(key=f'chart_{t}_{layout}_{stem}'):
                    st.image(web_chart(stem, t, layout), width='stretch', alt=alt)


st.title('Turkey Migration Analysis Dashboard')
st.markdown("""
Interactive exploration of refugee and asylum seeker flows involving Turkey from 2000-2025.  
This dashboard examines Turkey's unique dual role as both a major refugee host country and a source of asylum seekers.
""")

st.sidebar.header('About This Project')
st.sidebar.info(
    """
    **Data Source:** UNHCR Population Statistics Database
    
    This analysis explores:
    - Refugees seeking asylum **IN** Turkey (mainly from Afghanistan, Iraq, Iran)
    - Turkish citizens seeking asylum **abroad** (post-2016 surge)
    
    **Note:** Data for applications TO Turkey is less detailed after 2018. The Turkish 
    government took over registration from UNHCR that September.
    """
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Key Findings:**")
st.sidebar.markdown("""
**Turkey as Refugee Host:**
- Applications peaked at ~133k in 2015, mostly from Afghanistan and Iraq
- Few Syrians applied: most are under Temporary Protection, outside the asylum procedure
- ~2.4 million refugees lived in Turkey at the end of 2025, nearly all of them Syrians
- Recognition rates varied widely by nationality

**Turkey as Origin Country:**
- Initial surge after 2016 coup attempt
- Dramatic increase 2021-2023. The EU's asylum agency [links it](https://www.euaa.europa.eu/latest-asylum-trends-annual-analysis/applications) to repression and economic problems
- Applications peaked at ~125k in 2023
- ~149k refugees from Turkey lived abroad at the end of 2025
""")

with st.sidebar:
    _theme_watch(key='theme_watch', height=0, data={'patches': {t: theme_patch(t) for t in THEMES}})

with st.expander("Data Limitations & Important Context"):
    st.markdown("""
    ### Definitions

    **Applications** are first-time applications. Appeals, court reviews and repeat applications are left out, 
    because they count the same person again. A few countries, mainly Austria, report first applications and 
    appeals together, and those are kept. Some countries, mainly the UK and US, report some years 
    as cases, which can cover more than one person.

    **Accepted** is recognized refugees plus people given a weaker status (complementary protection). They are 
    counted in the year of the decision, which is often later than the year of the application.

    **Refugees** is the number living in a country at the end of a year, including people under Temporary 
    Protection. It is a total, not a yearly flow, so it cannot be added to applications.

    **Recognition rate** is recognized refugees ÷ total decisions. Total decisions include rejected and otherwise 
    closed cases, and decisions on appeal. Some countries report many more appeals than others, so small 
    differences between countries mean little.

    ### Data Completeness Issues
    
    **Syrian refugees:** Applications and decisions cover the formal asylum procedure only. Turkey's ~2.3 million 
    Syrian refugees (end of 2025) are under "Temporary Protection", outside that procedure. They appear only in 
    the number of refugees living in Turkey.

    **Decisions by Turkey:** UNHCR has none after 2023, so the number accepted by Turkey stops there.
    
    **United States in 2025:** UNHCR has only one of the two figures that the US normally reports. The missing one was 
    3,099 applications in 2024, so applications from Turkey and people accepted abroad are too low for 2025.

    **Change after 2018:** Until September 2018, UNHCR registered non-Syrian asylum seekers in Turkey. Later 
    figures come from the Turkish government and name only three or four countries of origin a year. Others, 
    such as Somalia, no longer appear separately. Part of the fall after 2018 may come from this change.
    
    **Recognition vs. immigration:** Recognition rates reflect formal asylum/refugee decisions only, not other 
    immigration pathways (work visas, student visas, family reunification, etc.).
    
    ### Implications
    
    The "FROM Turkey" data (Turkish asylum seekers abroad) is more complete and reliable for recent years, 
    while "TO Turkey" applications leave out most Syrians in every year, so they significantly underrepresent the 
    true scale of Turkey's refugee population. For that, use the number of refugees living in Turkey. 
    Comparisons across 2018 should be interpreted with caution.
    """)

@st.cache_data
def load_data():
    apps_to = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['apps_to_turkey'])
    apps_from = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['apps_from_turkey'])
    decisions_by = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['decisions_turkey'])
    decisions_abroad = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['decisions_others'])
    refugees_in = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['refugees_in_turkey'])
    refugees_from = pd.read_csv(CLEAN_DATA_DIR / CLEAN_DATASETS['refugees_from_turkey'])
    
    return apps_to, apps_from, decisions_by, decisions_abroad, refugees_in, refugees_from

apps_to_turkey, apps_from_turkey, decisions_by_turkey, decisions_abroad, refugees_in_turkey, refugees_from_turkey = load_data()


def refugees_now(refugees):
    """Refugees at the end of the last full year."""
    return refugees.loc[refugees['Year'] == LAST_FULL_YEAR, 'Refugees'].sum()


st.header('Quick Stats')

col1, col2 = st.columns(2)

with col1:
    total_apps_to_turkey = apps_to_turkey['Number of Applications'].sum()
    st.metric('First-Time Applications TO Turkey', f"{total_apps_to_turkey:,}")
    st.metric('Accepted BY Turkey', f"{accepted(decisions_by_turkey).sum():,}")
    st.metric(f'Refugees Living IN Turkey, End of {LAST_FULL_YEAR}', f"{refugees_now(refugees_in_turkey):,}")

with col2:
    total_apps_from_turkey = apps_from_turkey['Number of Applications'].sum()
    st.metric('First-Time Applications FROM Turkey', f"{total_apps_from_turkey:,}")
    st.metric('From Turkey, Accepted ABROAD', f"{accepted(decisions_abroad).sum():,}")
    st.metric(f'Refugees FROM Turkey Living Abroad, End of {LAST_FULL_YEAR}', f"{refugees_now(refugees_from_turkey):,}")

st.caption("""
Applications and people accepted are totals for 2000-2025, but decisions by Turkey end in 2023. Appeals, court reviews and 
repeat applications are not counted. Accepted means refugee status or a weaker protection. Only the refugee numbers include 
Syrians under Temporary Protection.
""")



st.header('Interactive Maps')
st.markdown("""
Use the **year slider** on each map to see how refugee flows evolved over time.  
Hover over countries for detailed statistics including recognition rates (recognized ÷ total decisions).
""")

tab1, tab2 = st.tabs(['Applications TO Turkey', 'Applications FROM Turkey'])

with tab1:
    show_map('to')

with tab2:
    show_map('from')



st.header('Detailed Analysis')
st.markdown("""
The following charts provide deeper statistical insights into application volumes, 
recognition rates by nationality, temporal trends, and the number of refugees. Expand each section to explore.
""")

with st.expander('Turkey as a Refugee Host Country'):
    show_static_chart('to_turkey_analysis', 'Four charts on asylum in Turkey: applications and people accepted for the top 10 '
                      'countries of origin, their recognition rates, applications per year, and the top 5 countries over time.')
    st.caption("""
    **Key Insights:** Afghanistan sent the most applications overall (~388k), followed by Iraq (~300k).  
    Syria has the highest recognition rate among top applicant countries (~94% of decisions), with others varying significantly.  
    The ~9k applications without a named country of origin (various, unknown or stateless) count in the yearly totals, but 
    are not ranked as a country.
    """)

with st.expander('Turkey as an Origin Country'):
    show_static_chart('from_turkey_analysis', 'Four charts on asylum seekers from Turkey: applications and people accepted for the '
                      'top 10 destination countries, their recognition rates, applications per year, and the top 5 countries over time.')
    st.caption("""
    **Key Insights:** Germany received the most Turkish asylum applications (~231k), followed by France.  
    Recognition rates vary widely by destination country, with Canada showing the highest among the top 10 (~81% of decisions).  
    These rates include appeals, which can change the order: the United Kingdom is above Germany (19.3% and 13.4%), but below 
    it without appeals and repeat applications (15.6% and 16.7%).  
    The US figure for 2025 is incomplete, so its line falls too far that year.
    """)

with st.expander("Comparative Analysis: Turkey's Dual Role"):
    show_static_chart('comparison_analysis', 'Two line charts for 2000 to 2025: applications to Turkey and from Turkey, and people '
                      'accepted by Turkey and accepted abroad.')
    st.caption("""
    **Key Insight:** First-time applications from Turkey have exceeded those to Turkey every year since 2022. 
    This also happened in 2000-2006 and 2009. In 2007 the two numbers were almost the same. From 2010 to 2021, Turkey received 
    more than its citizens filed abroad (in formal applications tracked by UNHCR).
    """)

with st.expander('Refugee Population: In Turkey and From Turkey'):
    show_static_chart('refugee_population', 'Two bar charts of refugees at the end of each year: those living in Turkey, split into '
                      'Syrians and other nationalities, and those from Turkey living abroad since 2013.')
    st.caption("""
    **Key Insights:** Refugees in Turkey peaked at ~3.8 million in 2021 and fell to ~2.4 million by the end of 2025. About 98% are Syrians.  
    Refugees from Turkey living abroad rose from ~58k in 2016 to ~149k in 2025, with the most in Germany (~49k). Earlier years 
    are not shown, because UNHCR changed how it counts refugees in Germany in 2013.
    """)
    
st.markdown("---")
st.markdown("""
<div style='text-align: center; font-size: 0.9em;'>
    <a href='https://github.com/oganbayril/turkey-asylum-analysis' target='_blank'>View on GitHub</a> 
    for detailed methodology and Jupyter notebooks<br>
    Data: UNHCR Population Statistics Database | Analysis: 2000-2025<br>
    <a href='https://oganbayril.com/projects' target='_blank'>Part of oganbayril.com</a>
</div>
""", unsafe_allow_html=True)