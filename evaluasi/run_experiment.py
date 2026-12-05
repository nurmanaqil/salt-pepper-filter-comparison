"""Satu crop x semua kondisi, atau seluruh 10 crop: filter + PSNR/SSIM.

Jalankan: python -S -B -m evaluasi.run_experiment --list-crops
Default hanya crop pertama; --all-crops memproses seluruh dataset (lama).
"""
import argparse
import csv
import json
import math
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from time import perf_counter
from src.image_io import load_gray, save_gray, save_mask
from src.filter_cli import filter_image
from evaluasi.evaluasi import measure

ROOT = Path(__file__).resolve().parents[1]


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    temporary = path.with_suffix(path.suffix+'.tmp')
    with temporary.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def write_config(path, config):
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(config,indent=2),encoding='utf-8')
    temporary.replace(path)


def run_crop(clean_dir, noisy_dir, output, crop_id, records, window=3, resume=False):
    """24 hasil per crop. CSV dicatat setelah tiap hasil, status selesai eksplisit."""
    from src.common import validate_window
    validate_window(window)
    exists = output.exists()
    if exists and not resume:
        raise FileExistsError(f'{output} sudah ada; gunakan --output dengan folder baru.')
    selected = sorted((r for r in records if r['crop_id'] == crop_id),
                      key=lambda r: (int(r['noise_percent']), r['rasio_salt_pepper']))
    if not selected:
        raise ValueError(f'Crop tidak ditemukan: {crop_id}')
    keys = [(r['noise_percent'], r['rasio_salt_pepper'], r['seed']) for r in selected]
    if len(keys) != len(set(keys)):
        raise ValueError('Duplikat kondisi dalam metadata.')
    source = noisy_dir.resolve()
    for row in selected:
        if not (source/row['citra_berderau']).resolve().is_relative_to(source):
            raise ValueError('Lokasi input metadata di luar folder noisy.')
    clean_files = [p for p in clean_dir.rglob(crop_id+'.png') if 'bukti' not in p.parts]
    if len(clean_files) != 1:
        raise ValueError('Citra bersih harus tepat satu untuk crop terpilih.')
    clean_path = clean_files[0]
    variants = [('smf_w'+str(window),'smf',dict(window=window)),
                ('psmf_wf'+str(window),'psmf',dict(WF=window)),
                ('ipsmf_gp3','ipsmf',dict(WF=window,GP=3)),
                ('ipsmf_gp5','ipsmf',dict(WF=window,GP=5))]
    config = dict(crop_id=crop_id, inputs=len(selected), expected_results=4*len(selected),
                  status='running', window=window, GP=[3,5], detector='shared adaptive; run independently',
                  numeric='Python float (double)', ssim='Gaussian 11, sigma=1.5, valid, population',
                  runtime='Python standard library only', completed_results=0)
    config_path = output/'config.json'
    ev = output/'evaluasi'
    rows = []
    # CSV adalah checkpoint: hanya hasil dengan metrik dan pasangan lengkap dilewati.
    expected = {(name,str(r['noise_percent']),r['rasio_salt_pepper'],str(r['seed'])):
                (r,method,params) for r in selected for name,method,params in variants}
    done = set()
    if exists:
        previous = json.loads(config_path.read_text(encoding='utf-8'))
        for key in ('crop_id','inputs','expected_results','window','GP','detector','numeric','ssim','runtime'):
            if previous.get(key) != config[key]:
                raise ValueError(f'Konfigurasi resume tidak cocok: {key}')
        report = ev/'rekap.csv'
        if report.exists():
            with report.open(encoding='utf-8-sig',newline='') as handle:
                rows = list(csv.DictReader(handle))
        for row in rows:
            key = (row['run_name'],row['noise_percent'],row['rasio'],row['seed'])
            if key not in expected or key in done or row['crop_id'] != crop_id:
                raise ValueError('Checkpoint mengandung duplikat atau kondisi tidak sesuai.')
            record,method,params = expected[key]
            relative = Path(record['citra_berderau'])
            target = output/row['run_name']/'restored'/relative
            if (Path(row['restored_path']).resolve() != target.resolve()
                    or Path(row['clean_path']).resolve() != clean_path.resolve()
                    or Path(row['noisy_path']).resolve() != (noisy_dir/relative).resolve()):
                raise ValueError('Lokasi pasangan checkpoint tidak cocok dengan dataset.')
            if any(str(row.get(k)) != str(v) for k,v in params.items()):
                raise ValueError('Parameter filter checkpoint tidak cocok.')
            for name in ('mse_global_hasil','psnr_global_hasil_db','ssim_global_hasil'):
                value = float(row[name])
                if math.isnan(value) or (name != 'psnr_global_hasil_db' and not math.isfinite(value)):
                    raise ValueError('Metrik checkpoint tidak valid.')
            restored = load_gray(target)
            mask_dir = 'mask_perubahan' if method=='smf' else 'mask_deteksi'
            mask = load_gray(output/row['run_name']/mask_dir/relative)
            if restored.shape != mask.shape or restored.height != int(row['crop_size']):
                raise ValueError('Dimensi checkpoint tidak cocok.')
            done.add(key)
        if previous['status']=='complete' and len(done)!=len(expected):
            raise ValueError('Run mengaku complete tetapi checkpoint tidak lengkap.')
        if len(done)==len(expected):
            print(f'{crop_id}: gunakan kembali {len(rows)} hasil lengkap.',flush=True)
            if previous['status']!='complete':
                config.update(status='complete',completed_results=len(rows))
                write_config(config_path,config)
            return rows
        print(f'{crop_id}: lanjutkan {len(rows)}/{len(expected)} hasil tersimpan.',flush=True)
    clean = load_gray(clean_path)
    # Tolak pasangan tidak lengkap sebelum mulai komputasi panjang.
    for row in selected:
        image = load_gray(noisy_dir/row['citra_berderau'])
        if image.shape != clean.shape:
            raise ValueError('Ukuran noisy dan clean tidak sama.')
    output.mkdir(parents=True,exist_ok=exists)
    ev.mkdir(exist_ok=exists)
    config['completed_results'] = len(rows)
    write_config(config_path,config)
    for record in selected:
        condition = (str(record['noise_percent']),record['rasio_salt_pepper'],str(record['seed']))
        if all((name,*condition) in done for name,_,_ in variants):
            continue
        relative = Path(record['citra_berderau'])
        noisy_path = noisy_dir/relative
        noisy = load_gray(noisy_path)
        changed = bytearray(a!=b for a,b in zip(clean.pixels,noisy.pixels))
        print(f'{crop_id} | {record["noise_percent"]}% | {record["rasio_salt_pepper"]}: evaluasi input',flush=True)
        baseline = measure(clean,noisy,changed)
        for name,method,params in variants:
            if (name,*condition) in done:
                continue
            print(f'  {name}: deteksi/restorasi...',flush=True)
            start = perf_counter()
            restored,mask,info = filter_image(method,noisy,**params)
            elapsed_filter = perf_counter()-start
            restored_path = output/name/'restored'/relative
            save_gray(restored,restored_path)
            mask_dir = 'mask_perubahan' if method=='smf' else 'mask_deteksi'
            save_mask(mask,clean.width,clean.height,output/name/mask_dir/relative)
            print(f'  {name}: hitung PSNR/SSIM...',flush=True)
            metrics = measure(clean,restored,changed)
            row = dict(run_name=name,metode=method,crop_id=crop_id,crop_size=clean.height,
                       noise_percent=record['noise_percent'],rasio=record['rasio_salt_pepper'],
                       seed=record['seed'],jumlah_piksel_berubah=sum(changed),
                       **{k.replace('_db','_input_db') if k.endswith('_db') else k+'_input':v for k,v in baseline.items()},
                       **{k.replace('_db','_hasil_db') if k.endswith('_db') else k+'_hasil':v for k,v in metrics.items()},
                       **info,filter_seconds=elapsed_filter,
                       clean_path=clean_path.as_posix(),noisy_path=noisy_path.as_posix(),
                       restored_path=restored_path.as_posix())
            rows.append(row)
            write_csv(ev/'rekap.csv',rows)
            write_csv(output/name/f'metadata_{method}.csv',[r for r in rows if r['run_name']==name])
            config['completed_results'] = len(rows)
            write_config(config_path,config)
            print(f'  PSNR={metrics["psnr_global_db"]:.4f}; SSIM={metrics["ssim_global"]}; '
                  f'sisa={info.get("unresolved_pixels")}',flush=True)
    config['status'] = 'complete'
    write_config(config_path,config)
    return rows


