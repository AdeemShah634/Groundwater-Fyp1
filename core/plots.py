from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
from matplotlib.transforms import Bbox

from core import config


def style_axes(axes):
    axes.set_facecolor(config.CHART_SURFACE)
    axes.grid(True, color=config.CHART_GRID, linewidth=0.6)
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(config.CHART_AXIS)
    axes.tick_params(colors=config.CHART_TEXT_SECONDARY, labelsize=9, length=0)


def new_chart():
    figure = Figure(figsize=config.CHART_SIZE_INCHES, layout="constrained", facecolor=config.CHART_SURFACE)
    axes = figure.subplots()
    style_axes(axes)
    return figure, axes


def add_titles(figure, axes, title, subtitle, note):
    axes.set_title(subtitle, loc="left", fontsize=9.5, color=config.CHART_TEXT_SECONDARY)
    figure.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=config.CHART_TEXT)
    figure.supxlabel(f"{config.SOURCE_LINE}. {note}", x=0.01, ha="left", fontsize=7.5,
                     color=config.CHART_TEXT_SECONDARY)


def label_axes(axes, x_label, y_label):
    axes.set_xlabel(x_label, color=config.CHART_TEXT_SECONDARY, fontsize=10)
    axes.set_ylabel(y_label, color=config.CHART_TEXT_SECONDARY, fontsize=10)


def name_points(figure, axes, inputs, named, x_column, y_column):
    renderer = FigureCanvasAgg(figure).get_renderer()
    figure.draw_without_rendering()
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
    figure, axes = new_chart()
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
    label_axes(axes, x_label, "Groundwater trend (mm of stored water per year)")
    axes.legend(frameon=False, fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY)
    add_titles(figure, axes, title, statistics,
               "Each point is one district: an average over the whole district, not a single-well measurement.")

    named = pd.concat([inputs.nsmallest(config.FASTEST_FALLING_TO_LABEL, slope),
                       inputs.nlargest(config.HIGHEST_VALUES_TO_LABEL, x_column)]).drop_duplicates("district")
    name_points(figure, axes, inputs, named, x_column, slope)
    return figure


def horizon_lines(values, title, subtitle, y_label, note):
    figure, axes = new_chart()
    for model in values.columns:
        axes.plot(values.index, values[model], color=config.MODEL_COLOURS[model], linewidth=2, markersize=7.5,
                  marker=config.MODEL_MARKERS[model], markeredgecolor=config.CHART_SURFACE, markeredgewidth=1.2,
                  label=config.MODEL_LABELS[model], zorder=3)
    axes.set_xticks(values.index, [f"Year {year}" for year in values.index])
    names_at_ends = len(values.columns) <= config.CHART_MAX_LINE_NAMES
    axes.set_xlim(values.index[0] - 0.3, values.index[-1] + (1.45 if names_at_ends else 0.3))
    axes.set_ylim(0, values.to_numpy().max() * 1.15)
    label_axes(axes, "How far ahead the forecast looks", y_label)
    legend = {"frameon": False, "fontsize": 8.5, "labelcolor": config.CHART_TEXT_SECONDARY}
    if not names_at_ends:
        axes.legend(**legend, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4)
        add_titles(figure, axes, title, subtitle, note)
        return figure

    gap = (axes.get_ylim()[1] - axes.get_ylim()[0]) * config.CHART_LABEL_GAP
    height = -gap
    for model, value in values.iloc[-1].sort_values().items():
        height = max(value, height + gap)
        axes.annotate(f"{config.MODEL_LABELS[model]} {value:.1f}", (values.index[-1], height), xytext=(9, 0),
                      textcoords="offset points", va="center", fontsize=8.5, color=config.CHART_TEXT)
    axes.legend(**legend, loc="upper left")
    add_titles(figure, axes, title, subtitle, note)
    return figure


def coverage_bars(coverage, model, title, subtitle, note):
    figure, axes = new_chart()
    promised = config.FORECAST_INTERVAL_WIDTH * 100
    bars = axes.bar(coverage.index, coverage, width=0.5, color=config.MODEL_COLOURS[model], zorder=3)
    axes.bar_label(bars, fmt="%.0f%%", padding=3, fontsize=9, color=config.CHART_TEXT)
    axes.axhline(promised, color=config.CHART_TEXT_SECONDARY, linewidth=1, linestyle=(0, (4, 3)), zorder=4)
    axes.annotate(f"{promised:.0f}%: what the band promises", (coverage.index[-1] + 0.45, promised), xytext=(0, 4),
                  textcoords="offset points", ha="right", fontsize=8.5, color=config.CHART_TEXT_SECONDARY)
    axes.set_xticks(coverage.index, [f"Year {year}" for year in coverage.index])
    axes.set_ylim(0, 100)
    axes.grid(False, axis="x")
    label_axes(axes, "How far ahead the forecast looks", "Real values inside the band (%)")
    add_titles(figure, axes, title, subtitle, note)
    return figure


def forecast_example(actual, test_forecast, final_forecast, model, title, subtitle, note):
    figure, axes = new_chart()
    colour, name = config.MODEL_COLOURS[model], config.MODEL_LABELS[model]
    band = f"{name}'s {config.FORECAST_INTERVAL_WIDTH * 100:.0f}% band"
    axes.fill_between(final_forecast.index, final_forecast["lower_mm"], final_forecast["upper_mm"], color=colour,
                      alpha=config.CHART_BAND_OPACITY, linewidth=0, label=band, zorder=2)
    axes.plot(actual.index, actual, color=config.CHART_TEXT_SECONDARY, linewidth=1.4, label="Real values", zorder=3)
    axes.plot(test_forecast.index, test_forecast, color=colour, linewidth=2, linestyle=(0, (4, 2)), zorder=4,
              label=f"Test: {name}'s forecast from data to {test_forecast.index[0] - pd.DateOffset(months=1):%b %Y}")
    axes.plot(final_forecast.index, final_forecast["yhat_mm"], color=colour, linewidth=2, zorder=4,
              label=f"{name}'s forecast from data to {actual.index[-1]:%b %Y}")
    axes.axhline(actual.min(), color=config.CHART_TEXT_SECONDARY, linewidth=0.8, linestyle=(0, (1, 3)), zorder=2)
    axes.annotate("Lowest value in the record", (actual.index[0], actual.min()), xytext=(0, -4),
                  textcoords="offset points", va="top", fontsize=8, color=config.CHART_TEXT_SECONDARY)
    low, high = axes.get_ylim()
    axes.set_ylim(low - (high - low) * 0.06, high + (high - low) * 0.22)
    label_axes(axes, "Month", "Groundwater storage (mm of stored water)")
    axes.legend(frameon=False, fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY, loc="upper left", ncols=2)
    add_titles(figure, axes, title, subtitle, note)
    return figure


def save_chart(figure, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=config.CHART_DPI)
