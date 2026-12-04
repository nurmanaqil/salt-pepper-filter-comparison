"""Cropping deterministik 1:1 area tulisan tangan IAM (multi-ukuran).

Mendeteksi batas garis pembatas formulir horizontal dan bounding box tinta
tulisan tangan pada halaman IAM grayscale 8-bit, lalu memotong area persegi
1:1 tanpa resize atau binarisasi.

Jalankan dari root proyek:
    python src/crop/crop_tulisan.py
    python src/crop/crop_tulisan.py --sizes 1920
"""

import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


BASE = Path(__file__).resolve().parents[2]  # src/crop/crop_tulisan.py -> root proyek


def detect_handwriting_bbox(arr):
    """Deteksi bounding box tulisan tangan dan batas aman formulir IAM.

    Mengembalikan ((bx0, by0, bx1, by1), (x_safe_min, y_safe_min, x_safe_max, y_safe_max)).
    Koordinat bersifat inklusif untuk bbox (bx0..bx1, by0..by1) dan eksklusif
    pada sisi atas/kanan/bawah untuk batas aman slicing.
    """
    if not isinstance(arr, np.ndarray) or arr.ndim != 2 or arr.dtype != np.uint8:
        raise ValueError('Input harus berupa array grayscale uint8 dua dimensi.')
    h, w = arr.shape
    dark = arr < 200
    row_sum = dark.sum(axis=1)
    hlines = np.where(row_sum > w * 0.4)[0]

    groups = []
    if len(hlines):
        start = prev = int(hlines[0])
        for y in hlines[1:]:
            y_int = int(y)
            if y_int > prev + 5:
                groups.append((start, prev))
                start = y_int
            prev = y_int
        groups.append((start, prev))

    top_candidates = [g for g in groups if g[1] < h * 0.45]
    bot_candidates = [g for g in groups if g[0] > h * 0.55]
    if not top_candidates or not bot_candidates:
        raise ValueError('Garis pembatas formulir atas/bawah tidak ditemukan pada citra.')

    top_end = top_candidates[-1][1]
    bot_start = bot_candidates[0][0]

    y_safe_min = top_end + 30
    y_safe_max = bot_start - 30
    x_safe_min = 150
    x_safe_max = w - 150
    if y_safe_max <= y_safe_min or x_safe_max <= x_safe_min:
        raise ValueError('Area aman formulir tidak valid atau terlalu kecil.')

    roi = arr[y_safe_min:y_safe_max, x_safe_min:x_safe_max]
    ink = roi < 180
    ys = np.where(ink.sum(axis=1) >= 5)[0]
    xs = np.where(ink.sum(axis=0) >= 5)[0]
    if not len(ys) or not len(xs):
        raise ValueError('Area tulisan tangan tidak terdeteksi di dalam area aman formulir.')

    bx0 = int(xs[0] + x_safe_min)
    bx1 = int(xs[-1] + x_safe_min)
    by0 = int(ys[0] + y_safe_min)
    by1 = int(ys[-1] + y_safe_min)
    return (bx0, by0, bx1, by1), (x_safe_min, y_safe_min, x_safe_max, y_safe_max)


def compute_square_crop(bbox, safe_bounds, size):
    """Hitung koordinat (x, y) kiri atas untuk crop persegi size x size."""
    if not isinstance(size, int) or size <= 0:
        raise ValueError('Ukuran crop harus bilangan bulat positif.')
    bx0, by0, bx1, by1 = bbox
    x_min, y_min, x_max, y_max = safe_bounds
    if size > (x_max - x_min) or size > (y_max - y_min):
        raise ValueError(
            f'Ukuran crop {size}x{size} melebihi area aman formulir '
            f'({x_max - x_min}x{y_max - y_min}).'
        )

    cx = (bx0 + bx1) // 2
    cy = (by0 + by1) // 2
    x = cx - size // 2
    y = cy - size // 2

    bbox_h = by1 - by0 + 1
    if size <= bbox_h:
        y = max(by0, min(y, by1 + 1 - size))

    bbox_w = bx1 - bx0 + 1
    if size <= bbox_w:
        x = max(bx0, min(x, bx1 + 1 - size))

    x = max(x_min, min(x, x_max - size))
    y = max(y_min, min(y, y_max - size))
    return int(x), int(y)


