"""Проверяем карандаш, отмену и содержимое сохранённого графика."""

import sys
import tkinter
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

from PIL import Image

import config
import dataset
from components.button import ActionButton
from components.drawing.styles import SELECTED
from components.drawing.thickness import ThicknessControl
from data_draw import DrawApp
from services.drawing import Drawing
from styles import theme


class BasicEnvironmentTests(unittest.TestCase):
    """Проверяем работу без дополнительных системных библиотек."""

    def test_start_without_optional_modules(self) -> None:
        """Запускаем редактор с готовыми PNG и обычным управлением Tk."""
        missing = dict.fromkeys(("AppKit", "Foundation", "pystray", "resvg_py"))
        with (
            patch.dict(sys.modules, missing),
            patch("components.common.svg_to_bytes", None),
            patch("tkinter.TkVersion", 8.6),
        ):
            root = tkinter.Tk()
            errors = []
            root.report_callback_exception = lambda kind, error, trace: errors.append(error)
            try:
                app = DrawApp(root, dataset.df)
                root.update()
                self.assertIsNotNone(app.background)
                app.select_tool("pencil")
                app.tray.show_desktop_icon()
                self.assertIsNone(app.tray.icon)
                self.assertFalse(errors, errors)
            finally:
                root.destroy()


class DrawingTests(unittest.TestCase):
    def test_square_and_continuous_line(self):
        drawing = Drawing((120, 80))
        self.assertFalse(drawing.start((-1, 25), "#17000D", 8))
        self.assertFalse(drawing.move((30, 20)))
        self.assertFalse(drawing.can_undo)
        drawing.start((20, 20), "#17000D", 8)
        self.assertEqual(drawing.marks.getbbox(), (16, 16, 24, 24))
        self.assertEqual(drawing.marks.getpixel((16, 16)), (23, 0, 13, 255))
        drawing.move((100, 20))
        self.assertEqual(drawing.marks.getbbox(), (16, 16, 104, 24))
        self.assertEqual(drawing.marks.getchannel("A").histogram()[255], 88 * 8)
        drawing.move((120, 25))
        drawing.move((100, 70))
        self.assertEqual(drawing.marks.getpixel((100, 55))[3], 0)

    def test_history_limit_after_resize(self):
        with patch.object(config, "UNDO_LIMIT", 2):
            drawing = Drawing((80, 80))
        for top in (10, 20, 30):
            drawing.start((10, top), "red", 1)
            drawing.finish()
        drawing.resize((160, 160))
        self.assertTrue(drawing.undo())
        self.assertEqual(drawing.marks.getbbox(), (20, 20, 22, 42))
        self.assertTrue(drawing.undo())
        self.assertEqual(drawing.marks.getbbox(), (20, 20, 22, 22))
        self.assertFalse(drawing.undo())

    def test_resize_round_trip_preserves_pixels_and_history(self) -> None:
        drawing = Drawing((200, 150))
        drawing.start((30, 20), "red", 1)
        drawing.move((80, 100))
        drawing.finish()
        first = drawing.marks.copy()
        drawing.start((55, 60), "blue", 5)
        drawing.finish()
        second = drawing.marks.copy()
        drawing.undo()
        for width in range(199, 99, -1):
            drawing.resize((width, 150))
        self.assertEqual(drawing.strokes[0].box[0], 15)
        drawing.resize((200, 150))
        self.assertEqual(drawing.marks, first)
        self.assertTrue(drawing.redo())
        self.assertEqual(drawing.marks, second)
        self.assertTrue(drawing.undo())
        self.assertEqual(drawing.marks, first)

    def test_smooth_resize_preserves_color_and_undo(self) -> None:
        drawing = Drawing((200, 150))
        drawing.start((20, 20), "#ff0000", 5)
        drawing.move((45, 45))
        drawing.finish()
        original = drawing.marks.copy()
        drawing.select((27, 27))
        drawing.finish()
        drawing.select((48, 48), "se")
        drawing.move((108, 108))
        drawing.finish()
        enlarged = drawing.marks.copy()
        self.assertTrue(any(enlarged.getchannel("A").histogram()[1:255]))
        self.assertEqual(enlarged.getpixel((60, 60)), (255, 0, 0, 255))
        self.assertTrue(drawing.undo())
        self.assertEqual(drawing.marks, original)
        self.assertTrue(drawing.redo())
        self.assertEqual(drawing.marks, enlarged)

    def test_restore_with_different_plot_margins(self) -> None:
        drawing = Drawing((400, 300), (100, 50, 300, 250))
        drawing.start((150, 200), "blue", 4)
        drawing.finish()
        drawing.start((20, 20), "red", 4)
        drawing.finish()
        drawing.undo()
        restored = Drawing((800, 500), (160, 50, 760, 450), drawing.snapshot())
        self.assertEqual(restored.marks.getbbox(), (304, 346, 316, 354))
        self.assertTrue(restored.redo())
        self.assertEqual(restored.marks.getpixel((32, 20)), (255, 0, 0, 255))

    def test_resize_during_stroke(self):
        for thickness in (8, 8.5):
            with self.subTest(thickness=thickness):
                drawing = Drawing((120, 80))
                drawing.start((20, 20), "red", thickness)
                drawing.resize((180, 120))
                self.assertFalse(drawing.undo())
                self.assertTrue(drawing.move((35, 40)))
                drawing.finish()
                self.assertTrue(drawing.undo())
                self.assertIsNone(drawing.marks.getbbox())

    def test_undo_restores_overlapping_strokes(self):
        drawing = Drawing((100, 100))
        drawing.start((0, 0), "red", 3)
        drawing.move((90, 90))
        drawing.finish()
        previous = drawing.marks.copy()
        drawing.start((35, 35), "blue", 9)
        self.assertFalse(drawing.undo())
        drawing.finish()
        self.assertTrue(drawing.undo())
        self.assertEqual(previous, drawing.marks)
        self.assertFalse(drawing.undo())


