"""Описываем оформление кнопок и их состояний."""

from dataclasses import dataclass

from styles import theme


@dataclass(frozen=True, kw_only=True)
class ButtonStyle:
    width: int
    height: int
    normal: str
    hover: str
    pressed: str
    font: tuple[str, int] | tuple[str, int, str]
    text: str
    icon: str
    border: str | None = None
    focus: str = theme.ACCENT_COLOR
    disabled: str = theme.DISABLED_BACKGROUND
    disabled_text: str = theme.DISABLED_TEXT
    radius: int = 6

    def colors(self, *, enabled: bool, hovered: bool, pressed: bool, focused: bool):
        """Определяем фон и обводку по текущему состоянию кнопки."""
        if not enabled:
            return self.disabled, self.disabled
        background = self.normal
        if hovered:
            background = self.hover
        if pressed:
            background = self.pressed
        if focused:
            return background, self.focus
        return background, self.border or background
