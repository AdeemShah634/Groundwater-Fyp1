"""Static charts for reports and PDFs, saved as PNG files. Drawing only: the numbers are calculated elsewhere."""

from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
from matplotlib.transforms import Bbox

from core import config


def style_axes(axes):
    """Take a chart's axes; make the grid and axis lines quiet, so the points stand out."""
    axes.set_facecolor(config.CHART_SURFACE)
    axes.grid(True, color=config.CHART_GRID, linewidth=0.6)
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(config.CHART_AXIS)
    axes.tick_params(colors=config.CHART_TEXT_SECONDARY, labelsize=9, length=0)


def name_points(figure, axes, inputs, named, x_column, y_column):
    """Take a finished chart and the rows to name; write each name where it covers no other name, point or edge.

    A name with no free side is left out rather than drawn over something: the report's tables carry every value.
    """
    renderer = FigureCanvasAgg(figure).get_renderer()
    figure.draw_without_rendering()  # Positions on the page are only final once the layout has been worked out
    centres = axes.transData.transform(inputs[[x_column, y_column]].to_numpy())
    clearance = config.CHART_POINT_CLEARANCE_PIXELS
    taken = [Bbox.from_extents(x - clearance, y - clearance, x + clearance, y + clearance) for x, y in centres]
    for district, x_value, y_value in zip(named["district"], named[x_column], named[y_column]):
        for x_shift, y_shift, horizontal, vertical in config.CHART_NAME_POSITIONS:
            name = axes.annotate(district, (x_value, y_value), xytext=(x_shift, y_shift), textcoords="offset points",
                                 fontsize=8, color=config.CHART_TEXT, ha=horizontal, va=vertical, zorder=4,
                                 bbox={"facecolor": config.CHART_SURFACE, "edgecolor": "none", "pad": 0.5})
            name.set_in_layout(False)
            box = name.get_window_extent(renderer)
            inside_chart = (axes.bbox.x0 <= box.x0 and box.x1 <= axes.bbox.x1
                            and axes.bbox.y0 <= box.y0 and box.y1 <= axes.bbox.y1)
            if inside_chart and not any(box.overlaps(other) for other in taken):
                taken.append(box)
                break
            name.remove()


def district_scatter(inputs, x_column, title, x_label, statistics, log_x=False):
    """Take one row per district; return a chart of its groundwater trend against x_column.

    The boundary-mismatch districts differ in colour and in shape, so they can be told apart in black
    and white. Only the fastest-falling districts and the highest x values are named, to keep it readable.
    """
    figure = Figure(figsize=config.CHART_SIZE_INCHES, layout="constrained", facecolor=config.CHART_SURFACE)
    axes = figure.subplots()
    style_axes(axes)
    slope = config.VARIABLE_GROUNDWATER

    groups = ((inputs[~inputs["boundary_mismatch"]], config.CHART_POINT, "o", "Map and PBS boundaries agree"),
              (inputs[inputs["boundary_mismatch"]], config.CHART_POINT_FLAGGED, "s",
               "Map and PBS areas differ by more than 20%"))
    for group, colour, marker, label in groups:
        axes.scatter(group[x_column], group[slope], s=config.CHART_POINT_SIZE, c=colour, marker=marker,
                     edgecolors=config.CHART_SURFACE, linewidths=1, label=label, zorder=3)

    if log_x:
        axes.set_xscale("log")
        axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    axes.axhline(0, color=config.CHART_TEXT_SECONDARY, linewidth=0.8, zorder=2)
    axes.set_xlabel(x_label, color=config.CHART_TEXT_SECONDARY, fontsize=10)
    axes.set_ylabel("Groundwater trend (mm of stored water per year)", color=config.CHART_TEXT_SECONDARY, fontsize=10)
    axes.set_title(statistics, loc="left", fontsize=9.5, color=config.CHART_TEXT_SECONDARY)
    axes.legend(frameon=False, fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY)
    figure.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=config.CHART_TEXT)
    figure.supxlabel(f"{config.SOURCE_LINE}. Each point is one district: an average over the whole district, "
                     "not a single-well measurement.",
                     x=0.01, ha="left", fontsize=7.5, color=config.CHART_TEXT_SECONDARY)

    named = pd.concat([inputs.nsmallest(config.FASTEST_FALLING_TO_LABEL, slope),
                       inputs.nlargest(config.HIGHEST_VALUES_TO_LABEL, x_column)]).drop_duplicates("district")
    name_points(figure, axes, inputs, named, x_column, slope)
    return figure


def save_chart(figure, path):
    """Take a chart and a file path; save the chart there as a PNG, creating the folder if needed."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=config.CHART_DPI)
