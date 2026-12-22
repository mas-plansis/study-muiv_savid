"""Проверяем выбор графиков, палитры и сохранение в улучшенной версии."""

import itertools
import tkinter
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
from matplotlib import colormaps
from PIL import Image

import config
from charts import visual
from components.button import ActionButton
from components.header import Header
from components.window import start_application
from data_scatter import ScatterApp
from data_visual import SavidApp, chart_type, dataset


class ChartTests(unittest.TestCase):
    def test_combinations(self):
        table = dataset.df
        numeric, categories = dataset.classify_columns(table)
        kinds = Counter(
            chart_type(x_axis, y_axis, categories)
            for x_axis, y_axis in itertools.product(table, repeat=2)
        )
        self.assertEqual(kinds, {"histogram": 4, "pie": 5, "scatter": 12, "bar": 40, "box": 20})
        for x_axis, y_axis in itertools.product(categories, numeric):
            self.assertEqual(chart_type(x_axis, y_axis, categories), "bar")
            self.assertEqual(chart_type(y_axis, x_axis, categories), "box")
        self.assertEqual(chart_type("order_date", "customer", categories), "bar")

    def test_palettes(self):
        self.assertEqual(config.DEFAULT_PALETTE, "YlOrRd")
        self.assertEqual(len(config.PALETTES), 29)
        self.assertEqual(len(set(config.PALETTES)), 29)
        for name in config.PALETTES:
            self.assertIn(name, colormaps)

    def test_labels_at_minimum_size(self):
        for x_axis, y_axis, kind in (
            ("order_quantity", "discount_value", "scatter"),
            ("sales", "customer", "box"),
            ("sales", "product_sub_category", "box"),
            ("order_quantity", "order_quantity", "histogram"),
            ("order_status", "sales", "bar"),
        ):
            with self.subTest(x_axis=x_axis, y_axis=y_axis):
                figure, axes = visual.scatter.create_plot(667, 286)
                with patch.object(visual.scatter, "create_plot", return_value=(figure, axes)):
                    visual.render_chart(dataset.df, x_axis, y_axis, kind, "winter", 667, 286)
                renderer = figure.canvas.get_renderer()
                labels = [axes.yaxis.label, axes.xaxis.label, *figure.texts]
                for axis in (axes.xaxis, axes.yaxis):
                    lower, upper = sorted(axis.get_view_interval())
                    ticks = [
                        tick.label1
                        for tick in axis.get_major_ticks()
                        if lower <= tick.get_loc() <= upper and tick.label1.get_visible()
                    ]
                    self.assertGreaterEqual(len(ticks), 2)
                    labels.extend(ticks)
                for first, second in itertools.combinations(labels, 2):
                    self.assertFalse(
                        first.get_window_extent(renderer).overlaps(
                            second.get_window_extent(renderer)
                        ),
                        (first.get_text(), second.get_text()),
                    )

    def test_large_category_counts(self):
        counts = pd.Series(np.arange(100, 0, -1))
        colors = colormaps["winter"](np.linspace(0.25, 0.95, len(counts)))
        _, bars = visual.scatter.create_plot(667, 286)
        visual.draw_bars(bars, counts, colors, 667)
        rectangles = bars.collections[0].get_paths()
        np.testing.assert_allclose([path.vertices[:, 1].max() for path in rectangles], counts)
        self.assertEqual(bars.get_ylim()[0], 0)

        _, pie = visual.scatter.create_plot(667, 286)
        visual.draw_pie(pie, counts, colors, 286)
        sectors = pie.collections[0].get_paths()
        self.assertEqual(len(sectors), len(counts))
        angles = np.deg2rad(90 - 360 * counts.cumsum().to_numpy() / counts.sum())
        np.testing.assert_allclose(
            [path.vertices[0] for path in sectors],
            np.column_stack((np.cos(angles), np.sin(angles))),
            atol=1e-6,
        )
        np.testing.assert_allclose(pie.collections[0].get_facecolors(), colors)

    def test_distributions(self):
        table = pd.DataFrame(
            {"amount": [1.0, 2.0, 3.0, 4.0, 11.0, None], "group": ["A", "A", "A", "B", "B", "B"]}
        )
        with patch.object(
            visual.scatter, "finish_plot", side_effect=lambda fig, ax, width, height: ax
        ):

            def plot(x_axis, y_axis):
                return visual.render_chart(
                    table,
                    x_axis,
                    y_axis,
                    chart_type(x_axis, y_axis, {"group"}),
                    "winter",
                    760,
                    420,
                )

            bars = plot("group", "amount").patches
            self.assertEqual([bar.get_height() for bar in bars], [3, 3])
            histogram = plot("amount", "amount")
            hist = histogram.patches
            self.assertEqual([label.get_text() for label in histogram.texts], list("1111000001"))
            self.assertEqual(len(hist), 10)
            np.testing.assert_allclose([bar.get_width() for bar in hist], 1)
            self.assertEqual(sum(bar.get_height() for bar in hist), 5)
            wedges = plot("group", "group").patches
            np.testing.assert_allclose(
                [wedge.theta2 - wedge.theta1 for wedge in wedges], [180, 180]
            )
            boxes = plot("amount", "group").collections
            np.testing.assert_allclose(boxes[1].get_paths()[0].vertices[:2, 0], [1.5, 2.5])
            np.testing.assert_allclose(boxes[2].get_segments()[0][:, 0], 2)
            table["amount"] = np.nan
            self.assertIsNone(plot("amount", "group"))
            self.assertEqual(len(plot("group", "amount").patches), 2)


