"""Generator salt-and-pepper Python standar; random.Random, bukan NumPy."""
import argparse
import csv
import hashlib
from pathlib import Path
import random
from src.image_io import GrayImage, load_gray, save_gray, save_mask
from src.common import validate_image

BASE = Path(__file__).resolve().parents[2]
RASIO_SALT = (25,50,75)
DEFAULT_NOISE_RATES = (30,60)


def buat_derau(citra,seed_crop,noise_percent=30):
    """Satu mask posisi bersama antar rasio; acuan tidak diubah.

    Seed diulang per densitas: 30% adalah awalan posisi 60% pada generator
    standar ini. Hasil RNG tidak identik dengan dataset lama dari NumPy.
    """
    validate_image(citra)
    if type(noise_percent) is not int or not 1 <= noise_percent <= 99:
        raise ValueError('noise_percent wajib integer 1..99.')
    total = len(citra.pixels)
    count = (total*noise_percent+50)//100
    # Shuffle penuh membuat mask densitas bersarang dengan seed yang sama.
    from array import array
    positions = array('I',range(total))
    random.Random(seed_crop).shuffle(positions)
    positions = positions[:count]
    injected = bytearray(total)
    for index in positions:
        injected[index] = 1
    result = {}
    for salt in RASIO_SALT:
        count_salt = (count*salt+50)//100
        noisy = citra.copy()
        for rank,index in enumerate(positions):
            noisy.pixels[index] = 255 if rank<count_salt else 0
        changed = bytearray(a!=b for a,b in zip(noisy.pixels,citra.pixels))
        result[salt] = noisy,injected.copy(),changed,count_salt
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=BASE/'dataset/clean')
    p.add_argument('--output',type=Path,default=BASE/'dataset/noisy')
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--noise-rates',type=int,nargs='+')
    p.add_argument('--noise-percent',type=int)
    p.add_argument('--recursive',action=argparse.BooleanOptionalAction,default=True)
    a = p.parse_args()
    if a.seed<0 or (a.noise_rates is not None and a.noise_percent is not None):
        p.error('Seed harus nonnegatif; gunakan salah satu opsi persentase.')
    rates = list(dict.fromkeys(a.noise_rates if a.noise_rates is not None else [a.noise_percent] if a.noise_percent is not None else DEFAULT_NOISE_RATES))
    if any(not 1<=rate<=99 for rate in rates):
        p.error('Persentase wajib 1..99.')
    if a.output.exists():
        p.error('Folder output sudah ada; gunakan folder baru.')
    if not a.input.is_dir():
        p.error('Folder input tidak ditemukan.')
    source,output = a.input.resolve(),a.output.resolve()
    if source.is_relative_to(output) or output.is_relative_to(source):
        p.error('Folder input dan output harus terpisah tanpa bersarang.')
    files = sorted(a.input.rglob('*.png') if a.recursive else a.input.glob('*.png'))
    files = [f for f in files if 'bukti' not in f.relative_to(a.input).parts and not any(t in f.stem for t in ('_mask_','_derau'))]
    if not files:
        p.error('Tidak ada PNG bersih.')
    for file in files:
        load_gray(file)
    rows = []
    for file in files:
        clean = load_gray(file)
        seed_crop = int.from_bytes(hashlib.sha256(f'{a.seed}\0{file.name}'.encode()).digest()[:8],'big')
        for rate in rates:
            for salt,(noisy,mask,changed,nsalt) in buat_derau(clean,seed_crop,rate).items():
                folder = a.output/file.relative_to(a.input).parent/f'noise_{rate}'/f'{salt}_{100-salt}'
                prefix = f'{file.stem}_seed{a.seed}'
                paths = dict(citra_berderau=folder/f'{prefix}_derau.png',mask_injeksi=folder/f'{prefix}_mask_injeksi.png',mask_berubah=folder/f'{prefix}_mask_berubah.png')
                save_gray(noisy,paths['citra_berderau'])
                save_mask(mask,clean.width,clean.height,paths['mask_injeksi'])
                save_mask(changed,clean.width,clean.height,paths['mask_berubah'])
                rows.append(dict(crop_id=file.stem,crop_size=clean.height,source_file=file.name,
                    source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),seed=a.seed,seed_crop=seed_crop,
                    rng='python.random.Random/MT19937',noise_percent=rate,rasio_salt_pepper=f'{salt}:{100-salt}',
                    width=clean.width,height=clean.height,total_piksel=len(mask),jumlah_injeksi=sum(mask),
                    jumlah_salt_ditugaskan=nsalt,jumlah_pepper_ditugaskan=sum(mask)-nsalt,
                    jumlah_piksel_berubah=sum(changed),
                    **{k:v.relative_to(a.output).as_posix() for k,v in paths.items()}))
                print(f'{file.name}: {rate}% {salt}:{100-salt}',flush=True)
    with (a.output/'metadata_derau.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'Selesai: {len(rows)} input dan {len(rows)*2} mask.')


if __name__=='__main__':
    main()
