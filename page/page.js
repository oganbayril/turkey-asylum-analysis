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

  function subplot(name) { return element(name)._fullLayout.geo._subplot; }
  function atStart(name) { return subplot(name).projection.scale() <= drawn[name].startScale * 1.001; }

  async function draw(name) {
    const gd = element(name);
    const map = maps[name];
    const state = {
      theme: root.dataset.theme,
      size: phoneQuery.matches ? "phone" : "wide",
      year: drawn[name] ? drawn[name].year : map.frames[0].name,
    };
    // Plotly changes what it is given, so it gets copies.
    const figure = structuredClone({
      data: map.data, frames: map.frames, layout: map.layouts[state.theme][state.size], config,
    });
    figure.data[1].marker.line.color = patches[state.theme].outline["marker.line.color"];
    await Plotly.newPlot(gd, figure);
    if (state.year !== map.frames[0].name) {
      await Plotly.animate(gd, [state.year],
        { mode: "immediate", frame: { duration: 0, redraw: true }, transition: { duration: 0 } });
    }
    state.startScale = subplot(name).projection.scale();
    drawn[name] = state;
    gd.classList.remove("zoomed");
    gd.on("plotly_sliderchange", event => { state.year = event.step.label; });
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
    shown = name;
    for (const button of document.querySelectorAll("[data-map-button]")) {
      const chosen = button.dataset.mapButton === name;
      button.setAttribute("aria-pressed", String(chosen));
      element(button.dataset.mapButton).hidden = !chosen;
    }
    scheduleRefresh();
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
  darkQuery.addEventListener("change", () => applyTheme(storedChoice()));
  phoneQuery.addEventListener("change", scheduleRefresh);

  // Plotly is a deferred script, so it is ready at this event. It measures its
  // text when it draws, so the fonts have to be there first.
  addEventListener("DOMContentLoaded", () => {
    queue = Promise.all([document.fonts.load("13px Inter"), document.fonts.load("20px Fraunces")]).catch(() => {});
    applyTheme(storedChoice());
  });
})();
