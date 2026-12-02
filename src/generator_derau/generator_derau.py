"""Generator salt-and-pepper berpasangan: default 30% & 60%, tiga rasio salt:pepper.

Jalankan dari root proyek:
    python src/generator_derau/generator_derau.py --seed 42
    python src/generator_derau/generator_derau.py --input dataset/hasil_crop_multi --output dataset/citra_berderau_multi --seed 42 --recursive
Dependensi: numpy dan Pillow. Input default: PNG pada dataset/hasil_crop (tanpa rekursi).
"""

import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image


BASE = Path(__file__).resolve().parents[2]  # src/generator_derau/ -> root proyek
RASIO_SALT = (25, 50, 75)
DEFAULT_NOISE_RATES = (30, 60)
EXCLUDED_SUFFIXES = ('_derau.png', '_mask_injeksi.png', '_mask_berubah.png')


def buat_derau(citra, seed_crop, noise_percent=30):
    """Kembalikan tiga kondisi dengan satu urutan posisi injeksi bersama.

    Jumlah dibulatkan ke bilangan bulat terdekat (setengah dibulatkan naik).
    Mask bool True menandai posisi terpilih atau piksel berubah.
    Citra acuan tidak diubah. Salt memakai awalan urutan posisi yang sama.
    """
    if citra.dtype != np.uint8 or citra.ndim != 2:
        raise ValueError('Input harus berupa array grayscale uint8 dua dimensi.')
    if isinstance(noise_percent, bool) or not isinstance(noise_percent, int) or not 1 <= noise_percent <= 99:
        raise ValueError('noise_percent harus bilangan bulat antara 1 dan 99.')
    jumlah_injeksi = (citra.size * noise_percent + 50) // 100
    rng = np.random.default_rng(seed_crop)
    posisi = rng.choice(citra.size, size=jumlah_injeksi, replace=False)
    mask_injeksi = np.zeros(citra.shape, dtype=bool)
    mask_injeksi.flat[posisi] = True
    hasil = {}
    for salt in RASIO_SALT:
        jumlah_salt = (jumlah_injeksi * salt + 50) // 100
        berderau = citra.copy()
        berderau.flat[posisi[:jumlah_salt]] = 255
        berderau.flat[posisi[jumlah_salt:]] = 0
        hasil[salt] = (berderau, mask_injeksi.copy(), berderau != citra, jumlah_salt)
    return hasil


