"""Показываем значок свёрнутого приложения и восстанавливаем окно."""

from io import BytesIO
from threading import Event, Thread

import config


class Tray:
    def __init__(self, window):
        self.window = window
        self.platform = window.tk.call("tk", "windowingsystem")
        self.icon = None
        self.restore_requested = Event()
        self.timer = None
        self.window.bind("<Map>", self.on_map, add="+")
        self.window.bind("<Destroy>", self.on_map, add="+")
        if self.platform == "aqua":
            window.createcommand("::tk::mac::ReopenApplication", self.restore)
            try:
                from AppKit import NSApplication, NSImage
            except ImportError:
                return

            self.application = NSApplication.sharedApplication()
            self.logo = NSImage.alloc().initWithContentsOfFile_(str(config.LOGO_FILE))
            self.application.setApplicationIconImage_(self.logo)
        self.window.bind("<Unmap>", self.on_unmap, add="+")

    def on_unmap(self, event):
        if event.widget is self.window and self.timer is None:
            self.timer = self.window.after_idle(self.show)

    def show(self):
        self.timer = None
        if self.window.state() != "iconic" or self.icon is not None:
            return
        if self.platform == "aqua":
            self.show_mac_icon()
            return
        self.show_desktop_icon()

    def show_mac_icon(self):
        from AppKit import NSSquareStatusItemLength, NSStatusBar

        from .macos import RestoreTarget

        self.target = RestoreTarget.alloc().init()
        self.target.request = self.restore_requested
        self.icon = NSStatusBar.systemStatusBar().statusItemWithLength_(NSSquareStatusItemLength)
        image = self.logo.copy()
        image.setSize_((18, 18))
        button = self.icon.button()
        button.setImage_(image)
        button.setToolTip_(config.APPLICATION_NAME)
        button.setTarget_(self.target)
        button.setAction_("restore:")
        self.check_restore()

    def show_desktop_icon(self):
        try:
            import pystray
            from resvg_py import svg_to_bytes
        except ImportError:
            # При отсутствии трея окно доступно через панель задач.
            return
        from PIL import Image

        drawing = svg_to_bytes(svg_path=str(config.LOGO_FILE), width=64, skip_system_fonts=True)
        image = Image.open(BytesIO(drawing)).convert("RGBA")
        menu = pystray.Menu(
            pystray.MenuItem("Открыть САВИД", self.restore_requested.set, default=True)
        )
        title = config.APPLICATION_NAME
        icon_type = pystray.Icon
        if icon_type.__module__ == "pystray._xorg":
            from .xorg import XorgIcon

            icon_type = XorgIcon
            # Имя окна значка X11 передаётся в Latin-1.
            title = "SAVID"
        self.icon = icon_type("savid", image, title, menu)
        Thread(target=self.icon.run, daemon=True).start()
        self.check_restore()

    def check_restore(self):
        """Обрабатываем запрос из панели уведомлений в главном потоке Tk."""
        self.timer = None
        if self.restore_requested.is_set():
            self.restore()
            return
        self.timer = self.window.after(100, self.check_restore)

    def restore(self):
        self.window.deiconify()
        self.window.lift()
        self.window.focus_set()

    def on_map(self, event):
        if event.widget is not self.window:
            return
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        if self.icon is None:
            return
        if self.platform == "aqua":
            from AppKit import NSStatusBar

            NSStatusBar.systemStatusBar().removeStatusItem_(self.icon)
            self.target = None
        if self.platform != "aqua":
            Thread(target=self.icon.stop, daemon=True).start()
        self.icon = None
        self.restore_requested.clear()
