"""Оформление инструментов рисования."""

from dataclasses import replace

from components.button.styles import ButtonStyle
from styles import theme

RAIL_WIDTH = 64
TOOL = ButtonStyle(
    width=42,
    height=38,
    normal=theme.PANEL_BACKGROUND,
    hover="#404854",
    pressed="#293F5B",
    font=theme.BODY_FONT,
    text=theme.PRIMARY_TEXT,
    icon="",
    disabled=theme.PANEL_BACKGROUND,
)
SELECTED = replace(TOOL, normal="#384F6B", hover="#384F6B", border=theme.ACCENT_COLOR)
