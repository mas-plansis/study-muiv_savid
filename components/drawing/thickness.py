"""Настраиваем толщину карандаша ползунком и точным вводом."""

import re
import tkinter
from dataclasses import replace
from decimal import Decimal

import config
from components.button import ActionButton
from components.common import label
from styles import theme

from . import styles


class ThicknessControl(tkinter.Frame):
    padding = 10

    def __init__(self, parent, on_change=None):
        super().__init__(parent, bg=theme.PANEL_BACKGROUND)
        self.on_change = on_change
        self.minimum = Decimal(str(config.PENCIL_MIN_THICKNESS))
        self.maximum = Decimal(str(config.PENCIL_MAX_THICKNESS))
        self.step = Decimal(str(config.PENCIL_THICKNESS_STEP))
        self.value = Decimal(str(config.PENCIL_THICKNESS))
        if (
            self.step <= 0
            or not 1 <= self.minimum <= self.value <= self.maximum
            or (self.maximum - self.minimum) % self.step
            or (self.value - self.minimum) % self.step
        ):
            raise ValueError("Проверьте диапазон, шаг и начальную толщину карандаша в config.py.")
        self.confirmed = self.value
        self.steps = int((self.maximum - self.minimum) / self.step)
        self.slider = tkinter.Canvas(
            self,
            width=150,
            height=32,
            bg=theme.PANEL_BACKGROUND,
            highlightthickness=0,
            takefocus=True,
            cursor="hand2",
        )
        self.slider.pack(side="left", padx=(0, 8))
        self.text = tkinter.StringVar(self, value=str(self.value))
        self.entry = tkinter.Entry(
            self,
            textvariable=self.text,
            width=max(3, len(str(self.minimum + self.steps * self.step)) + 1),
            justify="center",
            relief="flat",
            bg=theme.WINDOW_BACKGROUND,
            fg=theme.PRIMARY_TEXT,
            insertbackground=theme.PRIMARY_TEXT,
            font=theme.BODY_FONT,
            highlightthickness=1,
            highlightbackground=theme.DIVIDER_COLOR,
            highlightcolor=theme.ACCENT_COLOR,
        )
        self.entry.pack(side="left", ipady=4)
        label(self, "пкс", color=theme.SECONDARY_TEXT).pack(side="left", padx=(6, 0))
        self.text.trace_add("write", self.edit)
        self.entry.bind("<FocusOut>", self.commit)
        for event in ("<Configure>", "<FocusIn>", "<FocusOut>"):
            self.slider.bind(event, self.redraw)
        self.slider.bind("<ButtonPress-1>", self.drag)
        self.slider.bind("<B1-Motion>", self.drag)
        for widget in (self.entry, self.slider):
            widget.bind("<Up>", lambda event: self.set_value(self.value + self.step))
            widget.bind("<Down>", lambda event: self.set_value(self.value - self.step))
        self.slider.bind("<Right>", lambda event: self.set_value(self.value + self.step))
        self.slider.bind("<Left>", lambda event: self.set_value(self.value - self.step))
        self.slider.bind("<Home>", lambda event: self.set_value(self.minimum))
        self.slider.bind("<End>", lambda event: self.set_value(self.maximum))

    def edit(self, *args):
        raw = self.text.get().strip().replace(",", ".")
        if re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", raw):
            number = Decimal(raw)
            if self.minimum <= number <= self.maximum and not (number - self.minimum) % self.step:
                self.value = number
                self.entry.configure(fg=theme.PRIMARY_TEXT)
                self.redraw()
                if self.on_change:
                    self.on_change()
                return
        # При вводе 17 первая цифра ещё не означает выбор толщины 1.
        self.value = self.confirmed
        self.redraw()
        if self.on_change:
            self.on_change()
        self.entry.configure(fg="#FFA795")

    def commit(self, event=None):
        self.set_value(self.value)

    def set_value(self, number):
        bounded = min(self.maximum, max(self.minimum, Decimal(str(number))))
        index = round((bounded - self.minimum) / self.step)
        self.confirmed = self.minimum + index * self.step
        self.text.set(format(self.confirmed.normalize(), "f"))

    def drag(self, event):
        if event.type == tkinter.EventType.ButtonPress:
            self.slider.focus_set()
        length = max(1, self.slider.winfo_width() - 2 * self.padding)
        fraction = (event.x - self.padding) / length
        self.set_value(self.minimum + round(fraction * self.steps) * self.step)

    def redraw(self, event=None):
        canvas = self.slider
        right = canvas.winfo_width() - self.padding
        if right <= self.padding:
            return
        fraction = (self.value - self.minimum) / (self.maximum - self.minimum) if self.steps else 0
        center = self.padding + round(fraction * (right - self.padding))
        canvas.delete("all")
        canvas.create_line(
            self.padding, 16, right, 16, width=4, capstyle="round", fill=theme.SCROLL_THUMB
        )
        canvas.create_line(
            self.padding, 16, center, 16, width=4, capstyle="round", fill=theme.ACCENT_COLOR
        )
        canvas.create_oval(
            center - 7,
            9,
            center + 7,
            23,
            fill=theme.ACCENT_COLOR,
            outline=theme.WHITE_TEXT if canvas.focus_get() == canvas else theme.ACCENT_COLOR,
            tags="thumb",
        )


