"""IPSMF menurut Boo, Ibrahim & Toh (2009), DOI 10.1109/ICFCC.2009.87.

Jalankan dari root proyek: python -m src.ipsmf.ipsmf
Input hanya citra berderau; mask injeksi dan citra acuan tidak dipakai.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image

from src.psmf.psmf import _windows, _local_median, _masked_median

BASE = Path(__file__).resolve().parents[2]  # src/ipsmf/ipsmf.py -> root proyek
MAX_RECOVERY_ITER = 100


def _validate_image(image):
    if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8 or not image.size:
        raise ValueError('Input harus array grayscale uint8 dua dimensi yang tidak kosong.')


def detect_impulses(image, WD=None):
    """Estimasi RE (TI=40), lalu deteksi progresif ND=3; return mask, parameter.

    Jika WD=None (default), ukuran jendela deteksi dipilih adaptif sesuai
    Boo et al. (2009): WD=3 bila RE<=0.25 atau WD=5 selebihnya. Jika WD diisi
    bilangan ganjil >= 3, mode override non-adaptif digunakan.
    """
    _validate_image(image)
    work = image.astype(np.float32)
    RE = float(np.mean(np.abs(work - _local_median(work, 3)) >= 40))
    if WD is None:
        wd_val = 3 if RE <= 0.25 else 5
        wd_mode = 'adaptive'
    else:
        if isinstance(WD, bool) or not isinstance(WD, int) or WD < 3 or WD % 2 == 0:
            raise ValueError('WD override wajib bilangan bulat ganjil >= 3.')
        wd_val = WD
        wd_mode = 'override'
    TD = 65 - 50 * RE
    ND = 3
    mask = np.zeros(image.shape, dtype=bool)
    for _ in range(ND):
        med = _local_median(work, wd_val)
        # Persamaan deteksi mengganti hanya piksel yang BARU ditandai.
        new_flag = (~mask) & (np.abs(work - med) >= TD)
        work = np.where(new_flag, med, work)
        mask |= new_flag
    return mask, {'RE': RE, 'WD': wd_val, 'wd_mode': wd_mode, 'TD': TD, 'ND': ND}


def restore_image(image, mask, WF=3, GP=5, max_iter=MAX_RECOVERY_ITER):
    """Median-mean tetangga bersih, minimum GP; pembaruan serentak per iterasi.

    Return citra dan laporan. Tidak memperbesar jendela jika macet: piksel
    yang belum pulih dipertahankan dan jumlahnya dilaporkan secara eksplisit.
    Juga mencatat statistik jumlah tetangga bersih untuk analisis stabilitas mean.
    """
    _validate_image(image)
    if mask.shape != image.shape or mask.dtype != bool:
        raise ValueError('Mask wajib bool dengan ukuran sama seperti citra.')
    if isinstance(WF, bool) or not isinstance(WF, int) or WF < 3 or WF % 2 == 0:
        raise ValueError('WF wajib bilangan bulat ganjil >= 3.')
    max_neighbors = WF * WF - 1
    if (isinstance(GP, bool) or not isinstance(GP, int) or not 1 <= GP <= max_neighbors
            or isinstance(max_iter, bool) or not isinstance(max_iter, int) or max_iter < 1):
        raise ValueError(
            f'IPSMF memakai WF ganjil >= 3, GP integer 1..{max_neighbors}, max_iter integer positif.'
        )
    out = image.astype(np.float32)
    remaining = mask.copy()
    iterations = 0
    stop_reason = 'complete'
    resolved_pixels = 0
    total_neighbors_used = 0
    min_neighbors_used = None
    while remaining.any():
        if iterations >= max_iter:
            stop_reason = 'max_iter'
            break
        clean = ~remaining
        med, cnt = _masked_median(out, clean, WF)
        val = _windows(out, WF)
        cln = _windows(clean, WF)
        mean = np.divide(np.where(cln, val, 0).sum(axis=(-2, -1)), cnt,
                         out=np.zeros_like(out), where=cnt > 0)
        fixable = remaining & (cnt >= GP)
        if not fixable.any():
            stop_reason = 'no_progress'
            break
        used_cnt = cnt[fixable]
        resolved_pixels += int(used_cnt.size)
        total_neighbors_used += int(used_cnt.sum())
        batch_min = int(used_cnt.min())
        min_neighbors_used = batch_min if min_neighbors_used is None else min(min_neighbors_used, batch_min)
        out = np.where(fixable, (med + mean) / 2, out)
        remaining &= ~fixable
        iterations += 1
    avg_neighbors = (total_neighbors_used / resolved_pixels) if resolved_pixels else None
    return np.clip(np.rint(out), 0, 255).astype(np.uint8), {
        'recovery_iterations': iterations,
        'resolved_pixels': resolved_pixels,
        'unresolved_pixels': int(remaining.sum()),
        'avg_clean_neighbors_used': avg_neighbors,
        'min_clean_neighbors_used': min_neighbors_used,
        'stop_reason': stop_reason,
    }


def ipsmf_filter(image, GP=5, WF=3, WD=None, max_iter=MAX_RECOVERY_ITER, return_info=False):
    """Return (hasil uint8, mask bool), opsional ditambah laporan parameter."""
    mask, info = detect_impulses(image, WD=WD)
    restored, recovery = restore_image(image, mask, WF=WF, GP=GP, max_iter=max_iter)
    if return_info:
        return restored, mask, {**info, 'WF': WF, 'GP': GP,
                                'detected_pixels': int(mask.sum()), **recovery}
    return restored, mask


def process_folder(input_dir, output_dir, mask_dir, **params):
    input_dir, output_dir, mask_dir = map(Path, (input_dir, output_dir, mask_dir))
    # Cocok dengan generator: hanya *_derau.png, bukan mask atau gambar bukti.
    files = sorted(input_dir.rglob('*_derau.png'))
    if not files:
        raise ValueError(f'Tidak ada *_derau.png pada {input_dir}')
    if output_dir.exists() or mask_dir.exists():
        raise ValueError('Folder output/mask sudah ada; pilih folder baru agar hasil tidak tertimpa.')
    a, b = output_dir.resolve(), mask_dir.resolve()
    source = input_dir.resolve()
    if a == b or a in b.parents or b in a.parents or source == a or source == b or source in a.parents or source in b.parents:
        raise ValueError('Folder output dan mask harus terpisah dan di luar folder input.')
    # Validasi semua input sebelum membuat hasil.
    for path in files:
        with Image.open(path) as img:
            if img.mode != 'L':
                raise ValueError(f'{path}: wajib grayscale 8-bit mode L.')
    records = []
    for path in files:
        with Image.open(path) as img:
            image = np.array(img)
        restored, mask, info = ipsmf_filter(image, return_info=True, **params)
        relative = path.relative_to(input_dir)
        target = output_dir / relative
        mask_target = mask_dir / relative.parent / (path.stem + '_mask_deteksi.png')
        target.parent.mkdir(parents=True, exist_ok=True)
        mask_target.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(restored).save(target)
        Image.fromarray(mask.astype(np.uint8) * 255).save(mask_target)
        records.append({'citra_berderau': relative.as_posix(), **info})
        print(f'{relative}: deteksi={info["detected_pixels"]}, '
              f'sisa={info["unresolved_pixels"]}, status={info["stop_reason"]}')
    with (output_dir / 'metadata_ipsmf.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    return len(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=BASE / 'dataset' / 'citra_berderau')
    parser.add_argument('--output', type=Path, default=None)
    parser.add_argument('--mask_output', type=Path, default=None)
    parser.add_argument('--window', type=int, default=3)
    parser.add_argument('--gp', '--GP', dest='GP', type=int, default=5)
    parser.add_argument('--wf', '--WF', dest='WF', type=int, default=None)
    parser.add_argument('--wd', '--WD', dest='WD', type=int, default=None)
    parser.add_argument('--adaptive-wd', action='store_true',
                        help='Gunakan WD adaptif Boo et al. (2009) alih-alih menyamakan WD=--window')
    parser.add_argument('--max_iter', type=int, default=MAX_RECOVERY_ITER)
    args = parser.parse_args()
    if args.window < 3 or args.window % 2 == 0:
        parser.error('--window wajib bilangan bulat ganjil >= 3.')
    if args.adaptive_wd and args.WD is not None:
        parser.error('Gunakan salah satu antara --wd atau --adaptive-wd.')
    wf_val = args.window if args.WF is None else args.WF
    wd_val = None if args.adaptive_wd else (args.window if args.WD is None else args.WD)
    if wf_val < 3 or wf_val % 2 == 0:
        parser.error('--wf wajib bilangan bulat ganjil >= 3.')
    max_neighbors = wf_val * wf_val - 1
    if not 1 <= args.GP <= max_neighbors:
        parser.error(f'--gp wajib berada di rentang 1..{max_neighbors} untuk WF={wf_val}.')
    if wd_val is not None and (wd_val < 3 or wd_val % 2 == 0):
        parser.error('--wd wajib bilangan bulat ganjil >= 3.')
    if args.max_iter < 1:
        parser.error('--max_iter harus positif.')

    if args.GP == 5 and wf_val == 3 and wd_val == 3 and args.max_iter == MAX_RECOVERY_ITER:
        tag = 'ipsmf'
    elif wd_val == wf_val:
        tag = f'ipsmf_w{wf_val}_gp{args.GP}'
        if args.max_iter != MAX_RECOVERY_ITER:
            tag += f'_iter{args.max_iter}'
    else:
        tag = f'ipsmf_gp{args.GP}_wf{wf_val}'
        tag += f'_wd{wd_val}' if wd_val is not None else '_adaptive'
        if args.max_iter != MAX_RECOVERY_ITER:
            tag += f'_iter{args.max_iter}'
    if args.output is None:
        args.output = BASE / 'hasil' / tag
    if args.mask_output is None:
        args.mask_output = BASE / 'mask_deteksi' / tag

    try:
        count = process_folder(args.input, args.output, args.mask_output,
                               GP=args.GP, WF=wf_val, WD=wd_val, max_iter=args.max_iter)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f'Selesai: {count} citra. Hasil: {args.output}; mask: {args.mask_output}')


if __name__ == '__main__':
    main()