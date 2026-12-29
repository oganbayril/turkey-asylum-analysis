"""Shared chart look for the dashboard (portfolio theme, light and dark).

Colours come only from data_palette.py. Fonts: Inter for text, Fraunces for
titles; the browser gets them from the app's self-hosted @font-face rules
(.streamlit/config.toml), matplotlib from the TTFs in utils/fonts.
"""
import textwrap
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from . import data_palette as dp
from .config import VISUALIZATIONS_DIR

TEXT_FONT = "Inter, sans-serif"
TITLE_FONT = "Fraunces, serif"

# Map bins: decades (each step 10x the last). Values are integer counts >= 5.
BIN_EDGES = (10, 100, 1_000, 10_000)
BIN_LABELS = ("Under 10", "10–99", "100–999", "1,000–9,999", "10,000+")


def map_geo(theme="light"):
    """Map base layers. Apply with fig.update_geos(**map_geo(theme)) as well: a
    figure's geo.visible=False switches these layers off over the template."""
    t = dp.TOKENS[theme]
    return dict(
        bgcolor=t["paper"],
        showland=True,
        landcolor=dp.land(theme),
        showcountries=True,
        countrycolor=t["rule"],
        showcoastlines=True,
        coastlinecolor=t["rule"],
        showocean=False,
        showlakes=False,
        showframe=False,
    )


def page_layout(theme="light"):
    """Background and text, to set on each figure as well as in the template.

    Streamlit's chart wrapper fills paper_bgcolor, plot_bgcolor and font from
    the page's *current* theme whenever the figure leaves them unset (a
    template value does not count), so a chart drawn for the other theme would
    take the wrong background and text colour.
    """
    t = dp.TOKENS[theme]
    return dict(
        paper_bgcolor=t["paper"],
        plot_bgcolor=t["paper"],
        font=dict(family=TEXT_FONT, color=t["body"], size=13),
    )


def template(theme="light"):
    """Plotly template: fonts, backgrounds, text, hover, legend, colourbar, map, slider."""
    t = dp.TOKENS[theme]
    return go.layout.Template(
        layout=dict(
            **page_layout(theme),
            title=dict(font=dict(family=TITLE_FONT, color=t["ink"], size=20), x=0.01, xanchor="left"),
            colorway=dp.categorical(theme),
            margin=dict(l=8, r=8, t=56, b=56),
            hoverlabel=dict(
                bgcolor=t["paper"],
                bordercolor=t["ink"],
                font=dict(family=TEXT_FONT, color=t["ink"], size=13),
            ),
            legend=dict(bgcolor=t["legend_bg"], borderwidth=0, font=dict(color=t["body"])),
            coloraxis=dict(
                colorbar=dict(
                    outlinewidth=0,
                    ticks="",
                    tickfont=dict(color=t["body"]),
                    title=dict(font=dict(color=t["ink"])),
                )
            ),
            geo=map_geo(theme),
            annotationdefaults=dict(font=dict(color=t["muted"])),
            sliderdefaults=dict(
                bgcolor=t["wash"],
                activebgcolor=t["ink"],
                bordercolor=t["rule"],
                borderwidth=1,
                tickcolor=t["muted"],
                font=dict(color=t["body"], size=11),
                currentvalue=dict(font=dict(family=TITLE_FONT, color=t["ink"], size=18)),
            ),
            updatemenudefaults=dict(
                bgcolor=t["paper"],
                bordercolor=t["ink"],
                borderwidth=1,
                font=dict(color=t["ink"]),
            ),
        ),
        data=dict(
            choropleth=[go.Choropleth(marker=dict(line=dict(color=t["paper"], width=0.5)))],
        ),
    )


def apply_binned_scale(fig, theme="light"):
    """Colour an animated px.choropleth by BIN_EDGES on the sequential ramp.

    The colour value z becomes the bin index; the real count moves to the last
    customdata column and the hover template reads it from there with the same
    format, so hover text is unchanged. Fixed cmin/cmax keep the scale the same
    in every frame.
    """
    traces = [fig.data[0]] + [frame.data[0] for frame in fig.frames]
    for trace in traces:
        counts = np.asarray(trace.z)
        custom = np.asarray(trace.customdata, dtype=object)
        column = custom.shape[1]
        if trace.hovertemplate.count("%{z:,}") != 1:
            raise ValueError(f"Expected one %{{z:,}} in the hover template: {trace.hovertemplate}")
        trace.customdata = np.column_stack([custom, counts.astype(object)])
        trace.hovertemplate = trace.hovertemplate.replace("%{z:,}", "%{customdata[" + str(column) + "]:,}")
        trace.z = np.digitize(counts, BIN_EDGES)

    steps = len(BIN_LABELS)
    fig.update_coloraxes(
        colorscale=binned_colorscale(theme),
        cmin=-0.5,
        cmax=steps - 0.5,
        colorbar=dict(tickvals=list(range(steps)), ticktext=list(BIN_LABELS)),
    )
    return fig