class DrawWindowTests(unittest.TestCase):
    def setUp(self):
        self.window = tkinter.Tk()
        self.addCleanup(self.window.destroy)
        self.errors = []
        self.window.report_callback_exception = lambda kind, error, trace: self.errors.append(error)
        self.app = DrawApp(self.window, dataset.df)
        self.controls = self.app.controls
        self.canvas = self.app.canvas
        self.window.update()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def click_tool(self, name):
        self.click(self.controls.buttons[name])

    def click(self, button):
        for event in ("<ButtonPress-1>", "<ButtonRelease-1>"):
            button.event_generate(event, x=20, y=18)
        self.window.update()

    def stroke(self, top):
        self.canvas.event_generate("<ButtonPress-1>", x=40, y=top)
        self.canvas.event_generate("<B1-Motion>", x=100, y=top)
        self.canvas.event_generate("<ButtonRelease-1>", x=100, y=top)

    def test_layout_and_tools(self):
        for size in ("1000x650", "1438x861"):
            self.window.geometry(size)
            self.window.update()
            self.assertEqual(
                list(self.controls.buttons), ["pointer", "pencil", "eraser", "palette"]
            )
            self.assertEqual(self.controls.pack_slaves(), list(self.controls.buttons.values()))
            toolbar = self.app.toolbar
            self.assertEqual(
                [item for item in toolbar.pack_slaves() if isinstance(item, ActionButton)],
                [toolbar.save_button, self.controls.undo, self.controls.redo, self.controls.delete],
            )
            self.assertEqual(self.controls.winfo_width(), 64)
            self.assertEqual(
                self.controls.winfo_x(),
                self.app.toolbar.winfo_x() + self.app.toolbar.winfo_width() + 2,
            )
            self.assertEqual(self.controls.winfo_y(), self.app.toolbar.winfo_y())
            self.click_tool("pencil")
            width_control = self.controls.width_control
            self.assertFalse(width_control.entry.winfo_ismapped())
            self.assertEqual(self.controls.size_button.itemcget("value", "text"), "8 пкс")
            self.click(self.controls.size_button)
            self.assertEqual(width_control.winfo_width(), width_control.winfo_reqwidth())
            self.assertTrue(width_control.entry.winfo_ismapped())
            self.click(self.controls.size_button)
            self.assertFalse(width_control.entry.winfo_ismapped())
            self.assertEqual(self.controls.color, "#17000D")
            self.assertEqual(self.controls.thickness, 8)
            self.assertFalse(self.app.palette.winfo_ismapped())
            self.canvas.event_generate("<Motion>", x=40, y=45)
            self.assertEqual(self.canvas.itemcget(self.app.cursor_item, "state"), "normal")
            self.click_tool("pencil")
            self.assertEqual(self.app.tool, "pointer")
            self.assertEqual(str(self.canvas["cursor"]), "")
            self.assertFalse(self.app.palette.winfo_ismapped())

    def test_tooltip_above_controls(self):
        self.click_tool("pencil")
        tooltip = self.controls.tooltip
        caption = tooltip.caption
        for size in ("1000x650", "1438x861"):
            self.window.geometry(size)
            self.window.update()
            for button in (*self.controls.buttons.values(), self.controls.swatch):
                with self.subTest(size=size, button=button):
                    tooltip.show(button, "Палитра графика")
                    self.window.update()
                    self.assertTrue(caption.winfo_ismapped())
                    self.assertGreaterEqual(caption.winfo_rooty(), self.window.winfo_rooty())
                    self.assertLess(
                        caption.winfo_rooty() + caption.winfo_height(), button.winfo_rooty()
                    )
                    self.assertGreaterEqual(caption.winfo_rootx(), self.window.winfo_rootx())
                    self.assertLessEqual(
                        caption.winfo_rootx() + caption.winfo_width(),
                        self.window.winfo_rootx() + self.window.winfo_width(),
                    )
                    tooltip.hide()

    def test_selector_tooltips(self):
        tooltip = self.controls.tooltip
        for tool, button, caption in (
            ("palette", self.app.palette.button, "Палитра графика"),
            ("pencil", self.controls.size_button, "Толщина инструмента"),
        ):
            with self.subTest(tool=tool):
                self.click_tool(tool)
                with patch.object(tooltip, "schedule") as schedule:
                    button.event_generate("<Enter>")
                    schedule.assert_called_once_with(button, caption)
                tooltip.show(button, caption)
                self.window.update()
                self.assertTrue(tooltip.popup.winfo_ismapped())
                self.click(button)
                self.assertFalse(tooltip.popup.winfo_ismapped())
                button.event_generate("<Enter>")
                self.assertIsNone(tooltip.timer)

    def test_no_tooltips_during_color_selection(self):
        self.click_tool("pencil")
        tooltip = self.controls.tooltip
        swatch = self.controls.swatch
        tooltip.show(swatch, "Цвет карандаша")
        self.window.update()
        self.assertTrue(tooltip.caption.winfo_ismapped())

        def dialog(**options):
            self.assertEqual(tooltip.popup.state(), "withdrawn")
            tooltip.schedule(swatch, "Цвет карандаша")
            self.assertIsNone(tooltip.timer)
            return None, None

        with patch("tkinter.colorchooser.askcolor", side_effect=dialog):
            self.controls.choose_color()
        self.assertFalse(self.controls.dialog_open)
        tooltip.schedule(swatch, "Цвет карандаша")
        self.assertIsNotNone(tooltip.timer)
        with patch("tkinter.colorchooser.askcolor", side_effect=dialog):
            self.click(swatch)
        self.assertIsNone(tooltip.timer)
        self.click_tool("palette")
        self.click(self.app.palette.button)
        tooltip.schedule(self.controls.buttons["pencil"], "Карандаш")
        self.assertIsNone(tooltip.timer)

    def test_no_tooltip_during_overwrite_confirmation(self):
        tooltip = self.controls.tooltip
        pencil = self.controls.buttons["pencil"]
        tooltip.schedule(pencil, "Карандаш")

        def decline(*args, **kwargs):
            self.assertIsNone(tooltip.timer)
            tooltip.schedule(pencil, "Карандаш")
            self.assertIsNone(tooltip.timer)
            return False

        with TemporaryDirectory() as folder:
            path = Path(folder) / "existing.png"
            path.touch()
            with (
                patch("services.image_export.graph_path", return_value=path),
                patch("tkinter.messagebox.askyesno", side_effect=decline) as confirm,
            ):
                self.app.save_graph()
                confirm.assert_called_once()
        self.assertFalse(self.controls.dialog_open)

    def test_disabled_controls_without_chart(self):
        with patch("charts.visual.render_chart", return_value=None):
            self.app.update_chart()
        buttons = (self.controls.buttons["pencil"], self.app.toolbar.save_button)
        for button in (*buttons, self.controls.undo):
            self.assertEqual(str(button["state"]), "disabled")
            self.assertEqual(button.itemcget("icon", "disabledimage"), str(button.disabled_icon))
            gray = tuple(channel // 257 for channel in button.winfo_rgb(theme.DISABLED_TEXT))
            self.assertTrue(
                any(
                    button.disabled_icon.get(column, row) == gray
                    for row in range(button.disabled_icon.height())
                    for column in range(button.disabled_icon.width())
                )
            )
            self.click(button)
        self.assertEqual(self.app.tool, "pointer")
        self.app.update_chart()
        for button in buttons:
            self.assertEqual(str(button["state"]), "normal")
            self.assertEqual(button.itemcget("icon", "image"), str(button.icon))

    def test_single_pencil_color_dialog(self):
        self.click_tool("pencil")
        swatch = self.controls.swatch
        buttons = [
            item for item in self.controls.settings.pack_slaves() if isinstance(item, ActionButton)
        ]
        self.assertEqual(buttons, [swatch, self.controls.size_button])
        with patch(
            "tkinter.colorchooser.askcolor", return_value=((23, 162, 219), "#17a2db")
        ) as choose:
            self.click(swatch)
            choose.assert_called_once_with(
                color=config.PENCIL_COLOR, parent=self.window, title="Цвет карандаша"
            )
        self.assertEqual(swatch.style.normal, "#17a2db")
        with patch("tkinter.colorchooser.askcolor", return_value=(None, None)) as cancel:
            self.click(swatch)
            cancel.assert_called_once_with(
                color="#17a2db", parent=self.window, title="Цвет карандаша"
            )
        self.assertEqual(swatch.style.normal, "#17a2db")
        self.assertFalse(self.app.drawing.can_undo)
        self.stroke(50)
        self.assertEqual(self.canvas.current_image.getpixel((60, 50)), (23, 162, 219, 255))

    def test_start_with_pointer_and_palette(self):
        palette = self.app.palette
        self.assertEqual(self.app.tool, "pointer")
        self.assertEqual(self.controls.buttons["pointer"].style, SELECTED)
        self.assertEqual(str(self.canvas["cursor"]), "")
        self.assertFalse(self.controls.settings.winfo_ismapped())
        self.assertTrue(palette.winfo_ismapped())
        self.assertEqual(str(palette.button["state"]), "normal")
        self.assertFalse(palette.popup.winfo_ismapped())
        self.assertEqual(palette.value, config.DEFAULT_PALETTE)
        original = self.canvas.current_image.copy()
        self.click(palette.button)
        self.assertTrue(palette.popup.winfo_ismapped())
        palette.choose(config.PALETTES.index("winter"))
        self.window.update()
        self.assertNotEqual(original, self.canvas.current_image)
        self.assertEqual(self.app.tool, "pointer")
        self.assertFalse(palette.popup.winfo_ismapped())
        self.stroke(30)
        self.assertFalse(self.app.drawing.can_undo)
        self.click_tool("pencil")
        self.assertFalse(palette.winfo_ismapped())
        self.assertTrue(self.controls.settings.winfo_ismapped())

    def test_palette_requires_separate_click(self):
        palette = self.app.palette
        self.click_tool("pencil")
        self.assertFalse(palette.winfo_ismapped())
        self.click_tool("palette")
        self.assertTrue(palette.winfo_ismapped())
        self.assertFalse(palette.popup.winfo_ismapped())
        self.click(palette.button)
        self.assertTrue(palette.popup.winfo_ismapped())
        palette.choose(config.PALETTES.index("winter"))
        self.window.update()
        self.assertEqual(palette.value, "winter")
        self.assertFalse(palette.popup.winfo_ismapped())
        self.assertTrue(palette.winfo_ismapped())
        self.assertEqual(self.app.tool, "palette")
        self.click_tool("pencil")
        self.assertFalse(palette.winfo_ismapped())
        self.click_tool("palette")
        self.assertFalse(palette.popup.winfo_ismapped())
        self.assertFalse(self.controls.settings.winfo_ismapped())
        self.click_tool("palette")
        self.assertEqual(self.app.tool, "pointer")
        self.assertTrue(palette.winfo_ismapped())
        self.assertFalse(palette.popup.winfo_ismapped())
        self.assertEqual(palette.value, "winter")

    def test_pointer_keeps_palette(self):
        palette = self.app.palette
        for open_list in (False, True):
            with self.subTest(open_list=open_list):
                self.click_tool("pencil")
                self.click_tool("palette")
                if open_list:
                    self.click(palette.button)
                    self.assertTrue(palette.popup.winfo_ismapped())
                self.click_tool("pointer")
                self.assertEqual(self.app.tool, "pointer")
                self.assertTrue(palette.winfo_ismapped())
                self.assertFalse(palette.popup.winfo_ismapped())
                self.assertEqual(str(palette.button["state"]), "normal")
                self.assertFalse(self.controls.settings.winfo_ismapped())
                self.stroke(60)
                self.assertFalse(self.app.drawing.can_undo)

    def test_repeated_tool_clicks(self):
        self.click_tool("pencil")
        self.stroke(45)
        original = self.canvas.current_image.copy()
        self.click(self.controls.size_button)
        self.click_tool("pencil")
        self.assertFalse(self.controls.size_button.popup.winfo_ismapped())
        self.assertEqual(self.app.tool, "pointer")
        self.click_tool("palette")
        self.click(self.app.palette.button)
        self.assertTrue(self.app.palette.popup.winfo_ismapped())
        self.click_tool("palette")
        self.assertFalse(self.app.palette.popup.winfo_ismapped())
        self.assertTrue(self.app.palette.winfo_ismapped())
        self.assertEqual(self.app.tool, "pointer")
        self.click_tool("pointer")
        self.assertIsNone(self.app.tool)
        self.assertFalse(any(button.style == SELECTED for button in self.controls.buttons.values()))
        self.assertEqual(str(self.canvas["cursor"]), "")
        self.assertEqual(str(self.controls.swatch["state"]), "disabled")
        self.stroke(80)
        self.assertEqual(self.canvas.current_image, original)
        self.assertTrue(self.app.drawing.can_undo)
        self.click_tool("pointer")
        self.assertEqual(self.controls.buttons["pointer"].style, SELECTED)
        self.canvas.event_generate("<Button-3>", x=10, y=10)
        self.assertEqual(self.app.tool, "pointer")
        self.click(self.controls.undo)
        self.assertEqual(self.canvas.current_image, self.app.background)

    def test_configured_undo_button_and_keyboard(self):
        with patch.object(config, "UNDO_LIMIT", 2):
            self.app.select_axis("X", "discount")
        self.click_tool("pencil")
        initial = self.canvas.current_image.copy()
        self.stroke(30)
        first = self.canvas.current_image.copy()
        self.stroke(60)
        undo = self.controls.undo
        self.click(undo)
        self.assertEqual(self.canvas.current_image, first)
        self.assertEqual(str(undo["state"]), "normal")
        self.window.focus_force()
        self.window.update()
        self.window.event_generate("<Control-z>")
        self.assertEqual(self.canvas.current_image, initial)
        self.assertEqual(str(undo["state"]), "disabled")
        self.assertEqual(undo.itemcget("icon", "disabledimage"), str(undo.disabled_icon))

    def test_undo_button_and_new_stroke(self):
        undo = self.controls.undo
        self.assertEqual(str(undo["state"]), "disabled")
        self.click_tool("pencil")
        self.stroke(30)
        first = self.canvas.current_image.copy()
        self.assertEqual(str(undo["state"]), "normal")
        self.canvas.event_generate("<ButtonPress-1>", x=40, y=60)
        self.assertEqual(str(undo["state"]), "disabled")
        self.click(undo)
        self.assertTrue(self.app.drawing.active)
        self.canvas.event_generate("<ButtonRelease-1>", x=40, y=60)
        self.assertNotEqual(first, self.canvas.current_image)
        self.click(undo)
        self.assertEqual(first, self.canvas.current_image)
        self.assertEqual(str(undo["state"]), "disabled")
        self.click(undo)
        self.assertEqual(first, self.canvas.current_image)
        self.stroke(90)
        self.assertNotEqual(first, self.canvas.current_image)
        self.click(undo)
        self.assertEqual(first, self.canvas.current_image)

    def test_pointer_disables_pencil_settings(self):
        controls = self.controls
        self.click_tool("pencil")
        controls.width_control.set_value(12)
        self.stroke(40)
        self.click(controls.size_button)
        self.click_tool("pointer")
        self.assertTrue(controls.settings.winfo_ismapped())
        self.assertEqual(str(controls.undo["state"]), "normal")
        self.assertEqual(str(self.app.toolbar.save_button["state"]), "normal")
        with patch("tkinter.colorchooser.askcolor") as choose:
            for button in (controls.swatch, controls.size_button):
                self.assertEqual(str(button["state"]), "disabled")
                self.assertFalse(button.tk.getboolean(button["takefocus"]))
                self.click(button)
                button.focus_force()
                self.window.update()
                for key in ("Return", "space", "Down"):
                    button.event_generate(f"<KeyPress-{key}>")
                    button.event_generate(f"<KeyRelease-{key}>")
                self.window.update()
            choose.assert_not_called()
        self.assertFalse(controls.size_button.popup.winfo_ismapped())
        self.assertEqual(
            controls.size_button.itemcget("value", "disabledfill"), theme.DISABLED_TEXT
        )
        self.assertEqual(controls.swatch.style.disabled, theme.DISABLED_TEXT)
        self.click_tool("palette")
        self.click(self.app.palette.button)
        self.click_tool("pointer")
        self.assertTrue(self.app.palette.winfo_ismapped())
        self.assertFalse(self.app.palette.popup.winfo_ismapped())
        self.assertEqual(str(controls.swatch["state"]), "disabled")
        self.click_tool("pencil")
        for button in (controls.swatch, controls.size_button):
            self.assertEqual(str(button["state"]), "normal")
        self.assertEqual(controls.thickness, 12)
        self.assertEqual(controls.color, config.PENCIL_COLOR)
        self.click(controls.size_button)
        self.assertTrue(controls.size_button.popup.winfo_ismapped())

    def test_pointer_and_palette_leave_marks_intact(self):
        self.click_tool("pencil")
        self.stroke(40)
        first = self.canvas.current_image.copy()
        self.click_tool("pointer")
        self.assertTrue(self.controls.settings.winfo_ismapped())
        self.stroke(60)
        self.assertEqual(first, self.canvas.current_image)
        self.click_tool("palette")
        self.click(self.app.palette.button)
        self.click_tool("pencil")
        self.assertFalse(self.app.palette.popup.winfo_ismapped())
        self.assertFalse(self.app.palette.winfo_ismapped())
        self.assertTrue(self.controls.settings.winfo_ismapped())
        self.assertEqual(first, self.canvas.current_image)
        self.assertTrue(self.app.drawing.can_undo)

    def test_thickness_slider_and_input(self):
        self.click_tool("pencil")
        control = self.controls.width_control
        self.click(self.controls.size_button)
        slider = control.slider
        slider.event_generate("<ButtonPress-1>", x=0, y=16)
        self.assertEqual(control.entry.get(), "1")
        slider.event_generate("<B1-Motion>", x=slider.winfo_width(), y=16)
        self.window.update()
        self.assertTrue(self.controls.popup_open())
        slider.event_generate("<ButtonRelease-1>", x=slider.winfo_width(), y=16)
        self.window.update()
        self.assertFalse(self.controls.popup_open())
        self.click(self.controls.size_button)
        self.assertEqual(control.entry.get(), "16")
        control.entry.delete(0, "end")
        control.entry.insert(0, "11")
        self.assertEqual(self.controls.thickness, 11)
        self.assertLess(slider.coords("thumb")[2], slider.winfo_width() - 3)
        control.commit()
        for invalid in ("", "0", "17", "-2", "1.5", "текст"):
            control.entry.delete(0, "end")
            control.entry.insert(0, invalid)
            control.commit()
            self.assertEqual(control.entry.get(), "11")
            self.assertEqual(self.controls.thickness, 11)

    def test_draw_after_slider_drag(self):
        self.click_tool("pencil")
        button = self.controls.size_button
        slider = button.control.slider
        self.window.focus_force()
        for width in (16, 1, 12, 8):
            with self.subTest(width=width):
                self.click(button)
                self.assertIs(slider.winfo_toplevel(), button.popup)
                self.assertIsNot(button.popup, self.window)
                padding = button.control.padding
                travel = slider.winfo_width() - 2 * padding
                target = padding + round(travel * (width - 1) / 15)
                slider.event_generate("<ButtonPress-1>", x=padding, y=16)
                for position in range(padding, target + 1):
                    slider.event_generate("<B1-Motion>", x=position, y=16)
                slider.event_generate("<ButtonRelease-1>", x=target, y=16)
                self.window.update()
                self.assertFalse(button.popup.winfo_ismapped())
                self.assertEqual(button.popup.state(), "withdrawn")
                self.assertIsNone(self.window.grab_current())
                self.assertEqual(self.app.tool, "pencil")
                self.assertIs(
                    self.window.winfo_containing(
                        self.canvas.winfo_rootx() + 60, self.canvas.winfo_rooty() + 60
                    ),
                    self.canvas,
                )
                self.stroke(60)
                self.window.update()
                bounds = self.app.drawing.marks.getbbox()
                self.assertEqual(bounds[3] - bounds[1], width)
                self.click(self.controls.undo)
                self.assertEqual(self.canvas.current_image, self.app.background)

    def test_mac_slider_window_closes(self):
        if self.window.tk.call("tk", "windowingsystem") != "aqua":
            self.skipTest("Требуется Tk Aqua")
        from AppKit import NSApplication

        def panel_visible() -> bool:
            """Проверяем именно панель толщины среди собственных окон AppKit."""
            return any(
                panel.isVisible() and panel.title() == button.popup.title()
                for panel in NSApplication.sharedApplication().windows()
            )

        self.window.focus_force()
        self.window.update()
        button = self.controls.size_button
        slider = button.control.slider
        for position in (10, 140, 50, 90) * 3:
            self.click_tool("pencil")
            self.assertFalse(panel_visible())
            self.click(button)
            # Уведомление AppKit иногда поступает после первого цикла событий Tk.
            deadline = monotonic() + 1
            while not panel_visible() and monotonic() < deadline:
                self.window.after(10, self.window.quit)
                self.window.mainloop()
            self.assertTrue(panel_visible())
            self.assertTrue(slider.winfo_ismapped())
            slider.event_generate("<ButtonPress-1>", x=75, y=16)
            slider.event_generate("<B1-Motion>", x=position, y=16)
            self.window.update()
            slider.event_generate("<ButtonRelease-1>", x=position, y=16)
            self.window.update()
            self.assertFalse(panel_visible())
            self.click_tool("pointer")
            self.assertFalse(panel_visible())

    def test_thickness_click_and_outside(self):
        self.click_tool("pencil")
        button = self.controls.size_button
        self.click(button)
        slider = button.control.slider
        for event in ("<ButtonPress-1>", "<ButtonRelease-1>"):
            slider.event_generate(event, x=slider.winfo_width() - 10, y=16)
            self.window.update()
        self.assertFalse(button.popup.winfo_ismapped())
        self.assertEqual(button.itemcget("value", "text"), "16 пкс")
        self.stroke(60)
        bounds = self.app.drawing.marks.getbbox()
        self.assertEqual(bounds[3] - bounds[1], 16)
        original = self.canvas.current_image.copy()
        for target in (self.canvas, self.app.toolbar):
            self.click(button)
            self.assertTrue(button.popup.winfo_ismapped())
            self.click(target)
            self.assertFalse(button.popup.winfo_ismapped())
            self.assertEqual(self.canvas.current_image, original)
            self.assertEqual(self.controls.thickness, 16)
        self.click(self.controls.undo)
        self.assertEqual(self.canvas.current_image, self.app.background)

    def test_thickness_keyboard(self):
        self.click_tool("pencil")
        button = self.controls.size_button
        entry = button.control.entry
        for digits, key, expected in (
            ("17", "Return", 8),
            ("12", "Escape", 8),
            ("12", "Return", 12),
            ("19", "Return", 12),
        ):
            with self.subTest(digits=digits, key=key):
                self.click(button)
                entry.focus_force()
                self.window.update()
                entry.selection_range(0, "end")
                for symbol in (*digits, key):
                    entry.event_generate(f"<KeyPress-{symbol}>")
                    entry.event_generate(f"<KeyRelease-{symbol}>")
                    self.window.update()
                self.assertFalse(button.popup.winfo_ismapped())
                self.assertEqual(button.itemcget("value", "text"), f"{expected} пкс")
                self.assertEqual(self.controls.thickness, expected)

    def test_thickness_hides_visible_and_pending_tooltips(self):
        self.click_tool("pencil")
        tooltip = self.controls.tooltip
        pencil = self.controls.buttons["pencil"]
        button = self.controls.size_button
        tooltip.show(pencil, "Карандаш")
        self.window.update()
        self.assertTrue(tooltip.popup.winfo_ismapped())
        self.click(button)
        self.assertEqual(tooltip.popup.state(), "withdrawn")
        self.assertTrue(button.popup.winfo_ismapped())
        tooltip.show(pencil, "Карандаш")
        self.assertFalse(tooltip.popup.winfo_ismapped())
        self.click(button)
        tooltip.schedule(pencil, "Карандаш")
        self.assertIsNotNone(tooltip.timer)
        self.click(button)
        self.assertIsNone(tooltip.timer)
        self.assertEqual(tooltip.popup.state(), "withdrawn")
        self.assertTrue(button.popup.winfo_ismapped())

    def test_thickness_popup(self):
        self.click_tool("pencil")
        button = self.controls.size_button
        self.click(button)
        self.assertTrue(self.controls.popup_open())
        self.controls.tooltip.schedule(self.controls.swatch, "Цвет")
        self.assertIsNone(self.controls.tooltip.timer)
        button.control.text.set("12")
        self.assertEqual(button.itemcget("value", "text"), "12 пкс")
        self.click(self.canvas)
        self.assertFalse(button.popup.winfo_ismapped())
        self.assertFalse(self.app.drawing.can_undo)
        self.click(button)
        self.assertEqual(button.control.entry.get(), "12")
        self.click_tool("pointer")
        self.assertFalse(button.popup.winfo_ismapped())

    def test_half_pixel_step(self):
        with patch.object(config, "PENCIL_THICKNESS_STEP", 0.5):
            control = ThicknessControl(self.window)
        control.text.set("8,5")
        self.assertEqual(control.value, 8.5)
        control.commit()
        control.text.set("8.2")
        control.commit()
        self.assertEqual(control.entry.get(), "8.5")
        drawing = Drawing((24, 24))
        drawing.start((12, 12), "red", control.value)
        self.assertEqual(drawing.marks.getpixel((15, 15))[3], 255)
        self.assertEqual(drawing.marks.getpixel((16, 15))[3], 128)
        drawing.move((12, 20))
        self.assertEqual(drawing.marks.getpixel((16, 15))[3], 128)
        control.destroy()

    def test_custom_thickness_limits(self):
        with (
            patch.object(config, "PENCIL_MIN_THICKNESS", 4),
            patch.object(config, "PENCIL_MAX_THICKNESS", 28),
        ):
            control = ThicknessControl(self.window)
        control.set_value(1)
        self.assertEqual(control.value, 4)
        control.text.set("26")
        self.assertEqual(control.value, 26)
        control.set_value(50)
        self.assertEqual(control.value, 28)
        control.destroy()

    def test_all_thickness_options(self):
        self.click_tool("pencil")
        for size in range(config.PENCIL_MIN_THICKNESS, config.PENCIL_MAX_THICKNESS + 1):
            with self.subTest(size=size):
                self.controls.width_control.set_value(size)
                self.canvas.event_generate("<ButtonPress-1>", x=60, y=60)
                self.canvas.event_generate("<ButtonRelease-1>", x=60, y=60)
                start = 60 - size // 2
                self.assertEqual(
                    self.app.drawing.marks.getbbox(), (start, start, start + size, start + size)
                )
                self.app.undo()

    def test_save_button_excludes_cursor(self):
        self.click_tool("pencil")
        self.stroke(60)
        self.canvas.event_generate("<Motion>", x=70, y=150)
        expected = self.canvas.current_image.copy()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "drawing.png"
            with patch("services.image_export.graph_path", return_value=path):
                self.click(self.app.toolbar.save_button)
            with Image.open(path) as saved:
                self.assertEqual(saved.tobytes(), expected.tobytes())
        self.assertTrue(self.app.drawing.can_undo)

    def test_undo_shortcuts_after_slider(self):
        self.window.focus_force()
        self.window.update()
        self.click_tool("pencil")
        self.stroke(30)
        first = self.canvas.current_image.copy()
        platform = self.window.tk.call("tk", "windowingsystem")
        shortcuts = ["<Control-z>"]
        if platform == "aqua":
            shortcuts.extend(["<Control-Cyrillic_ya>", "<Command-z>", "<Command-Cyrillic_ya>"])
        for shortcut in shortcuts:
            with self.subTest(shortcut=shortcut):
                self.click(self.controls.size_button)
                self.click(self.controls.width_control.slider)
                self.stroke(60)
                self.assertNotEqual(first, self.canvas.current_image)
                for attempt in range(2):
                    with self.subTest(attempt=attempt):
                        focused = self.window.focus_get()
                        if platform == "win32":
                            # VK_Z соответствует физической клавише Z в обеих раскладках.
                            focused.event_generate("<Control-KeyPress>", keycode=0x5A)
                        else:
                            focused.event_generate(shortcut)
                        self.window.update()
                        self.assertEqual(self.canvas.current_image, first)
                        self.assertEqual(str(self.controls.undo["state"]), "disabled")

    def test_undo_and_save(self):
        self.click_tool("pencil")
        self.stroke(30)
        first = self.canvas.current_image.copy()
        self.assertEqual(first.getpixel((67, 30)), (23, 0, 13, 255))
        with patch(
            "tkinter.colorchooser.askcolor", return_value=((0, 255, 0), "#00ff00")
        ) as choose:
            self.controls.swatch.action()
            choose.assert_called_once()
        with patch("tkinter.colorchooser.askcolor", return_value=(None, None)):
            self.controls.swatch.action()
        self.controls.width_control.set_value(3)
        self.assertEqual(self.controls.thickness, 3)
        self.canvas.event_generate("<ButtonPress-1>", x=48, y=50)
        self.assertEqual(self.canvas.current_image.getpixel((48, 50)), (0, 255, 0, 255))
        self.window.focus_force()
        self.window.update()
        self.window.event_generate("<Control-z>")
        self.assertTrue(self.app.drawing.active)
        self.assertNotEqual(first, self.canvas.current_image)
        self.canvas.event_generate("<ButtonRelease-1>", x=48, y=50)
        self.window.event_generate("<Control-z>")
        self.assertEqual(self.canvas.current_image, first)
        self.window.event_generate("<Control-z>")
        self.assertEqual(self.canvas.current_image, first)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "graph.png"
            with patch("services.image_export.graph_path", return_value=path):
                self.app.save_graph()
            with Image.open(path) as saved:
                self.assertEqual(saved.tobytes(), first.tobytes())

    def test_exit_and_redraw(self):
        initial = self.canvas.current_image.copy()
        self.stroke(30)
        self.assertEqual(initial, self.canvas.current_image)
        self.click_tool("pencil")
        self.window.event_generate("<ButtonPress-1>", x=10, y=10)
        self.canvas.event_generate("<B1-Motion>", x=100, y=30)
        self.assertFalse(self.app.drawing.active)
        self.stroke(30)
        self.canvas.event_generate("<Button-3>", x=50, y=40)
        self.assertEqual(self.app.tool, "pointer")
        self.click_tool("palette")
        self.app.palette.button.action()
        self.window.update()
        self.assertTrue(self.app.palette.popup.winfo_ismapped())
        self.app.palette.choose(config.PALETTES.index("winter"))
        self.window.update()
        self.assertEqual(self.canvas.current_image.getpixel((67, 30)), (23, 0, 13, 255))
        self.window.geometry("1100x700")
        self.window.update()
        self.assertIsNotNone(self.app.drawing.marks.getbbox())
        self.app.undo()
        self.assertEqual(self.canvas.current_image, self.app.background)
        for selector, name in [
            (self.app.horizontal_selector, "discount"),
            (self.app.vertical_selector, "product_category"),
        ]:
            self.click_tool("pencil")
            self.stroke(30)
            selector.buttons[name].action()
            self.assertEqual(self.app.tool, "pointer")
            self.assertFalse(self.app.drawing.can_undo)
            self.assertIsNone(self.app.drawing.marks.getbbox())

    def assert_export(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "drawing.png"
            with patch("services.image_export.graph_path", return_value=path):
                self.app.save_graph()
            with Image.open(path) as saved:
                self.assertEqual(saved.tobytes(), self.canvas.current_image.tobytes())
                self.assertEqual(saved.tobytes(), self.app.composite().tobytes())

    def drag_between(self, start, end):
        self.canvas.event_generate("<ButtonPress-1>", x=start[0], y=start[1])
        self.canvas.event_generate("<B1-Motion>", x=end[0], y=end[1])
        self.canvas.event_generate("<ButtonRelease-1>", x=end[0], y=end[1])

    def test_edit_clears_previous_export_status(self) -> None:
        self.click_tool("pencil")
        self.stroke(30)
        self.assert_export()
        self.assertIn("drawing.png", self.app.toolbar.status["text"])
        self.stroke(60)
        self.assertEqual(self.app.toolbar.status["text"], "")
        self.assert_export()
        self.app.undo()
        self.assertEqual(self.app.toolbar.status["text"], "")

    def test_edit_selected_stroke(self):
        self.click_tool("pencil")
        self.stroke(30)
        self.stroke(70)
        self.click_tool("pointer")
        drawing = self.app.drawing
        neighbor = drawing.strokes[1]
        self.drag_between((60, 30), (80, 45))
        self.assertEqual(drawing.selection, (56, 41, 124, 49))
        self.assertEqual(len(self.canvas.find_withtag("selection")), 5)
        self.assert_export()
        corner = self.app.handles["se"]
        self.drag_between(corner, (corner[0] + 15, corner[1] + 10))
        self.assertEqual(drawing.selection, (56, 41, 139, 59))
        self.assertIs(drawing.strokes[1], neighbor)
        self.assert_export()
        edited = self.canvas.current_image.copy()
        self.drag_between((200, 110), (200, 110))
        self.assertIsNone(drawing.selection)
        self.app.delete()
        self.assertEqual(edited, self.canvas.current_image)
        self.drag_between((75, 48), (75, 48))
        self.click(self.controls.delete)
        self.assertEqual(drawing.strokes, (neighbor,))
        self.assert_export()
        self.click(self.controls.undo)
        self.assertEqual(edited, self.canvas.current_image)
        self.assertFalse(drawing.can_undo)
        self.assert_export()
        self.click(self.controls.redo)
        self.assertEqual(drawing.strokes, (neighbor,))
        self.assert_export()

    def test_eraser_outline_matches_mask_and_stays_out_of_png(self) -> None:
        """Сверяем свободное поле внутри контура с фактической маской ластика."""
        self.click_tool("eraser")
        outline = self.app.eraser_outline
        halo = self.app.eraser_halo
        self.assertEqual(str(self.canvas["cursor"]), "none")
        for size in (1, 7, 8, 16):
            with self.subTest(size=size):
                self.controls.width_control.set_value(size)
                self.canvas.event_generate("<Motion>", x=60, y=40)
                self.assertEqual(self.canvas.itemcget(outline, "state"), "normal")
                self.assertEqual(self.canvas.itemcget(halo, "state"), "normal")
                left, top, right, bottom = self.canvas.coords(outline)
                self.assertEqual((right - left - 1, bottom - top - 1), (size, size))
                self.canvas.event_generate("<ButtonPress-1>", x=60, y=40)
                self.assertEqual(
                    self.app.drawing.mask.getbbox(), (left + 1, top + 1, right, bottom)
                )
                self.canvas.event_generate("<B1-Motion>", x=80, y=40)
                self.assertEqual(self.canvas.coords(outline), [left + 20, top, right + 20, bottom])
                self.canvas.event_generate("<ButtonRelease-1>", x=80, y=40)
        self.assert_export()
        self.assertFalse(self.app.drawing.can_undo)
        self.canvas.event_generate("<Leave>")
        self.assertEqual(self.canvas.itemcget(outline, "state"), "hidden")
        self.canvas.event_generate("<Motion>", x=0, y=0)
        self.assertEqual(self.canvas.itemcget(outline, "state"), "normal")
        self.click_tool("pencil")
        for item in (outline, halo):
            self.assertEqual(self.canvas.itemcget(item, "state"), "hidden")

    def test_independent_tool_sizes(self) -> None:
        self.click_tool("pencil")
        self.controls.width_control.set_value(3)
        self.click_tool("eraser")
        self.assertEqual(self.controls.thickness, 8)
        self.controls.width_control.set_value(16)
        self.click_tool("palette")
        self.click_tool("pencil")
        self.assertEqual(self.controls.thickness, 3)
        self.stroke(30)
        self.assertEqual(self.app.drawing.marks.getbbox(), (39, 29, 102, 32))
        self.click_tool("pointer")
        self.click_tool("eraser")
        self.assertEqual(self.controls.thickness, 16)
        self.drag_between((70, 30), (70, 30))
        self.assertEqual(self.app.drawing.marks.getpixel((77, 30))[3], 0)
        self.assertEqual(self.app.drawing.marks.getpixel((78, 30))[3], 255)

    def test_restore_annotations_per_axis_pair(self) -> None:
        self.click_tool("pencil")
        self.stroke(30)
        first = self.canvas.current_image.copy()
        self.app.select_axis("X", "discount")
        self.assertIsNone(self.app.drawing.marks.getbbox())
        self.click_tool("pencil")
        self.stroke(50)
        second = self.canvas.current_image.copy()
        self.app.undo()
        self.app.select_axis("X", "order_quantity")
        self.assertEqual(self.canvas.current_image, first)
        self.assertFalse(self.app.drawing.can_redo)
        self.assert_export()
        self.app.undo()
        self.assertIsNone(self.app.drawing.marks.getbbox())
        self.app.select_axis("X", "discount")
        self.app.redo()
        self.assertEqual(self.canvas.current_image, second)
        self.app.select_axis("Y", "discount")
        self.assertIsNone(self.app.drawing.marks.getbbox())
        self.app.select_axis("Y", "sales")
        self.assertEqual(self.canvas.current_image, second)

    def test_eraser_crossing(self):
        background = self.app.background.copy()
        self.click_tool("pencil")
        self.stroke(30)
        self.drag_between((70, 10), (70, 75))
        before = self.canvas.current_image.copy()
        self.click_tool("eraser")
        self.stroke(100)
        self.assertEqual(self.canvas.current_image, before)
        self.drag_between((70, 30), (70, 30))
        drawing = self.app.drawing
        self.assertEqual(drawing.marks.getpixel((70, 30))[3], 0)
        self.assertEqual(drawing.marks.getpixel((45, 30))[3], 255)
        self.assertEqual(drawing.marks.getpixel((70, 55))[3], 255)
        self.assertEqual(self.app.background, background)
        self.assert_export()
        self.app.undo()
        self.assertEqual(before, self.canvas.current_image)
        self.stroke(100)
        self.assertTrue(drawing.can_redo)
        self.app.redo()
        self.assertEqual(drawing.marks.getpixel((70, 30))[3], 0)

    def test_redo_keys_and_branch(self):
        self.window.focus_force()
        self.window.update()
        self.click_tool("pencil")
        self.app.redo()
        self.stroke(30)
        first = self.canvas.current_image.copy()
        self.stroke(65)
        second = self.canvas.current_image.copy()
        shortcuts = ["<Control-y>", "<Control-Shift-Z>"]
        if self.window.tk.call("tk", "windowingsystem") == "aqua":
            shortcuts.append("<Command-Shift-Z>")
        for shortcut in shortcuts:
            with self.subTest(shortcut=shortcut):
                self.app.undo()
                self.assertEqual(first, self.canvas.current_image)
                self.canvas.event_generate(shortcut)
                self.window.update()
                self.assertEqual(second, self.canvas.current_image)
        self.app.undo()
        self.canvas.event_generate("<ButtonPress-1>", x=45, y=90)
        active = self.canvas.current_image.copy()
        self.assertEqual(str(self.controls.redo["state"]), "disabled")
        self.app.redo()
        self.app.undo()
        self.assertEqual(self.canvas.current_image, active)
        self.canvas.event_generate("<ButtonRelease-1>", x=45, y=90)
        self.assertFalse(self.app.drawing.can_redo)
        self.app.undo()
        self.assertEqual(first, self.canvas.current_image)
        self.assertFalse(self.app.drawing.can_undo)
