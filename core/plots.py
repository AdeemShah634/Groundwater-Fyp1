"""Static charts for reports and PDFs, saved as PNG files. Drawing only: the numbers are calculated elsewhere."""

import math
from pathlib import Path

import pandas as pd
import shapely
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch
from matplotlib.path import Path as MatplotlibPath
from matplotlib.ticker import FuncFormatter
from matplotlib.transforms import Bbox
from shapely import wkt

from core import config


def style_axes(axes):
    """Take a chart's axes; make the grid and axis lines quiet, so the points stand out."""
    axes.set_facecolor(config.CHART_SURFACE)
    axes.grid(True, color=config.CHART_GRID, linewidth=0.6)
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(config.CHART_AXIS)
    axes.tick_params(colors=config.CHART_TEXT_SECONDARY, labelsize=9, length=0)


def new_chart():
    """Return an empty chart, as (figure, axes), in the project's style."""
    figure = Figure(figsize=config.CHART_SIZE_INCHES, layout="constrained", facecolor=config.CHART_SURFACE)
    axes = figure.subplots()
    style_axes(axes)
    return figure, axes


def add_titles(figure, axes, title, subtitle, note):
    """Take a chart; add its title, the line under the title, and the source line with a note at the foot."""
    axes.set_title(subtitle, loc="left", fontsize=9.5, color=config.CHART_TEXT_SECONDARY)
    figure.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=config.CHART_TEXT)
    figure.supxlabel(f"{config.SOURCE_LINE}. {note}", x=0.01, ha="left", fontsize=7.5,
                     color=config.CHART_TEXT_SECONDARY)


def label_axes(axes, x_label, y_label):
    """Take a chart's axes; name both, with units."""
    axes.set_xlabel(x_label, color=config.CHART_TEXT_SECONDARY, fontsize=10)
    axes.set_ylabel(y_label, color=config.CHART_TEXT_SECONDARY, fontsize=10)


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
    """Take one row per horizon year and one column per model; return a line chart with one line per model.

    The legend names every line and each model has its own marker shape, so the lines can be told apart without
    relying on colour. Up to CHART_MAX_LINE_NAMES lines are also named at their right-hand ends; more names would
    crowd each other, so then the legend, below the chart, names them alone.
    """
    figure, axes = new_chart()
    for model in values.columns:
        axes.plot(values.index, values[model], color=config.MODEL_COLOURS[model], linewidth=2, markersize=7.5,
                  marker=config.MODEL_MARKERS[model], markeredgecolor=config.CHART_SURFACE, markeredgewidth=1.2,
                  label=config.MODEL_LABELS[model], zorder=3)
    axes.set_xticks(values.index, [f"Year {year}" for year in values.index])
    names_at_ends = len(values.columns) <= config.CHART_MAX_LINE_NAMES
    # Room on the right for the names at the ends of the lines
    axes.set_xlim(values.index[0] - 0.3, values.index[-1] + (1.45 if names_at_ends else 0.3))
    axes.set_ylim(0, values.to_numpy().max() * 1.15)
    label_axes(axes, "How far ahead the forecast looks", y_label)
    legend = {"frameon": False, "fontsize": 8.5, "labelcolor": config.CHART_TEXT_SECONDARY}
    if not names_at_ends:
        axes.legend(**legend, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4)
        add_titles(figure, axes, title, subtitle, note)
        return figure

    # Names are placed lowest first; one that would touch the name below it is moved up just enough to clear it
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
    """Take the share of real values inside one model's band per horizon year (%); return a bar chart.

    A dashed line marks the share the band promises, so each bar can be read against it.
    """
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
    """Take a district's real values, one model's past forecast and its new forecast; return them on one time line.

    actual and test_forecast are values indexed by month. final_forecast has yhat_mm, lower_mm and upper_mm.
    """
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
    axes.set_ylim(low - (high - low) * 0.06, high + (high - low) * 0.22)  # Room for the legend and the floor's name
    label_axes(axes, "Month", "Groundwater storage (mm of stored water)")
    axes.legend(frameon=False, fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY, loc="upper left", ncols=2)
    add_titles(figure, axes, title, subtitle, note)
    return figure


# --- Maps and the ranking chart (Part 6) ---

def district_shapes(district_rows):
    """Take the rows from clean.build_district_rows; return {district_id: shape}, at full detail."""
    return {row["district_id"]: wkt.loads(row["geometry_wkt"]) for row in district_rows}


def label_positions(shapes, labels):
    """Take {district_id: shape} and {district_id: label}; return rows of (district, x, y) for name_points.

    Each label is pinned to a point that is always inside its district, even for oddly shaped ones.
    """
    points = {district_id: shapes[district_id].representative_point() for district_id in labels}
    return pd.DataFrame({"district": list(labels.values()), "x": [point.x for point in points.values()],
                         "y": [point.y for point in points.values()]})


