"""Evaluasi satu pasangan clean, noisy, dan restored (MSE berubah, MSE global, PSNR, SSIM)."""
import argparse
import math
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image


SSIM_WINDOW = 11
SSIM_SIGMA = 1.5
SSIM_L = 255.0
SSIM_C1 = (0.01 * SSIM_L) ** 2
SSIM_C2 = (0.03 * SSIM_L) ** 2


def load_gray(path):
    """Baca grayscale 8-bit tanpa konversi atau perubahan gambar."""
    with Image.open(path) as image:
        if image.mode != 'L':
            raise ValueError(f'{path}: wajib grayscale 8-bit (mode L), ditemukan {image.mode}.')
        return np.array(image)


def _validate_pair_arrays(*images):
    for image in images:
        if (not isinstance(image, np.ndarray) or image.ndim != 2
                or image.dtype != np.uint8 or not image.size):
            raise ValueError('Semua citra wajib array grayscale uint8 dua dimensi, tidak kosong.')
    first_shape = images[0].shape
    if any(image.shape != first_shape for image in images[1:]):
        raise ValueError('Ukuran citra yang dibandingkan harus sama.')


def _gaussian_kernel_1d(size=SSIM_WINDOW, sigma=SSIM_SIGMA):
    half = size // 2
    coords = np.arange(-half, half + 1, dtype=np.float64)
    kernel = np.exp(-(coords ** 2) / (2.0 * sigma ** 2))
    return kernel / kernel.sum()


def _gaussian_filter_valid(arr, kernel):
    """Konvolusi 2D separable valid menggunakan pure NumPy."""
    k = len(kernel)
    horiz = np.tensordot(sliding_window_view(arr, k, axis=1), kernel, axes=([-1], [0]))
    return np.tensordot(sliding_window_view(horiz, k, axis=0), kernel, axes=([-1], [0]))


def compute_ssim(img_a, img_b, window=SSIM_WINDOW, sigma=SSIM_SIGMA):
    """Hitung mean SSIM (Wang et al., 2004) dengan pure NumPy separable Gaussian."""
    _validate_pair_arrays(img_a, img_b)
    if min(img_a.shape) < window:
        raise ValueError(f'Ukuran citra minimal {window}x{window} untuk menghitung SSIM.')

    kernel = _gaussian_kernel_1d(window, sigma)
    x = img_a.astype(np.float64)
    y = img_b.astype(np.float64)

    mu_x = _gaussian_filter_valid(x, kernel)
    mu_y = _gaussian_filter_valid(y, kernel)
    mu_x2 = mu_x * mu_x
    mu_y2 = mu_y * mu_y
    mu_xy = mu_x * mu_y

    sigma_x2 = _gaussian_filter_valid(x * x, kernel) - mu_x2
    sigma_y2 = _gaussian_filter_valid(y * y, kernel) - mu_y2
    sigma_xy = _gaussian_filter_valid(x * y, kernel) - mu_xy

    num = (2.0 * mu_xy + SSIM_C1) * (2.0 * sigma_xy + SSIM_C2)
    den = (mu_x2 + mu_y2 + SSIM_C1) * (sigma_x2 + sigma_y2 + SSIM_C2)
    ssim_map = num / den
    return float(ssim_map.mean())


def evaluate_pair(clean, noisy, restored):
    """Hitung metrik input dan hasil pada mask tetap noisy != clean.

    MSE area berubah bernilai None jika mask kosong; PSNR bernilai inf jika
    MSE global nol. SSIM dihitung jika ukuran citra minimal 11x11.
    """
    _validate_pair_arrays(clean, noisy, restored)

    changed = noisy != clean
    count = int(changed.sum())
    result = {'jumlah_piksel_berubah': count}
    can_ssim = min(clean.shape) >= SSIM_WINDOW

    for label, candidate in [('input', noisy), ('hasil', restored)]:
        squared = (candidate.astype(np.float64) - clean.astype(np.float64)) ** 2
        mse_global = float(squared.mean())
        result[f'mse_berubah_{label}'] = float(squared[changed].mean()) if count else None
        result[f'mse_global_{label}'] = mse_global
        result[f'psnr_global_{label}_db'] = (
            10 * math.log10(255 ** 2 / mse_global) if mse_global else math.inf)
        result[f'ssim_global_{label}'] = compute_ssim(clean, candidate) if can_ssim else None

    result['metric_note'] = '' if count else 'empty_changed_mask'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean', type=Path, required=True, help='Citra asli/crop bersih')
    parser.add_argument('--noisy', type=Path, required=True, help='Citra berderau dari crop yang sama')
    parser.add_argument('--restored', type=Path, required=True, help='Hasil satu filter untuk input noisy tersebut')
    args = parser.parse_args(argv)
    try:
        result = evaluate_pair(load_gray(args.clean), load_gray(args.noisy), load_gray(args.restored))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    for key, value in result.items():
        if value is None:
            value = 'NA'
        elif isinstance(value, float) and math.isfinite(value):
            value = f'{value:.10f}'.rstrip('0').rstrip('.')
        print(f'{key}: {value}')


if __name__ == '__main__':
    main()
