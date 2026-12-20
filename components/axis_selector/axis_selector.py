"""Показываем доступные признаки и отмечаем выбор для одной оси."""

import tkinter
from functools import partial
from tkinter import font

from components.button import ActionButton
from components.common import icon_label, label, load_icon
from components.scrollbar import Scrollbar
from components.tooltip import Tooltip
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
        panel = tkinter.Frame(self, bg=theme.PANEL_BACKGROUND)
        panel.pack(
            fill="both",
            expand=True,
            padx=styles.CHOICES_PADDING[axis],
            pady=8 if expanded else (styles.CHOICES_TOP, 0),
        )
        choices = self.vertical_list(panel) if axis == "Y" else panel
        for column_index in range(len(column_names)):
            column_name = column_names[column_index]
            button = ActionButton(
                choices, partial(on_select, axis, column_name), style=styles.COLUMN_BUTTON
            )
            if expanded:
                button.configure(height=styles.EXPANDED_BUTTON_HEIGHT)
            if axis == "Y":
                button.pack(fill="x", pady=3 if expanded else styles.VERTICAL_BUTTON_PADDING)
                self.bind_wheel(button)
                button.bind("<FocusIn>", self.reveal_button, add="+")
            elif expanded:
                row, col = divmod(column_index, 3)
                choices.columnconfigure(col, weight=1, uniform="columns")
                button.grid(row=row, column=col, sticky="ew", padx=5, pady=3)
            else:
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
            self.buttons[column_name] = button
            button.bind("<Configure>", partial(self.draw_button, column_name))

        self.update_dividers()

    def vertical_list(self, panel: tkinter.Frame) -> tkinter.Frame:
        """Оставляем заголовок и сведения о файле вне прокручиваемого списка."""
        self.viewport = tkinter.Canvas(
            panel, bg=theme.PANEL_BACKGROUND, highlightthickness=0, width=1, height=1
        )
        self.scrollbar = Scrollbar(panel, self.viewport)
        self.viewport.pack(side="left", fill="both", expand=True)
        choices = tkinter.Frame(self.viewport, bg=theme.PANEL_BACKGROUND)
        item = self.viewport.create_window(0, 0, window=choices, anchor="nw")

        def fit_list(event: tkinter.Event) -> None:
            """Показываем полосу только при нехватке места по высоте."""
            height = choices.winfo_reqheight()
            available = self.viewport.winfo_height()
            width = self.viewport.winfo_width()
            self.viewport.itemconfigure(item, width=width)
            self.viewport.configure(scrollregion=(0, 0, width, max(height, available)))
            if height > available:
                if not self.scrollbar.winfo_manager():
                    self.scrollbar.pack(side="right", fill="y", before=self.viewport)
            else:
                self.scrollbar.pack_forget()
                self.viewport.yview_moveto(0)

        for widget in (self.viewport, choices):
            self.bind_wheel(widget)
            widget.bind("<Configure>", fit_list)
        return choices

    def bind_wheel(self, widget: tkinter.Widget) -> None:
        """Обрабатываем колесо только в списке оси Y."""
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(event, self.scrollbar.wheel)

    def reveal_button(self, event: tkinter.Event) -> None:
        """При переходе клавишей Tab показываем кнопку целиком."""
        button = event.widget
        top = button.winfo_y()
        bottom = top + button.winfo_height()
        start = self.viewport.canvasy(0)
        height = self.viewport.winfo_height()
        total = button.master.winfo_height()
        if top < start:
            self.viewport.yview_moveto(top / total)
        elif bottom > start + height:
            self.viewport.yview_moveto((bottom - height) / total)

    def attach_tooltips(self, tooltip: Tooltip) -> None:
        """Показываем полное имя только у сокращённых подписей."""

        def on_enter(event: tkinter.Event, name: str) -> None:
            if event.widget.shortened:
                tooltip.schedule(event.widget, name)

        for name, button in self.buttons.items():
            button.shortened = False
            button.bind("<Enter>", partial(on_enter, name=name), add="+")
            for event in ("<Leave>", "<Unmap>", "<Configure>"):
                button.bind(event, tooltip.hide, add="+")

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
        available_width = (
            width - caption_start - check_inset - styles.ICON_HALF_WIDTH - styles.CAPTION_GAP
        )
        button.caption_font = font.Font(root=button, font=button.style.font)
        # Длина надписи зависит от шрифта, при выборе он становится полужирным.
        caption = column_name
        button.shortened = button.caption_font.measure(caption) > available_width
        if button.shortened:
            low, high = 0, len(column_name)
            while low < high:
                middle = (low + high + 1) // 2
                if button.caption_font.measure(column_name[:middle] + "...") <= available_width:
                    low = middle
                else:
                    high = middle - 1
            caption = column_name[:low] + "..."
        icon = button.style.icon
        if column_name in self.categorical:
            icon = "category-selected" if selected else "category"
        button.create_image(inset, center, image=self.icons[icon])
        button.create_text(
            caption_start,
            center,
            anchor="w",
            text=caption,
            fill=button.style.text,
            font=button.caption_font,
        )
        if selected:
            button.create_image(width - check_inset, center, image=self.icons["check"])
