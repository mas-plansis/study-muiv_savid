"""Проверяем окно приложения в отдельной графической сессии X11."""

import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


def command(*arguments):
    return subprocess.check_output(arguments, text=True, timeout=15).strip()


@unittest.skipUnless(
    sys.platform == "linux" and os.environ.get("SAVID_X11_TEST") == "1",
    "Используем выделенную сессию Xvfb с Openbox",
)
class WindowTests(unittest.TestCase):
    def wait_for(self, condition):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.1)
        self.fail(f"Не выполнено условие {condition.__name__}")

    def geometry(self):
        description = command("xwininfo", "-id", self.window_id)
        return tuple(
            int(re.search(pattern + r":\s+(-?\d+)", description)[1])
            for pattern in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")
        )

    def drag(self, left, top, horizontal, vertical):
        command(
            "xdotool",
            "mousemove",
            str(left),
            str(top),
            "mousedown",
            "1",
            "sleep",
            "0.1",
            "mousemove",
            str(left + horizontal // 2),
            str(top + vertical // 2),
            "sleep",
            "0.15",
            "mousemove",
            str(left + horizontal),
            str(top + vertical),
            "sleep",
            "0.2",
            "mouseup",
            "1",
        )

    def click(self, left, top):
        command(
            "xdotool", "mousemove", "--window", self.window_id, str(left), str(top), "click", "1"
        )

    def click_header_button(self, offset):
        """Ждём перемещения самой кнопки после изменения рамки окна Openbox."""
        width = self.geometry()[2]
        button_left = width - offset - 24

        def button_ready():
            tree = command("xwininfo", "-id", self.window_id, "-tree")
            return f" 48x36+{button_left}+0 " in tree

        self.wait_for(button_ready)
        self.click(width - offset, 18)

    def stop_application(self):
        if self.application.poll() is None:
            self.application.terminate()
            self.application.wait(timeout=5)

    def test_slider_then_draw(self):
        """Отправляем события мыши через X11 без прямого вызова обработчиков Tk."""
        import tkinter

        import dataset
        from data_draw import DrawApp

        window = tkinter.Tk()
        self.addCleanup(window.destroy)
        application = DrawApp(window, dataset.df)
        window.update()
        controls = application.controls

        def mouse(widget, left, top, *actions):
            command(
                "xdotool",
                "mousemove",
                str(widget.winfo_rootx() + left),
                str(widget.winfo_rooty() + top),
                *actions,
            )
            window.update()

        mouse(controls.buttons["pencil"], 20, 18, "click", "1")
        self.assertEqual(application.tool, "pencil")
        for width in (16, 1):
            mouse(controls.size_button, 35, 18, "click", "1")
            slider = controls.width_control.slider
            self.assertTrue(slider.winfo_ismapped())
            mouse(slider, 75, 16, "mousedown", "1")
            mouse(slider, slider.winfo_width() - 10 if width == 16 else 10, 16)
            command("xdotool", "mouseup", "1")
            window.update()
            self.assertFalse(slider.winfo_ismapped())
            self.assertEqual(controls.thickness, width)
            mouse(application.canvas, 60, 60, "mousedown", "1")
            mouse(application.canvas, 120, 60, "mouseup", "1")
            bounds = application.drawing.marks.getbbox()
            self.assertEqual(bounds[3] - bounds[1], width)
            mouse(controls.undo, 20, 18, "click", "1")
            self.assertIsNone(application.drawing.marks.getbbox())

    def test_undo_keyboard_layouts(self):
        """Меняем раскладку только внутри выделенного дисплея Xvfb."""
        import tkinter

        import dataset
        from data_draw import DrawApp

        window = tkinter.Tk()
        self.addCleanup(window.destroy)
        self.addCleanup(command, "setxkbmap", "us")
        application = DrawApp(window, dataset.df)
        window.update()
        application.select_tool("pencil")
        canvas = application.canvas
        canvas.focus_force()
        window.update()
        canvas.event_generate("<ButtonPress-1>", x=40, y=30)
        canvas.event_generate("<ButtonRelease-1>", x=40, y=30)
        first = canvas.current_image.copy()
        for layout in ("us", "ru"):
            with self.subTest(layout=layout):
                command("setxkbmap", layout)
                window.update()
                canvas.event_generate("<ButtonPress-1>", x=40, y=60)
                # Код клавиши Z на виртуальной клавиатуре Xvfb.
                command("xdotool", "key", "ctrl+52")
                window.update()
                self.assertTrue(application.drawing.active)
                canvas.event_generate("<ButtonRelease-1>", x=40, y=60)
                self.assertNotEqual(first, canvas.current_image)
                for attempt in range(2):
                    command("xdotool", "key", "ctrl+52")
                    window.update()
                    self.assertEqual(canvas.current_image, first, attempt)
                    self.assertFalse(application.drawing.can_undo)

    def test_openbox_window(self):
        """Проверяем рамку, изменение размеров, сохранение и кнопки окна через X11."""
        output = TemporaryDirectory()
        self.addCleanup(output.cleanup)
        directory = Path(output.name)
        log_path = directory / "application.log"
        log = log_path.open("wb")
        self.addCleanup(log.close)
        self.application = subprocess.Popen(
            [
                sys.executable,
                "-c",
                (
                    "import sys, config, data_visual; from pathlib import Path; "
                    "config.GRAPH_DIRECTORY = Path(sys.argv[1]); data_visual.main()"
                ),
                str(directory),
            ],
            stderr=log,
        )
        self.addCleanup(self.stop_application)
        self.window_id = command(
            "xdotool", "search", "--sync", "--onlyvisible", "--class", "^Tk$"
        ).splitlines()[0]
        self.wait_for(lambda: command("xdotool", "getactivewindow") == self.window_id)
        frame = command("xprop", "-id", self.window_id, "_NET_FRAME_EXTENTS")
        self.assertIn("= 1, 1, 1, 1", frame)
        left, top, width, height = self.geometry()
        self.drag(left + width, top + 250, -90, 0)
        self.wait_for(lambda: self.geometry()[2] < width)
        left, top, width, height = self.geometry()
        self.drag(left + 350, top + height, 0, -70)
        self.wait_for(lambda: self.geometry()[3] < height)
        left, top, width, height = self.geometry()
        self.drag(left + 480, top + 18, 30, 20)
        self.wait_for(lambda: self.geometry()[0] > left)
        self.click(105, 301)
        self.click(380, 62)
        self.wait_for(lambda: bool(list(directory.glob("graph*.png"))))
        with Image.open(next(directory.glob("graph*.png"))) as graph:
            self.assertEqual(graph.size, (width - 333, height - 364))
            graph.verify()
        self.click_header_button(72)
        self.wait_for(lambda: self.geometry()[2] > width)
        self.click_header_button(72)
        self.wait_for(lambda: self.geometry()[2:] == (width, height))
        self.click_header_button(120)
        self.wait_for(lambda: "Iconic" in command("xprop", "-id", self.window_id, "WM_STATE"))
        icon = command(
            "xdotool", "search", "--sync", "--onlyvisible", "--name", "^SAVID$"
        ).splitlines()[0]
        command("xdotool", "mousemove", "--window", icon, "8", "8", "sleep", "0.3", "click", "1")
        self.wait_for(lambda: "Normal" in command("xprop", "-id", self.window_id, "WM_STATE"))
        self.click_header_button(24)
        self.assertEqual(self.application.wait(timeout=5), 0)
        log.close()
        self.assertNotIn("Traceback", log_path.read_text(encoding="utf-8"))