def _collect_inputs(input_dir, recursive):
    if recursive:
        candidates = sorted(input_dir.rglob('*.png'))
        files = [
            p for p in candidates
            if 'bukti' not in p.relative_to(input_dir).parts
            and not p.name.endswith(EXCLUDED_SUFFIXES)
        ]
    else:
        files = sorted(input_dir.glob('*.png'))
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=BASE / 'dataset' / 'hasil_crop')
    parser.add_argument('--output', type=Path, default=BASE / 'dataset' / 'citra_berderau')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--noise-rates', type=int, nargs='+', default=None,
                        help='Daftar persentase derau (1..99), default: 30 60')
    parser.add_argument('--noise-percent', type=int, default=None,
                        help='Satu persentase derau (1..99), alias untuk --noise-rates')
    parser.add_argument('--recursive', action='store_true',
                        help='Pindai PNG secara rekursif (mengabaikan folder bukti)')
    args = parser.parse_args()
    if args.seed < 0:
        parser.error('Seed harus bilangan bulat nonnegatif.')
    if args.noise_rates is not None and args.noise_percent is not None:
        parser.error('Gunakan salah satu antara --noise-rates atau --noise-percent.')
    if args.noise_rates is not None:
        raw_rates = args.noise_rates
    elif args.noise_percent is not None:
        raw_rates = [args.noise_percent]
    else:
        raw_rates = list(DEFAULT_NOISE_RATES)

    noise_rates = []
    for rate in raw_rates:
        if not 1 <= rate <= 99:
            parser.error(f'Persentase derau harus 1..99 (ditemukan {rate}).')
        if rate not in noise_rates:
            noise_rates.append(rate)

    if not args.input.is_dir():
        parser.error(f'Folder input tidak ditemukan: {args.input}')
    if args.output.exists():
        parser.error('Folder output sudah ada; gunakan --output dengan folder baru.')
    files = _collect_inputs(args.input, args.recursive)
    if not files:
        parser.error(f'Tidak ada PNG pada folder input: {args.input}')

    # Periksa semua input sebelum menulis keluaran apa pun.
    inputs = []
    for path in files:
        with Image.open(path) as image:
            if image.mode != 'L' or image.width != image.height or image.width <= 0:
                parser.error(f'{path.name}: wajib grayscale 8-bit L dengan rasio 1:1 persegi.')
            inputs.append((path, np.array(image)))

    legacy_mode = (noise_rates == [30] and not args.recursive)
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for path, citra in inputs:
        rel_parent = path.relative_to(args.input).parent
        # Seed per crop stabil terhadap urutan/jumlah file input.
        # Nama berbeda menghasilkan urutan acak berbeda, tetap dapat diulang.
        seed_crop = int.from_bytes(
            hashlib.sha256(f'{args.seed}\0{path.name}'.encode('utf-8')).digest()[:8],
            'big',
        )
        source_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        for rate in noise_rates:
            conditions = buat_derau(citra, seed_crop, noise_percent=rate)
            for salt, (berderau, injeksi, berubah, jumlah_salt) in conditions.items():
                ratio_name = f'{salt}_{100 - salt}'
                if legacy_mode:
                    folder = args.output / ratio_name
                else:
                    folder = args.output / rel_parent / f'noise_{rate}' / ratio_name
                folder.mkdir(parents=True, exist_ok=True)
                prefix = f'{path.stem}_seed{args.seed}'
                nama = {
                    'citra_berderau': f'{prefix}_derau.png',
                    'mask_injeksi': f'{prefix}_mask_injeksi.png',
                    'mask_berubah': f'{prefix}_mask_berubah.png',
                }
                Image.fromarray(berderau).save(folder / nama['citra_berderau'])
                # PNG mask: putih (255) = ditandai, hitam (0) = tidak ditandai.
                Image.fromarray(injeksi.astype(np.uint8) * 255).save(folder / nama['mask_injeksi'])
                Image.fromarray(berubah.astype(np.uint8) * 255).save(folder / nama['mask_berubah'])
                n_injeksi = int(injeksi.sum())
                n_berubah = int(berubah.sum())
                records.append({
                    'crop_id': path.stem,
                    'crop_size': citra.shape[0],
                    'source_file': path.name,
                    'source_sha256': source_sha,
                    'seed': args.seed,
                    'seed_crop': seed_crop,
                    'rng': 'numpy.default_rng/PCG64',
                    'numpy_version': np.__version__,
                    'noise_percent': rate,
                    'rasio_salt_pepper': f'{salt}:{100 - salt}',
                    'width': citra.shape[1], 'height': citra.shape[0],
                    'total_piksel': citra.size,
                    'target_injeksi_persen': rate,
                    'jumlah_injeksi': n_injeksi,
                    'injeksi_aktual_persen': 100 * n_injeksi / citra.size,
                    'jumlah_salt_ditugaskan': jumlah_salt,
                    'jumlah_pepper_ditugaskan': n_injeksi - jumlah_salt,
                    'salt_aktual_persen_dari_injeksi': 100 * jumlah_salt / n_injeksi,
                    'jumlah_piksel_berubah': n_berubah,
                    'berubah_aktual_persen': 100 * n_berubah / citra.size,
                    **{key: (folder / name).relative_to(args.output).as_posix()
                       for key, name in nama.items()},
                })
                print(f'{path.name} | size={citra.shape[0]} | noise={rate}% | {salt}:{100-salt} | '
                      f'injeksi={n_injeksi}, salt={jumlah_salt}, pepper={n_injeksi-jumlah_salt}, berubah={n_berubah}')

    with (args.output / 'metadata_derau.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f'Selesai: {len(records)} citra berderau dan {len(records) * 2} mask.')
    print(f'Output: {args.output.resolve()}')


if __name__ == '__main__':
    main()
