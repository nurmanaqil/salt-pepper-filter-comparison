"""Kontrak detektor bersama dan regresi pembaruan piksel baru."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from src.psmf.psmf import detect_impulses, psmf_filter
from src.ipsmf.ipsmf import ipsmf_filter
from src.psmf import psmf
from src.ipsmf import ipsmf


class SharedDetectionTests(unittest.TestCase):
    def test_same_mask_and_parameters_for_both_restorations(self):
        rng = np.random.default_rng(12)
        for image in (np.full((13, 13), 120, np.uint8),
                      rng.choice(np.array([0, 120, 255], np.uint8), (13, 13))):
            original = image.copy()
            for wd in (None, 3, 5):
                _, p_mask, p_info = psmf_filter(image, WD=wd, return_info=True)
                _, i_mask, i_info = ipsmf_filter(image, WD=wd, return_info=True)
                np.testing.assert_array_equal(p_mask, i_mask)
                for key in ('RE', 'WD', 'TD', 'ND', 'wd_mode', 'td_mode'):
                    self.assertEqual(p_info[key], i_info[key])
            np.testing.assert_array_equal(image, original)

    def test_detection_matches_scalar_new_flags_only(self):
        image = np.random.default_rng(1).choice(
            np.array([0, 40, 90, 160, 220, 255], np.uint8), (9, 9))
        work = image.astype(float)
        expected = np.zeros(image.shape, bool)
        for _ in range(3):
            padded = np.pad(work, 1, mode='reflect')
            med = np.array([[np.median(padded[y:y+3, x:x+3])
                             for x in range(9)] for y in range(9)])
            new = ~expected & (np.abs(work - med) >= 50)
            work[new] = med[new]
            expected |= new
        np.testing.assert_array_equal(detect_impulses(image, WD=3, TD=50), expected)

    def test_cli_defaults_produce_identical_masks(self):
        image = np.random.default_rng(12).choice(
            np.array([0, 120, 255], np.uint8), (13, 13))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'input'
            source.mkdir()
            Image.fromarray(image).save(source / 'sample_derau.png')
            for module, name in ((psmf, 'p'), (ipsmf, 'i')):
                args = ['filter', '--input', str(source), '--output', str(root / name),
                        '--mask_output', str(root / (name + '_mask'))]
                with patch('sys.argv', args), contextlib.redirect_stdout(io.StringIO()):
                    module.main()
            with Image.open(root / 'p_mask/sample_derau.png') as p, Image.open(
                    root / 'i_mask/sample_derau_mask_deteksi.png') as i:
                np.testing.assert_array_equal(np.array(p), np.array(i))


if __name__ == '__main__':
    unittest.main()
