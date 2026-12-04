"""Restorasi PSMF mempertahankan WF tanpa fallback."""
import unittest
from unittest.mock import patch

import numpy as np

from src.psmf import psmf


class RestorationTests(unittest.TestCase):
    def test_stalled_mask_keeps_pixels_and_reports_remaining(self):
        image = np.arange(25, dtype=np.uint8).reshape(5, 5)
        mask = np.ones(image.shape, bool)
        result, info = psmf.restore_image(image, mask, return_info=True)
        np.testing.assert_array_equal(result, image)
        self.assertEqual(info, {'recovery_iterations': 0, 'resolved_pixels': 0,
                                'unresolved_pixels': 25, 'stop_reason': 'no_progress'})

    def test_iteration_limit_does_not_expand_window(self):
        image = np.zeros((9, 9), np.uint8)
        image[4, 4] = 120
        mask = np.ones(image.shape, bool)
        mask[4, 4] = False
        with patch.object(psmf, '_masked_median', wraps=psmf._masked_median) as median:
            result, info = psmf.restore_image(image, mask, WF=3, max_iter=1, return_info=True)
        self.assertEqual([call.args[2] for call in median.call_args_list], [3])
        self.assertEqual(info['stop_reason'], 'max_iter')
        self.assertEqual(info['resolved_pixels'], 8)
        self.assertEqual(info['unresolved_pixels'], 72)
        self.assertEqual(result[0, 0], image[0, 0])
        np.testing.assert_array_equal(mask, image == 0)

    def test_complete_and_array_return_remain_supported(self):
        image = np.full((5, 5), 120, np.uint8)
        image[2, 2] = 255
        mask = np.zeros(image.shape, bool)
        mask[2, 2] = True
        result, info = psmf.restore_image(image, mask, return_info=True)
        self.assertEqual(result[2, 2], 120)
        self.assertEqual(info['stop_reason'], 'complete')
        self.assertEqual(info['recovery_iterations'], 1)
        self.assertEqual(info['unresolved_pixels'], 0)
        np.testing.assert_array_equal(psmf.restore_image(image, mask), result)


if __name__ == '__main__':
    unittest.main()