def shape_path(shape):
    """Take a district's shape; return it as a drawable path, with any holes."""
    vertices, codes = [], []
    for polygon in shapely.get_parts(shape):
        for ring in (polygon.exterior, *polygon.interiors):
            points = list(ring.coords)
            vertices += points
            codes += [MatplotlibPath.MOVETO] + [MatplotlibPath.LINETO] * (len(points) - 2) + [MatplotlibPath.CLOSEPOLY]
    return MatplotlibPath(vertices, codes)


def contrast(first, second):
    """Take two colours; return their contrast ratio (WCAG 2), from 1 (none) to 21 (black on white)."""
    def luminance(colour):
        channels = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in to_rgb(colour)]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def ink_on(fill):
    """Take a fill colour; return the dark or light ink that stands out more on it, for lines drawn over the fill."""
    return max((config.CHART_TEXT, config.CHART_SURFACE), key=lambda ink: contrast(fill, ink))


def new_map_figure(size):
    """Return an empty figure and its map axes, in the project's style."""
    figure = Figure(figsize=size, layout="constrained", facecolor=config.CHART_SURFACE)
    return figure, figure.subplots()


def frame_map(axes, shapes):
    """Take a map's axes and {district_id: shape}; fit the view to the province, keep true proportions, draw its edge."""
    style_axes(axes)
    axes.grid(False)
    province = shapely.union_all(list(shapes.values()))
    west, south, east, north = province.bounds
    axes.set_xlim(west - config.MAP_MARGIN_DEGREES, east + config.MAP_MARGIN_DEGREES)
    axes.set_ylim(south - config.MAP_MARGIN_DEGREES, north + config.MAP_MARGIN_DEGREES)
    # A degree of longitude is shorter than a degree of latitude away from the equator; this keeps shapes true
    axes.set_aspect(1 / math.cos(math.radians((south + north) / 2)))
    axes.add_patch(PathPatch(shape_path(province), facecolor="none", edgecolor=config.CHART_TEXT_SECONDARY,
                             linewidth=0.8, zorder=3))


def draw_stress(axes, shapes, levels, on_floor, marker_size):
    """Take a map's axes, {district_id: shape}, {district_id: stress level} and the district_ids on the floor; draw them.

    White gaps separate the districts. Lines over the two worst levels and a triangle on each district on the floor
    carry the meaning as well as colour does.
    """
    for district_id, shape in shapes.items():
        fill = config.STRESS_COLOURS[levels[district_id]]
        axes.add_patch(PathPatch(shape_path(shape), facecolor=fill, edgecolor=config.CHART_SURFACE, linewidth=0.6,
                                 hatch=config.STRESS_HATCHES[levels[district_id]], hatchcolor=ink_on(fill), zorder=2))
    points = [shapes[district_id].representative_point() for district_id in on_floor]
    axes.scatter([point.x for point in points], [point.y for point in points], s=marker_size,
                 marker=config.FLOOR_MARKER, c=config.CHART_TEXT, edgecolors=config.CHART_SURFACE, linewidths=1,
                 zorder=4)


def stress_legend(level_labels, floor_label):
    """Take a label per stress level and one for the floor; return the legend entries of a stress map."""
    handles = [Patch(facecolor=config.STRESS_COLOURS[level], edgecolor=config.CHART_SURFACE,
                     hatch=config.STRESS_HATCHES[level], hatchcolor=ink_on(config.STRESS_COLOURS[level]),
                     label=label) for level, label in level_labels.items()]
    handles.append(Line2D([], [], linestyle="none", marker=config.FLOOR_MARKER, markersize=8,
                          markerfacecolor=config.CHART_TEXT, markeredgecolor=config.CHART_SURFACE, label=floor_label))
    return handles


def stress_map(shapes, levels, on_floor, named, title, subtitle, note, level_labels, floor_label):
    """Take the district shapes, each district's stress level, the districts on the floor and the rows to name
    (district, x, y); return one map."""
    figure, axes = new_map_figure(config.MAP_SIZE_INCHES)
    frame_map(axes, shapes)
    draw_stress(axes, shapes, levels, on_floor, marker_size=48)
    label_axes(axes, "Longitude (degrees east)", "Latitude (degrees north)")
    # The north-west corner of the frame lies outside the province, so the legend covers no district there
    axes.legend(handles=stress_legend(level_labels, floor_label), loc="upper left", frameon=False, fontsize=8.5,
                labelcolor=config.CHART_TEXT_SECONDARY)
    add_titles(figure, axes, title, subtitle, note)
    name_points(figure, axes, named, named, "x", "y")
    return figure