def binned_colorscale(theme="light"):
    """Stepped colourscale: one flat band of the sequential ramp per bin."""
    colours = dp.sequential(theme, len(BIN_LABELS))
    steps = len(colours)
    scale = []
    for i, colour in enumerate(colours):
        scale += [[i / steps, colour], [(i + 1) / steps, colour]]
    return scale


def theme_patch(theme="light"):
    """Everything that differs between a light and a dark map, as the layout and
    trace arguments of Plotly.update. The page applies it in the browser when the
    viewer switches theme, so the map keeps its year, zoom and position."""
    t = dp.TOKENS[theme]
    layout = {
        "template": template(theme).to_plotly_json(),
        **page_layout(theme),
        "coloraxis.colorscale": binned_colorscale(theme),
        "annotations[0].font.color": t["muted"],
    }
    layout.update({f"geo.{key}": value for key, value in map_geo(theme).items() if key.endswith("color")})
    # Trace 1 is the outline drawn around Türkiye.
    return {"layout": layout, "outline": {"marker.line.color": dp.highlight(theme)}}


def _wrap_title(text):
    """Break a one-line title at the space nearest its middle (same words, two lines)."""
    if "<br>" in text or " " not in text:
        return text
    middle = len(text) / 2
    cut = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - middle))
    return text[:cut] + "<br>" + text[cut + 1:]


PHONE_HEIGHT = 534


def phone_layout(fig):
    """Copy of an animated map laid out for phones (about 480px wide or less).

    The map gets the full width; the colourbar runs horizontally below it, then
    the source note (up to two lines), then the play buttons and year slider. The title wraps onto
    two lines at a smaller size so it is not clipped. Data, frames and hover are
    untouched.
    """
    fig = go.Figure(fig)
    top, bottom = 96, 204  # top leaves a strip above the title for Plotly's toolbar
    plot_h = PHONE_HEIGHT - top - bottom
    below = lambda px: -px / plot_h  # paper y for `px` pixels under the map

    fig.update_layout(
        height=PHONE_HEIGHT,
        margin=dict(l=0, r=0, t=top, b=bottom),
        title=dict(text=_wrap_title(fig.layout.title.text), font=dict(size=16), x=0.02,
                   yref="paper", y=1, yanchor="bottom", pad=dict(b=10)),
    )
    fig.update_coloraxes(colorbar=dict(
        orientation="h", lenmode="fraction", len=1, x=0.5, xanchor="center",
        y=below(6), yanchor="top", thickness=12,
        title=dict(side="top"), tickfont=dict(size=10),
    ))
    fig.update_annotations(y=below(84), yanchor="top", x=0, xanchor="left")
    fig.update_layout(
        updatemenus=[dict(x=0, xanchor="left", pad=dict(t=126, r=10))],
        sliders=[dict(x=0.27, len=0.68, pad=dict(t=118, b=10))],  # room for the last year label
    )
    return fig


# --- matplotlib (static PNGs made in notebooks/02_analysis.ipynb) ---------------

FONT_DIR = Path(__file__).parent / "fonts"


# 'wide' puts the panels side by side, 'phone' stacks them in one column.
CHART_LAYOUTS = ("wide", "phone")

# Small laptops and tablets show the wide layout about 700-790px wide. At this
# figure size (in inches), 10pt text comes out at about 9-10px there.
WIDE_CHART_SIZE = (11, 7.6)
WIDE_DPI = 140

# A phone shows the charts about 325px wide. At this figure width (in inches),
# 10pt text comes out at about 11px there.
PHONE_CHART_WIDTH = 4.2
PHONE_PANEL_HEIGHT = 3.7


def static_chart_name(stem, theme="light", layout="wide"):
    """File name of a static chart: light and wide keep the original name, others add _phone, _dark."""
    return stem + ("_phone" if layout == "phone" else "") + ("_dark" if theme == "dark" else "") + ".png"


