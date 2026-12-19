"""Показываем одну подсказку внутри окна, пока доступен инструмент."""

import tkinter

from styles import theme


class Tooltip:
    def __init__(self, window, blocked):
        self.window = window
        self.blocked = blocked
        self.timer = None
        # Отдельное окно исключает наложение подсказки на перерисованные кнопки Tk Aqua.
        self.popup = tkinter.Toplevel(window, takefocus=False)
        self.popup.withdraw()
        self.popup.overrideredirect(True)
        self.popup.transient(window)
        self.caption = tkinter.Label(
            self.popup,
            bg=theme.POPUP_BACKGROUND,
            fg=theme.PRIMARY_TEXT,
            font=(theme.FONT_FAMILY, -14),
            padx=10,
            pady=6,
            highlightthickness=1,
            highlightbackground=theme.DIVIDER_COLOR,
        )
        self.caption.pack()
        window.bind("<Configure>", self.window_changed, add="+")
        window.bind("<ButtonPress>", self.hide, add="+")
        window.bind("<FocusOut>", self.hide, add="+")
        window.bind("<Unmap>", self.hide, add="+")

    def window_changed(self, event):
        if event.widget is self.window:
            self.hide()

    def attach(self, widget, caption):
        widget.bind("<Enter>", lambda event: self.schedule(widget, caption), add="+")
        for event in ("<Leave>", "<ButtonPress>", "<KeyPress>", "<Unmap>"):
            widget.bind(event, self.hide, add="+")

    def schedule(self, widget, caption):
        self.hide()
        if not self.blocked():
            self.timer = self.window.after(500, self.show, widget, caption)

    def show(self, widget, caption):
        self.hide()
        if self.blocked() or self.window.grab_current() or not widget.winfo_viewable():
            return
        self.caption.configure(text=caption)
        width = self.caption.winfo_reqwidth()
        height = self.caption.winfo_reqheight()
        center = widget.winfo_rootx() - self.window.winfo_rootx() + widget.winfo_width() // 2
        left = min(center - width // 2, self.window.winfo_width() - width - 4)
        top = widget.winfo_rooty() - self.window.winfo_rooty() - height - 8
        screen_left = self.window.winfo_rootx() + max(4, left)
        screen_top = self.window.winfo_rooty() + max(0, top)
        self.popup.geometry(f"{width}x{height}+{screen_left}+{screen_top}")
        self.popup.deiconify()
        self.popup.lift()

    def hide(self, event=None):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        if self.popup.winfo_exists() and self.popup.state() != "withdrawn":
            self.popup.withdraw()
