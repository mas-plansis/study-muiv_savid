"""Проверяем выбор осей и сохранение видимого графика на данных варианта 12м."""

import sys
import tkinter
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from matplotlib.markers import MarkerStyle
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas

import config
import data_scatter
import data_visual
from charts import scatter
from components.axis_selector import styles as axis_selector_styles
from components.header import native
from components.toolbar import styles as toolbar_styles
from services import image_export
from styles import layout, theme


class TickTests(unittest.TestCase):
    def test_repeated_pairs_remain_aligned(self) -> None:
        table = pandas.DataFrame({"first": [1, None, 1, 2, 3], "second": [5, 8, 5, None, 9]})
        horizontal, vertical = scatter.prepare_pairs(table, "first", "second")
        self.assertEqual(list(zip(horizontal, vertical, strict=True)), [(1, 5), (1, 5), (3, 9)])
        self.assertEqual(horizontal.index.tolist(), [0, 2, 4])

    def test_small_ticks(self):
        for value in (4e-8, -4e-8, 1.25e-10, 1e-6, 0.0, -0.0):
            label = scatter.format_tick(value, 0)
            self.assertEqual(float(label.replace(",", ".")), value)
        self.assertEqual(scatter.format_tick(-0.0, 0), "0")
        self.assertEqual(scatter.format_tick(1234.5, 0), "1 234,5")


class HeaderTests(unittest.TestCase):
    def test_linux_zoom(self):
        window = Mock()
        window.tk.call.return_value = "x11"
        window.tk.getboolean.return_value = False
        native.toggle_maximize(window)
        window.attributes.assert_called_with("-zoomed", True)

    def test_windows_restore(self):
        window = Mock()
        window.tk.call.return_value = "win32"
        window.state.return_value = "zoomed"
        native.toggle_maximize(window)
        window.state.assert_called_with("normal")


