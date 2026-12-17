"""Задаём оформление панели инструментов и кнопки сохранения."""

from components.button.styles import ButtonStyle
from styles import theme

STATUS_PADDING = 20
SAVE_BUTTON_PADDING = 19
SAVE_BUTTON_FONT = (theme.FONT_FAMILY, -16, "bold")
SAVE_BUTTON = ButtonStyle(
    width=187,
    height=36,
    normal="#1464D8",
    hover="#2777ED",
    pressed="#104DA6",
    font=SAVE_BUTTON_FONT,
    text=theme.WHITE_TEXT,
    icon="download",
    border="#4185E7",
)
SAVE_ICON_LEFT = 25
SAVE_CAPTION_LEFT = 47
