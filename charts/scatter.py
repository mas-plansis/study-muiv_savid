"""Строим точечный график без зависимости от окна приложения."""

import pandas
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullLocator
from PIL import Image

import config
import schema
from charts import scatter_styles as style
from styles import theme


def prepare_pairs(table, x_axis, y_axis):
    """Отбираем строки, в которых заполнены обе координаты."""
    coordinates = table[[x_axis, y_axis]].dropna()
    return coordinates.iloc[:, 0], coordinates.iloc[:, 1]


def format_tick(value, position):
    """Разделяем разряды чисел пробелами и убираем лишние нули."""
    if value == 0:
        return "0"
    if abs(value) < 1e-5:
        return f"{value:.6g}".replace(".", ",")
    return f"{value:,.6f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def render_chart(table, x_axis, y_axis, width, height, *, color=None):
    """Строим график и возвращаем его изображение для холста и сохранения."""
    horizontal, vertical = prepare_pairs(table, x_axis, y_axis)
    if horizontal.empty:
        return None

    figure, axes = create_plot(width, height)
    options = style.SCATTER_STYLE.copy()
    if color is not None:
        options["color"] = color
    axes.scatter(horizontal, vertical, marker=config.SCATTER_MARKER, **options)
    scale_note = configure_scales(axes, horizontal, vertical)
    add_titles(figure, x_axis, y_axis, scale_note, height)
    return finish_plot(figure, axes, width, height)


def create_plot(width, height):
    figure = Figure(
        figsize=(width / style.CHART_DPI, height / style.CHART_DPI),
        dpi=style.CHART_DPI,
        facecolor=theme.CHART_BACKGROUND,
    )
    FigureCanvasAgg(figure)
    axes = figure.add_subplot(facecolor=theme.CHART_BACKGROUND)
    for position, spine in axes.spines.items():
        spine.set_visible(position in style.VISIBLE_SPINES)
        spine.set_color(style.AXIS_COLOR)
        spine.set_linewidth(style.LINE_WIDTH)
    axes.tick_params(**style.TICK_STYLE)
    axes.tick_params(axis="x", pad=style.HORIZONTAL_TICK_PADDING)
    axes.set_axisbelow(True)
    axes.grid(axis="y", color=style.GRID_COLOR, linewidth=style.LINE_WIDTH)
    axes.margins(*style.CHART_MARGINS)

    return figure, axes


def space_tick_labels(axis, renderer):
    """После компоновки скрываем тесные подписи, сохраняя деления и сетку."""
    lower, upper = sorted(axis.get_view_interval())
    # Обновляем позиции подписей после изменения размеров области построения.
    axis.get_tightbbox(renderer)
    labels = [
        tick.label1
        for tick in axis.get_major_ticks()
        if lower <= tick.get_loc() <= upper and tick.label1.get_visible()
    ]
    bounds = [label.get_window_extent(renderer).padded(2) for label in labels]
    if len(labels) < 2:
        return
    for step in range(1, len(labels) + 1):
        if all(
            not bounds[index].overlaps(bounds[index - step])
            for index in range(step, len(labels), step)
        ):
            for index, label in enumerate(labels):
                if index % step:
                    label.set_visible(False)
            break


def fit_vertical_label(axes, renderer, height):
    """На низком холсте размещаем длинную подпись под заголовком графика."""
    label = axes.yaxis.label
    available_top = height - style.CHART_HEADER_HEIGHT
    bounds = label.get_window_extent(renderer)
    if bounds.y1 <= available_top:
        return
    available_height = available_top - 12
    if bounds.height > available_height > 0:
        label.set_fontsize(label.get_fontsize() * available_height / bounds.height)
    label.set_y(
        (available_top - min(bounds.height, available_height) / 2 - axes.bbox.y0) / axes.bbox.height
    )


