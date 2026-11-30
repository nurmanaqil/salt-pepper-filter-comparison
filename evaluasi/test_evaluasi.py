"""Bukti hitung manual dan kasus batas evaluator C2."""
import contextlib
import io
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from evaluasi.evaluasi import compute_ssim, evaluate_pair, load_gray, main


class EvaluasiTests(unittest.TestCase):
    def setUp(self):
        self.clean = np.array([[10, 20], [30, 40]], dtype=np.uint8)
        self.noisy = np.array([[255, 20], [30, 0]], dtype=np.uint8)
        self.restored = np.array([[12, 20], [30, 36]], dtype=np.uint8)

    def test_manual_example(self):
        result = evaluate_pair(self.clean, self.noisy, self.restored)
        self.assertEqual(result['jumlah_piksel_berubah'], 2)
        self.assertEqual(result['mse_berubah_hasil'], 10)
        self.assertEqual(result['mse_global_hasil'], 5)
        self.assertAlmostEqual(result['psnr_global_hasil_db'], 41.1411035653)
        self.assertEqual(result['mse_berubah_input'], (245**2 + 40**2) / 2)

    def test_uint8_does_not_overflow(self):
        clean = np.array([[0]], dtype=np.uint8)
        noisy = np.array([[255]], dtype=np.uint8)
        self.assertEqual(evaluate_pair(clean, noisy, noisy)['mse_global_hasil'], 65025)

    def test_perfect_recovery(self):
        result = evaluate_pair(self.clean, self.noisy, self.clean)
        self.assertEqual(result['mse_berubah_hasil'], 0)
        self.assertTrue(math.isinf(result['psnr_global_hasil_db']))

    def test_empty_changed_mask(self):
        result = evaluate_pair(self.clean, self.clean, self.clean)
        self.assertIsNone(result['mse_berubah_hasil'])
        self.assertEqual(result['metric_note'], 'empty_changed_mask')
        self.assertEqual(result['mse_global_hasil'], 0)

    def test_global_error_still_counts_when_changed_mask_empty(self):
        result = evaluate_pair(self.clean, self.clean, self.restored)
        self.assertIsNone(result['mse_berubah_hasil'])
        self.assertEqual(result['mse_global_hasil'], 5)

    def test_mask_is_fixed_from_noisy_not_restored(self):
        clean = np.array([[10, 20]], dtype=np.uint8)
        noisy = np.array([[255, 20]], dtype=np.uint8)
        restored = np.array([[10, 24]], dtype=np.uint8)
        result = evaluate_pair(clean, noisy, restored)
        self.assertEqual(result['mse_berubah_hasil'], 0)
        self.assertEqual(result['mse_global_hasil'], 8)

    def test_mismatched_dimensions_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_pair(self.clean, self.noisy[:1], self.restored)

    def test_non_grayscale_and_wrong_dtype_rejected(self):
        for invalid in [np.zeros((2, 2, 3), np.uint8), self.clean.astype(float), np.array([], np.uint8)]:
            with self.subTest(shape=invalid.shape, dtype=invalid.dtype), self.assertRaises(ValueError):
                evaluate_pair(invalid, self.noisy, self.restored)

    def test_rgb_file_is_not_silently_converted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rgb.png'
            Image.new('RGB', (2, 2)).save(path)
            with self.assertRaises(ValueError):
                load_gray(path)

    def test_cli_reads_three_files_without_creating_output_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, array in [('clean', self.clean), ('noisy', self.noisy), ('restored', self.restored)]:
                Image.fromarray(array).save(folder / f'{name}.png')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main(['--clean', str(folder / 'clean.png'), '--noisy', str(folder / 'noisy.png'),
                      '--restored', str(folder / 'restored.png')])
            self.assertIn('mse_berubah_hasil: 10', output.getvalue())
            self.assertIn('psnr_global_hasil_db: 41.1411035653', output.getvalue())
            self.assertIn('ssim_global_hasil: NA', output.getvalue())
            self.assertEqual(len(list(folder.iterdir())), 3)

    def test_ssim_identical_images_is_one(self):
        const_img = np.full((15, 15), 128, dtype=np.uint8)
        self.assertAlmostEqual(compute_ssim(const_img, const_img), 1.0, places=12)

        rng = np.random.default_rng(7)
        textured = rng.integers(0, 256, size=(32, 32), dtype=np.uint8)
        self.assertAlmostEqual(compute_ssim(textured, textured), 1.0, places=12)

    def test_ssim_symmetry_range_and_noise_degradation(self):
        rng = np.random.default_rng(99)
        clean = rng.integers(40, 220, size=(32, 32), dtype=np.uint8)
        noisy = clean.copy()
        noisy[::3, ::3] = 255
        noisy[1::4, 1::4] = 0

        s_ab = compute_ssim(clean, noisy)
        s_ba = compute_ssim(noisy, clean)
        self.assertAlmostEqual(s_ab, s_ba, places=12)
        self.assertGreaterEqual(s_ab, -1.0)
        self.assertLess(s_ab, 1.0)

    def test_ssim_validation(self):
        small = np.full((10, 10), 100, dtype=np.uint8)
        with self.assertRaises(ValueError):
            compute_ssim(small, small)
        valid = np.full((16, 16), 100, dtype=np.uint8)
        with self.assertRaises(ValueError):
            compute_ssim(valid, np.full((16, 15), 100, dtype=np.uint8))
        with self.assertRaises(ValueError):
            compute_ssim(valid.astype(np.float64), valid)

    def test_evaluate_pair_includes_ssim_for_sufficient_size(self):
        rng = np.random.default_rng(123)
        clean = rng.integers(60, 200, size=(24, 24), dtype=np.uint8)
        noisy = clean.copy()
        noisy[5, 5] = 255
        noisy[10, 10] = 0
        restored = clean.copy()
        restored[5, 5] = 130

        result = evaluate_pair(clean, noisy, restored)
        self.assertIsNotNone(result['ssim_global_input'])
        self.assertIsNotNone(result['ssim_global_hasil'])
        self.assertGreater(result['ssim_global_hasil'], result['ssim_global_input'])
        self.assertEqual(result['metric_note'], '')


if __name__ == '__main__':
    unittest.main()
