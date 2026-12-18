"""Показываем доступные признаки и отмечаем выбор для одной оси."""

import tkinter
from functools import partial
from tkinter import font

from components.button import ActionButton
from components.common import icon_label, label, load_icon
from styles import layout, theme

from . import styles


class AxisSelector(tkinter.Frame):
    def __init__(
        self,
        parent,
        axis,
        column_names,
        selected_column,
        on_select,
        *,
        expanded=False,
        categorical=(),
    ):
        super().__init__(parent, bg=theme.PANEL_BACKGROUND)
        self.selected_column = selected_column
        self.buttons = {}
        icon_names = (styles.COLUMN_BUTTON.icon, styles.SELECTED_COLUMN_BUTTON.icon, "check")
        self.icons = {name: load_icon(self, name) for name in icon_names}
        self.categorical = categorical
        if categorical:
            for name in ("category", "category-selected"):
                self.icons[name] = load_icon(self, name)
        self.dividers = {}
        self.build_heading(axis)
        choices = tkinter.Frame(self, bg=theme.PANEL_BACKGROUND)
        choices.pack(
            fill="both",
            expand=True,
            padx=styles.CHOICES_PADDING[axis],
            pady=8 if expanded else (styles.CHOICES_TOP, 0),
        )
        for column_index in range(len(column_names)):
            column_name = column_names[column_index]
            button = ActionButton(
                choices, partial(on_select, axis, column_name), style=styles.COLUMN_BUTTON
            )
            if expanded:
                # На низком экране равномерно уменьшаем высоту строк.
                columns = 3 if axis == "X" else 1
                row, col = divmod(column_index, columns)
                choices.columnconfigure(col, weight=1, uniform="columns")
                choices.rowconfigure(row, weight=1, uniform="rows")
                button.configure(height=42)
                button.grid(
                    row=row, column=col, sticky="nsew", padx=5 if axis == "X" else 0, pady=3
                )
            elif axis == "X":
                choices.columnconfigure(column_index, weight=1, uniform="columns")
                button.grid(
                    row=0,
                    column=column_index,
                    sticky="ew",
                    padx=styles.HORIZONTAL_BUTTON_GAP,
                    pady=styles.HORIZONTAL_BUTTON_PADDING,
                )
                if column_index:
                    divider = tkinter.Frame(
                        choices,
                        bg=styles.COLUMN_DIVIDER_COLOR,
                        width=1,
                        height=styles.COLUMN_DIVIDER_HEIGHT,
                    )
                    self.dividers[column_index] = divider
            elif axis == "Y":
                button.pack(fill="x", pady=styles.VERTICAL_BUTTON_PADDING)
            self.buttons[column_name] = button
            button.bind("<Configure>", partial(self.draw_button, column_name))

        self.update_dividers()

    def update_dividers(self):
        """Показываем разделители между соседними невыбранными полями."""
        names = list(self.buttons)
        for index, divider in self.dividers.items():
            if self.selected_column in names[index - 1 : index + 1]:
                divider.grid_remove()
                continue
            divider.grid(row=0, column=index, sticky="w")

    def build_heading(self, axis):
        heading = tkinter.Frame(self, bg=theme.PANEL_BACKGROUND, height=layout.PANEL_HEADING_HEIGHT)
        heading.pack(fill="x")
        heading.pack_propagate(False)
        tkinter.Frame(heading, height=1, bg=theme.DIVIDER_COLOR).pack(side="bottom", fill="x")
        icon_label(heading, f"axis-{axis.lower()}").pack(
            side="left", padx=(styles.AXIS_ICON_PADDING[axis], styles.AXIS_ICON_SPACING)
        )
        label(heading, f"Ось {axis}", styles.AXIS_HEADING_FONT).pack(side="left")

    def select(self, column_name):
        """Перерисовываем только предыдущую и новую кнопки."""
        if self.selected_column == column_name:
            return
        previous_column = self.selected_column
        self.selected_column = column_name
        self.update_dividers()
        self.draw_button(previous_column)
        self.draw_button(column_name)

    def draw_button(self, column_name, event=None):
        button = self.buttons[column_name]
        selected = column_name == self.selected_column
        width = button.winfo_width()
        height = button.winfo_height()
        center = height // 2
        button.delete("all")
        button.style = styles.COLUMN_BUTTON
        if selected:
            button.style = styles.SELECTED_COLUMN_BUTTON
        button.refresh()
        # На узких кнопках оставляем место для отметки выбора.
        inset = min(styles.COLUMN_ICON_INSET, width // styles.COLUMN_INSET_DIVISOR)
        caption_start = inset + styles.COLUMN_TEXT_OFFSET
        check_inset = min(styles.CHECKMARK_INSET, width // styles.CHECKMARK_INSET_DIVISOR)
        available_width = width - caption_start - check_inset - styles.ICON_HALF_WIDTH
        button.caption_font = font.Font(root=button, font=button.style.font)
        size = abs(button.style.font[1])
        while (
            size > styles.MINIMUM_COLUMN_FONT_SIZE
            and button.caption_font.measure(column_name) > available_width
        ):
            size -= 1
            button.caption_font.configure(size=-size)
        icon = button.style.icon
        if column_name in self.categorical:
            icon = "category-selected" if selected else "category"
        button.create_image(inset, center, image=self.icons[icon])
        button.create_text(
            caption_start,
            center,
            anchor="w",
            text=column_name,
            fill=button.style.text,
            font=button.caption_font,
        )
        if selected:
            button.create_image(width - check_inset, center, image=self.icons["check"])