def finish_plot(figure, axes, width, height):
    canvas = figure.canvas
    layout_top = 1 - style.CHART_HEADER_HEIGHT / height
    figure.tight_layout(rect=(*style.CHART_LAYOUT_BOUNDS, layout_top))
    # Учитываем ширину подписей делений, когда они выходят за поля макета.
    bounds = axes.get_position()
    left = max(bounds.x0, style.PLOT_LEFT / width)
    right = min(bounds.x1, 1 - style.PLOT_RIGHT / width)
    bottom = max(bounds.y0, style.PLOT_BOTTOM / height) if axes.axison else bounds.y0
    top = min(bounds.y1, 1 - style.PLOT_TOP / height)
    if left < right and bottom < top:
        axes.set_position((left, bottom, right - left, top - bottom))
    if axes.axison:
        renderer = canvas.get_renderer()
        space_tick_labels(axes.xaxis, renderer)
        space_tick_labels(axes.yaxis, renderer)
        fit_vertical_label(axes, renderer, height)
    canvas.draw()
    image = Image.frombytes("RGBA", canvas.get_width_height(), canvas.buffer_rgba().tobytes())
    # У Matplotlib начало координат внизу, у слоя пометок вверху.
    bounds = axes.bbox
    image.info["plot_box"] = (
        round(bounds.x0),
        image.height - round(bounds.y1),
        round(bounds.x1),
        image.height - round(bounds.y0),
    )
    return image


def configure_scales(axes, horizontal, vertical):
    """Настраиваем шкалы и подписи для каждой координаты."""
    scale_note = ""
    for axis, values in ((axes.xaxis, horizontal), (axes.yaxis, vertical)):
        logarithmic = (
            values.name in schema.LOGARITHMIC_COLUMNS
            and horizontal.name != vertical.name
            and values.min() > 0
            and values.max() / values.min() >= 100
        )
        if logarithmic:
            if axis is axes.xaxis:
                axes.set_xscale("log")
            if axis is axes.yaxis:
                axes.set_yscale("log")
            axis.set_major_locator(LogLocator(base=10))
            axis.set_minor_locator(NullLocator())
            scale_note = "Логарифмическая шкала сумм"
        if not logarithmic:
            integer_ticks = pandas.api.types.is_integer_dtype(values)
            intervals = 6
            if axis is axes.xaxis:
                spacing = style.SHORT_TICK_SPACING
                if values.abs().max() >= 10000:
                    spacing = style.LONG_TICK_SPACING
                intervals = max(
                    3, min(style.MAX_HORIZONTAL_INTERVALS, int(axes.bbox.width / spacing))
                )
            axis.set_major_locator(MaxNLocator(nbins=intervals, integer=integer_ticks))
        axis.set_major_formatter(FuncFormatter(format_tick))
        for tick_label in axis.get_ticklabels():
            tick_label.set_fontfamily(style.CHART_FONT)
        axis.labelpad = style.VERTICAL_LABEL_PADDING
        if axis is axes.xaxis:
            axis.labelpad = style.HORIZONTAL_LABEL_PADDING
        axis.set_label_text(values.name, **style.AXIS_LABEL_STYLE)

    return scale_note


def add_titles(figure, x_axis, y_axis, scale_note, height):
    """Подписываем график и указываем тип шкалы."""
    horizontal_label = schema.COLUMN_LABELS.get(x_axis, x_axis)
    vertical_label = schema.COLUMN_LABELS.get(y_axis, y_axis)
    title = vertical_label
    if x_axis != y_axis:
        title = f"{vertical_label} и {horizontal_label.lower()}"
    heading(figure, title, "Точечный график", scale_note, height)


def heading(figure, title, kind, scale_note, height):
    text_inset = style.CHART_TEXT_INSET / figure.bbox.width
    title_position = 1 - style.CHART_TITLE_TOP / height
    note_position = 1 - style.CHART_NOTE_TOP / height
    caption = figure.text(text_inset, title_position, title, **style.CHART_TITLE_STYLE)
    available = figure.bbox.width - 2 * style.CHART_TEXT_INSET
    length = caption.get_window_extent(figure.canvas.get_renderer()).width
    if length > available > 0:
        caption.set_fontsize(caption.get_fontsize() * available / length)
    figure.text(text_inset, note_position, kind, **style.CHART_NOTE_STYLE)
    figure.text(1 - text_inset, note_position, scale_note, ha="right", **style.CHART_NOTE_STYLE)
