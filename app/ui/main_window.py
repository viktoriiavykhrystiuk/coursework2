"""
Головне вікно.
  * зліва -- бічна панель: зображення, алгоритм, параметри, тестова копія, кнопки;
  * вгорі -- картки з головними показниками;
  * по центру -- вкладки "Особливі точки", "Зіставлення", "Порівняння".
"""
import csv
import json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QSplitter, QStyle, QTableWidget, QTableWidgetItem, QTabWidget, QToolBar,
    QVBoxLayout, QWidget,
)

from app.core import pipeline
from app.core.algorithms import ALGORITHMS, UNAVAILABLE
from app.ui import theme
from app.ui.icons import make_icon
from app.ui.image_view import ImageView
from app.ui.widgets import BarChart, ImageSlot, Section, SliderRow, StatCard
from app.ui.worker import Task

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
IMAGE_FILTER = "Зображення (" + " ".join(f"*{e}" for e in sorted(IMAGE_EXT)) + ")"

COMPARE_COLUMNS = ["Алгоритм", "Дескриптор", "Точки 1 / 2", "Детекція, мс",
                   "Зіставлення, мс", "Збіги", "Правильні", "Точність", "Частка збігів"]


def _fmt_pct(x):
    return "—" if x is None else f"{x:.1%}"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Локальні ознаки зображень — SIFT · ORB · BRISK · KAZE · AKAZE")
        self.resize(1360, 860)
        self.setAcceptDrops(True)

        # --- стан ---
        self.img1 = self.img2_file = None
        self.path1 = self.path2 = None
        self.current = None          # AnalysisResult, що зараз показано
        self.comparison = []         # список AnalysisResult з режиму порівняння
        self.run_info = None         # параметри запуску, що дав поточні результати
        self._pending_info = None    # параметри запуску, що зараз виконується
        self._task = None            # фонове завдання, що виконується
        self._theme_name = "dark"

        self._build_actions()
        self._build_ui()
        self.apply_theme("dark")
        self._update_state()

        if UNAVAILABLE:
            self.statusBar().showMessage(
                "Недоступні у цій версії OpenCV: " + ", ".join(UNAVAILABLE)
                + ". Встановіть opencv-contrib-python.")
        else:
            self.statusBar().showMessage(
                "Відкрийте зображення або перетягніть файл у вікно.")

    # =====================================================================
    #                         побудова інтерфейсу
    # =====================================================================

    def _build_actions(self):
        self._icon_names = {}      # дія -> назва іконки (перемальовуються при зміні теми)

        def act(text, slot, shortcut=None, icon_name=None, tip=""):
            a = QAction(text, self)
            if icon_name is not None:
                self._icon_names[a] = icon_name
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.setToolTip(f"{tip or text}" + (f"  ·  {shortcut}" if shortcut else ""))
            a.triggered.connect(slot)
            return a

        self.act_open1 = act("Зображення 1", self.open_image1, "Ctrl+O", "image",
                             "Відкрити перше зображення")
        self.act_open2 = act("Зображення 2", self.open_image2, "Ctrl+Shift+O", "images",
                             "Відкрити друге зображення")
        self.act_run = act("Аналіз", self.run_analysis, "Ctrl+R", "play",
                           "Виконати аналіз вибраним алгоритмом")
        self.act_compare = act("Порівняти всі", self.compare_all, "Ctrl+Shift+R",
                               "compare", "Запустити всі алгоритми і порівняти")
        self.act_save = act("Зберегти", self.save_results, "Ctrl+S", "save",
                            "Зберегти вхідні зображення, параметри та результати")
        self.act_fit = act("Вписати", lambda: self._zoom("fit"), "Ctrl+0", None,
                           "Вписати зображення у вікно, також подвійний клік")
        self.act_100 = act("1:1", lambda: self._zoom("100"), "Ctrl+1", None, "Реальний розмір")
        self.act_zin = act("＋", lambda: self._zoom("in"), "Ctrl+=", None, "Збільшити")
        self.act_zout = act("－", lambda: self._zoom("out"), "Ctrl+-", None, "Зменшити")
        self.act_theme = act("Світла тема", self.toggle_theme, None, None, "Перемкнути тему")

        bar = QToolBar("Інструменти")
        bar.setMovable(False)
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        bar.setIconSize(QSize(18, 18))
        for a in (self.act_open1, self.act_open2):
            bar.addAction(a)
        bar.addSeparator()
        for a in (self.act_run, self.act_compare, self.act_save):
            bar.addAction(a)
        bar.addSeparator()
        for a in (self.act_fit, self.act_100, self.act_zin, self.act_zout):
            bar.addAction(a)
        self.lbl_zoom = QLabel("")
        self.lbl_zoom.setObjectName("muted")
        self.lbl_zoom.setMinimumWidth(60)
        bar.addWidget(self.lbl_zoom)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        bar.addWidget(spacer)
        bar.addAction(self.act_theme)
        self.addToolBar(bar)

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 6)
        layout.setSpacing(10)
        layout.addWidget(self._build_sidebar())
        layout.addLayout(self._build_main_area(), stretch=1)

        self.progress = QProgressBar()
        self.progress.setFixedWidth(220)
        self.progress.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress)

    # ---------- бічна панель ----------

    def _build_sidebar(self):
        inner = QWidget()
        inner.setObjectName("sidebarInner")
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)

        title = QLabel("Аналіз локальних ознак")
        title.setObjectName("appTitle")
        col.addWidget(title)

        # -- зображення --
        sec = Section("Зображення")
        self.slot1 = ImageSlot("Зображення 1", "не вибрано")
        self.slot2 = ImageSlot("Зображення 2", "необов'язково")
        hint = QLabel("Якщо друге зображення не вибране, буде створено тестову копію "
                      "першого. Файли можна перетягнути у вікно.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        for w in (self.slot1, self.slot2, hint):
            sec.body.addWidget(w)
        self.slot1.pickRequested.connect(self.open_image1)
        self.slot1.clearRequested.connect(self.clear_image1)
        self.slot2.pickRequested.connect(self.open_image2)
        self.slot2.clearRequested.connect(self.clear_image2)
        col.addWidget(sec)

        # -- алгоритм --
        sec = Section("Алгоритм")
        self.cmb_algo = QComboBox()
        self.cmb_algo.addItems(ALGORITHMS.keys())
        self.lbl_algo_info = QLabel()
        self.lbl_algo_info.setObjectName("hint")
        self.lbl_algo_info.setWordWrap(True)
        sec.body.addWidget(self.cmb_algo)
        sec.body.addWidget(self.lbl_algo_info)
        self.cmb_algo.currentTextChanged.connect(self._on_algo_changed)
        col.addWidget(sec)

        # -- параметри --
        sec = Section("Параметри")
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.spn_points = QSpinBox()
        self.spn_points.setRange(0, 20000)
        self.spn_points.setSingleStep(100)
        self.spn_points.setSpecialValueText("типово")
        self.spn_points.setToolTip("Максимальна кількість особливих точок.\n"
                                   "«типово» -- без обмеження, для ORB -- 500.")
        form.addRow("Макс. точок:", self.spn_points)
        sec.body.addLayout(form)
        self.sld_ratio = SliderRow("Поріг тесту Лоу", 50, 95, 75, 0.01, "{:.2f}",
                                   "Менше значення -- суворіший відбір збігів.")
        self.sld_draw = SliderRow("Малювати збігів", 10, 300, 80, 1, "{:.0f}",
                                  "Скільки найкращих збігів показувати на малюнку.")
        sec.body.addWidget(self.sld_ratio)
        sec.body.addWidget(self.sld_draw)
        self.sld_draw.slider.valueChanged.connect(self._redraw_matches)
        col.addWidget(sec)

        # -- тестова копія --
        self.sec_copy = Section("Тестова копія")
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.spn_angle = QDoubleSpinBox()
        self.spn_angle.setRange(-180, 180)
        self.spn_angle.setValue(30)
        self.spn_angle.setSuffix("°")
        self.spn_scale = QDoubleSpinBox()
        self.spn_scale.setRange(0.1, 3.0)
        self.spn_scale.setSingleStep(0.1)
        self.spn_scale.setValue(0.7)
        self.spn_scale.setPrefix("×")
        form.addRow("Поворот:", self.spn_angle)
        form.addRow("Масштаб:", self.spn_scale)
        self.sec_copy.body.addLayout(form)
        col.addWidget(self.sec_copy)

        # -- кнопки --
        self.btn_run = QPushButton("Аналізувати")
        self.btn_run.setObjectName("primary")
        self.btn_compare = QPushButton("Порівняти всі алгоритми")
        self.btn_run.clicked.connect(self.run_analysis)
        self.btn_compare.clicked.connect(self.compare_all)
        col.addWidget(self.btn_run)
        col.addWidget(self.btn_compare)
        col.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedWidth(310)
        self._on_algo_changed(self.cmb_algo.currentText())
        return scroll

    # ---------- основна область ----------

    def _build_main_area(self):
        col = QVBoxLayout()
        col.setSpacing(10)

        # -- картки показників --
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_points = StatCard("Особливі точки")
        self.card_matches = StatCard("Збіги після тесту Лоу")
        self.card_correct = StatCard("Правильні збіги")
        self.card_time = StatCard("Час детекції")
        self.card_desc = StatCard("Дескриптор")
        for c in (self.card_points, self.card_matches, self.card_correct,
                  self.card_time, self.card_desc):
            cards.addWidget(c)
        col.addLayout(cards)

        # -- вкладки --
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        # вкладка 1: оригінал поруч з особливими точками
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(8, 8, 8, 8)
        self.view_orig = ImageView("Відкрийте зображення")
        self.view_kp = ImageView("Тут з'являться особливі точки\nпісля натискання «Аналізувати»")
        self.view_orig.link(self.view_kp)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._titled("Оригінал", self.view_orig))
        split.addWidget(self._titled("Особливі точки  ·  коло = масштаб, лінія = орієнтація",
                                     self.view_kp))
        split.setSizes([1, 1])
        lay.addWidget(split)
        self.tabs.addTab(tab, "Особливі точки")

        # вкладка 2: зіставлення
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(8, 8, 8, 8)
        self.view_matches = ImageView("Тут з'явиться зіставлення двох зображень")
        self.lbl_legend = QLabel()
        self.lbl_legend.setObjectName("hint")
        self.lbl_legend.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.lbl_legend)
        lay.addWidget(self.view_matches, 1)
        self.tabs.addTab(tab, "Зіставлення")

        # вкладка 3: порівняння алгоритмів
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(8, 8, 8, 8)
        hint = QLabel("Натисніть «Порівняти всі алгоритми». Клік по рядку показує "
                      "результат цього алгоритму на інших вкладках.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        self.table = QTableWidget(0, len(COMPARE_COLUMNS))
        self.table.setHorizontalHeaderLabels(COMPARE_COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setMaximumHeight(210)
        self.table.itemSelectionChanged.connect(self._on_compare_row)

        self.chart_points = BarChart("Особливі точки · більше — краще", "{:.0f}", "max")
        self.chart_time = BarChart("Час детекції, мс · менше — краще", "{:.1f}", "min")
        self.chart_correct = BarChart("Правильні збіги · більше — краще", "{:.0f}", "max")
        self.chart_prec = BarChart("Точність збігів · більше — краще", "{:.0%}", "max")
        self.charts = (self.chart_points, self.chart_time, self.chart_correct, self.chart_prec)
        grid = QGridLayout()
        grid.setSpacing(10)
        for i, ch in enumerate(self.charts):
            grid.addWidget(ch, i // 2, i % 2)

        lay.addWidget(hint)
        lay.addWidget(self.table)
        lay.addLayout(grid, 1)
        self.tabs.addTab(tab, "Порівняння")

        col.addWidget(self.tabs, 1)

        for v in (self.view_orig, self.view_kp, self.view_matches):
            v.zoomChanged.connect(self._show_zoom)
        self.tabs.currentChanged.connect(lambda _: self._show_zoom())
        self._update_legend(None)
        return col

    @staticmethod
    def _titled(title, widget):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lbl = QLabel(title)
        lbl.setObjectName("hint")
        lay.addWidget(lbl)
        lay.addWidget(widget, 1)
        return box

    # =====================================================================
    #                           дії з зображеннями
    # =====================================================================

    def open_image1(self):
        path = self._ask_path("Виберіть перше зображення")
        if path:
            self._load(path, slot=1)

    def open_image2(self):
        path = self._ask_path("Виберіть друге зображення")
        if path:
            self._load(path, slot=2)

    def clear_image1(self):
        self.img1 = self.path1 = None
        self.slot1.clear()
        self.view_orig.set_image(None)
        self._reset_results()
        self._update_state()

    def clear_image2(self):
        self.img2_file = self.path2 = None
        self.slot2.clear()
        self._update_state()

    def _load(self, path, slot):
        try:
            img = pipeline.read_image(path)
        except ValueError as e:
            QMessageBox.warning(self, "Помилка", str(e))
            return
        name = Path(path).name
        if slot == 1:
            self.img1, self.path1 = img, path
            self.slot1.set_image(img, name)
            self._reset_results()
            self.view_orig.set_image(img)
            self.view_orig.fit()
            self.tabs.setCurrentIndex(0)
        else:
            self.img2_file, self.path2 = img, path
            self.slot2.set_image(img, name)
        self.statusBar().showMessage(f"Відкрито: {name}, {img.shape[1]}×{img.shape[0]}")
        self._update_state()

    def _ask_path(self, title):
        path, _ = QFileDialog.getOpenFileName(self, title, "", IMAGE_FILTER)
        return path

    # перетягування файлів у вікно
    def dragEnterEvent(self, event):
        if any(Path(u.toLocalFile()).suffix.lower() in IMAGE_EXT
               for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls()
                 if Path(u.toLocalFile()).suffix.lower() in IMAGE_EXT]
        if not paths:
            return
        if len(paths) >= 2:
            self._load(paths[0], 1)
            self._load(paths[1], 2)
        elif self.img1 is None:
            self._load(paths[0], 1)
        else:
            self._load(paths[0], 2)

    # =====================================================================
    #                              обчислення
    # =====================================================================

    def _settings(self):
        return pipeline.Settings(
            max_points=self.spn_points.value(),
            ratio=self.sld_ratio.value(),
            draw_limit=int(self.sld_draw.value()),
        )

    def _second_image(self):
        """Друге зображення: файл або тестова копія першого з відомою матрицею."""
        if self.img2_file is not None:
            return self.img2_file, None
        img2, m = pipeline.transform(self.img1, self.spn_angle.value(), self.spn_scale.value())
        return img2, m

    def run_analysis(self):
        if self.img1 is None or self._task is not None:
            return
        algo = ALGORITHMS[self.cmb_algo.currentText()]
        img2, m = self._second_image()
        settings = self._settings()
        self._pending_info = self._make_run_info("один алгоритм", [algo.name], settings)

        def job(progress, img1, img2, algo, settings, m):
            progress(10, f"{algo.name}: пошук особливих точок…")
            return pipeline.analyze(img1, img2, algo, settings, m)

        self._start(Task(job, self.img1, img2, algo, settings, m), self._on_single_done)

    def compare_all(self):
        if self.img1 is None or self._task is not None:
            return
        img2, m = self._second_image()
        settings = self._settings()
        algos = list(ALGORITHMS.values())
        self._pending_info = self._make_run_info(
            "порівняння всіх", [a.name for a in algos], settings)

        def job(progress, img1, img2, algos, settings, m):
            results = []
            for i, algo in enumerate(algos):
                progress(int(100 * i / len(algos)), f"Порівняння: {algo.name}, {i + 1} з {len(algos)}…")
                results.append(pipeline.analyze(img1, img2, algo, settings, m))
            return results

        self._start(Task(job, self.img1, img2, algos, settings, m), self._on_compare_done)

    def _start(self, task, on_done):
        # старі результати вже не актуальні -- очищаємо картки, малюнки, таблицю
        self._reset_results()
        self.statusBar().showMessage("Обчислення…")
        self._task = task
        task.signals.progress.connect(self._on_progress)
        task.signals.finished.connect(on_done)
        task.signals.finished.connect(self._on_task_end)
        task.signals.failed.connect(self._on_failed)
        self.progress.setValue(0)
        self.progress.setVisible(True)
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self._update_state()
        task.start()

    def _on_progress(self, percent, text):
        self.progress.setValue(percent)
        self.statusBar().showMessage(text)

    def _on_task_end(self, *_):
        self._task = None
        self.progress.setVisible(False)
        QApplication.restoreOverrideCursor()
        self._update_state()

    def _on_failed(self, message):
        self._on_task_end()
        QMessageBox.critical(self, "Помилка під час аналізу", message)

    def _on_single_done(self, result):
        self.run_info = self._pending_info
        # новий одиночний аналіз -- старе порівняння вже не відповідає параметрам
        self.comparison = []
        self.table.setRowCount(0)
        for ch in self.charts:
            ch.set_data([], [])
        self._show_result(result)
        if self.tabs.currentIndex() == 2:
            self.tabs.setCurrentIndex(0)
        m = result.matching
        self.statusBar().showMessage(
            f"{result.algorithm.name}: {result.d1.count} точок, {m.count} збігів, "
            f"правильних {m.correct if m.correct is not None else '—'}.")

    def _on_compare_done(self, results):
        self.run_info = self._pending_info
        self.comparison = results
        self._fill_comparison()
        self.tabs.setCurrentIndex(2)
        # показуємо результат алгоритму, вибраного у списку
        name = self.cmb_algo.currentText()
        row = next((i for i, r in enumerate(results) if r.algorithm.name == name), 0)
        self.table.blockSignals(True)
        self.table.selectRow(row)
        self.table.blockSignals(False)
        self._on_compare_row()          # оновлюємо картки та малюнки явно
        self.statusBar().showMessage(f"Порівняння завершено: {len(results)} алгоритмів.")

    # =====================================================================
    #                          показ результатів
    # =====================================================================

    def _show_result(self, r):
        self.current = r
        self.view_orig.set_image(r.img1)
        self.view_kp.set_image(r.keypoints_img)
        self.view_matches.set_image(r.matches_img)
        m = r.matching

        self.card_points.set(f"{r.d1.count} / {r.d2.count}", "зображення 1 / 2")
        self.card_matches.set(str(m.count), f"{_fmt_pct(r.match_share)} від точок")
        if m.correct is None:
            self.card_correct.set("—", m.verify_method)
        else:
            self.card_correct.set(str(m.correct), f"точність {_fmt_pct(r.precision)} · {m.verify_method}")
        self.card_time.set(f"{r.d1.time_ms:.1f} мс",
                           f"зобр. 2: {r.d2.time_ms:.1f} мс · зіставл.: {m.time_ms:.1f} мс")
        self.card_desc.set(r.algorithm.name,
                           f"{r.algorithm.descriptor_kind}, {r.d1.descriptor_size} "
                           f"{'байт' if r.algorithm.descriptor_kind == 'бінарний' else 'чисел'}")
        self._update_legend(r)
        self._update_state()

    def _update_legend(self, r):
        c = theme.THEMES[self._theme_name]
        if r is None:
            self.lbl_legend.setText("Зіставлення ще не виконано.")
            return
        shown = min(r.matching.count, int(self.sld_draw.value()))
        if r.matching.correct is None:
            text = (f"Показано {shown} найкращих збігів із {r.matching.count}. "
                    "Правильність перевірити не вдалося.")
        else:
            text = (f"Показано {shown} найкращих збігів із {r.matching.count}:  "
                    f"<span style='color:{c['good']}'>■ правильні</span>  "
                    f"<span style='color:{c['bad']}'>■ хибні</span>  "
                    f"·  перевірка: {r.matching.verify_method}")
        self.lbl_legend.setText(text)

    def _redraw_matches(self, *_):
        """Змінили к-сть збігів для малювання -- перемальовуємо без перерахунку."""
        limit = int(self.sld_draw.value())
        for r in self.comparison:
            if r is not self.current:
                r.matches_img = None      # перемалюються, коли їх виберуть
        if self.current is not None:
            pipeline.redraw(self.current, limit)
            self.view_matches.set_image(self.current.matches_img)
            self._update_legend(self.current)

    def _fill_comparison(self):
        rows = self.comparison
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            m = r.matching
            values = [
                r.algorithm.name,
                f"{r.algorithm.descriptor_kind}, {r.d1.descriptor_size}",
                f"{r.d1.count} / {r.d2.count}",
                f"{r.d1.time_ms:.1f}",
                f"{m.time_ms:.1f}",
                str(m.count),
                "—" if m.correct is None else str(m.correct),
                _fmt_pct(r.precision),
                _fmt_pct(r.match_share),
            ]
            for j, v in enumerate(values):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, j, item)

        names = [r.algorithm.name for r in rows]
        self.chart_points.set_data(names, [r.d1.count for r in rows])
        self.chart_time.set_data(names, [r.d1.time_ms for r in rows])
        self.chart_correct.set_data(names, [r.matching.correct for r in rows])
        self.chart_prec.set_data(names, [r.precision for r in rows])

    def _on_compare_row(self):
        row = self.table.currentRow()
        if not (0 <= row < len(self.comparison)):
            return
        r = self.comparison[row]
        if r.matches_img is None:
            pipeline.redraw(r, int(self.sld_draw.value()))
        self.cmb_algo.blockSignals(True)
        self.cmb_algo.setCurrentText(r.algorithm.name)
        self.cmb_algo.blockSignals(False)
        self._on_algo_changed(r.algorithm.name)
        self._show_result(r)

    def _reset_results(self):
        self.current = None
        self.comparison = []
        self.run_info = None
        self.view_kp.set_image(None)
        self.view_matches.set_image(None)
        self.table.setRowCount(0)
        for ch in self.charts:
            ch.set_data([], [])
        for card in (self.card_points, self.card_matches, self.card_correct,
                     self.card_time, self.card_desc):
            card.set("—")
        self._update_legend(None)

    # =====================================================================
    #                               збереження
    # =====================================================================

    def _make_run_info(self, mode, algo_names, settings):
        """Параметри запуску, які задав користувач -- записуються у parameters.json."""
        if self.img2_file is not None:
            second = {"джерело": "файл", "шлях": str(self.path2)}
        else:
            second = {"джерело": "тестова копія зображення 1",
                      "поворот_градусів": self.spn_angle.value(),
                      "масштаб": self.spn_scale.value()}
        return {
            "режим": mode,
            "алгоритми": algo_names,
            "зображення_1": str(self.path1),
            "зображення_2": second,
            "макс_точок": settings.max_points if settings.max_points else "типово",
            "поріг_тесту_Лоу": round(settings.ratio, 2),
        }

    def save_results(self):
        """
        Зберігає в папку result_<назва>_<дата-час>:
          parameters.json            -- параметри запуску
          input_1.png (input_2.png)  -- вхідні дані; друге зображення -- лише якщо воно з файлу
          results.csv, <алгоритм>_matches.png -- вихідні дані
        """
        if self.current is None or self.run_info is None:
            return
        base = QFileDialog.getExistingDirectory(self, "Куди зберегти результати")
        if not base:
            return
        results = self.comparison or [self.current]
        label = "comparison" if self.comparison else self.current.algorithm.name.lower()
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        folder = Path(base) / f"result_{label}_{stamp}"
        limit = int(self.sld_draw.value())
        try:
            folder.mkdir(parents=True)

            # параметри
            with open(folder / "parameters.json", "w", encoding="utf-8") as f:
                json.dump(self.run_info, f, ensure_ascii=False, indent=2)

            # вхідні дані
            pipeline.save_image(folder / "input_1.png", results[0].img1)
            if self.img2_file is not None:
                pipeline.save_image(folder / "input_2.png", results[0].img2)

            # вихідні дані
            self._save_csv(folder / "results.csv", results)
            for r in results:
                pipeline.redraw(r, limit)
                pipeline.save_image(folder / f"{r.algorithm.name.lower()}_matches.png", r.matches_img)
        except Exception as e:
            QMessageBox.critical(self, "Помилка збереження", str(e))
            return
        self.statusBar().showMessage(f"Збережено в папку {folder}")

    def _save_csv(self, path, results):
        # utf-8-sig і ";" -- щоб файл коректно відкривався в Excel
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Алгоритм", "Тип дескриптора", "Розмір дескриптора",
                        "Точки 1", "Точки 2", "Детекція 1, мс", "Детекція 2, мс",
                        "Зіставлення, мс", "Збіги", "Правильні", "Точність",
                        "Частка збігів", "Перевірка"])
            for r in results:
                m = r.matching
                w.writerow([r.algorithm.name, r.algorithm.descriptor_kind,
                            r.d1.descriptor_size, r.d1.count, r.d2.count,
                            f"{r.d1.time_ms:.2f}", f"{r.d2.time_ms:.2f}", f"{m.time_ms:.2f}",
                            m.count, "" if m.correct is None else m.correct,
                            "" if r.precision is None else f"{r.precision:.4f}",
                            f"{r.match_share:.4f}", m.verify_method])

    # =====================================================================
    #                              допоміжне
    # =====================================================================

    def _on_algo_changed(self, name):
        algo = ALGORITHMS.get(name)
        self.lbl_algo_info.setText(algo.description if algo else "")

    def _active_view(self):
        return {0: self.view_kp if self.view_kp.has_image() else self.view_orig,
                1: self.view_matches}.get(self.tabs.currentIndex())

    def _zoom(self, how):
        view = self._active_view()
        if view is None:
            return
        {"fit": view.fit, "100": view.actual_size,
         "in": lambda: view.zoom_by(1.25), "out": lambda: view.zoom_by(0.8)}[how]()

    def _show_zoom(self, *_):
        view = self._active_view()
        self.lbl_zoom.setText(f"{view.zoom_level():.0%}" if view and view.has_image() else "")

    def toggle_theme(self):
        self.apply_theme("light" if self._theme_name == "dark" else "dark")

    def apply_theme(self, name):
        self._theme_name = name
        t = theme.THEMES[name]
        QApplication.instance().setStyleSheet(theme.stylesheet(t))
        for ch in self.charts:
            ch.set_colors(t)
        for a, icon_name in self._icon_names.items():
            color = t["accent"] if icon_name == "play" else t["text"]
            a.setIcon(make_icon(icon_name, color))
        self.act_theme.setText("Світла тема" if name == "dark" else "Темна тема")
        self._update_legend(self.current)

    def _update_state(self):
        busy = self._task is not None
        has1 = self.img1 is not None
        has2 = self.img2_file is not None
        has_result = self.current is not None
        for w in (self.btn_run, self.act_run):
            w.setEnabled(has1 and not busy)
        for w in (self.btn_compare, self.act_compare):
            w.setEnabled(has1 and not busy and len(ALGORITHMS) > 1)
        self.act_open2.setEnabled(has1 and not busy)
        self.slot2.btn_pick.setEnabled(has1 and not busy)
        self.act_open1.setEnabled(not busy)
        self.slot1.btn_pick.setEnabled(not busy)
        self.act_save.setEnabled(has_result and self.run_info is not None and not busy)
        self.sec_copy.setEnabled(not has2)
        self.sec_copy.setToolTip("Не використовується: вибрано зображення 2" if has2 else "")
