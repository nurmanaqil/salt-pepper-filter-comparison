"""
psmf.py - Progressive Switching Median Filter (PSMF)

Referensi: Z. Wang & D. Zhang, "Progressive Switching Median Filter for the
Removal of Impulse Noise from Highly Corrupted Images", IEEE Trans. Circuits
and Systems II, 1999.
"""

import argparse
import csv
import os
import warnings

import numpy as np
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.common import _windows, _local_median, _masked_median, detect_impulses
from PIL import Image

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
SKIP_NAME_KEYWORDS = ("mask", "ground", "truth")
MAX_RECOVERY_ITER = 100 


def restore_image(image, mask, WF=3, max_iter=MAX_RECOVERY_ITER, return_info=False):
    """Median progresif dengan WF tetap; piksel tertunda dipertahankan saat berhenti."""
    if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8 or not image.size:
        raise ValueError('Input harus grayscale uint8 dua dimensi yang tidak kosong.')
    if not isinstance(mask, np.ndarray) or mask.shape != image.shape or mask.dtype != bool:
        raise ValueError('Mask harus bool dengan ukuran sama seperti citra.')
    if isinstance(WF, bool) or not isinstance(WF, int) or WF < 3 or WF % 2 == 0:
        raise ValueError('WF harus integer ganjil >= 3.')
    if isinstance(max_iter, bool) or not isinstance(max_iter, int) or max_iter < 1:
        raise ValueError('max_iter harus integer positif.')
    out = image.astype(np.float32)              
    remaining = mask.copy()                   
    iterations = 0
    stop_reason = 'complete'

    while remaining.any():
        if iterations >= max_iter:
            stop_reason = 'max_iter'
            break
        clean = ~remaining                   
        med, cnt = _masked_median(out, clean, WF)
        fixable = remaining & (cnt > 0)
        if not fixable.any():
            stop_reason = 'no_progress'
            break
        out = np.where(fixable, med, out)
        remaining &= ~fixable                   
        iterations += 1

    restored = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    if return_info:
        unresolved = int(remaining.sum())
        return restored, {
            'recovery_iterations': iterations,
            'resolved_pixels': int(mask.sum()) - unresolved,
            'unresolved_pixels': unresolved,
            'stop_reason': stop_reason,
        }
    return restored


def psmf_filter(image, WD=None, WF=3, ND=3, TD=None, return_info=False):
    if isinstance(WF, bool) or not isinstance(WF, int) or WF < 3 or WF % 2 == 0:
        raise ValueError("WF harus bilangan bulat ganjil >= 3.")

    mask, detection_info = detect_impulses(image, WD=WD, ND=ND, TD=TD, return_info=True)
    restored, rec_info = restore_image(image, mask, WF=WF, return_info=True)
    if return_info:
        return restored, mask, {
            **detection_info,
            'WF': WF,
            'detected_pixels': int(mask.sum()),
            **rec_info,
            'total_pixels': int(image.size),
        }
    return restored, mask


def _is_target_image(filename):
    stem, ext = os.path.splitext(filename)
    if ext.lower() not in IMAGE_EXTENSIONS:
        return False
    low = stem.lower()
    return not any(k in low for k in SKIP_NAME_KEYWORDS)


