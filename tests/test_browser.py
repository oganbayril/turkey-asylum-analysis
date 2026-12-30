"""The built page (site/) in a real browser, without a window.

Uses choreographer, which kaleido already installs, and the Edge or Chrome on this
computer. The page is served from this computer, so no internet is needed.
"""
import asyncio
import functools
import http.server
import json
import threading
import time

import choreographer
import numpy as np
import pytest
from choreographer.browsers.chromium import Chromium
from choreographer.errors import ChromeNotFoundError

from build_site import CHARTS, MAPS, SITE_DIR
from utils import data_palette as dp
from utils.plot_theme import BIN_EDGES, static_chart_name

DESKTOP, PHONE = (1280, 900), (390, 844)

# Runs before the page's own scripts, so no early error is missed.
COLLECT_ERRORS = """
window.pageErrors = [];
addEventListener("error", e => pageErrors.push(e.message || "failed to load " + e.target.src), true);
addEventListener("unhandledrejection", e => pageErrors.push(String(e.reason)));
document.addEventListener("securitypolicyviolation", e => pageErrors.push("CSP blocked " + e.blockedURI));
const consoleError = console.error;
console.error = (...args) => { pageErrors.push(args.join(" ")); consoleError(...args); };
"""


class VisitorsBrowser(Chromium):
    """Without two settings of choreographer that a visitor's browser does not have."""

    def get_cli(self):
        return [part for part in super().get_cli()
                if part not in ('--disable-lazy-loading', '--disable-web-security')]


class Server(http.server.SimpleHTTPRequestHandler):
    requested = []  # paths, in the order the browser asked for them

    def do_GET(self):
        self.requested.append(self.path.split('?')[0])
        super().do_GET()

    def log_message(self, *args):
        pass


