"""Вертикальная полоса прокрутки для списков САВИД."""

import tkinter

from styles import theme


class Scrollbar(tkinter.Canvas):
    def __init__(self, parent, target):
        super().__init__(parent, width=16, height=1, bg=target["bg"], highlightthickness=0)
        self.target = target
        self.first, self.last = 0.0, 1.0
        self.offset = None
        self.thumb = self.create_line(
            8,
            8,
            8,
            9,
            width=6,
            capstyle="round",
            fill=theme.SCROLL_THUMB,
            activefill=theme.ACCENT_COLOR,
        )
        self.bind("<Configure>", self.refresh)
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Unmap>", self.release)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind(event, self.wheel)
        target.configure(yscrollcommand=self.set)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.refresh()

    def refresh(self, event=None):
        track = max(0, self.winfo_height() - 8)
        visible = self.last - self.first
        if visible >= 1 or track <= 24:
            self.itemconfigure(self.thumb, state="hidden")
            self.offset = None
            return
        length = max(24, round(track * visible))
        self.travel = track - length
        self.top = 4 + round(self.travel * self.first / (1 - visible))
        self.bottom = self.top + length
        self.coords(self.thumb, 8, self.top + 3, 8, self.bottom - 3)
        self.itemconfigure(self.thumb, state="normal")

    def press(self, event):
        if self.itemcget(self.thumb, "state") == "hidden":
            return
        if self.top <= event.y <= self.bottom:
            self.offset = event.y - self.top
            self.itemconfigure(self.thumb, fill=theme.ACCENT_COLOR)
        else:
            self.target.yview_scroll(-1 if event.y < self.top else 1, "pages")

    def drag(self, event):
        if self.offset is None or not self.travel:
            return
        fraction = (event.y - self.offset - 4) / self.travel
        self.target.yview_moveto(max(0, min(1, fraction)) * (1 - self.last + self.first))

    def release(self, event):
        self.offset = None
        self.itemconfigure(self.thumb, fill=theme.SCROLL_THUMB)

    def wheel(self, event):
        self.target.yview_scroll(-1 if event.num == 4 or event.delta > 0 else 1, "units")
        return "break"
