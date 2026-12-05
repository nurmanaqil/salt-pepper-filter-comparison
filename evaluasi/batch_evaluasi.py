"""Evaluasi run lengkap pada experiments/standard/<crop_id>.

Jalankan: python -B -m evaluasi.batch_evaluasi
Input hasil wajib tersusun sebagai <nama_run>/restored.
"""

import argparse
import csv
import math
import re
from pathlib import Path

if __package__:
    from .evaluasi import evaluate_pair, load_gray
else:
    from evaluasi import evaluate_pair, load_gray


BASE = Path(__file__).resolve().parents[1]  # evaluasi/batch_evaluasi.py -> root proyek
SEED_RE = re.compile(r'^(?P<crop_id>.+)_seed(?P<seed>\d+)_derau$')
NOISE_RE = re.compile(r'^noise_(?P<rate>\d+)$')
RATIO_RE = re.compile(r'^(25_75|50_50|75_25)$')
METHOD_PREFIXES = ('ipsmf', 'psmf', 'smf')


def _parse_run_folder(name):
    low = name.lower()
    for prefix in METHOD_PREFIXES:
        if low == prefix:
            return prefix, 'default'
        if low.startswith(prefix + '_'):
            return prefix, name[len(prefix) + 1:]
    return name, 'custom'


def _build_clean_index(clean_dir):
    index = {}
    for path in sorted(clean_dir.rglob('*.png')):
        if 'bukti' in path.relative_to(clean_dir).parts:
            continue
        arr = load_gray(path)
        key = (path.stem, arr.shape[0])
        if key in index:
            raise ValueError(f'Duplikat citra bersih untuk {key}: {index[key]} dan {path}')
        index[key] = (path, arr)
    if not index:
        raise ValueError(f'Tidak ada PNG citra bersih pada {clean_dir}')
    return index


def _extract_path_info(relative_path, noisy_path):
    match = SEED_RE.match(relative_path.stem)
    if not match:
        raise ValueError(f'Nama file hasil tidak sesuai pola *_seed<N>_derau.png: {relative_path}')
    crop_id = match.group('crop_id')
    seed = int(match.group('seed'))

    noise_percent = 30
    rasio = ''
    for part in reversed(noisy_path.parent.parts):
        nm = NOISE_RE.match(part)
        if nm and noise_percent == 30:
            noise_percent = int(nm.group('rate'))
        if RATIO_RE.match(part) and not rasio:
            rasio = part.replace('_', ':')
    return crop_id, seed, noise_percent, rasio


def _format_csv_val(val):
    if val is None:
        return 'NA'
    if isinstance(val, float) and math.isfinite(val):
        return f'{val:.10f}'.rstrip('0').rstrip('.')
    return val


def run_batch(clean_dir, noisy_dir, results_root, output_csv, overwrite=False, crop_id=None):
    if not clean_dir.is_dir():
        raise FileNotFoundError(f'Folder clean tidak ditemukan: {clean_dir}')
    if not noisy_dir.is_dir():
        raise FileNotFoundError(f'Folder noisy tidak ditemukan: {noisy_dir}')
    if not results_root.is_dir():
        raise FileNotFoundError(f'Folder hasil tidak ditemukan: {results_root}')
    if output_csv.exists() and not overwrite:
        raise FileExistsError(f'File output sudah ada ({output_csv}); gunakan --overwrite atau path baru.')

    clean_index = _build_clean_index(clean_dir)
    run_dirs = sorted(p for p in results_root.iterdir() if p.is_dir() and p.name != 'evaluasi')
    if not run_dirs:
        raise ValueError(f'Tidak ada subfolder run pada {results_root}')

    rows = []
    for run_dir in run_dirs:
        run_name = run_dir.name
        metode, parameter = _parse_run_folder(run_name)
        restored_dir = run_dir / 'restored'
        if not restored_dir.is_dir():
            raise ValueError(f'Folder restored tidak ditemukan: {run_dir}')
        restored_files = sorted(restored_dir.rglob('*_derau.png'))
        expected = {p.relative_to(noisy_dir) for p in noisy_dir.rglob('*_derau.png')
                    if crop_id is None or SEED_RE.fullmatch(p.stem)
                    and SEED_RE.fullmatch(p.stem).group('crop_id') == crop_id}
        actual = {p.relative_to(restored_dir) for p in restored_files}
        if actual != expected:
            raise ValueError(f'Run {run_name} tidak lengkap: hilang={len(expected-actual)}, ekstra={len(actual-expected)}')
        for restored_path in restored_files:
            rel = restored_path.relative_to(restored_dir)
            noisy_path = noisy_dir / rel
            if not noisy_path.is_file():
                raise FileNotFoundError(
                    f'Pasangan noisy tidak ditemukan untuk {restored_path}: {noisy_path}'
                )

            restored_arr = load_gray(restored_path)
            noisy_arr = load_gray(noisy_path)
            crop_size = restored_arr.shape[0]
            crop_id, seed, noise_percent, rasio = _extract_path_info(rel, noisy_path)

            clean_key = (crop_id, crop_size)
            if clean_key not in clean_index:
                raise FileNotFoundError(
                    f'Citra bersih tidak ditemukan untuk crop_id={crop_id}, size={crop_size} di {clean_dir}'
                )
            clean_path, clean_arr = clean_index[clean_key]

            metrics = evaluate_pair(clean_arr, noisy_arr, restored_arr)
            rows.append({
                'run_name': run_name,
                'metode': metode,
                'parameter': parameter,
                'crop_id': crop_id,
                'crop_size': crop_size,
                'noise_percent': noise_percent,
                'rasio': rasio,
                'seed': seed,
                **{k: _format_csv_val(v) for k, v in metrics.items()},
                'clean_path': clean_path.as_posix(),
                'noisy_path': noisy_path.as_posix(),
                'restored_path': restored_path.as_posix(),
            })

    if not rows:
        raise ValueError(f'Tidak ada file *_derau.png yang ditemukan pada {results_root}')

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean-dir', type=Path, default=BASE / 'dataset' / 'clean')
    parser.add_argument('--noisy-dir', type=Path, default=BASE / 'dataset' / 'noisy')
    parser.add_argument('--results-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--crop-id', help='Batasi pasangan ke satu crop saat input berisi seluruh dataset.')
    args = parser.parse_args(argv)

    try:
        count = run_batch(args.clean_dir, args.noisy_dir, args.results_root, args.output, args.overwrite, args.crop_id)
    except (OSError, ValueError, FileExistsError) as error:
        parser.error(str(error))
    print(f'Selesai: {count} baris evaluasi ditulis ke {args.output}')


if __name__ == '__main__':
    main()
