"""
Реєстр алгоритмів виявлення локальних ознак.

Щоб додати новий алгоритм -- достатньо дописати один рядок у _SPECS.
Інтерфейс (випадаючий список, порівняння) підхопить його автоматично.
"""
from dataclasses import dataclass
from typing import Callable, Optional

import cv2


@dataclass(frozen=True)
class Algorithm:
    name: str
    create: Callable[..., "cv2.Feature2D"]  # функція, що створює детектор OpenCV
    norm: int                               # метрика для порівняння дескрипторів
    descriptor_kind: str                    # "дійсний" або "бінарний"
    description: str                        # короткий опис для інтерфейсу
    nfeatures_kw: Optional[str] = None      # назва параметра "макс. к-сть точок", якщо він є


def _find_factory(name):
    """
    Шукає функцію створення детектора.
    В OpenCV 4 усі алгоритми лежать прямо в cv2, а в OpenCV 5 BRISK, KAZE та AKAZE
    перенесено в модуль cv2.xfeatures2d (пакет opencv-contrib-python).
    """
    for module in (cv2, getattr(cv2, "xfeatures2d", None)):
        factory = getattr(module, f"{name}_create", None)
        if factory is not None:
            return factory
    return None


# назва, метрика, тип дескриптора, опис, параметр кількості точок
_SPECS = [
    ("SIFT", cv2.NORM_L2, "дійсний",
     "Еталон точності. Гаусова піраміда масштабів, дескриптор зі 128 чисел. "
     "Повільніший за бінарні методи.", "nfeatures"),
    ("ORB", cv2.NORM_HAMMING, "бінарний",
     "Дуже швидкий. Орієнтація через центроїд інтенсивності, бінарний дескриптор "
     "256 біт. Слабке місце -- великі зміни масштабу.", "nfeatures"),
    ("BRISK", cv2.NORM_HAMMING, "бінарний",
     "Шукає точки в октавах і між ними, масштаб уточнює інтерполяцією. "
     "Бінарний дескриптор 512 біт.", None),
    ("KAZE", cv2.NORM_L2, "дійсний",
     "Нелінійна дифузія замість гаусіана: згладжує області, але зберігає межі. "
     "Точна локалізація, але найповільніший.", None),
    ("AKAZE", cv2.NORM_HAMMING, "бінарний",
     "Прискорений KAZE з бінарним дескриптором. Компроміс між точністю та швидкістю.",
     None),
]

ALGORITHMS = {}     # доступні алгоритми: назва -> Algorithm
UNAVAILABLE = []    # назви алгоритмів, яких немає у встановленій версії OpenCV

for _name, _norm, _kind, _descr, _nkw in _SPECS:
    _factory = _find_factory(_name)
    if _factory is None:
        UNAVAILABLE.append(_name)
    else:
        ALGORITHMS[_name] = Algorithm(_name, _factory, _norm, _kind, _descr, _nkw)