def chart_panels(rows, cols, layout="wide", figsize=WIDE_CHART_SIZE, **kwargs):
    """Figure and axes for a chart of several panels, indexed the same way in both layouts.

    `figsize` is for the wide layout. Keep its width, so that the text has the same size in every chart.
    """
    import matplotlib.pyplot as plt

    if layout == "wide":
        return plt.subplots(rows, cols, figsize=figsize, **kwargs)
    # A subfigure per panel gives each its own margins, so one panel's long
    # country names do not shrink the others. They cannot share an axis.
    panels = rows * cols
    fig = plt.figure(figsize=(PHONE_CHART_WIDTH, PHONE_PANEL_HEIGHT * panels), layout="constrained")
    axes = np.array([part.subplots() for part in fig.subfigures(panels, 1)])
    return fig, axes.reshape(rows, cols).squeeze()


def save_chart(fig, stem, theme="light", layout="wide"):
    """Save a finished chart for the dashboard. Notebooks show only the wide layout."""
    import matplotlib.pyplot as plt

    path = VISUALIZATIONS_DIR / static_chart_name(stem, theme, layout)
    if layout == "wide":
        _fit_for_wide(fig)
        fig.tight_layout()
        fig.savefig(path, dpi=WIDE_DPI, bbox_inches="tight")
        plt.show()
    else:
        _fit_for_phone(fig)
        fig.savefig(path, dpi=240)
        plt.close(fig)


def _shorten_counts(ax):
    """Write counts on an axis as 50k instead of 50000."""
    from matplotlib.ticker import EngFormatter

    for axis in (ax.xaxis, ax.yaxis):
        if axis.get_label_text().startswith("Number of"):
            axis.set_major_formatter(EngFormatter(sep=""))


def _fit_for_wide(fig):
    """Fit titles, counts and slanted country names to panels side by side. The data is untouched."""
    for ax in fig.axes:
        side_by_side = ax.get_subplotspec().get_gridspec().ncols > 1
        if side_by_side and len(ax.get_title()) > 50:
            ax.set_title(ax.get_title().replace(" - ", "\n"))  # the part after the dash gets its own line
        _shorten_counts(ax)
        for label in ax.get_xticklabels():
            if label.get_rotation() % 90:
                label.set(ha="right", rotation_mode="anchor")  # the end of the name points at its bar


def _fit_for_phone(fig):
    """Fit titles, legends, counts and lines to a narrow column. The data is untouched."""
    for ax in fig.axes:
        # Titles and legends go above the plot, where they have the full width.
        ax.figure.suptitle(textwrap.fill(ax.get_title(), 48), x=0.02, ha="left", fontsize=11.5,
                           color=ax.title.get_color())
        ax.set_title("")
        _shorten_counts(ax)
        for axis in (ax.xaxis, ax.yaxis):
            if axis.get_label_text().startswith("Number of"):
                axis.set_label_text(textwrap.fill(axis.get_label_text(), 30))
        for line in ax.lines:
            line.set(linewidth=1.5, markersize=3)
        if ax.get_legend():
            longest = sorted(len(text.get_text()) for text in ax.get_legend().get_texts())[-2:]
            ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=2 if sum(longest) <= 40 else 1, fontsize=9,
                      handlelength=1.4, columnspacing=1.2, borderaxespad=0.2)
    fig.get_layout_engine().set(h_pad=0.1)
    fig.suptitle(textwrap.fill(fig.get_suptitle(), 32), fontsize=14, fontweight="bold", fontfamily="Fraunces")


def mpl_rc(theme="light"):
    """rcParams for matplotlib/pandas charts in the portfolio look."""
    from cycler import cycler
    from matplotlib import font_manager

    for font_file in ("Inter.ttf", "Fraunces.ttf"):
        font_manager.fontManager.addfont(str(FONT_DIR / font_file))

    t = dp.TOKENS[theme]
    return {
        "font.family": "Inter",
        "text.color": t["body"],
        "axes.titlecolor": t["ink"],
        "axes.labelcolor": t["body"],
        "xtick.color": t["muted"],
        "ytick.color": t["muted"],
        "xtick.labelcolor": t["body"],
        "ytick.labelcolor": t["body"],
        "axes.prop_cycle": cycler(color=dp.categorical(theme)),
        "figure.facecolor": t["paper"],
        "axes.facecolor": t["paper"],
        "savefig.facecolor": t["paper"],
        "axes.edgecolor": t["rule"],
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": t["rule"],
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "patch.edgecolor": "none",
    }
