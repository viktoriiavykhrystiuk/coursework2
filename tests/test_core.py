import os
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import pipeline as p
from app.core.algorithms import ALGORITHMS


def make_test_image(seed=1, w=640, h=480):
    rng = np.random.default_rng(seed)
    img = np.full((h, w, 3), 128, np.uint8)
    for _ in range(60):
        color = tuple(int(c) for c in rng.integers(0, 256, 3))
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        if rng.random() < 0.5:
            cv2.circle(img, (x, y), int(rng.integers(5, 40)), color, -1)
        else:
            cv2.rectangle(img, (x, y), (x + int(rng.integers(10, 60)), y + int(rng.integers(10, 60))), color, -1)
    noise = rng.integers(0, 30, img.shape, dtype=np.uint8)
    return cv2.GaussianBlur(cv2.add(img, noise), (3, 3), 0)


class TestCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = make_test_image()

    def test_identity_gives_full_precision(self):
        img2, m = p.transform(self.img, 0, 1.0)
        for name, algo in ALGORITHMS.items():
            with self.subTest(algorithm=name):
                r = p.analyze(self.img, img2, algo, p.Settings(), m)
                self.assertGreater(r.matching.count, 0)
                self.assertEqual(r.precision, 1.0)

    def test_rotation_keeps_most_matches_correct(self):
        img2, m = p.transform(self.img, 30, 0.7)
        for name, algo in ALGORITHMS.items():
            with self.subTest(algorithm=name):
                r = p.analyze(self.img, img2, algo, p.Settings(), m)
                self.assertGreaterEqual(r.precision, 0.5)

    def test_transform_keeps_center(self):
        _, m = p.transform(self.img, 37, 0.6)
        h, w = self.img.shape[:2]
        center = np.array([w / 2, h / 2])
        self.assertTrue(np.allclose(m[:, :2] @ center + m[:, 2], center))

    def test_max_points_limit(self):
        for name, algo in ALGORITHMS.items():
            with self.subTest(algorithm=name):
                d = p.detect(self.img, algo, max_points=50)
                self.assertLessEqual(d.count, 50)
                self.assertEqual(len(d.keypoints), d.descriptors.shape[0])

    def test_stricter_ratio_gives_fewer_matches(self):
        img2, _ = p.transform(self.img, 20, 0.9)
        algo = ALGORITHMS["ORB"]
        d1, d2 = p.detect(self.img, algo), p.detect(img2, algo)
        loose = p.match(d1, d2, algo, ratio=0.9)
        strict = p.match(d1, d2, algo, ratio=0.5)
        self.assertLessEqual(strict.count, loose.count)

    def test_ransac_when_matrix_unknown(self):
        img2, _ = p.transform(self.img, 15, 0.8)
        r = p.analyze(self.img, img2, ALGORITHMS["SIFT"], p.Settings(), None)
        self.assertEqual(r.matching.verify_method, "RANSAC")
        self.assertGreater(r.precision, 0.8)

    def test_too_few_matches_for_ransac(self):
        algo = ALGORITHMS["ORB"]
        d1 = p.detect(self.img, algo)
        matching = p.Matching(p.match(d1, d1, algo).matches[:3], 0.0)
        p.verify(matching, d1, d1)
        self.assertEqual(matching.verify_method, "замало збігів для RANSAC")
        self.assertIsNone(matching.correct)

    def test_flat_image_does_not_crash(self):
        flat = np.full((200, 200, 3), 100, np.uint8)
        for name, algo in ALGORITHMS.items():
            with self.subTest(algorithm=name):
                r = p.analyze(flat, flat, algo, p.Settings())
                self.assertEqual(r.d1.count, 0)
                self.assertEqual(r.matching.verify_method, "немає збігів")
                self.assertEqual(r.match_share, 0.0)

    def test_save_and_read_image(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "test.png")
            p.save_image(path, self.img)
            self.assertTrue(np.array_equal(p.read_image(path), self.img))

    def test_read_not_an_image(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "fake.png")
            with open(path, "w") as f:
                f.write("not an image")
            with self.assertRaises(ValueError):
                p.read_image(path)

    def test_norm_matches_descriptor_kind(self):
        for name, algo in ALGORITHMS.items():
            with self.subTest(algorithm=name):
                expected = cv2.NORM_HAMMING if algo.descriptor_kind == "бінарний" else cv2.NORM_L2
                self.assertEqual(algo.norm, expected)

    def test_drawing_sizes(self):
        img2, m = p.transform(self.img, 10, 1.0)
        r = p.analyze(self.img, img2, ALGORITHMS["ORB"], p.Settings(draw_limit=20), m)
        h, w = self.img.shape[:2]
        self.assertEqual(r.keypoints_img.shape, self.img.shape)
        self.assertEqual(r.matches_img.shape[1], 2 * w)
        p.redraw(r, draw_limit=5)
        self.assertEqual(r.matches_img.shape[0], h)


if __name__ == "__main__":
    unittest.main()
