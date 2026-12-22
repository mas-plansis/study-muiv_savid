"""Показываем категории, которые не поместились рядом с круговой диаграммой."""

import tkinter
from tkinter import ttk

import pandas as pd
from matplotlib.colors import to_hex

from charts import visual
from styles import theme


def show_legend(parent: tkinter.Misc, counts: pd.Series, palette: str) -> tkinter.Toplevel:
    """Выводим все группы и частоты в том же порядке и цвете, что и секторы."""
    dialog = tkinter.Toplevel(parent)
    dialog.title(f"Все категории ({len(counts)})")
    dialog.transient(parent)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.minsize(320, 200)
    rows = tkinter.Text(
        dialog,
        width=48,
        height=16,
        wrap="word",
        padx=16,
        pady=10,
        spacing1=5,
        spacing3=5,
        font=theme.BODY_FONT,
        bg=theme.POPUP_BACKGROUND,
        fg=theme.PRIMARY_TEXT,
        relief="flat",
        highlightthickness=0,
    )
    scroll = ttk.Scrollbar(dialog, command=rows.yview)
    rows.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    rows.pack(expand=True, fill="both")
    colors = visual.category_colors(palette, len(counts))
    for (category, count), color in zip(counts.items(), colors, strict=True):
        shade = to_hex(color)
        rows.tag_configure(shade, foreground=shade)
        rows.insert("end", "■", (shade,))
        rows.insert("end", f"   {visual.category_label(category)}  ·  {count}\n")
    rows.configure(state="disabled")
    dialog.wait_visibility()
    dialog.grab_set()
    rows.focus_set()
    return dialog