class StartupTests(unittest.TestCase):
    def test_cancel_load(self):
        root = tkinter.Tk()
        with (
            patch.object(dataset, "load_error", "Файл не найден."),
            patch.object(root, "destroy") as close,
        ):
            start_application(root, SavidApp)
            root.update()
            panel = root.children["load_error"]
            actions = {
                widget.itemcget("caption", "text"): widget
                for widget in panel.children["actions"].winfo_children()
                if isinstance(widget, ActionButton)
            }
            self.assertEqual(set(actions), {"Повторить", "Отменить"})
            header = next(widget for widget in root.winfo_children() if isinstance(widget, Header))
            controls = [
                widget for widget in header.winfo_children() if isinstance(widget, ActionButton)
            ]
            self.assertEqual(controls, [header.close_button])
            self.assertFalse(header.bind("<Double-Button-1>"))
            self.assertEqual(
                panel.children["actions"].winfo_x() + panel.children["actions"].winfo_width(),
                panel.winfo_width() - 32,
            )
            cancel = actions["Отменить"]
            self.assertLess(actions["Повторить"].winfo_x(), cancel.winfo_x())
            cancel.event_generate("<ButtonPress-1>", x=10, y=10)
            cancel.event_generate("<ButtonRelease-1>", x=10, y=10)
            close.assert_called_once_with()
        root.destroy()

    def test_incompatible_file_and_retry(self):
        original = config.DATA_FILE.read_bytes()
        for application in (ScatterApp, SavidApp):
            with self.subTest(application=application), TemporaryDirectory() as folder:
                path = Path(folder) / "dataset.csv"
                path.write_text("name,price\nBook,100\n", encoding="utf-8")
                with (
                    patch.object(config, "DATA_FILE", path),
                    patch.object(dataset, "df"),
                    patch.object(dataset, "load_error"),
                ):
                    dataset.refresh_dataset()
                    self.assertIsNone(dataset.df)
                    root = tkinter.Tk()
                    try:
                        root.withdraw()
                        start_application(root, application)
                        root.deiconify()
                        root.update()
                        panel = root.children["load_error"]
                        widgets = panel.winfo_children()
                        self.assertTrue(root.winfo_ismapped())
                        self.assertTrue(
                            any(
                                "Сумма продаж" in widget.cget("text")
                                for widget in widgets
                                if isinstance(widget, tkinter.Label)
                            )
                        )
                        retry = next(
                            widget
                            for widget in panel.children["actions"].winfo_children()
                            if isinstance(widget, ActionButton)
                            and widget.itemcget("caption", "text") == "Повторить"
                        )
                        path.unlink()
                        retry.action()
                        self.assertTrue(panel.winfo_exists())
                        self.assertIn("Файл не найден", dataset.load_error)
                        path.write_bytes(bytes([255, 254, 200]))
                        retry.action()
                        self.assertIn("Неверная кодировка", dataset.load_error)
                        path.write_text('name,"price', encoding="utf-8")
                        retry.action()
                        self.assertIn("Неверный формат CSV", dataset.load_error)
                        path.write_bytes(original)
                        retry.action()
                        root.update()
                        self.assertIsNone(dataset.load_error)
                        self.assertFalse(panel.winfo_exists())
                        header = next(
                            widget for widget in root.winfo_children() if isinstance(widget, Header)
                        )
                        self.assertTrue(header.minimize_button.winfo_ismapped())
                        self.assertTrue(header.maximize_button.winfo_ismapped())
                        self.assertTrue(root.winfo_ismapped())
                        self.assertTrue(
                            any(
                                isinstance(widget, tkinter.Canvas)
                                for widget in root.winfo_children()
                            )
                        )
                    finally:
                        root.destroy()


