"""Pilot dua crop x enam kondisi; pakai ulang hasil SMF/PSMF dan evaluasi satu input.

Jalankan dari root: python -B -m evaluasi.pilot
Tidak mengubah dataset lengkap atau hasil shared_detector_v1.
"""
import csv
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw

from evaluasi.evaluasi import evaluate_pair, load_gray
from src.ipsmf.ipsmf import process_folder

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    source = ROOT / 'dataset/noisy'
    records = read_rows(source / 'metadata_derau.csv')
    crop_ids = sorted({r['crop_id'] for r in records})[:2]
    selected = [r for r in records if r['crop_id'] in crop_ids]
    if len(crop_ids) != 2 or len(selected) != 12:
        raise ValueError('Pilot memerlukan dua crop dengan masing-masing enam kondisi.')
    pilot_data = ROOT / 'dataset/pilot_2_crops'
    runs = ROOT / 'experiments/pilot_2_crops'
    if pilot_data.exists() or runs.exists():
        raise FileExistsError('Pilot sudah ada; gunakan hasil yang tersedia agar tidak menimpa.')
    clean_index = {p.name: p for p in (ROOT/'dataset/clean').rglob('*.png')}
    cached = {
        'smf_w3': ROOT/'experiments/shared_detector_v1/smf_w3/restored',
        'psmf_wf3': ROOT/'experiments/shared_detector_v1/psmf_shared_wf3_wdadaptive/restored',
    }
    # Periksa semua pasangan sebelum menulis subset.
    for r in selected:
        for key in ('citra_berderau', 'mask_injeksi', 'mask_berubah'):
            if not (source/r[key]).is_file():
                raise FileNotFoundError(source/r[key])
        if r['source_file'] not in clean_index:
            raise FileNotFoundError(r['source_file'])
        for folder in cached.values():
            if not (folder/r['citra_berderau']).is_file():
                raise FileNotFoundError(folder/r['citra_berderau'])
    for r in selected:
        for key in ('citra_berderau', 'mask_injeksi', 'mask_berubah'):
            dst = pilot_data/'noisy'/r[key]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source/r[key], dst)
    for name in sorted({r['source_file'] for r in selected}):
        target = pilot_data/'clean'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(clean_index[name], target)
    write_rows(pilot_data/'noisy/metadata_derau.csv', selected)
    manifest = {'crop_ids': crop_ids, 'inputs': 12, 'WF': 3, 'GP': [3, 5],
                'detector': 'shared adaptive', 'status': 'running',
                'note': 'SMF/PSMF disalin dari run lengkap, tidak dihitung ulang.'}
    runs.mkdir(parents=True)
    (runs/'config.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    for name, folder in cached.items():
        for r in selected:
            dst = runs/name/'restored'/r['citra_berderau']
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder/r['citra_berderau'], dst)
        metadata_name = 'metadata_smf.csv' if name.startswith('smf') else 'metadata_psmf.csv'
        old = read_rows(folder/metadata_name)
        paths = {r['citra_berderau'] for r in selected}
        write_rows(runs/name/'restored'/metadata_name, [r for r in old if r['file'] in paths])
    print('Subset siap: dua crop, 12 input. SMF/PSMF digunakan ulang.', flush=True)
    for gp in (3, 5):
        print(f'Mulai IPSMF GP={gp}: 12 input', flush=True)
        process_folder(pilot_data/'noisy', runs/f'ipsmf_gp{gp}'/'restored',
                       runs/f'ipsmf_gp{gp}'/'mask_deteksi', GP=gp, WF=3)

    sample = next(r for r in selected if r['crop_id'] == crop_ids[0]
                  and int(r['noise_percent']) == 30 and r['rasio_salt_pepper'] == '50:50')
    clean = load_gray(clean_index[sample['source_file']])
    noisy = load_gray(source/sample['citra_berderau'])
    report = []
    panels = [('Clean', clean), ('Noisy 30% 50:50', noisy)]
    for name in ('smf_w3', 'psmf_wf3', 'ipsmf_gp3', 'ipsmf_gp5'):
        restored = load_gray(runs/name/'restored'/sample['citra_berderau'])
        metrics = evaluate_pair(clean, noisy, restored)
        record = {'run': name, 'input': sample['citra_berderau'], **metrics}
        if name.startswith('ipsmf'):
            metadata = read_rows(runs/name/'restored/metadata_ipsmf.csv')
            info = next(r for r in metadata if r['citra_berderau'] == sample['citra_berderau'])
        else:
            metadata_name = 'metadata_smf.csv' if name.startswith('smf') else 'metadata_psmf.csv'
            info = next(r for r in read_rows(runs/name/'restored'/metadata_name)
                        if r['file'] == sample['citra_berderau'])
        record.update({key: info.get(key, 'NA') for key in
                       ('unresolved_pixels', 'recovery_iterations', 'stop_reason')})
        report.append(record)
        panels.append((name, restored))
        print(name, 'PSNR', metrics['psnr_global_hasil_db'],
              'SSIM', metrics['ssim_global_hasil'], flush=True)
    write_rows(runs/'evaluasi/satu_citra.csv', report)
    # Area contoh tetap di pusat, bukan dipilih sesudah melihat skor.
    panel = Image.new('RGB', (960, 712), 'white')
    draw = ImageDraw.Draw(panel)
    for i, (name, arr) in enumerate(panels):
        image = Image.fromarray(arr).crop((800, 800, 1120, 1120)).convert('RGB')
        x, y = (i % 3)*320, (i//3)*356
        draw.text((x+8, y+8), name, fill='black')
        panel.paste(image, (x, y+32))
    panel.save(runs/'evaluasi/perbandingan_area_tengah.png')
    manifest['status'] = 'filters_complete_one_input_evaluated'
    manifest['evaluated_input'] = sample['citra_berderau']
    (runs/'config.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Selesai. CSV dan visual:', runs/'evaluasi', flush=True)


if __name__ == '__main__':
    main()
