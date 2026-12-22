"""Создаём подписи и загружаем значки интерфейса."""

import re
import tkinter
from io import BytesIO

from PIL import Image

import config
from styles import theme

try:
    from resvg_py import svg_to_bytes
except ImportError:
    svg_to_bytes = None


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


def needs_png() -> bool:
    """Выбираем готовые значки для Tk без поддержки SVG и без resvg."""
    return tkinter.TkVersion < 9 and svg_to_bytes is None


def png_image(parent: tkinter.Misc, image: Image.Image) -> tkinter.PhotoImage:
    """Передаём пиксели в Tk с сохранением прозрачности."""
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return tkinter.PhotoImage(master=parent, data=buffer.getvalue(), format="png")


def svg_image(parent, drawing, width=None):
    """Загружаем SVG средствами Tk или преобразуем его в памяти для Tk 8.6."""
    if tkinter.TkVersion >= 9:
        image_format = "svg"
        if width is not None:
            image_format = f"svg -scaletowidth {width}"
        return tkinter.PhotoImage(master=parent, data=drawing, format=image_format)

    if needs_png():
        path = config.ASSETS_DIRECTORY / "png" / f"savid-{width}.png"
        return tkinter.PhotoImage(master=parent, file=str(path))
    image_data = svg_to_bytes(svg_string=drawing, width=width, skip_system_fonts=True)
    return tkinter.PhotoImage(master=parent, data=image_data, format="png")


def load_icon(parent: tkinter.Misc, name: str, tint: str | None = None) -> tkinter.PhotoImage:
    """Сохраняем исходную форму значка при смене цвета."""
    if needs_png():
        with Image.open(config.ASSETS_DIRECTORY / "png" / f"{name}.png") as image:
            if tint is None:
                return png_image(parent, image)
            muted = Image.new("RGBA", image.size, tint)
            muted.putalpha(image.getchannel("A"))
            return png_image(parent, muted)
    source = (config.ICON_DIRECTORY / f"{name}.svg").read_text(encoding="utf-8")
    if tint is not None:
        source = re.sub(r"#[0-9a-fA-F]{6}\b", tint, source)
    return svg_image(parent, source)


def icon_label(parent, name):
    widget = label(parent, "")
    widget.icon = load_icon(parent, name)
    widget.configure(image=widget.icon)
    return widget
