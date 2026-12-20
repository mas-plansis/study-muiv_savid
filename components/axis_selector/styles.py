"""Оформляем выбор признаков по осям."""

from dataclasses import replace

from components.button.styles import ButtonStyle
from styles import theme

SELECTION_BACKGROUND = "#384F6B"
COLUMN_TEXT = "#E1E2E4"
AXIS_HEADING_FONT = (theme.FONT_FAMILY, -19, "bold")
COLUMN_FONT_SIZE = 18
MINIMUM_BUTTON_WIDTH = 160

CHOICES_PADDING = {"X": (9, 12), "Y": (9, 10)}
CHOICES_TOP = 13
EXPANDED_BUTTON_HEIGHT = 43
HORIZONTAL_BUTTON_GAP = 5
HORIZONTAL_BUTTON_PADDING = 10
VERTICAL_BUTTON_PADDING = (7, 6)
COLUMN_DIVIDER_HEIGHT = 36
COLUMN_DIVIDER_COLOR = "#505054"
AXIS_ICON_SPACING = 11
AXIS_ICON_PADDING = {"X": 21, "Y": 19}
COLUMN_ICON_INSET = 25
CHECKMARK_INSET = 28
COLUMN_TEXT_OFFSET = 21
COLUMN_INSET_DIVISOR = 10
ICON_HALF_WIDTH = 12
CAPTION_GAP = 7

CHECKMARK_INSET_DIVISOR = 8

# Ширину кнопки признака определяет родительская панель.
COLUMN_BUTTON = ButtonStyle(
    width=MINIMUM_BUTTON_WIDTH,
    height=48,
    normal=theme.PANEL_BACKGROUND,
    hover="#404145",
    pressed="#252E39",
    font=(theme.FONT_FAMILY, -COLUMN_FONT_SIZE),
    text=COLUMN_TEXT,
    icon="column",
)
SELECTED_COLUMN_BUTTON = replace(
    COLUMN_BUTTON,
    normal=SELECTION_BACKGROUND,
    hover="#456383",
    pressed="#293F59",
    font=(*COLUMN_BUTTON.font, "bold"),
    text=theme.WHITE_TEXT,
    icon="column-selected",
)