def run_crops(clean_dir, noisy_dir, output, crops, records, window=3, workers=1, resume=False):
    """Setiap pekerja menulis folder crop sendiri; rekap gabungan ditulis parent."""
    if type(workers) is not int or not 1 <= workers <= 8:
        raise ValueError('workers wajib integer 1..8.')
    if any((output/crop).exists() for crop in crops) and not resume:
        raise FileExistsError('Run sudah ada; gunakan --resume atau output baru.')
    arguments = [(clean_dir,noisy_dir,output/crop,crop,records,window,resume) for crop in crops]
    if workers==1:
        return [row for args in arguments for row in run_crop(*args)]
    with ProcessPoolExecutor(max_workers=min(workers,len(crops)),mp_context=get_context('spawn')) as pool:
        futures = [pool.submit(run_crop,*args) for args in arguments]
        return [row for future in futures for row in future.result()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean-dir',type=Path,default=ROOT/'dataset/clean')
    parser.add_argument('--noisy-dir',type=Path,default=ROOT/'dataset/noisy')
    parser.add_argument('--output',type=Path,default=ROOT/'experiments/standard')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--crop-id')
    group.add_argument('--all-crops',action='store_true')
    parser.add_argument('--list-crops',action='store_true')
    parser.add_argument('--window',type=int,default=3)
    parser.add_argument('--workers',type=int,default=1,help='Proses paralel antar crop (1..8).')
    parser.add_argument('--resume',action='store_true',help='Validasi dan lewati hasil yang sudah tercatat lengkap.')
    a = parser.parse_args(argv)
    try:
        from src.common import validate_window
        validate_window(a.window)
        source,clean,out = a.noisy_dir.resolve(),a.clean_dir.resolve(),a.output.resolve()
        if any(out.is_relative_to(p) or p.is_relative_to(out) for p in (source,clean)):
            raise ValueError('Output harus di luar folder dataset tanpa saling bersarang.')
        with (a.noisy_dir/'metadata_derau.csv').open(encoding='utf-8-sig',newline='') as f:
            records = list(csv.DictReader(f))
        crops = sorted({r['crop_id'] for r in records})
        if not crops:
            raise ValueError('Metadata kosong.')
        if a.list_crops:
            for crop in crops:
                print(crop)
            return
        selected = crops if a.all_crops else [a.crop_id or crops[0]]
        for crop in selected:
            if crop not in crops:
                raise ValueError(f'Crop tidak dikenal: {crop}')
            if (a.output/crop).exists() and not a.resume:
                raise FileExistsError(f'Run {crop} sudah ada; pilih output baru.')
        all_rows = run_crops(a.clean_dir,a.noisy_dir,a.output,selected,records,a.window,a.workers,a.resume)
        if a.all_crops:
            write_csv(a.output/'rekap_semua.csv',all_rows)
    except (ValueError,OSError) as error:
        parser.error(str(error))
    print(f'Selesai: {len(all_rows)} hasil. Output: {a.output}')


if __name__ == '__main__':
    main()