def process_folder(input_dir, output_dir, mask_dir, **params):
    paths = [Path(p).resolve() for p in (input_dir, output_dir, mask_dir)]
    if any(a.is_relative_to(b) or b.is_relative_to(a)
           for i, a in enumerate(paths) for b in paths[i + 1:]):
        raise ValueError('Folder input, hasil, dan mask harus terpisah tanpa saling bersarang.')
    if paths[1].exists() or paths[2].exists():
        raise ValueError('Folder hasil/mask sudah ada; gunakan folder baru agar tidak menimpa.')
    if not os.path.isdir(input_dir):
        raise FileNotFoundError(
            f"Folder input tidak ditemukan: '{os.path.abspath(input_dir)}'. "
            "Periksa --input atau jalankan dari folder root proyek."
        )
    count = 0
    rows = []
    for root, _, files in os.walk(input_dir):
        rel = os.path.relpath(root, input_dir)
        for name in sorted(files):
            if not _is_target_image(name):
                continue
            src = os.path.join(root, name)
            img = np.array(Image.open(src).convert("L"), dtype=np.uint8)

            restored, mask, info = psmf_filter(img, return_info=True, **params)

            out_sub = os.path.normpath(os.path.join(output_dir, rel))
            mask_sub = os.path.normpath(os.path.join(mask_dir, rel))
            os.makedirs(out_sub, exist_ok=True)
            os.makedirs(mask_sub, exist_ok=True)

            Image.fromarray(restored).save(os.path.join(out_sub, name))
            stem = os.path.splitext(name)[0]
            Image.fromarray((mask * 255).astype(np.uint8)).save(
                os.path.join(mask_sub, stem + ".png")
            )
            rel_file = name if rel == "." else os.path.join(rel, name).replace("\\", "/")
            rows.append({'file': rel_file, **info})
            count += 1
    if rows:
        os.makedirs(output_dir, exist_ok=True)
        csv_path = os.path.join(output_dir, "metadata_psmf.csv")
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return count


def main():
    ap = argparse.ArgumentParser(description="PSMF batch processing")
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(here))
    ap.add_argument("--input", default=os.path.join(root, "dataset", "noisy"))
    ap.add_argument("--output", default=None)
    ap.add_argument("--mask_output", default=None)
    ap.add_argument("--window", type=int, default=3)
    ap.add_argument("--wd", "--WD", dest="WD", type=int, default=None)
    ap.add_argument("--wf", "--WF", dest="WF", type=int, default=None)
    ap.add_argument("--nd", "--ND", dest="ND", type=int, default=3)
    ap.add_argument('--adaptive-wd', action='store_true', help='WD adaptif (default); jangan digabung dengan --wd.')
    ap.add_argument("--td", "--TD", dest="TD", type=float, default=None,
                    help='Override ambang; default TD=65-50*RE.')
    a = ap.parse_args()

    if a.window < 3 or a.window % 2 == 0:
        ap.error("--window harus bilangan bulat ganjil >= 3.")
    if a.adaptive_wd and a.WD is not None:
        ap.error('Gunakan salah satu --wd atau --adaptive-wd.')
    wd_val = a.WD
    wf_val = a.window if a.WF is None else a.WF
    if (wd_val is not None and (wd_val < 3 or wd_val % 2 == 0)) or wf_val < 3 or wf_val % 2 == 0:
        ap.error("--wd dan --wf harus bilangan bulat ganjil >= 3.")
    if a.ND < 1:
        ap.error("--nd harus bilangan bulat positif.")

    if a.TD is not None and (not np.isfinite(a.TD) or not 0 < a.TD <= 255):
        ap.error('--td harus positif <= 255.')
    tag = f'psmf_shared_wf{wf_val}_wd{wd_val if wd_val is not None else "adaptive"}'
    if a.ND != 3 or a.TD is not None:
        tag += f'_nd{a.ND}_td{a.TD}'
    if a.output is None:
        a.output = os.path.join(root, "experiments", "shared_detector_v1", tag, "restored")
    if a.mask_output is None:
        a.mask_output = os.path.join(root, "experiments", "shared_detector_v1", tag, "mask_deteksi")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        n = process_folder(a.input, a.output, a.mask_output,
                           WD=wd_val, WF=wf_val, ND=a.ND, TD=a.TD)
    if n == 0:
        print("PERINGATAN: 0 citra diproses. Cek folder input dan "
              "SKIP_NAME_KEYWORDS / IMAGE_EXTENSIONS.")
    print(f"Selesai: {n} citra diproses -> '{a.output}' dan '{a.mask_output}'")


if __name__ == "__main__":
    main()
