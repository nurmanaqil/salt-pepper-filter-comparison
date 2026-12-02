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
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
SKIP_NAME_KEYWORDS = ("mask", "ground", "truth")
MAX_RECOVERY_ITER = 100 


def _windows(img, w):
    r = w // 2
    padded = np.pad(img, r, mode="reflect")
    return sliding_window_view(padded, (w, w))


def _local_median(img, w):
    win = _windows(img, w)
    flat = win.reshape(img.shape[0], img.shape[1], -1)
    return np.median(flat, axis=-1)


def _masked_median(img, clean, w):
    val = _windows(img, w)
    cln = _windows(clean.astype(np.uint8), w).astype(bool)

    h, wd = img.shape
    val = val.reshape(h, wd, -1).astype(np.float32)
    cln = cln.reshape(h, wd, -1)

    cnt = cln.sum(axis=-1)
    val = np.where(cln, val, np.inf)
    val.sort(axis=-1)

    lo = np.clip((cnt - 1) // 2, 0, None)
    hi = np.clip(cnt // 2, 0, None)
    v_lo = np.take_along_axis(val, lo[..., None], axis=-1)[..., 0]
    v_hi = np.take_along_axis(val, hi[..., None], axis=-1)[..., 0]
    med = (v_lo + v_hi) / 2.0
    med[cnt == 0] = 0.0
    return med, cnt


def detect_impulses(image, WD=3, ND=3, TD=50):
    work = image.astype(np.int16)  
    mask = np.zeros(image.shape, dtype=bool)

    for _ in range(ND):
        med = np.rint(_local_median(work, WD)).astype(np.int16)
        diff = np.abs(work - med)               
        new_flag = diff >= TD
        if not new_flag.any():
            break
        mask |= new_flag                         
        work = np.where(new_flag, med, work)    
    return mask


def restore_image(image, mask, WF=3, max_iter=MAX_RECOVERY_ITER, return_info=False):
    out = image.astype(np.float32)              
    remaining = mask.copy()                   

    for _ in range(max_iter):
        if not remaining.any():
            break
        clean = ~remaining                   
        med, cnt = _masked_median(out, clean, WF)
        fixable = remaining & (cnt > 0)
        if not fixable.any():
            break                               
        out = np.where(fixable, med, out)
        remaining &= ~fixable                   

    fallback_used = False
    if remaining.any():
        fallback_used = True
        out = _fallback_restore(out, remaining, WF)

    restored = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    if return_info:
        return restored, {'fallback_used': fallback_used}
    return restored


def _fallback_restore(out, remaining, WF):
    h, w = out.shape
    max_w = 2 * max(h, w) + 1
    win = WF + 2
    while remaining.any() and win <= max_w:
        clean = ~remaining
        if not clean.any():
            break
        med, cnt = _masked_median(out, clean, win)
        fixable = remaining & (cnt > 0)
        out = np.where(fixable, med, out)
        remaining &= ~fixable
        win += 2
    return out


def psmf_filter(image, WD=3, WF=3, ND=3, TD=50, return_info=False):
    if image.ndim != 2:
        raise ValueError("psmf_filter hanya menerima array 2D (grayscale).")
    if WD < 3 or WF < 3 or WD % 2 == 0 or WF % 2 == 0:
        raise ValueError("WD dan WF harus bilangan bulat ganjil >= 3.")
    image = np.asarray(image, dtype=np.uint8)

    mask = detect_impulses(image, WD=WD, ND=ND, TD=TD)
    restored, rec_info = restore_image(image, mask, WF=WF, return_info=True)
    if return_info:
        return restored, mask, {
            'WD': WD,
            'WF': WF,
            'ND': ND,
            'TD': TD,
            'detected_pixels': int(mask.sum()),
            'fallback_used': rec_info['fallback_used'],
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
    ap.add_argument("--input", default=os.path.join(root, "dataset", "citra_berderau"))
    ap.add_argument("--output", default=None)
    ap.add_argument("--mask_output", default=None)
    ap.add_argument("--window", type=int, default=3)
    ap.add_argument("--wd", "--WD", dest="WD", type=int, default=None)
    ap.add_argument("--wf", "--WF", dest="WF", type=int, default=None)
    ap.add_argument("--nd", "--ND", dest="ND", type=int, default=3)
    ap.add_argument("--td", "--TD", dest="TD", type=int, default=50)
    a = ap.parse_args()

    if a.window < 3 or a.window % 2 == 0:
        ap.error("--window harus bilangan bulat ganjil >= 3.")
    wd_val = a.window if a.WD is None else a.WD
    wf_val = a.window if a.WF is None else a.WF
    if wd_val < 3 or wf_val < 3 or wd_val % 2 == 0 or wf_val % 2 == 0:
        ap.error("--wd dan --wf harus bilangan bulat ganjil >= 3.")
    if a.ND < 1:
        ap.error("--nd harus bilangan bulat positif.")

    if wd_val == 3 and wf_val == 3 and a.ND == 3 and a.TD == 50:
        tag = "psmf"
    elif wd_val == wf_val:
        tag = f"psmf_w{wd_val}"
        if a.ND != 3 or a.TD != 50:
            tag += f"_nd{a.ND}_td{a.TD}"
    else:
        tag = f"psmf_wd{wd_val}_wf{wf_val}"
        if a.ND != 3 or a.TD != 50:
            tag += f"_nd{a.ND}_td{a.TD}"
    if a.output is None:
        a.output = os.path.join(root, "hasil", tag)
    if a.mask_output is None:
        a.mask_output = os.path.join(root, "mask_deteksi", tag)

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