def _save_evidence_image(source_arr, x, y, size, page_id, out_path):
    """Simpan gambar bukti dengan kotak merah lokasi crop (diperkecil agar ringan)."""
    rgb = Image.fromarray(source_arr, mode='L').convert('RGB')
    draw = ImageDraw.Draw(rgb)
    draw.rectangle([x, y, x + size - 1, y + size - 1], outline=(220, 20, 20), width=6)

    target_w = 900
    scale = target_w / rgb.width
    target_h = max(1, int(round(rgb.height * scale)))
    resized = rgb.resize((target_w, target_h), Image.Resampling.BILINEAR)

    header_h = 44
    canvas = Image.new('RGB', (target_w, target_h + header_h), (255, 255, 255))
    canvas.paste(resized, (0, header_h))
    info_draw = ImageDraw.Draw(canvas)
    info_draw.text(
        (12, 8),
        f'Halaman: {page_id} | x={x}, y={y}, w={size}, h={size}',
        fill=(0, 0, 0),
    )
    info_draw.text(
        (12, 24),
        'Kotak merah = lokasi crop; gambar bukti diperkecil untuk verifikasi visual.',
        fill=(40, 40, 40),
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=BASE / 'dataset' / 'original')
    parser.add_argument('--output', type=Path, default=BASE / 'dataset' / 'clean')
    parser.add_argument('--sizes', type=int, nargs='+', default=[1920])
    parser.add_argument('--count', type=int, default=None, help='Jumlah halaman valid yang dipilih berurutan.')
    parser.add_argument('--exclude-pages', nargs='*', default=[], help='ID halaman yang tidak dipakai.')
    args = parser.parse_args()
    if args.count is not None and args.count < 1:
        parser.error('--count harus positif.')

    if not args.input.is_dir():
        parser.error(f'Folder input tidak ditemukan: {args.input}')
    if args.output.exists():
        parser.error(f'Folder output sudah ada ({args.output}); gunakan --output baru.')
    sizes = []
    for sz in args.sizes:
        if sz < 16:
            parser.error('Setiap ukuran pada --sizes wajib bilangan bulat >= 16.')
        if sz not in sizes:
            sizes.append(sz)

    files = sorted(args.input.glob('*.png'))
    if not files:
        parser.error(f'Tidak ada PNG pada folder input: {args.input}')

    # Validasi dan hitung seluruh bounding box sebelum menulis keluaran apa pun.
    prepared = []
    for path in files:
        if path.stem in args.exclude_pages:
            continue
        with Image.open(path) as image:
            if image.mode != 'L':
                parser.error(f'{path.name}: wajib grayscale 8-bit mode L (ditemukan {image.mode}).')
            arr = np.array(image)
        try:
            bbox, safe_bounds = detect_handwriting_bbox(arr)
            crops_for_file = []
            for sz in sizes:
                x, y = compute_square_crop(bbox, safe_bounds, sz)
                crops_for_file.append((sz, x, y))
        except ValueError as error:
            if args.count is None:
                raise
            print(f'Dilewati {path.name}: {error}')
            continue
        prepared.append((path, arr, bbox, crops_for_file))
        if args.count is not None and len(prepared) == args.count:
            break

    if not prepared or (args.count is not None and len(prepared) != args.count):
        parser.error(f'Halaman valid tidak cukup: ditemukan {len(prepared)}, target {args.count}.')

    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for path, arr, bbox, crops_for_file in prepared:
        source_bytes = path.read_bytes()
        source_sha = hashlib.sha256(source_bytes).hexdigest()
        page_id = path.stem
        src_h, src_w = arr.shape
        bx0, by0, bx1, by1 = bbox

        for sz, x, y in crops_for_file:
            size_dir = args.output / f'size_{sz}'
            bukti_dir = size_dir / 'bukti'
            size_dir.mkdir(parents=True, exist_ok=True)
            bukti_dir.mkdir(parents=True, exist_ok=True)

            crop_id = f'{page_id}_x{x}_y{y}_{sz}x{sz}'
            crop_name = f'{crop_id}.png'
            evidence_name = f'{crop_id}_lokasi.jpg'
            crop_path = size_dir / crop_name
            evidence_path = bukti_dir / evidence_name

            crop_arr = arr[y:y + sz, x:x + sz]
            Image.fromarray(crop_arr, mode='L').save(crop_path)
            _save_evidence_image(arr, x, y, sz, page_id, evidence_path)

            out_sha = hashlib.sha256(crop_path.read_bytes()).hexdigest()
            records.append({
                'crop_id': crop_id,
                'page_id': page_id,
                'source_file': path.name,
                'source_sha256': source_sha,
                'source_width': src_w,
                'source_height': src_h,
                'source_mode': 'L',
                'crop_size': sz,
                'x': x,
                'y': y,
                'width': sz,
                'height': sz,
                'right_exclusive': x + sz,
                'bottom_exclusive': y + sz,
                'bbox_x0': bx0,
                'bbox_y0': by0,
                'bbox_x1': bx1,
                'bbox_y1': by1,
                'output_mode': 'L',
                'output_sha256': out_sha,
                'crop_file': crop_path.relative_to(args.output).as_posix(),
                'evidence_file': evidence_path.relative_to(args.output).as_posix(),
                'selection_method': 'auto_bbox_centered',
            })
            print(f'{page_id} | size={sz} | x={x}, y={y} | bbox=({bx0},{by0})-({bx1},{by1})')

    csv_path = args.output / 'metadata_crop.csv'
    with csv_path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f'Selesai: {len(records)} crop dan {len(records)} bukti -> {args.output}')


if __name__ == '__main__':
    main()