class VisualTests(unittest.TestCase):
    def setUp(self):
        self.root = tkinter.Tk()
        self.addCleanup(self.root.destroy)
        self.errors = []
        self.root.report_callback_exception = lambda kind, error, trace: self.errors.append(error)
        self.app = SavidApp(self.root, dataset.df)
        self.root.update()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_full_legend(self) -> None:
        """Проверяем последнюю категорию за пределами видимой части списка."""
        self.app.select_axis("X", "customer")
        self.app.select_axis("Y", "customer")
        self.root.update()
        button = self.app.legend_button
        self.assertTrue(button.winfo_ismapped())
        self.assertIs(
            self.root.winfo_containing(button.winfo_rootx() + 8, button.winfo_rooty() + 8), button
        )
        button.invoke()
        self.root.update()
        dialog = self.root.grab_current()
        self.assertIsInstance(dialog, tkinter.Toplevel)
        rows = next(child for child in dialog.winfo_children() if isinstance(child, tkinter.Text))
        counts = dataset.df["customer"].value_counts()
        lines = rows.get("1.0", "end").strip().splitlines()
        self.assertEqual(len(lines), len(counts))
        self.assertTrue(lines[-1].endswith(f"{counts.index[-1]}  ·  {counts.iloc[-1]}"))
        rows.yview_moveto(1)
        self.root.update()
        self.assertAlmostEqual(rows.yview()[1], 1)
        dialog.destroy()
        self.app.select_axis("X", "product_category")
        self.app.select_axis("Y", "product_category")
        self.root.update()
        self.assertFalse(button.winfo_ismapped())

    def test_axes_and_menu(self):
        self.root.geometry("1000x650")
        self.root.update()
        for selector in (self.app.horizontal_selector, self.app.vertical_selector):
            self.assertEqual(list(selector.buttons), list(dataset.df.columns))
            for button in selector.buttons.values():
                self.assertTrue(button.winfo_ismapped())
                self.assertGreaterEqual(button.winfo_height(), 24)
                self.assertLessEqual(
                    button.winfo_y() + button.winfo_height(), button.master.winfo_height()
                )
        status = self.app.toolbar.status
        self.app.toolbar.show_status("Сохранено: graph12_34_56.png")
        self.root.update()
        self.assertGreaterEqual(status.winfo_width(), status.winfo_reqwidth())
        self.assertGreaterEqual(status.winfo_height(), status.winfo_reqheight())
        palette = self.app.palette
        self.assertEqual(palette.value, "YlOrRd")
        palette.button.event_generate("<ButtonPress-1>", x=8, y=8)
        palette.button.event_generate("<ButtonRelease-1>", x=8, y=8)
        self.root.update()
        self.assertTrue(palette.popup.winfo_ismapped())
        self.assertLessEqual(
            palette.popup.winfo_rooty() + palette.popup.winfo_height(),
            self.root.winfo_rooty() + self.root.winfo_height(),
        )
        self.assertEqual(palette.popup.winfo_toplevel(), palette.popup)
        previous = self.app.canvas.current_image.tobytes()
        palette.listing.event_generate("<ButtonPress-1>", x=32, y=50)
        self.root.update()
        self.assertEqual(palette.value, "OrRd")
        self.assertFalse(previous == self.app.canvas.current_image.tobytes())
        self.assertFalse(palette.popup.winfo_ismapped())

    def test_palette_dismissal(self):
        """Меню закрывается кнопкой и щелчком по холсту без смены палитры."""
        palette = self.app.palette

        def click(widget):
            widget.event_generate("<ButtonPress-1>", x=15, y=15)
            self.root.update()
            widget.event_generate("<ButtonRelease-1>", x=15, y=15)
            self.root.update()

        for target in (palette.button, self.app.canvas):
            click(palette.button)
            self.assertTrue(palette.listing.winfo_ismapped())
            click(target)
            self.assertFalse(palette.listing.winfo_ismapped())
            self.assertEqual(palette.popup.state(), "withdrawn")
            self.assertEqual(palette.value, config.DEFAULT_PALETTE)

    def test_long_axis_caption(self) -> None:
        """Сокращаем только подпись, выбор и подсказка используют исходное имя."""
        name = "product_sub_category"
        self.root.geometry("1000x650")
        self.root.update()
        selector = self.app.horizontal_selector
        button = selector.buttons[name]
        button.action()
        self.root.update()
        self.assertEqual(self.app.x_axis, name)
        self.assertGreaterEqual(button.winfo_width(), 160)
        text = button.find_all()[2]
        self.assertTrue(button.itemcget(text, "text").endswith("..."))
        self.assertLess(button.bbox(text)[2], button.bbox(button.find_all()[3])[0])
        with patch.object(self.app.tooltip, "schedule") as schedule:
            button.event_generate("<Enter>")
            schedule.assert_called_once_with(button, name)
        self.root.geometry("1438x861")
        self.root.update()
        self.assertEqual(button.itemcget(button.find_all()[2], "text"), name)
        self.assertFalse(button.shortened)

    def test_axis_scroll_and_fixed_height(self) -> None:
        """Проверяем прокрутку, фокус и возврат списка к верхнему краю."""
        selector = self.app.vertical_selector
        viewport = selector.viewport
        buttons = list(selector.buttons.values())
        first, last = buttons[0], buttons[-1]
        for geometry, overflow in (("1438x861", False), ("1000x650", True), ("1438x861", False)):
            self.root.geometry(geometry)
            self.root.update()
            self.assertEqual(bool(selector.scrollbar.winfo_ismapped()), overflow)
            self.assertEqual(viewport.yview()[0], 0)
            for name, button in selector.buttons.items():
                self.assertEqual(button.winfo_height(), 43)
                self.assertEqual(
                    button.winfo_height(), self.app.horizontal_selector.buttons[name].winfo_height()
                )
            if not overflow:
                self.assertEqual(first.winfo_rooty() - viewport.winfo_rooty(), 3)
                continue
            first.event_generate("<MouseWheel>", delta=-120)
            self.root.update()
            self.assertGreater(viewport.yview()[0], 0)
            first.focus_force()
            self.root.update()
            self.assertGreaterEqual(first.winfo_rooty(), viewport.winfo_rooty())
            last.focus_force()
            self.root.update()
            self.assertLessEqual(
                last.winfo_rooty() + last.winfo_height(),
                viewport.winfo_rooty() + viewport.winfo_height(),
            )
            last.action()
            self.assertEqual(self.app.y_axis, "product_sub_category")
        self.assertEqual(self.app.y_axis, "product_sub_category")

    def test_palette_scrollbar(self):
        palette = self.app.palette
        palette.toggle()
        self.root.update()
        scrollbar = palette.scrollbar
        self.assertTrue(scrollbar.winfo_ismapped())
        self.assertGreater(scrollbar.first, 0)
        self.assertLess(scrollbar.last, 1)
        for end in (0, scrollbar.winfo_height()):
            scrollbar.event_generate(
                "<ButtonPress-1>", x=8, y=(scrollbar.top + scrollbar.bottom) // 2
            )
            scrollbar.event_generate("<B1-Motion>", x=8, y=end)
            scrollbar.event_generate("<ButtonRelease-1>", x=8, y=end)
            self.root.update()
            self.assertEqual(scrollbar.last if end else scrollbar.first, 1 if end else 0)
        scrollbar.event_generate("<ButtonPress-1>", x=8, y=5)
        scrollbar.event_generate("<ButtonRelease-1>", x=8, y=5)
        self.root.update()
        self.assertLess(scrollbar.last, 1)
        self.assertEqual(palette.value, config.DEFAULT_PALETTE)
        self.assertTrue(palette.popup.winfo_ismapped())

    def test_palette_keyboard(self):
        palette = self.app.palette
        for key, expected in [("End", "winter"), ("Home", "viridis")]:
            palette.toggle()
            self.root.update()
            palette.key(SimpleNamespace(keysym=key))
            palette.key(SimpleNamespace(keysym="Return"))
            self.root.update()
            self.assertEqual(palette.value, expected)
        palette.toggle()
        self.root.update()
        palette.key(SimpleNamespace(keysym="Down"))
        palette.key(SimpleNamespace(keysym="Escape"))
        self.assertEqual(palette.value, "viridis")

    def test_change_palette_and_export(self):
        app = self.app
        with TemporaryDirectory() as folder:
            for chart_index, (x_axis, y_axis) in enumerate(
                [
                    ("order_quantity", "sales"),
                    ("discount", "discount"),
                    ("product_category", "product_category"),
                    ("product_category", "order_status"),
                    ("sales", "product_category"),
                ]
            ):
                app.horizontal_selector.buttons[x_axis].action()
                app.vertical_selector.buttons[y_axis].action()
                before = app.canvas.current_image.tobytes()
                app.palette.choose(
                    config.PALETTES.index("winter" if chart_index % 2 == 0 else "summer")
                )
                image = app.canvas.current_image
                self.assertFalse(before == image.tobytes())
                path = Path(folder) / f"{chart_index}.png"
                with patch("services.image_export.graph_path", return_value=path):
                    app.save_graph()
                with Image.open(path) as saved:
                    self.assertEqual(saved.size, image.size)
                    self.assertTrue(saved.tobytes() == image.tobytes())
