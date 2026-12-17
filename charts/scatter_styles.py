"""Задаём оформление холста, осей и точек графика."""

from matplotlib import font_manager

from styles import theme

CHART_DPI = 100
POINTS_PER_PIXEL = 72 / CHART_DPI
AVAILABLE_FONTS = set(font_manager.get_font_names())
CHART_FONT = next(
    family
    for family in (theme.FONT_FAMILY, "Liberation Sans", "DejaVu Sans")
    if family in AVAILABLE_FONTS
)
LINE_WIDTH = POINTS_PER_PIXEL
SCATTER_STYLE = {"s": (12.8 * POINTS_PER_PIXEL) ** 2, "color": "#357DDA", "linewidths": 0}
VISIBLE_SPINES = ("left", "bottom")
AXIS_COLOR = "#9BA5B3"
GRID_COLOR = "#E4E7EC"
TICK_STYLE = {"length": 0, "pad": 10, "colors": "#616771", "labelsize": 16 * POINTS_PER_PIXEL}
AXIS_LABEL_STYLE = {
    "family": CHART_FONT,
    "fontsize": 19 * POINTS_PER_PIXEL,
    "weight": "bold",
    "color": "#232528",
}
HORIZONTAL_LABEL_PADDING = 15
VERTICAL_LABEL_PADDING = 12
HORIZONTAL_TICK_PADDING = 12
SHORT_TICK_SPACING = 80
LONG_TICK_SPACING = 135
MAX_HORIZONTAL_INTERVALS = 11
CHART_MARGINS = (0.035, 0.075)
CHART_TITLE_STYLE = {
    "va": "top",
    "family": CHART_FONT,
    "fontsize": 28 * POINTS_PER_PIXEL,
    "weight": "bold",
    "color": "#232528",
}
CHART_NOTE_STYLE = {
    "va": "top",
    "family": CHART_FONT,
    "fontsize": 17 * POINTS_PER_PIXEL,
    "color": "#616771",
}
CHART_TEXT_INSET = 35
CHART_TITLE_TOP = 30
CHART_NOTE_TOP = 68
CHART_HEADER_HEIGHT = 96
CHART_LAYOUT_BOUNDS = (0.015, 0, 0.975)
PLOT_BOTTOM = 90
PLOT_RIGHT = 47
PLOT_TOP = 112
PLOT_LEFT = 109