class Page:
    """Small synchronous wrapper around one browser tab."""

    def __init__(self, runner, tab, url):
        self.runner, self.tab, self.url = runner, tab, url

    def command(self, name, **params):
        reply = self.runner.run(asyncio.wait_for(self.tab.send_command(name, params=params), 20))
        assert 'error' not in reply, reply
        return reply['result']

    def js(self, code):
        """Run JavaScript in the page and return its value."""
        reply = self.command('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True)
        assert 'exceptionDetails' not in reply, reply
        return reply['result'].get('value')

    def wait_for(self, condition, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            if self.js(f'Boolean({condition})'):
                return
            time.sleep(0.05)
        pytest.fail(f'still not true after {seconds} s: {condition}; errors: {self.js("window.pageErrors")}')

    def resize(self, size):
        width, height = size
        self.command('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1,
                     mobile=width < 600)
        self.command('Emulation.setTouchEmulationEnabled', enabled=width < 600, maxTouchPoints=2)

    def prefer(self, theme):
        """The light or dark setting of the visitor's computer."""
        self.command('Emulation.setEmulatedMedia', features=[{'name': 'prefers-color-scheme', 'value': theme}])

    def open(self, size=DESKTOP, theme='light'):
        """Load the page as a new visitor with this window size and this setting on their computer."""
        # Set up on a blank tab: changing them on the old page would make it download other charts.
        self.go_to('about:blank')
        self.resize(size)
        self.prefer(theme)
        self.go_to(self.url)
        self.wait_for_map('to')

    def go_to(self, url):
        self.command('Page.navigate', url=url)
        self.wait_for(f'location.href === "{url}" && document.readyState === "complete"')

    def wait_for_map(self, name):
        self.wait_for(f'document.querySelectorAll("#map-{name} .choroplethlayer path").length > 1')

    def click(self, selector):
        self.js(f'document.querySelector({json.dumps(selector)}).click()')

    def show_year(self, name, year):
        """Move the year slider, as a click on it does."""
        self.js(f"""(() => {{ const map = document.getElementById("map-{name}");
            const step = map._fullLayout.sliders[0].steps.find(s => s.label === "{year}");
            map.emit("plotly_sliderchange", {{step}});
            return Plotly.animate(map, ...step.args).then(() => 1); }})()""")

    def year(self, name):
        return self.js(f"""(() => {{ const slider = document.getElementById("map-{name}")._fullLayout.sliders[0];
            return slider.steps[slider.active].label; }})()""")

    def click_on_slider(self, name, year):
        """With the mouse, on the place of this year."""
        x, y = self.js(f"""(() => {{ const map = document.getElementById("map-{name}");
            const rail = map.querySelector(".slider-rail-touch-rect");
            rail.scrollIntoView({{block: "center", behavior: "instant"}});
            const r = rail.getBoundingClientRect(), steps = map._fullLayout.sliders[0].steps;
            return [r.x + r.width * steps.findIndex(s => s.label === "{year}") / (steps.length - 1), r.y + r.height / 2]; }})()""")
        for kind in ('mousePressed', 'mouseReleased'):
            self.command('Input.dispatchMouseEvent', type=kind, x=x, y=y, button='left', clickCount=1)
        # The label changes first, the map in the next moment.
        self.wait_for(f'document.getElementById("map-{name}")._fullLayout._currentFrame === "{year}"')
        self.wait_for_year(name, year)

    def wait_for_year(self, name, year):
        self.wait_for(f"""(() => {{ const slider = document.getElementById("map-{name}")._fullLayout.sliders[0];
            return slider.steps[slider.active].label === "{year}"; }})()""")

    def play_button(self):
        return self.js("""(() => { const button = document.querySelector("[data-play]");
            return [button.textContent, button.getAttribute("aria-pressed")]; })()""")

    def scale(self, name='to'):
        return self.js(f'document.getElementById("map-{name}")._fullLayout.geo._subplot.projection.scale()')

    def map_point(self, name='to'):
        """A point on the map, in window coordinates, after scrolling to it."""
        return self.js(f"""(() => {{ const map = document.querySelector("#map-{name} .geo .bg");
            map.scrollIntoView({{block: "center", behavior: "instant"}});
            const r = map.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()""")

    def wheel(self, delta, name='to'):
        """Turn the wheel over the map. Returns how far the page scrolled."""
        x, y = self.map_point(name)
        before = self.js('scrollY')
        self.command('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=delta)
        time.sleep(0.4)
        return self.js('scrollY') - before

    def swipe_up(self, distance=200):
        """One finger, starting on the map. Returns how far the page scrolled."""
        x, y = self.map_point()
        before = self.js('scrollY')
        self.command('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x': x, 'y': y}])
        for step in range(1, 11):
            self.command('Input.dispatchTouchEvent', type='touchMove',
                         touchPoints=[{'x': x, 'y': y - distance * step / 10}])
        self.command('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
        time.sleep(0.4)
        return self.js('scrollY') - before


@pytest.fixture(scope='module')
def tab():
    """One browser and one local web server for all tests in this file."""
    handler = functools.partial(Server, directory=str(SITE_DIR))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with asyncio.Runner() as runner:
            try:
                browser = choreographer.Browser(browser_cls=VisitorsBrowser, headless=True)
            except ChromeNotFoundError:
                pytest.skip('needs Edge or Chrome')
            runner.run(browser.open())
            try:
                page = Page(runner, runner.run(browser.create_tab('about:blank')),
                            f'http://127.0.0.1:{server.server_port}/')
                page.command('Page.enable')
                page.command('Network.enable')
                page.command('Network.setCacheDisabled', cacheDisabled=True)  # every page load is a first visit
                page.command('Page.addScriptToEvaluateOnNewDocument', source=COLLECT_ERRORS)
                yield page
            finally:
                runner.run(browser.close())
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def page(tab):
    """The page freshly loaded in light mode, with no saved choices and no error during the test."""
    tab.open()
    yield tab
    errors = tab.js('pageErrors')
    tab.js('localStorage.clear()')
    assert errors == []


# --- drawing -----------------------------------------------------------------

@pytest.mark.parametrize('size', [DESKTOP, PHONE])
def test_both_maps_are_drawn_from_this_site_only(page, size):
    page.open(size)
    page.click('[data-map-button=from]')
    page.wait_for_map('from')
    assert page.js('document.querySelector("#map-to").offsetParent') is None  # hidden
    hosts = page.js("""[...new Set(performance.getEntriesByType("resource")
                        .filter(r => r.name.startsWith("http")).map(r => new URL(r.name).hostname))]""")
    assert hosts == ['127.0.0.1']
    assert page.js('document.documentElement.scrollWidth <= innerWidth')  # nothing sticks out sideways


@pytest.mark.parametrize('theme', dp.THEMES)
@pytest.mark.parametrize('size, layout', [(DESKTOP, 'wide'), (PHONE, 'phone')])
def test_only_the_charts_on_screen_are_downloaded(page, size, layout, theme):
    page.go_to('about:blank')
    Server.requested.clear()
    page.open(size, theme)
    time.sleep(0.3)

    def charts():
        return sorted(path.removeprefix('/charts/') for path in Server.requested if path.startswith('/charts/'))

    assert charts() == []
    for stem in CHARTS:
        name = static_chart_name(stem, theme, layout)
        page.js(f"""(() => {{ const chart = [...document.querySelectorAll("details")].find(d => d.innerHTML.includes("{name}?"));
                   chart.open = true; chart.scrollIntoView({{behavior: "instant"}}); }})()""")
        page.wait_for(f"""[...document.images].some(i => i.currentSrc.includes("/{name}?") && i.complete
                                                       && i.naturalWidth && i.offsetWidth)""", seconds=5)
    assert charts() == sorted(static_chart_name(stem, theme, layout) for stem in CHARTS)


def test_foreign_scripts_are_blocked(tab):
    """The security policy is really in force: a script that is not part of the page does not run."""
    tab.open()
    tab.js("""(() => { const script = document.createElement("script"); script.textContent = "window.foreign = 1";
              document.body.append(script); })()""")
    assert tab.js('window.foreign') is None
    tab.wait_for('pageErrors.some(error => error.startsWith("CSP blocked"))')


def test_hover_shows_the_country(page):
    x, y = page.js("""(() => { document.querySelector("#map-to .geo").scrollIntoView({block: "center", behavior: "instant"});
        const iran = [...document.querySelectorAll("#map-to .choroplethlayer path")].find(p => p.__data__.loc === "IRN");
        const r = iran.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()""")
    page.command('Input.dispatchMouseEvent', type='mouseMoved', x=x - 3, y=y)
    page.command('Input.dispatchMouseEvent', type='mouseMoved', x=x, y=y)
    page.wait_for('document.querySelector("#map-to .hoverlayer .hovertext")')
    text = page.js('document.querySelector("#map-to .hoverlayer").textContent')
    assert 'Iran' in text and 'Applications=' in text and 'Recognition Rate=' in text


def test_a_click_on_the_year_slider_shows_that_year(page, clean):
    """The colours on the map, not only the label: every country in the band of its number."""
    apps = clean['apps_to_turkey']
    in_2015 = apps[apps['Year'] == 2015].groupby('Country of Origin Code')['Number of Applications'].sum()
    colours = dp.sequential('light', len(BIN_EDGES) + 1)
    expected = {code: colours[np.digitize(count, BIN_EDGES)] for code, count in in_2015.items()}

    page.click_on_slider('to', 2015)
    # On this map, someone came from the Dominican Republic in this year only.
    page.wait_for("""[...document.querySelectorAll("#map-to .choroplethlayer path")].some(p => p.__data__.loc === "DOM")""")
    shown = page.js("""Object.fromEntries([...document.querySelectorAll("#map-to .choroplethlayer path")]
        .filter(p => p.__data__.loc !== "TUR").map(p => [p.__data__.loc,
            "#" + p.getAttribute("fill").match(/\\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, "0")).join("")]))""")
    assert {'AFG', 'IRQ', 'IRN'} <= shown.keys()
    assert shown == {code: expected[code] for code in shown}
    # Not drawn: people without a country, and places too small for this map.
    assert in_2015[~in_2015.index.isin(shown)].sum() < 0.01 * in_2015.sum()


# --- Play and Pause ------------------------------------------------------------

PLAY, PAUSE = ['Play', 'false'], ['Pause', 'true']


def test_play_and_pause(page):
    view = page.scale()
    assert (page.year('to'), page.play_button()) == ('2018', PLAY)
    page.click('[data-play]')
    page.wait_for_year('to', 2000)  # after the last year comes the first
    assert page.play_button() == PAUSE
    page.wait_for_year('to', 2002)
    assert page.scale() == view
    page.click('[data-play]')
    paused = page.year('to')
    time.sleep(1.5)
    assert (page.year('to'), page.play_button()) == (paused, PLAY)
    page.click('[data-play]')
    page.wait_for_year('to', int(paused) + 1)


def test_play_ends_at_the_last_year(page):
    page.click_on_slider('to', 2016)
    page.click('[data-play]')
    page.wait_for_year('to', 2018)
    page.wait_for('document.querySelector("[data-play]").textContent === "Play"')
    time.sleep(1)
    assert (page.year('to'), page.play_button()) == ('2018', PLAY)


def test_the_slider_stops_play(page):
    page.click('[data-play]')
    page.wait_for_year('to', 2001)
    page.click_on_slider('to', 2012)
    time.sleep(1.5)
    assert (page.year('to'), page.play_button()) == ('2012', PLAY)


def test_the_slider_follows_play_after_a_quick_click_on_it(page):
    """Released while the map is being redrawn: Plotly then took the slider for still being dragged."""
    page.js("""(() => { const map = document.getElementById("map-to"), rail = map.querySelector(".slider-rail-touch-rect");
        const r = rail.getBoundingClientRect(), at = {bubbles: true, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2};
        map.once("plotly_animatingframe", () => setTimeout(() => rail.dispatchEvent(new MouseEvent("mouseup", at))));
        rail.dispatchEvent(new MouseEvent("mousedown", at)); })()""")
    page.wait_for_year('to', 2009)
    time.sleep(0.5)
    page.click('[data-play]')
    page.wait_for_year('to', 2011)


def test_the_other_map_stops_play(page):
    page.click('[data-play]')
    page.wait_for_year('to', 2001)
    page.click('[data-map-button=from]')
    page.wait_for_map('from')
    stopped = page.year('to')
    time.sleep(1.5)
    assert (page.year('to'), page.year('from'), page.play_button()) == (stopped, '2025', PLAY)


def test_play_waits_for_a_map_that_is_loading(page):
    page.js("""document.querySelector("[data-map-button=from]").click(); document.querySelector("[data-play]").click()""")
    page.wait_for_map('from')
    page.wait_for_year('from', 2001)
    assert (page.year('to'), page.play_button()) == ('2018', PAUSE)


# --- theme and layout ----------------------------------------------------------

# On phones the colourbar lies below the map.
PHONE_LAYOUT = '(document.getElementById("map-to")._fullLayout.coloraxis.colorbar.orientation === "h")'
PAPER = {theme: dp.TOKENS[theme]['paper'] for theme in dp.THEMES}


def map_is(name, theme):
    return (f'(() => {{ const map = document.getElementById("map-{name}"); '
            f'return map._fullLayout.paper_bgcolor === "{PAPER[theme]}" '
            f'&& map._fullData[1].marker.line.color === "{dp.highlight(theme)}"; }})()')


def test_theme_switch_keeps_the_year_and_zoom_of_both_maps(page):
    page.show_year('to', 2015)
    page.click('[data-map-button=from]')
    page.wait_for_map('from')
    page.show_year('from', 2023)
    page.wheel(-300, 'from')
    zoomed = page.scale('from')

    page.click('[data-theme-button=dark]')
    page.wait_for(map_is('from', 'dark'))
    assert (page.year('from'), page.scale('from')) == ('2023', pytest.approx(zoomed))
    assert page.js(map_is('to', 'light'))  # hidden, so it waits
    page.click('[data-map-button=to]')
    page.wait_for(map_is('to', 'dark'))
    assert page.year('to') == '2015'


def test_theme_choice_is_remembered_and_system_follows_the_computer(page):
    page.click('[data-theme-button=dark]')
    page.open()
    assert page.js('document.documentElement.dataset.theme') == 'dark'
    page.wait_for(map_is('to', 'dark'))
    page.click('[data-theme-button=system]')
    page.wait_for(map_is('to', 'light'))
    page.prefer('dark')
    page.wait_for(map_is('to', 'dark'))


def test_theme_switch_while_the_years_play(page):
    page.click('[data-play]')
    page.wait_for_year('to', 2002)
    page.click('[data-theme-button=dark]')
    page.wait_for(map_is('to', 'dark'))
    year = int(page.year('to'))
    page.wait_for(f'document.getElementById("map-to")._fullLayout.sliders[0].active > {year - 2000}')
    assert page.js(map_is('to', 'dark'))
    assert page.play_button() == PAUSE


def test_turning_the_phone_stops_play(page):
    page.open(PHONE)
    page.click('[data-play]')
    page.wait_for_year('to', 2002)
    page.resize((844, 390))
    page.wait_for(f'!{PHONE_LAYOUT}')
    page.wait_for('document.querySelector("[data-play]").textContent === "Play"')
    page.wait_for('document.querySelectorAll("#map-to .choroplethlayer path").length > 1')
    stopped = page.year('to')
    time.sleep(1.5)
    assert page.year('to') == stopped != '2018'


def test_turning_the_phone_changes_the_layout_and_keeps_the_year(page):
    page.open(PHONE)
    assert page.js(PHONE_LAYOUT)
    page.show_year('to', 2015)
    page.resize((844, 390))
    page.wait_for(f'!{PHONE_LAYOUT}')
    page.wait_for('document.getElementById("map-to")._fullLayout.sliders[0].active === 15')
    page.resize(PHONE)
    page.wait_for(PHONE_LAYOUT)
    page.wait_for('document.getElementById("map-to")._fullLayout.sliders[0].active === 15')


@pytest.mark.parametrize('width', [320, 360, 480, 481, 640, 768, 1280])
def test_no_text_of_the_maps_is_cut_off(page, width):
    page.open((width, 900))
    page.js('document.querySelector("[data-map-button=from]").click()')
    page.wait_for_map('from')
    for name in MAPS:
        page.click(f'[data-map-button={name}]')
        cut = page.js(f"""(() => {{ const map = document.getElementById("map-{name}"), box = map.getBoundingClientRect();
            return [...map.querySelectorAll("svg text")].filter(text => {{ const r = text.getBoundingClientRect();
                return r.width && (r.left < box.left || r.right > box.right || r.top < box.top || r.bottom > box.bottom);
            }}).map(text => text.textContent); }})()""")
        assert cut == []
        title = page.js(f'document.getElementById("title-{name}").textContent')
        assert title == MAPS[name]().layout.title.text


# --- moving the map ------------------------------------------------------------

def test_wheel_zooms_in_and_otherwise_scrolls_the_page(page):
    start = page.scale()
    assert page.wheel(200) > 0  # down: the page moves, not the map
    assert page.scale() == start
    assert page.wheel(-200) == 0  # up: the map zooms in
    assert page.scale() > start
    assert page.wheel(200) == 0  # down again: the map zooms out first
    assert page.scale() == pytest.approx(start, rel=0.01)


def test_a_larger_window_does_not_count_as_zoomed_in(page):
    page.open((700, 900))
    small = page.scale()
    page.resize(DESKTOP)
    page.wait_for(f'document.getElementById("map-to")._fullLayout.geo._subplot.projection.scale() > {small * 1.2}')
    assert not page.js('document.getElementById("map-to").classList.contains("zoomed")')
    larger = page.scale()
    assert page.wheel(200) > 0
    assert page.scale() == larger


def test_one_finger_scrolls_the_page_until_the_map_is_zoomed_in(page):
    page.open(PHONE)
    start = page.scale()
    assert page.swipe_up() > 100
    assert page.scale() == start
    page.wheel(-300)
    page.wait_for('document.getElementById("map-to").classList.contains("zoomed")')
    assert page.swipe_up() == 0  # moves the map instead