class ScatterTests(unittest.TestCase):
    def setUp(self):
        self.window = tkinter.Tk()
        self.addCleanup(self.window.destroy)
        self.callback_errors = []
        self.window.report_callback_exception = self.record_callback_error
        self.application = data_visual.SavidApp(self.window, data_visual.dataset.df)
        self.window.update()
        self.application.update_chart()
        self.window.update()

    def record_callback_error(self, error_type, error, traceback):
        self.callback_errors.append(error)

    def tearDown(self):
        self.assertEqual(self.callback_errors, [])

    def click(self, button):
        button.event_generate("<ButtonPress-1>", x=10, y=10)
        button.event_generate("<ButtonRelease-1>", x=10, y=10)

    def test_button_states(self):
        application = self.application
        button = application.vertical_selector.buttons["discount"]
        self.assertEqual(button["cursor"], "arrow")
        button.event_generate("<Enter>")
        hover = button.background_image.get(15, 15)
        button.event_generate("<ButtonPress-1>", x=10, y=10)
        self.assertNotEqual(button.background_image.get(15, 15), hover)
        self.assertEqual(application.y_axis, "sales")
        button.event_generate("<ButtonRelease-1>", x=-1, y=10)
        self.assertEqual(application.y_axis, "sales")
        button.event_generate("<FocusOut>")
        button.event_generate("<FocusIn>")
        self.assertEqual(
            button.background_image.get(15, 0), tuple(bytes.fromhex(theme.ACCENT_COLOR[1:]))
        )
        self.click(button)
        button.event_generate("<Leave>")
        self.assertIs(button.style, axis_selector_styles.SELECTED_COLUMN_BUTTON)
        self.assertEqual(application.y_axis, "discount")

    def test_disabled_style(self):
        for style in (
            axis_selector_styles.COLUMN_BUTTON,
            axis_selector_styles.SELECTED_COLUMN_BUTTON,
            toolbar_styles.SAVE_BUTTON,
        ):
            with self.subTest(icon=style.icon):
                colors = style.colors(enabled=False, hovered=True, pressed=True, focused=True)
                self.assertEqual(colors, (style.disabled, style.disabled))

    def test_figma_layout(self):
        """Сверяем размеры и положение элементов с исходным макетом."""
        self.assertEqual((layout.INITIAL_WINDOW_WIDTH, layout.INITIAL_WINDOW_HEIGHT), (1438, 861))
        self.window.geometry("1438x861")
        self.window.update()
        application = self.application

        def bounds(widget):
            return (
                widget.winfo_rootx() - self.window.winfo_rootx(),
                widget.winfo_rooty() - self.window.winfo_rooty(),
                widget.winfo_width(),
                widget.winfo_height(),
            )

        header = application.header
        self.assertEqual(bounds(header), (0, 0, 1438, 36))
        self.assertEqual(header.title["text"], self.window.title())
        self.assertEqual(bounds(header.close_button), (1390, 0, 48, 36))
        self.assertEqual(bounds(header.maximize_button), (1342, 0, 48, 36))
        self.assertEqual(bounds(header.minimize_button), (1294, 0, 48, 36))
        self.assertEqual(bounds(application.canvas), (311, 110, 1105, 497))
        self.assertEqual(bounds(application.toolbar.save_button), (308, 44, 187, 36))
        self.assertEqual(bounds(application.horizontal_selector), (289, 631, 1149, 215))
        self.assertEqual(bounds(application.vertical_selector), (0, 36, 287, 595))
        for index, name in enumerate(application.column_names):
            horizontal = application.horizontal_selector.buttons[name]
            vertical = application.vertical_selector.buttons[name]
            row, col = divmod(index, 3)
            left, top, width, height = bounds(horizontal)
            self.assertEqual(left, 303 + 376 * col)
            self.assertAlmostEqual(top, 694 + 49 * row, delta=1)
            self.assertEqual(width, 366)
            self.assertAlmostEqual(height, 43, delta=1)
            left, top, width, height = bounds(vertical)
            self.assertEqual((left, width), (9, 268))
            self.assertEqual(top, 99 + index * 49)
            self.assertEqual(height, horizontal.winfo_height())
            for button in (horizontal, vertical):
                self.assertEqual(button["cursor"], "arrow")
                self.assertEqual(
                    button.coords(button.find_all()[1]), [25, button.winfo_height() // 2]
                )

    def test_header_drag_after_click(self):
        header = self.application.header
        with patch.object(native, "toggle_maximize") as toggle:
            header.start_double_click(Mock(x_root=250, y_root=100))
            header.move_to(280, 120)
            header.stop_drag(None)
            toggle.assert_not_called()
            header.start_double_click(Mock(x_root=280, y_root=120))
            header.stop_drag(None)
            toggle.assert_called_once_with(self.window)

    def test_drag_from_maximized_window(self):
        header = self.application.header
        header.expanded = True
        with patch.object(native, "toggle_maximize") as restore:
            header.start_drag(Mock(x_root=300, y_root=100))
            header.move_to(350, 110)
            header.move_to(370, 140)
            restore.assert_called_once_with(self.window)
            self.assertFalse(header.expanded)
            header.stop_drag()

    @unittest.skipUnless(sys.platform == "darwin", "Требуется macOS")
    def test_menu_bar_restore(self):
        """Восстанавливаем свёрнутое окно нажатием на значок в строке меню."""
        self.click(self.application.header.minimize_button)
        self.window.after(900, self.window.quit)
        self.window.mainloop()
        self.assertEqual(self.window.state(), "iconic")
        tray = self.application.tray
        self.assertIsNotNone(tray.icon)
        tray.icon.button().performSelector_withObject_afterDelay_("performClick:", None, 0.1)
        self.window.after(1200, self.window.quit)
        self.window.mainloop()
        self.assertEqual(self.window.state(), "normal")
        self.assertIsNone(tray.icon)

    def test_header_controls(self):
        header = self.application.header
        with patch.object(native, "toggle_maximize") as toggle:
            self.click(header.maximize_button)
            toggle.assert_called_once_with(self.window)
        for button in (header.close_button, header.minimize_button):
            with patch.object(button, "action") as action:
                button.event_generate("<Enter>")
                self.assertEqual(
                    button.background_image.get(4, 4), tuple(bytes.fromhex(button.style.hover[1:]))
                )
                self.click(button)
                action.assert_called_once()
                self.assertIsNone(header.drag_origin)

    def test_button_corners(self):
        """Сверяем заливку и скругления у выбранных полей и кнопки экспорта."""
        application = self.application
        for button in (
            application.toolbar.save_button,
            application.horizontal_selector.buttons[application.x_axis],
            application.vertical_selector.buttons[application.y_axis],
        ):
            background = button.background_image
            width = button.winfo_width()
            height = button.winfo_height()
            self.assertEqual((background.width(), background.height()), (width, height))
            for left in (0, width - 1):
                for top in (0, height - 1):
                    self.assertTrue(background.transparency_get(left, top))
            self.assertFalse(background.transparency_get(width // 2, 0))
            self.assertFalse(background.transparency_get(0, height // 2))

    def test_axis_buttons(self):
        application = self.application
        columns = ["order_quantity", "sales", "discount", "discount_value"]
        self.assertEqual(
            list(application.horizontal_selector.buttons), list(application.table.columns)
        )
        self.assertEqual(
            list(application.vertical_selector.buttons), list(application.table.columns)
        )
        self.assertEqual(application.x_axis, columns[0])
        self.assertEqual(application.y_axis, columns[1])
        for x_axis in columns:
            self.click(application.horizontal_selector.buttons[x_axis])
            for y_axis in columns:
                self.click(application.vertical_selector.buttons[y_axis])
                self.window.update()
                self.assertEqual(application.x_axis, x_axis)
                self.assertEqual(application.y_axis, y_axis)
                self.assertIsNotNone(application.canvas.current_image)
                expected_image = data_visual.visual.render_chart(
                    application.table,
                    x_axis,
                    y_axis,
                    "histogram" if x_axis == y_axis else "scatter",
                    "YlOrRd",
                    application.canvas.winfo_width(),
                    application.canvas.winfo_height(),
                )
                self.assertEqual(
                    application.canvas.current_image.tobytes(), expected_image.tobytes()
                )
                horizontal, vertical = scatter.prepare_pairs(application.table, x_axis, y_axis)
                self.assertEqual(len(horizontal), 2750)
                if x_axis == y_axis:
                    self.assertTrue(horizontal.equals(vertical))
        self.assertEqual(len(application.canvas.find_all()), 2)

    def test_chart_labels_and_points(self):
        application = self.application
        figure = scatter.Figure(figsize=(9, 5))
        with patch.object(scatter, "Figure", return_value=figure):
            application.select_axis("X", "discount")
            axes = figure.axes[0]
            self.assertEqual(axes.get_xlabel(), "discount")
            self.assertEqual(axes.get_ylabel(), "sales")
            # Вариант маркера № 7 в индивидуальном задании.
            star = MarkerStyle("*")
            expected = star.get_path().transformed(star.get_transform())
            actual = axes.collections[0].get_paths()[0]
            self.assertEqual(actual.vertices.tolist(), expected.vertices.tolist())
            self.assertEqual(actual.codes.tolist(), expected.codes.tolist())
            points = axes.collections[0].get_offsets()
            self.assertEqual(len(points), 2750)
            self.assertTrue((points[:, 0] == application.table["discount"].to_numpy()).all())
            self.assertTrue((points[:, 1] == application.table["sales"].to_numpy()).all())

    def test_continuous_resize(self):
        """Проверяем обе оси изменения размера без запуска таймеров Tk."""
        canvas = self.application.canvas
        for width, height in ((1100, 690), (1170, 690), (1240, 690), (1240, 740), (1240, 790)):
            self.window.geometry(f"{width}x{height}")
            self.window.update_idletasks()
            self.assertEqual(
                (self.window.winfo_width(), self.window.winfo_height()), (width, height)
            )
            expected = canvas.winfo_width(), canvas.winfo_height()
            self.assertEqual(canvas.current_image.size, expected)
            self.assertEqual((canvas.graph_photo.width(), canvas.graph_photo.height()), expected)

    def test_resize(self):
        application = self.application
        for geometry in ("1000x650", "1240x780"):
            self.window.geometry(geometry)
            self.window.update()
            expected_size = application.canvas.winfo_width(), application.canvas.winfo_height()
            self.assertEqual(application.canvas.current_image.size, expected_size)

    def test_export(self):
        application = self.application
        with (
            TemporaryDirectory() as directory,
            patch.object(config, "GRAPH_DIRECTORY", Path(directory) / "output"),
            patch.object(image_export, "datetime") as clock,
        ):
            clock.now.return_value = datetime(2026, 12, 16, 9, 5, 2)
            self.click(application.toolbar.save_button)
            saved_file = Path(directory) / "output" / "graph09_05_02.png"
            with Image.open(saved_file) as graph:
                self.assertEqual(graph.format, "PNG")
                self.assertEqual(graph.tobytes(), application.canvas.current_image.tobytes())
            with patch.object(tkinter.messagebox, "askyesno", return_value=False) as confirm:
                application.save_graph()
                confirm.assert_called_once()
            with (
                patch.object(config, "GRAPH_DIRECTORY", saved_file),
                patch.object(tkinter.messagebox, "showerror") as warning,
            ):
                application.save_graph()
                warning.assert_called_once()
            self.assertIsNotNone(application.canvas.current_image)

    def test_save_during_resize(self):
        application = self.application
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "resized.png"
            self.window.geometry("1010x665")
            self.window.update_idletasks()
            with patch.object(image_export, "graph_path", return_value=destination):
                application.save_graph()
            with Image.open(destination) as saved:
                expected = application.canvas.winfo_width(), application.canvas.winfo_height()
                self.assertEqual(saved.size, expected)
                self.assertEqual(saved.tobytes(), application.canvas.current_image.tobytes())

    def test_missing_pairs(self):
        application = self.application
        application.table = pandas.DataFrame(
            {"order_quantity": [1, None, 3], "sales": [None, 2, 4]}
        )
        horizontal, vertical = scatter.prepare_pairs(application.table, "order_quantity", "sales")
        self.assertEqual(list(zip(horizontal, vertical)), [(3, 4)])
        application.table = application.table.iloc[:2]
        application.update_chart()
        self.assertIsNone(application.canvas.current_image)
        self.assertEqual(str(application.toolbar.save_button["state"]), "disabled")
        application.select_axis("Y", "order_quantity")
        self.assertIsNotNone(application.canvas.current_image)


class ExportTests(unittest.TestCase):
    def test_overwrite_requires_confirmation(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "graph09_05_02.png"
            first_graph = Image.new("RGB", (10, 10), "blue")
            second_graph = Image.new("RGB", (20, 20), "red")
            image_export.save_png(first_graph, destination)
            with self.assertRaises(FileExistsError):
                image_export.save_png(second_graph, destination)
            with Image.open(destination) as saved:
                self.assertEqual(saved.tobytes(), first_graph.tobytes())
            image_export.save_png(second_graph, destination, overwrite=True)
            with Image.open(destination) as saved:
                self.assertEqual(saved.tobytes(), second_graph.tobytes())
            self.assertEqual(list(Path(directory).iterdir()), [destination])

    def test_failed_write_preserves_previous_graph(self):
        with TemporaryDirectory() as directory:
            destination = Path(directory) / "graph09_05_02.png"
            image = Image.new("RGB", (10, 10), "blue")
            image.save(destination)
            previous_graph = destination.read_bytes()

            def interrupted_write(output_file, **options):
                if isinstance(output_file, Path):
                    output_file.write_bytes(b"partial")
                    raise OSError("Ошибка записи")
                output_file.write(b"partial")
                raise OSError("Ошибка записи")

            with (
                patch.object(image, "save", side_effect=interrupted_write),
                self.assertRaises(OSError),
            ):
                image_export.save_png(image, destination, overwrite=True)
            self.assertEqual(destination.read_bytes(), previous_graph)
            self.assertEqual(list(Path(directory).iterdir()), [destination])


class PrimaryVisualizationTests(unittest.TestCase):
    def test_numeric_axes_and_diagonal(self):
        """Проверяем самостоятельную работу задания 2 с общими компонентами."""
        window = tkinter.Tk()
        self.addCleanup(window.destroy)
        app = data_scatter.ScatterApp(window, data_scatter.dataset.df)
        window.geometry("1438x861")
        window.update()
        columns = ["order_quantity", "sales", "discount", "discount_value"]
        for selector in (app.horizontal_selector, app.vertical_selector):
            self.assertEqual(list(selector.buttons), columns)
        self.assertEqual(len(app.horizontal_selector.dividers), 3)
        window.geometry("1000x650")
        window.update()
        for name, button in app.horizontal_selector.buttons.items():
            app.horizontal_selector.select(name)
            items = button.find_all()
            self.assertGreaterEqual(button.winfo_width(), 160)
            self.assertLess(button.bbox(items[2])[2], button.bbox(items[3])[0])
        app.horizontal_selector.select("order_quantity")
        window.geometry("1438x861")
        window.update()
        self.assertEqual(app.canvas.current_image.size, (1105, 552))
        app.select_axis("Y", "order_quantity")
        expected = scatter.render_chart(app.table, "order_quantity", "order_quantity", 1105, 552)
        self.assertTrue(app.canvas.current_image.tobytes() == expected.tobytes())


if __name__ == "__main__":
    unittest.main()
