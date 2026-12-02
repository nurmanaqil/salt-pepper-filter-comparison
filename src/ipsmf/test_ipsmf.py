"""Jalankan dari root proyek: python -m unittest src.ipsmf.test_ipsmf"""
import unittest

import numpy as np

from src.ipsmf.ipsmf import detect_impulses, ipsmf_filter, restore_image


class IPSMFTests(unittest.TestCase):
    def test_constant_image(self):
        image = np.full((9, 9), 120, dtype=np.uint8)
        result, mask, info = ipsmf_filter(image, return_info=True)
        np.testing.assert_array_equal(result, image)
        self.assertFalse(mask.any())
        self.assertEqual((info['RE'], info['WD'], info['TD']), (0, 3, 65))

    def test_isolated_salt_and_pepper(self):
        for value in (0, 255):
            image = np.full((9, 9), 120, dtype=np.uint8)
            image[4, 4] = value
            result, mask = ipsmf_filter(image)
            self.assertEqual(int(mask.sum()), 1)
            self.assertEqual(int(result[4, 4]), 120)
            np.testing.assert_array_equal(result[~mask], image[~mask])

    def test_median_mean_manual(self):
        image = np.array([[10, 20, 30], [40, 255, 50], [60, 70, 200]], dtype=np.uint8)
        mask = np.zeros((3, 3), dtype=bool)
        mask[1, 1] = True
        result, info = restore_image(image, mask)
        # Median=45; mean=60; hasil=52.5, np.rint -> 52.
        self.assertEqual(int(result[1, 1]), 52)
        self.assertEqual(info['unresolved_pixels'], 0)

    def test_minimum_good_pixels_and_stall(self):
        image = np.full((5, 5), 100, dtype=np.uint8)
        mask = np.ones(image.shape, dtype=bool)
        mask[1:3, 1:3] = False  # pusat hanya memiliki empat piksel bersih
        result, info = restore_image(image, mask)
        self.assertEqual(info['stop_reason'], 'no_progress')
        self.assertEqual(info['unresolved_pixels'], 21)
        np.testing.assert_array_equal(result, image)

    def test_adaptive_detection_and_synchronous_update(self):
        rng = np.random.default_rng(12)
        image = rng.choice(np.array([0, 120, 255], dtype=np.uint8), (13, 13))
        work = image.astype(float)
        def median_at(array, w):
            padded = np.pad(array, w // 2, mode='reflect')
            return np.array([[np.median(padded[y:y+w, x:x+w])
                              for x in range(13)] for y in range(13)])
        RE = float(np.mean(np.abs(work - median_at(work, 3)) >= 40))
        WD = 3 if RE <= .25 else 5
        mask = np.zeros(image.shape, dtype=bool)
        for _ in range(3):
            med = median_at(work, WD)
            new = (~mask) & (np.abs(work - med) >= 65 - 50 * RE)
            work[new] = med[new]
            mask |= new
        actual, info = detect_impulses(image)
        self.assertEqual(info['WD'], 5)
        self.assertEqual(info['wd_mode'], 'adaptive')
        np.testing.assert_array_equal(actual, mask)

    def test_clean_neighbor_metrics_and_gp_variation(self):
        image = np.full((5, 5), 100, dtype=np.uint8)
        mask = np.zeros((5, 5), dtype=bool)
        mask[2, 2] = True  # memiliki 8 tetangga bersih pada WF=3
        mask[0, 0] = True  # pojok: pada padding reflect juga punya tetangga bersih
        _, info_gp5 = restore_image(image, mask, WF=3, GP=5)
        self.assertEqual(info_gp5['resolved_pixels'], 2)
        self.assertEqual(info_gp5['unresolved_pixels'], 0)
        self.assertEqual(info_gp5['min_clean_neighbors_used'], 8)
        self.assertAlmostEqual(info_gp5['avg_clean_neighbors_used'], 8.0)

        # Kasus 4 tetangga bersih di sekitar pusat -> lolos jika GP=4, macet jika GP=5
        stall_mask = np.ones((5, 5), dtype=bool)
        stall_mask[1:3, 1:3] = False  # piksel (1,1) tidak rusak; di sekitar (2,2) ada 3 bersih; (1,3) ada 2..
        stall_mask[:] = True
        stall_mask[0, 1] = False
        stall_mask[1, 0] = False
        stall_mask[1, 2] = False
        stall_mask[2, 1] = False
        _, info_fail = restore_image(image, stall_mask, WF=3, GP=5)
        self.assertEqual(info_fail['resolved_pixels'], 0)
        self.assertIsNone(info_fail['avg_clean_neighbors_used'])
        _, info_pass = restore_image(image, stall_mask, WF=3, GP=4)
        self.assertGreaterEqual(info_pass['resolved_pixels'], 1)
        self.assertGreaterEqual(info_pass['min_clean_neighbors_used'], 4)

    def test_wf_and_wd_override_and_validation(self):
        image = np.full((11, 11), 120, dtype=np.uint8)
        image[5, 5] = 255
        result, mask, info = ipsmf_filter(image, GP=12, WF=5, WD=5, return_info=True)
        self.assertEqual(info['WF'], 5)
        self.assertEqual(info['WD'], 5)
        self.assertEqual(info['wd_mode'], 'override')
        self.assertEqual(info['GP'], 12)
        self.assertEqual(int(mask.sum()), 1)
        self.assertEqual(int(result[5, 5]), 120)

        with self.assertRaises(ValueError):
            ipsmf_filter(image, GP=9, WF=3)
        with self.assertRaises(ValueError):
            ipsmf_filter(image, GP=5, WF=4)
        with self.assertRaises(ValueError):
            detect_impulses(image, WD=4)

    def test_uniform_window_and_configurable_gp(self):
        image = np.full((9, 9), 120, dtype=np.uint8)
        image[4, 4] = 0
        for gp in (3, 5):
            result, mask, info = ipsmf_filter(image, GP=gp, WF=3, WD=3, return_info=True)
            self.assertEqual(info['WD'], 3)
            self.assertEqual(info['WF'], 3)
            self.assertEqual(info['GP'], gp)
            self.assertEqual(int(mask.sum()), 1)
            self.assertEqual(int(result[4, 4]), 120)


if __name__ == '__main__':
    unittest.main()