def stress_map_grid(shapes, panels, title, note, level_labels, floor_label):
    """Take the district shapes and six (panel title, levels, district_ids on the floor) panels; return small maps."""
    figure = Figure(figsize=config.MAP_GRID_SIZE_INCHES, layout="constrained", facecolor=config.CHART_SURFACE)
    # A thin strip on top holds the title and the legend, so neither can push the maps out of shape
    header, body = figure.subfigures(2, 1, height_ratios=(1, 9))
    grid = body.subplots(2, 3, sharex=True, sharey=True)
    for axes, (panel_title, levels, on_floor) in zip(grid.flat, panels):
        frame_map(axes, shapes)
        draw_stress(axes, shapes, levels, on_floor, marker_size=22)
        axes.set_title(panel_title, loc="left", fontsize=10, color=config.CHART_TEXT)
    for axes in grid[:, 0]:
        axes.set_ylabel("Latitude (degrees north)", color=config.CHART_TEXT_SECONDARY, fontsize=9)
    for axes in grid[-1, :]:
        axes.set_xlabel("Longitude (degrees east)", color=config.CHART_TEXT_SECONDARY, fontsize=9)
    header.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=config.CHART_TEXT)
    header.legend(handles=stress_legend(level_labels, floor_label), loc="lower center", ncols=3, frameon=False,
                  fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY)
    body.supxlabel(f"{config.SOURCE_LINE}. {note}", x=0.01, ha="left", fontsize=7.5,
                   color=config.CHART_TEXT_SECONDARY)
    return figure


def risk_map(shapes, scores, named, title, subtitle, note, scale_label):
    """Take the district shapes, {district_id: composite score} and the rows to name (district, x, y); return the map.

    One blue, light to dark: the darker the district, the more urgent.
    """
    colour_scale = LinearSegmentedColormap.from_list("risk", config.RISK_MAP_RAMP)
    figure, axes = new_map_figure(config.MAP_SIZE_INCHES)
    frame_map(axes, shapes)
    for district_id, shape in shapes.items():
        axes.add_patch(PathPatch(shape_path(shape), facecolor=colour_scale(scores[district_id] / 100),
                                 edgecolor=config.CHART_SURFACE, linewidth=0.6, zorder=2))
    scale = figure.colorbar(ScalarMappable(norm=Normalize(0, 100), cmap=colour_scale), ax=axes, shrink=0.7, pad=0.02)
    scale.set_label(scale_label, color=config.CHART_TEXT_SECONDARY, fontsize=9)
    scale.outline.set_visible(False)
    scale.ax.tick_params(colors=config.CHART_TEXT_SECONDARY, labelsize=8.5, length=0)
    label_axes(axes, "Longitude (degrees east)", "Latitude (degrees north)")
    add_titles(figure, axes, title, subtitle, note)
    name_points(figure, axes, named, named, "x", "y")
    return figure


def ranking_bars(table, title, subtitle, note):
    """Take one row per district, most urgent first, with a label and each component's part of the composite score;
    return horizontal bars with the three parts stacked, so each bar's length is the district's composite score."""
    figure = Figure(figsize=config.RANKING_CHART_SIZE_INCHES, layout="constrained", facecolor=config.CHART_SURFACE)
    axes = figure.subplots()
    style_axes(axes)
    axes.grid(False, axis="y")
    positions = list(range(len(table)))[::-1]  # The most urgent district at the top
    left = pd.Series(0.0, index=table.index)
    for component in config.RISK_COMPONENTS:
        axes.barh(positions, table[component], left=left, height=0.72, color=config.RISK_COMPONENT_COLOURS[component],
                  edgecolor=config.CHART_SURFACE, linewidth=1, label=config.RISK_COMPONENT_LABELS[component], zorder=3)
        left = left + table[component]
    for position, total in zip(positions, left):
        axes.annotate(f"{total:.1f}", (total, position), xytext=(4, 0), textcoords="offset points", va="center",
                      fontsize=8, color=config.CHART_TEXT)
    axes.set_yticks(positions, table["label"], fontsize=8.5, color=config.CHART_TEXT)
    axes.set_xlim(0, 100)
    axes.set_ylim(-0.6, len(table) - 0.4)
    label_axes(axes, "Composite risk score (0 to 100; higher means more urgent)", "District, most urgent first")
    axes.legend(frameon=False, fontsize=8.5, labelcolor=config.CHART_TEXT_SECONDARY, loc="lower right")
    add_titles(figure, axes, title, subtitle, note)
    return figure


def save_chart(figure, path):
    """Take a chart and a file path; save the chart there as a PNG, creating the folder if needed."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=config.CHART_DPI)
