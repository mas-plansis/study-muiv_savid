"""Создаём подписи и загружаем значки интерфейса."""

import tkinter

import config
from styles import theme


def label(parent, caption, font=theme.BODY_FONT, color=theme.PRIMARY_TEXT):
    return tkinter.Label(
        parent,
        text=caption,
        bg=parent["bg"],
        fg=color,
        font=font,
        anchor="w",
        padx=0,
        pady=0,
        borderwidth=0,
    )


def svg_image(parent, drawing, width=None):
    """Загружаем SVG средствами Tk или преобразуем его в памяти для Tk 8.6."""
    if tkinter.TkVersion >= 9:
        image_format = "svg"
        if width is not None:
            image_format = f"svg -scaletowidth {width}"
        return tkinter.PhotoImage(master=parent, data=drawing, format=image_format)

    from resvg_py import svg_to_bytes

    image_data = svg_to_bytes(svg_string=drawing, width=width, skip_system_fonts=True)
    return tkinter.PhotoImage(master=parent, data=image_data, format="png")


def load_icon(parent, name):
    """Загружаем векторный значок для текущего окна."""
    path = config.ICON_DIRECTORY / f"{name}.svg"
    return svg_image(parent, path.read_text(encoding="utf-8"))


def icon_label(parent, name):
    widget = label(parent, "")
    widget.icon = load_icon(parent, name)
    widget.configure(image=widget.icon)
    return widget
