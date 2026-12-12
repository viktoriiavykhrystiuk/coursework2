"""
Перевірка запуску на будь-якій ОС: створює головне вікно, проганяє всі алгоритми
на тестовій копії і зберігає скріншот вікна. Запуск:  python tests/smoke_gui.py
"""
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from app.core import pipeline
from app.core.algorithms import ALGORITHMS, UNAVAILABLE
from app.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.resize(1360, 860)
    window.show()
    app.processEvents()

    print("ОС:", platform.system(), platform.release())
    print("Python:", platform.python_version(), "| OpenCV:", cv2.__version__)
    print("Вкладки:", [window.tabs.tabText(i) for i in range(window.tabs.count())])
    if UNAVAILABLE:
        print("Недоступні алгоритми:", UNAVAILABLE)
        sys.exit(1)

    rng = np.random.default_rng(1)
    img = np.full((480, 640, 3), 128, np.uint8)
    for _ in range(60):
        x, y = (int(v) for v in rng.integers(0, 480, 2))
        color = tuple(int(c) for c in rng.integers(0, 256, 3))
        cv2.circle(img, (x, y), int(rng.integers(5, 40)), color, -1)
    img2, m = pipeline.transform(img, 30, 0.7)

    for algo in ALGORITHMS.values():
        r = pipeline.analyze(img, img2, algo, pipeline.Settings(), m)
        print(f"{algo.name:6} точок {r.d1.count:5}  збігів {r.matching.count:5}  "
              f"правильних {r.matching.correct}  перевірка: {r.matching.verify_method}")
        assert r.matching.count > 0, f"{algo.name}: немає збігів"

    name = f"screenshot-{platform.system().lower()}.png"
    window.grab().save(name)
    print("Скріншот:", name)
    print("OK")


if __name__ == "__main__":
    main()
