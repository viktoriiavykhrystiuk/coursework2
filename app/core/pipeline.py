"""
Логіка обробки зображень (без інтерфейсу): читання, детекція, зіставлення,
перевірка правильності збігів, малювання.
Цей модуль нічого не знає про Qt -- його можна викликати і з консолі, і з тестів.
"""
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from .algorithms import Algorithm

# кольори малювання (BGR)
COLOR_KEYPOINT = (0, 215, 255)   # жовтий
COLOR_CORRECT = (90, 200, 70)    # зелений -- правильний збіг
COLOR_WRONG = (70, 70, 235)      # червоний -- хибний збіг
COLOR_UNKNOWN = (245, 160, 60)   # синій -- правильність невідома


# ---------- налаштування та результати ----------

@dataclass
class Settings:
    max_points: int = 0       # 0 = типове значення алгоритму
    ratio: float = 0.75       # поріг тесту Лоу
    draw_limit: int = 80      # скільки найкращих збігів малювати
    tolerance: float = 3.0    # фіксований допуск (пікселі) для перевірки правильності збігу


@dataclass
class Detection:
    keypoints: tuple
    descriptors: Optional[np.ndarray]
    time_ms: float

    @property
    def count(self):
        return len(self.keypoints)

    @property
    def descriptor_size(self):
        return 0 if self.descriptors is None else self.descriptors.shape[1]


@dataclass
class Matching:
    matches: list
    time_ms: float
    correct_mask: Optional[list] = None   # True/False для кожного збігу або None
    verify_method: str = "—"

    @property
    def count(self):
        return len(self.matches)

    @property
    def correct(self):
        return None if self.correct_mask is None else int(sum(self.correct_mask))


@dataclass
class AnalysisResult:
    algorithm: Algorithm
    img1: np.ndarray
    img2: np.ndarray
    d1: Detection
    d2: Detection
    matching: Matching
    keypoints_img: np.ndarray = field(repr=False, default=None)
    matches_img: np.ndarray = field(repr=False, default=None)

    @property
    def precision(self):
        """Точність: частка правильних серед знайдених збігів."""
        c = self.matching.correct
        if c is None or self.matching.count == 0:
            return None
        return c / self.matching.count

    @property
    def match_share(self):
        """Частка точок першого зображення, для яких знайдено збіг."""
        return self.matching.count / self.d1.count if self.d1.count else 0.0


# ---------- введення / виведення ----------

def read_image(path):
    """Читає зображення; працює зі шляхами з кирилицею на Windows."""
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Не вдалося відкрити зображення: {path}")
    return img


def save_image(path, img):
    ok, buf = cv2.imencode(Path(path).suffix or ".png", img)
    if not ok:
        raise ValueError(f"Не вдалося зберегти зображення: {path}")
    buf.tofile(str(path))


def transform(img, angle=0.0, scale=1.0):
    """
    Тестова копія: поворот на angle градусів і масштаб у scale разів.
    Повертає (зображення, матриця 2x3). Матриця потрібна, щоб перевірити,
    чи правильно знайдено збіги.
    """
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
    return cv2.warpAffine(img, m, (w, h)), m


# ---------- основні кроки ----------