class ThicknessSelector(ActionButton):
    """Показываем образец штриха и раскрываем настройки под кнопкой."""

    def __init__(self, parent):
        style = replace(
            styles.TOOL,
            width=144,
            disabled=theme.DISABLED_BACKGROUND,
            height=34,
            normal=theme.WINDOW_BACKGROUND,
            border=theme.DIVIDER_COLOR,
        )
        super().__init__(parent, self.toggle, style)
        self.window = self.winfo_toplevel()
        # В Tk Aqua наложенный Frame оставляет следы на границе холста.
        self.popup = tkinter.Toplevel(self.window, bg=theme.DIVIDER_COLOR, bd=1)
        self.popup.title("Толщина карандаша")
        self.popup.withdraw()
        self.popup.overrideredirect(True)
        # В Aqua при возврате фокуса transient может снова показать скрытую панель.
        if self.tk.call("tk", "windowingsystem") != "aqua":
            self.popup.transient(self.window)
        self.control = ThicknessControl(self.popup, self.preview)
        self.control.configure(padx=14, pady=12)
        self.control.pack()
        self.control.slider.bind("<ButtonRelease-1>", self.release_slider)
        self.create_line(16, 17, 40, 17, capstyle="round", fill=theme.PRIMARY_TEXT, tags="sample")
        self.create_text(83, 17, font=theme.BODY_FONT, fill=theme.PRIMARY_TEXT, tags="value")
        self.create_line(119, 14, 125, 20, 131, 14, width=2, fill=theme.PRIMARY_TEXT, tags="arrow")
        for tag in ("sample", "value", "arrow"):
            self.itemconfigure(tag, disabledfill=theme.DISABLED_TEXT)
        self.preview()
        self.bind("<Down>", self.toggle)
        self.bind("<Unmap>", self.close, add="+")
        self.popup.bind("<Escape>", self.close)
        self.popup.bind("<Return>", self.close)
        self.popup.bind("<FocusOut>", self.focus_out)
        self.window.bind("<ButtonPress-1>", self.outside, add="+")
        self.window.bind("<Configure>", self.reposition, add="+")

    def release_slider(self, event):
        # Сначала Tk завершает перетаскивание и освобождает мышь.
        self.after_idle(self.close)

    def reposition(self, event=None):
        if event is not None and (
            event.widget is not self.window or not self.popup.winfo_ismapped()
        ):
            return
        left = self.winfo_rootx() + self.winfo_width() - self.popup.winfo_reqwidth()
        top = self.winfo_rooty() + self.winfo_height() + 6
        self.popup.geometry(f"+{left}+{top}")

    def preview(self):
        value = self.control.value
        self.itemconfigure("sample", width=min(22, float(value)))
        self.itemconfigure("value", text=f"{value.normalize():f} пкс")

    def toggle(self, event=None):
        if str(self["state"]) == "disabled":
            return
        if self.popup.winfo_ismapped():
            self.close()
            return
        self.opening_value = self.control.value
        self.coords("arrow", 119, 20, 125, 14, 131, 20)
        self.popup.update_idletasks()
        self.reposition()
        self.popup.deiconify()
        self.popup.lift()
        self.control.entry.focus_set()
        self.control.entry.selection_range(0, "end")

    def close(self, event=None):
        if self.popup.state() == "withdrawn":
            return
        if event is not None and event.keysym == "Escape":
            self.control.set_value(self.opening_value)
        else:
            self.control.commit()
        restore_focus = self.focus_get() in (self.control.entry, self.control.slider)
        self.popup.withdraw()
        if self.tk.call("tk", "windowingsystem") == "aqua":
            self.hide_mac_panel()
        self.coords("arrow", 119, 14, 125, 20, 131, 14)
        if restore_focus:
            self.focus_set()

    def hide_mac_panel(self) -> None:
        """Скрываем панель, если AppKit ещё показывает её после withdraw."""
        try:
            from AppKit import NSApplication
        except ImportError:
            return
        for panel in NSApplication.sharedApplication().windows():
            if panel.title() == self.popup.title() and panel.isVisible():
                panel.orderOut_(None)

    def outside(self, event):
        if event.widget is not self:
            self.close()

    def focus_out(self, event):
        if event.widget is self.popup:
            self.after_idle(self.check_focus)

    def check_focus(self):
        if self.popup.winfo_ismapped() and self.popup.focus_displayof() is None:
            self.close()
