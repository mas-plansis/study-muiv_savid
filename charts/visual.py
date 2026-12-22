"""Строим распределения и сравниваем группы по выбранным признакам."""

import numpy as np
import pandas as pd
from matplotlib import colormaps
from matplotlib.collections import LineCollection, PatchCollection, PolyCollection
from matplotlib.patches import Wedge
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullLocator

import schema
from charts import scatter
from charts import scatter_styles as style

# В больших сериях рисуем все элементы одной коллекцией Matplotlib.
COLLECTION_THRESHOLD = 64

TYPES = {
    "histogram": "Гистограмма",
    "pie": "Круговая диаграмма",
    "bar": "Столбчатая диаграмма",
    "box": "Коробочная диаграмма",
}


def category_label(value):
    if isinstance(value, pd.Timestamp):
        return value.strftime("%d.%m.%Y")
    return str(value)


def tick_positions(count, limit):
    """Прореживаем подписи, сохраняя все группы на графике."""
    return np.linspace(0, count - 1, min(count, limit), dtype=int)


def draw_boxes(ax, pairs, colors, height):
    """Рисуем квартильные интервалы и полный размах X для каждой группы Y."""
    x_axis, y_axis = pairs.columns
    groups = pairs.groupby(y_axis, observed=True)[x_axis]
    statistics = groups.quantile([0, 0.25, 0.5, 0.75, 1]).unstack()
    boxes, whiskers, medians = [], [], []
    for group_index, (low, q1, median, q3, high) in enumerate(statistics.to_numpy()):
        boxes.append(
            [
                (q1, group_index - 0.3),
                (q3, group_index - 0.3),
                (q3, group_index + 0.3),
                (q1, group_index + 0.3),
            ]
        )
        whiskers.extend(
            [
                [(low, group_index), (high, group_index)],
                [(low, group_index - 0.16), (low, group_index + 0.16)],
                [(high, group_index - 0.16), (high, group_index + 0.16)],
            ]
        )
        medians.append([(median, group_index - 0.3), (median, group_index + 0.3)])
    # Несколько коллекций вместо отдельных объектов для каждой даты или покупателя.
    ax.add_collection(LineCollection(whiskers, colors="#616771", linewidths=0.8))
    ax.add_collection(
        PolyCollection(boxes, facecolors=colors, edgecolors=colors, linewidths=0.6, zorder=3)
    )
    ax.add_collection(LineCollection(medians, colors="#232528", linewidths=1.4, zorder=4))
    ax.autoscale_view()
    ticks = tick_positions(len(boxes), max(2, (height - 180) // 25))
    ax.set_yticks(
        ticks, [category_label(statistics.index[tick_index]) for tick_index in ticks], fontsize=9
    )
    ax.set_ylim(len(boxes) - 0.5, -0.5)
    ax.set_xlabel(x_axis, **style.AXIS_LABEL_STYLE)
    ax.set_ylabel(y_axis, **style.AXIS_LABEL_STYLE)
    ax.grid(False)
    ax.grid(axis="x", color=style.GRID_COLOR, linewidth=style.LINE_WIDTH)
    values = pairs[x_axis]
    if (
        x_axis in schema.LOGARITHMIC_COLUMNS
        and values.min() > 0
        and values.max() / values.min() >= 100
    ):
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(base=10))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(FuncFormatter(scatter.format_tick))
        return "Логарифмическая шкала сумм"
    return ""


def category_counts(data: pd.Series) -> pd.Series:
    """Сохраняем один порядок категорий для секторов, легенды и столбцов."""
    counts = data.value_counts()
    return counts[counts > 0]


def category_colors(palette: str, count: int) -> np.ndarray:
    """Выбираем те же оттенки для диаграммы и полного списка."""
    return colormaps[palette](np.linspace(0.25, 0.95, count))


def legend_limit(height: int) -> int:
    """Ограничиваем высоту легенды на самом графике."""
    return max(3, (height - 130) // 23)


def draw_pie(ax, counts, colors, height):
    if len(counts) >= COLLECTION_THRESHOLD:
        angles = 90 - np.r_[0, counts.to_numpy().cumsum()] * 360.0 / counts.sum()
        wedges = [
            Wedge((0, 0), 1, end, start, facecolor=color)
            for start, end, color in zip(angles[:-1], angles[1:], colors, strict=True)
        ]
        ax.add_collection(
            PatchCollection(wedges, facecolors=colors, edgecolors="none", antialiased=False)
        )
        ax.set(aspect="equal", xlim=(-1.25, 1.25), ylim=(-1.25, 1.25))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_axis_off()
    else:
        wedges, _ = ax.pie(counts.to_numpy(), colors=colors, startangle=90, counterclock=False)
    limit = legend_limit(height)
    labels = [
        f"{category_label(category)}  ·  {count}" for category, count in counts.iloc[:limit].items()
    ]
    ax.legend(
        wedges[:limit],
        labels,
        loc="center left",
        bbox_to_anchor=(1, 0.5),
        frameon=False,
        prop={"family": style.CHART_FONT, "size": 10},
    )
    if len(counts) > limit:
        return f"В легенде {limit} из {len(counts)} групп"
    return ""


def draw_bars(ax, counts, colors, width):
    positions = np.arange(len(counts))
    if len(counts) >= COLLECTION_THRESHOLD:
        rectangles = [
            [(index - 0.4, 0), (index - 0.4, count), (index + 0.4, count), (index + 0.4, 0)]
            for index, count in enumerate(counts.to_numpy())
        ]
        collection = PolyCollection(rectangles, facecolors=colors, edgecolors="none", snap=False)
        collection.sticky_edges.y.append(0)
        ax.add_collection(collection)
        ax.autoscale_view()
    else:
        bars = ax.bar(positions, counts.to_numpy(), color=colors)
        if len(counts) <= 5:
            ax.bar_label(bars, padding=3, fontsize=10)
            ax.margins(y=0.18)
    ticks = tick_positions(len(counts), max(2, (width - 140) // 125))
    labels = [category_label(counts.index[tick_index]) for tick_index in ticks]
    rotate = max(map(len, labels)) * 7 > (width - 140) / len(labels)
    ax.set_xticks(
        ticks, labels, rotation=22 if rotate else 0, ha="right" if rotate else "center", fontsize=9
    )


def render_chart(table, x_axis, y_axis, kind, palette, width, height):
    cmap = colormaps[palette]
    if kind == "scatter":
        return scatter.render_chart(table, x_axis, y_axis, width, height, color=cmap(0.65))

    # Для одномерных распределений пропуски в другом столбце не влияют на результат.
    data = table[[x_axis, y_axis]].dropna() if kind == "box" else table[x_axis].dropna()
    if data.empty:
        return None
    figure, ax = scatter.create_plot(width, height)
    title = schema.COLUMN_LABELS.get(x_axis, x_axis)
    note = ""
    ax.xaxis.set_major_formatter(FuncFormatter(scatter.format_tick))
    ax.xaxis.set_major_locator(MaxNLocator(nbins=max(3, (width - 160) // 135)))
    match kind:
        case "box":
            colors = cmap(np.linspace(0.32, 0.92, data[y_axis].nunique()))
            title += f" по группам ({y_axis})"
            note = draw_boxes(ax, data, colors, height)
        case "histogram":
            _, _, patches = ax.hist(data.to_numpy(), bins=10)
            for patch, color in zip(patches, cmap(np.linspace(0.15, 0.95, 10)), strict=True):
                patch.set_facecolor(color)
            ax.bar_label(patches, fmt="%.0f", padding=2, fontsize=9, color="#232528")
            ax.margins(y=0.25)
            note = "10 равных интервалов"
        case "pie" | "bar":
            counts = category_counts(data)
            colors = category_colors(palette, len(counts))
            if kind == "pie":
                note = draw_pie(ax, counts, colors, height)
            else:
                draw_bars(ax, counts, colors, width)
        case _:
            raise ValueError(f"Неизвестный тип графика: {kind}")
    if kind in ("histogram", "bar"):
        ax.set_xlabel(x_axis, labelpad=10, **style.AXIS_LABEL_STYLE)
        ax.set_ylabel("Число записей", labelpad=10, **style.AXIS_LABEL_STYLE)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    scatter.heading(figure, title, TYPES[kind], note, height)
    return scatter.finish_plot(figure, ax, width, height)