def detect(img, algorithm: Algorithm, max_points=0) -> Detection:
    """Кроки 1-2: пошук особливих точок і обчислення дескрипторів."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    kwargs = {}
    if max_points and algorithm.nfeatures_kw:
        kwargs[algorithm.nfeatures_kw] = int(max_points)
    detector = algorithm.create(**kwargs)

    t0 = time.perf_counter()
    if max_points and not algorithm.nfeatures_kw:
        # алгоритм не має власного обмеження -- залишаємо найсильніші точки
        keypoints = detector.detect(gray, None)
        keypoints = sorted(keypoints, key=lambda k: k.response, reverse=True)[:max_points]
        keypoints, descriptors = detector.compute(gray, keypoints)
    else:
        keypoints, descriptors = detector.detectAndCompute(gray, None)
        if max_points and len(keypoints) > max_points:
            # SIFT може повернути на 1-2 точки більше (точки-"двійники" з різною орієнтацією)
            order = sorted(range(len(keypoints)), key=lambda i: keypoints[i].response,
                           reverse=True)[:max_points]
            keypoints = [keypoints[i] for i in order]
            descriptors = descriptors[order]
    elapsed = (time.perf_counter() - t0) * 1000
    return Detection(tuple(keypoints), descriptors, elapsed)


def match(d1: Detection, d2: Detection, algorithm: Algorithm, ratio=0.75) -> Matching:
    """Крок 3: зіставлення дескрипторів + тест відношення Лоу."""
    t0 = time.perf_counter()
    good = []
    if d1.descriptors is not None and d2.descriptors is not None and d2.count >= 2:
        matcher = cv2.BFMatcher(algorithm.norm)
        for pair in matcher.knnMatch(d1.descriptors, d2.descriptors, k=2):
            if len(pair) == 2 and pair[0].distance < ratio * pair[1].distance:
                good.append(pair[0])
    elapsed = (time.perf_counter() - t0) * 1000
    return Matching(good, elapsed)


def verify(matching: Matching, d1: Detection, d2: Detection, m=None, tolerance=3.0):
    """
    Крок 4: які збіги правильні.
    * Якщо перетворення відоме (тестова копія) -- переносимо точку з першого
      зображення матрицею m і дивимось, чи вона лягла поруч із знайденою парою.
    * Якщо друге зображення -- окремий файл, оцінюємо перетворення методом RANSAC
      і вважаємо правильними ті збіги, що з ним узгоджуються (inliers).
    """
    if not matching.matches:
        matching.correct_mask, matching.verify_method = [], "немає збігів"
        return matching
    pts1 = np.float32([d1.keypoints[x.queryIdx].pt for x in matching.matches])
    pts2 = np.float32([d2.keypoints[x.trainIdx].pt for x in matching.matches])

    if m is not None:
        projected = pts1 @ m[:, :2].T + m[:, 2]
        dist = np.linalg.norm(projected - pts2, axis=1)
        matching.correct_mask = (dist <= tolerance).tolist()
        matching.verify_method = "відоме перетворення"
    elif len(pts1) >= 4:
        _, inliers = cv2.findHomography(pts1, pts2, cv2.RANSAC, tolerance)
        if inliers is not None:
            matching.correct_mask = inliers.ravel().astype(bool).tolist()
            matching.verify_method = "RANSAC"
    else:
        matching.verify_method = "замало збігів для RANSAC"
    return matching


def analyze(img1, img2, algorithm: Algorithm, settings: Settings, m=None) -> AnalysisResult:
    """Повний цикл для одного алгоритму: детекція, зіставлення, перевірка, малювання."""
    d1 = detect(img1, algorithm, settings.max_points)
    d2 = detect(img2, algorithm, settings.max_points)
    matching = match(d1, d2, algorithm, settings.ratio)
    verify(matching, d1, d2, m, settings.tolerance)
    result = AnalysisResult(algorithm, img1, img2, d1, d2, matching)
    redraw(result, settings.draw_limit)
    return result


# ---------- візуалізація ----------

def draw_keypoints(img, detection: Detection):
    """Коло = масштаб точки, лінія-радіус = її орієнтація."""
    return cv2.drawKeypoints(
        img, detection.keypoints, None, color=COLOR_KEYPOINT,
        flags=cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)


def draw_matches(img1, d1, img2, d2, matching: Matching, limit=80):
    """
    Малює limit найкращих збігів. Якщо правильність відома:
    зелені лінії -- правильні збіги, червоні -- хибні.
    """
    order = sorted(range(matching.count), key=lambda i: matching.matches[i].distance)[:limit]
    flags = cv2.DRAW_MATCHES_FLAGS_NOT_DRAW_SINGLE_POINTS
    mask = matching.correct_mask
    if mask is None:
        chosen = [matching.matches[i] for i in order]
        return cv2.drawMatches(img1, d1.keypoints, img2, d2.keypoints, chosen, None,
                               matchColor=COLOR_UNKNOWN, flags=flags)
    wrong = [matching.matches[i] for i in order if not mask[i]]
    right = [matching.matches[i] for i in order if mask[i]]
    out = cv2.drawMatches(img1, d1.keypoints, img2, d2.keypoints, wrong, None,
                          matchColor=COLOR_WRONG, flags=flags)
    return cv2.drawMatches(img1, d1.keypoints, img2, d2.keypoints, right, out,
                           matchColor=COLOR_CORRECT,
                           flags=flags | cv2.DRAW_MATCHES_FLAGS_DRAW_OVER_OUTIMG)


def redraw(result: AnalysisResult, draw_limit=80):
    """Перемальовує картинки результату, наприклад після зміни к-сті збігів."""
    result.keypoints_img = draw_keypoints(result.img1, result.d1)
    result.matches_img = draw_matches(result.img1, result.d1, result.img2, result.d2,
                                      result.matching, draw_limit)
    return result
