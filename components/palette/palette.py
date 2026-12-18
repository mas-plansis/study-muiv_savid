"""Выбираем палитру по названию и образцу цветов."""

import tkinter
from tkinter import ttk

from matplotlib import colormaps
from matplotlib.colors import to_hex

import config
from components.button import ActionButton
from components.common import label
from styles import theme

from .styles import BUTTON, ROW, SELECTED, VISIBLE, WIDTH


def swatch(canvas, left, center_y, name):
    for color_index, level in enumerate((0.12, 0.32, 0.52, 0.72, 0.92)):
        color = to_hex(colormaps[name](level))
        canvas.create_rectangle(
            left + color_index * 21,
            center_y - 11,
            left + color_index * 21 + 21,
            center_y + 11,
            fill=color,
            outline="",
        )


class PaletteSelector(tkinter.Frame):
    def __init__(self, parent, on_change):
        super().__init__(parent, bg=theme.PANEL_BACKGROUND)
        self.on_change = on_change
        self.value = config.DEFAULT_PALETTE
        self.button = ActionButton(self, self.toggle, BUTTON)
        self.button.pack(side="right")
        self.caption = label(self, "Палитра графика", color=theme.ACCENT_COLOR)
        self.caption.pack(side="right", padx=14)
        parent.bind("<Configure>", self.adapt_width, add="+")
        self.button.bind("<Down>", self.toggle)
        self.draw_button()
        self.window = self.winfo_toplevel()
        # Отдельное окно исключает остатки меню поверх холста при закрытии в Tk Aqua.
        self.popup = tkinter.Toplevel(self.window, bg=theme.DIVIDER_COLOR, bd=1)
        self.popup.withdraw()
        self.popup.overrideredirect(True)
        self.popup.transient(self.window)
        self.listing = tkinter.Canvas(
            self.popup,
            width=WIDTH,
            height=ROW * VISIBLE,
            bg="#292C31",
            highlightthickness=0,
            yscrollincrement=ROW,
            scrollregion=(0, 0, WIDTH, len(config.PALETTES) * ROW),
        )
        scroll = ttk.Scrollbar(self.popup, command=self.listing.yview)
        scroll.pack(side="right", fill="y")
        self.listing.configure(yscrollcommand=scroll.set)
        self.listing.pack(side="left")
        for palette_index, name in enumerate(config.PALETTES):
            center = palette_index * ROW + ROW // 2
            swatch(self.listing, 10, center, name)
            self.listing.create_text(
                131, center, anchor="w", text=name, font=theme.BODY_FONT, fill=theme.PRIMARY_TEXT
            )
        self.listing.bind("<Button-1>", self.choose_row)
        self.listing.bind("<Motion>", self.hover)
        self.listing.bind("<MouseWheel>", self.wheel)
        for key in ("Button-4", "Button-5"):
            self.listing.bind(f"<{key}>", self.wheel)
        self.listing.bind("<Key>", self.key)
        self.window.bind("<Button-1>", self.outside, add="+")
        self.window.bind("<Unmap>", self.hide_on_minimize, add="+")
        self.window.bind("<Configure>", self.reposition, add="+")
        self.popup.bind("<FocusOut>", self.focus_out, add="+")
        self.popup.bind("<Map>", self.arrow)
        self.popup.bind("<Unmap>", self.arrow)

    def adapt_width(self, event):
        if event.width < 1020:
            self.caption.pack_forget()
        elif not self.caption.winfo_manager():
            self.caption.pack(side="right", padx=14)

    def hide_on_minimize(self, event):
        if event.widget is self.window:
            self.close(restore_focus=False)

    def reposition(self, event=None):
        if event is not None and (
            event.widget is not self.window or not self.popup.winfo_ismapped()
        ):
            return
        popup_left = (
            self.button.winfo_rootx() + self.button.winfo_width() - self.popup.winfo_reqwidth()
        )
        popup_top = self.button.winfo_rooty() + self.button.winfo_height() + 6
        self.popup.geometry(f"+{popup_left}+{popup_top}")

    def focus_out(self, event):
        if event.widget is self.popup:
            self.popup.after_idle(self.check_focus)

    def check_focus(self):
        if self.popup.winfo_ismapped() and self.popup.focus_displayof() is None:
            self.close(restore_focus=False)

    def arrow(self, event):
        self.button.delete("arrow")
        offset = -3 if event.type == tkinter.EventType.Map else 3
        self.button.create_line(
            207,
            19 - offset,
            213,
            19 + offset,
            219,
            19 - offset,
            width=2,
            fill=theme.PRIMARY_TEXT,
            tags="arrow",
        )

    def draw_button(self):
        self.button.delete("all")
        self.button.refresh()
        swatch(self.button, 11, 19, self.value)
        self.button.create_text(
            125, 19, text=self.value, anchor="w", font=theme.BODY_FONT, fill=theme.PRIMARY_TEXT
        )
        self.button.create_line(
            207, 16, 213, 22, 219, 16, width=2, fill=theme.PRIMARY_TEXT, tags="arrow"
        )

    def toggle(self, event=None):
        if self.popup.winfo_ismapped():
            self.close()
            return
        self.popup.update_idletasks()
        self.reposition()
        self.popup.deiconify()
        self.popup.lift()
        self.listing.update_idletasks()
        self.listing.focus_set()
        self.index = config.PALETTES.index(self.value)
        self.listing.yview_moveto(
            min(self.index, len(config.PALETTES) - VISIBLE) / len(config.PALETTES)
        )
        self.listing.delete("check")
        self.listing.create_text(
            WIDTH - 18, self.index * ROW + ROW // 2, text="✓", fill=theme.ACCENT_COLOR, tags="check"
        )
        self.highlight(self.index)

    def close(self, restore_focus=True):
        if self.popup.state() == "withdrawn":
            return
        self.popup.withdraw()
        if restore_focus:
            self.button.focus_set()

    def outside(self, event):
        if event.widget is not self.button:
            self.close(restore_focus=False)

    def highlight(self, index):
        self.index = min(max(0, index), len(config.PALETTES) - 1)
        self.listing.delete("focus")
        top = self.index * ROW
        self.listing.create_rectangle(
            1, top, WIDTH - 1, top + ROW, fill=SELECTED, outline="", tags="focus"
        )
        self.listing.tag_lower("focus")

    def hover(self, event):
        self.highlight(int(self.listing.canvasy(event.y) // ROW))

    def wheel(self, event):
        up = event.num == 4 or event.delta > 0
        self.listing.yview_scroll(-1 if up else 1, "units")
        self.hover(event)
        return "break"

    def choose_row(self, event):
        self.hover(event)
        self.choose(self.index)

    def choose(self, index):
        self.close()
        name = config.PALETTES[index]
        if self.value != name:
            self.value = name
            self.draw_button()
            self.on_change()

    def key(self, event):
        key = event.keysym
        match key:
            case "Escape" | "Tab":
                self.close()
            case "space" | "Return":
                self.choose(self.index)
            case "Up" | "Down" | "Home" | "End":
                self.highlight(
                    {
                        "Up": self.index - 1,
                        "Down": self.index + 1,
                        "Home": 0,
                        "End": len(config.PALETTES) - 1,
                    }[key]
                )
                first = int(self.listing.canvasy(0) // ROW)
                if not first <= self.index < first + VISIBLE:
                    self.listing.yview_moveto(
                        (self.index if self.index < first else self.index - VISIBLE + 1)
                        / len(config.PALETTES)
                    )
        return "break"
