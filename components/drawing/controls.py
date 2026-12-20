"""Панель инструментов и настройки активного карандаша."""

import tkinter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from decimal import Decimal
from tkinter import colorchooser

import config
from components.button import ActionButton
from components.palette import PaletteSelector
from components.toolbar import Toolbar
from components.tooltip import Tooltip
from styles import theme

from . import styles
from .thickness import ThicknessSelector


def icon_button(parent: tkinter.Misc, name: str, action: Callable[[], object]) -> ActionButton:
    """Создаём кнопку с векторным значком."""
    button = ActionButton(parent, action, styles.TOOL)
    button.add_icon(name, 21, 19)
    return button


class DrawingControls(tkinter.Frame):
    """Показываем команды редактирования и настройки активного инструмента."""

    def __init__(
        self,
        window: tkinter.Tk,
        toolbar: Toolbar,
        palette: PaletteSelector,
        select_tool: Callable[[str], None],
        undo: Callable[[], object],
        redo: Callable[[], object],
        delete: Callable[[], object],
    ) -> None:
        super().__init__(window, width=styles.RAIL_WIDTH, bg=theme.PANEL_BACKGROUND)
        self.pack_propagate(False)
        self.palette = palette
        self.settings_tool = "palette"
        self.buttons = {}
        for name in ("pointer", "pencil", "eraser", "palette"):
            button = icon_button(self, name, lambda tool=name: select_tool(tool))
            button.pack(pady=7)
            self.buttons[name] = button

        tkinter.Frame(toolbar, width=1, height=32, bg=theme.DIVIDER_COLOR).pack(side="left")
        self.undo = icon_button(toolbar, "undo", undo)
        self.undo.pack(side="left", padx=(8, 2))

        self.redo = icon_button(toolbar, "redo", redo)
        self.redo.pack(side="left", padx=2)
        self.delete = icon_button(toolbar, "delete", delete)
        self.delete.pack(side="left", padx=2)
        self.redo.set_enabled(False)
        self.delete.set_enabled(False)
        self.color = config.PENCIL_COLOR
        self.settings = tkinter.Frame(toolbar, bg=theme.PANEL_BACKGROUND)
        self.swatch = ActionButton(
            self.settings,
            self.choose_color,
            replace(styles.TOOL, width=32, height=32, disabled=theme.DISABLED_TEXT),
        )
        self.swatch.pack(side="left")
        self.update_swatch()
        self.size_button = ThicknessSelector(self.settings)
        self.size_button.pack(side="left", padx=(12, 0))
        self.width_control = self.size_button.control
        self.tool_sizes = dict.fromkeys(("pencil", "eraser"), self.width_control.value)
        self.undo.set_enabled(False)
        self.dialog_open = False
        self.tooltip = Tooltip(window, self.popup_open)
        self.tooltip.attach(self.undo, "Назад")
        self.tooltip.attach(self.redo, "Вперёд")
        self.tooltip.attach(self.delete, "Удалить пометку")
        self.tooltip.attach(self.buttons["eraser"], "Ластик")
        self.tooltip.attach(self.buttons["pointer"], "Указатель")
        self.tooltip.attach(self.buttons["pencil"], "Карандаш")
        self.tooltip.attach(self.buttons["palette"], "Палитра графика")
        self.tooltip.attach(self.swatch, "Цвет карандаша")
        self.tooltip.attach(self.size_button, "Толщина инструмента")
        self.palette.attach_tooltip(self.tooltip)
        self.size_button.popup.bind("<Map>", self.tooltip.hide, add="+")

    def popup_open(self) -> bool:
        """Проверяем, мешает ли подсказка открытому диалогу."""
        return (
            self.dialog_open
            or self.palette.popup.winfo_ismapped()
            or self.size_button.popup.winfo_ismapped()
        )

    def select(self, name: str | None) -> None:
        """Подсвечиваем активную кнопку и показываем её настройки."""
        self.tooltip.hide()
        for tool, button in self.buttons.items():
            button.style = styles.SELECTED if name == tool else styles.TOOL
            button.refresh()
        self.size_button.close()
        drawing_enabled = name == "pencil"
        self.swatch.set_enabled(drawing_enabled)
        self.size_button.set_enabled(name in ("pencil", "eraser"))
        if self.settings_tool in self.tool_sizes:
            self.tool_sizes[self.settings_tool] = self.thickness
        if name in self.tool_sizes:
            self.width_control.set_value(self.tool_sizes[name])
        if name in ("palette", "pencil", "eraser"):
            self.settings_tool = name
        self.palette.button.set_enabled(self.settings_tool == "palette" and name is not None)
        if self.settings_tool == "palette":
            self.settings.pack_forget()
            self.palette.pack(side="right", padx=22)
        else:
            self.palette.pack_forget()
            self.settings.pack(side="right", padx=10)

    def update_swatch(self) -> None:
        """Отображаем выбранный цвет карандаша."""
        self.swatch.style = replace(
            self.swatch.style,
            normal=self.color,
            hover=self.color,
            pressed=self.color,
            border=theme.SECONDARY_TEXT,
            radius=4,
        )
        self.swatch.refresh()

    @contextmanager
    def suspend_tooltips(self) -> Iterator[None]:
        """Приостанавливаем подсказки на время диалога."""
        self.tooltip.hide()
        self.size_button.close()
        previous = self.dialog_open
        self.dialog_open = True
        try:
            yield
        finally:
            self.dialog_open = previous

    def choose_color(self) -> None:
        """Сохраняем новый цвет после подтверждения выбора."""
        if str(self.swatch["state"]) == "disabled":
            return
        with self.suspend_tooltips():
            _, color = colorchooser.askcolor(
                color=self.color, parent=self.winfo_toplevel(), title="Цвет карандаша"
            )
        if color:
            self.color = color
            self.update_swatch()

    @property
    def thickness(self) -> Decimal:
        """Возвращаем текущую толщину инструмента."""
        return self.width_control.value
