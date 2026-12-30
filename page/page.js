// The two maps and the colour theme. build_site.py puts the figures in #map-data.
(function () {
  "use strict";
  const { maps, patches, config } = JSON.parse(document.getElementById("map-data").textContent);
  const THEME_KEY = "turkey-asylum-theme";
  const root = document.documentElement;
  const darkQuery = matchMedia("(prefers-color-scheme: dark)");
  const phoneQuery = matchMedia("(max-width: 480px)");
  const element = name => document.getElementById("map-" + name);

  // ---- maps ---------------------------------------------------------------
  let shown = "to";
  const drawn = {};  // for each map on the page: its theme, layout and year

  // Not zoomed in: the map fits its frame, whatever the size of the window.
  function atStart(name) {
    const { projection, fitScale } = element(name)._fullLayout.geo._subplot;
    return projection.scale() <= fitScale * 1.001;
  }

  async function draw(name) {
    const gd = element(name);
    const map = maps[name];
    const firstShown = map.frames.at(-1).name;  // the figure opens on its last year
    pause();
    const state = {
      theme: root.dataset.theme,
      size: phoneQuery.matches ? "phone" : "wide",
      year: drawn[name] ? drawn[name].year : firstShown,
    };
    // Plotly changes what it is given, so it gets copies.
    const figure = structuredClone({
      data: map.data, frames: map.frames, layout: map.layouts[state.theme][state.size], config,
    });
    figure.data[1].marker.line.color = patches[state.theme].outline["marker.line.color"];
    await Plotly.newPlot(gd, figure);
    if (state.year !== firstShown) {
      await Plotly.animate(gd, [state.year],
        { mode: "immediate", frame: { duration: 0, redraw: true }, transition: { duration: 0 } });
    }
    drawn[name] = state;
    gd.classList.remove("zoomed");
    gd.on("plotly_sliderchange", event => { state.year = event.step.label; });
    // Released during a redraw, the slider still counts as dragged in Plotly 3.3.1 and stops following the year.
    gd.on("plotly_sliderend", () => { gd._fullLayout.sliders[0]._dragging = false; });
    gd.on("plotly_animatingframe", event => { state.year = event.name; });
    gd.on("plotly_relayout", () => gd.classList.toggle("zoomed", !atStart(name)));
  }

  // Bring the map on screen up to date. The hidden one waits until it is shown.
  async function refresh() {
    const name = shown;
    const state = drawn[name];
    if (!state || state.size !== (phoneQuery.matches ? "phone" : "wide")) {
      await draw(name);
    } else if (state.theme !== root.dataset.theme) {
      // Only the colours change, so the map keeps its year, zoom and position.
      state.theme = root.dataset.theme;
      const patch = structuredClone(patches[state.theme]);
      await Plotly.update(element(name), patch.outline, patch.layout, [1]);
    }
  }
  // One change at a time, also when someone clicks quickly.
  let queue = Promise.resolve();
  function scheduleRefresh() {
    queue = queue.then(refresh).catch(error => {
      console.error(error);
      if (!drawn[shown]) element(shown).textContent = "The map could not be loaded. Please reload the page.";
    });
  }

  function showMap(name) {
    if (name !== shown) pause();
    shown = name;
    for (const button of document.querySelectorAll("[data-map-button]")) {
      const chosen = button.dataset.mapButton === name;
      button.setAttribute("aria-pressed", String(chosen));
      document.getElementById("panel-" + button.dataset.mapButton).hidden = !chosen;
    }
    scheduleRefresh();
  }

  // ---- Play / Pause -------------------------------------------------------
  const playButton = document.querySelector("[data-play]");
  let playing = null;  // the map whose years are running

  function setPlaying(name) {
    playing = name;
    playButton.setAttribute("aria-pressed", String(name !== null));
    playButton.textContent = name === null ? "Play" : "Pause";
  }
  function play() {
    const name = shown;
    if (!drawn[name]) return;
    // From the year after the one on the map; from the first year if that was the last.
    const years = maps[name].frames.map(frame => frame.name);
    const next = (years.indexOf(drawn[name].year) + 1) % years.length;
    setPlaying(name);
    // Plotly rejects this promise when Pause or the slider interrupts it, which is no error here.
    const stopped = () => setPlaying(null);
    Plotly.animate(element(name), years.slice(next),
      { mode: "immediate", frame: { duration: 700, redraw: true }, transition: { duration: 0 } }).then(stopped, stopped);
  }
  function pause() {
    if (playing === null) return;
    Plotly.animate(element(playing), [null],
      { mode: "immediate", frame: { duration: 0, redraw: false }, transition: { duration: 0 } }).catch(() => {});
    setPlaying(null);
  }

  // ---- theme --------------------------------------------------------------
  function storedChoice() {
    try { return localStorage.getItem(THEME_KEY) || "system"; } catch (e) { return "system"; }
  }
  function applyTheme(choice) {
    const dark = choice === "dark" || (choice === "system" && darkQuery.matches);
    root.dataset.theme = dark ? "dark" : "light";
    for (const button of document.querySelectorAll("[data-theme-button]")) {
      button.setAttribute("aria-pressed", String(button.dataset.themeButton === choice));
    }
    scheduleRefresh();
  }

  // ---- start --------------------------------------------------------------
  for (const button of document.querySelectorAll("[data-theme-button]")) {
    button.addEventListener("click", () => {
      try { localStorage.setItem(THEME_KEY, button.dataset.themeButton); } catch (e) {}
      applyTheme(button.dataset.themeButton);
    });
  }
  for (const button of document.querySelectorAll("[data-map-button]")) {
    const name = button.dataset.mapButton;
    button.addEventListener("click", () => showMap(name));
    // Scrolling down over a map that is not zoomed in scrolls the page, instead of shrinking the map.
    element(name).addEventListener("wheel", event => {
      if (event.deltaY > 0 && drawn[name] && atStart(name)) event.stopPropagation();
    }, { capture: true, passive: true });
  }
  playButton.addEventListener("click", () => {
    // After any change under way, because the map may still be loading.
    queue = queue.then(() => playing === null ? play() : pause());
  });
  darkQuery.addEventListener("change", () => applyTheme(storedChoice()));
  phoneQuery.addEventListener("change", scheduleRefresh);

  // Plotly is a deferred script, so it is ready at this event. It measures its
  // text when it draws, so the fonts have to be there first.
  addEventListener("DOMContentLoaded", () => {
    queue = Promise.all([document.fonts.load("13px Inter"), document.fonts.load("20px Fraunces")]).catch(() => {});
    applyTheme(storedChoice());
  });
})();
