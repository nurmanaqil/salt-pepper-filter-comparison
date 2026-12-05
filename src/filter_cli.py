"""CLI folder bersama; input hanya *_derau.png, bukan mask generator."""
import argparse
import csv
from pathlib import Path
from src.image_io import load_gray, save_gray, save_mask
from src.common import validate_window
from math import isfinite

ROOT = Path(__file__).resolve().parents[1]


def filter_image(method, image, **params):
    if method == 'smf':
        from src.smf.smf import smf_filter
        result, mask = smf_filter(image, params.get('window',3))
        return result, mask, dict(window=params.get('window',3), changed_pixels=sum(mask),
                                  mask_type='output_ne_input', stop_reason='not_applicable',
                                  unresolved_pixels=None)
    if method == 'psmf':
        from src.psmf.psmf import psmf_filter
        return psmf_filter(image, return_info=True, **params)
    if method == 'ipsmf':
        from src.ipsmf.ipsmf import ipsmf_filter
        return ipsmf_filter(image, return_info=True, **params)
    raise ValueError('Metode tidak dikenal.')


def process_folder(method, input_dir, output_dir, mask_dir, **params):
    source, output, masks = [Path(p).resolve() for p in (input_dir, output_dir, mask_dir)]
    paths = (source,output,masks)
    if any(a.is_relative_to(b) or b.is_relative_to(a)
           for i,a in enumerate(paths) for b in paths[i+1:]):
        raise ValueError('Folder input, hasil dan mask harus terpisah tanpa bersarang.')
    if output.exists() or masks.exists():
        raise FileExistsError('Folder hasil/mask sudah ada; gunakan nama run baru.')
    files = sorted(source.rglob('*_derau.png'))
    if not files:
        raise ValueError('Tidak ditemukan *_derau.png.')
    # Validasi seluruh format sebelum membuat folder hasil.
    for path in files:
        load_gray(path)
    rows = []
    for path in files:
        result, mask, info = filter_image(method, load_gray(path), **params)
        relative = path.relative_to(source)
        save_gray(result, output/relative)
        save_mask(mask,result.width,result.height,masks/relative)
        rows.append(dict(citra_berderau=relative.as_posix(),**info))
        print(f'{relative}: {info}',flush=True)
    with (output/f'metadata_{method}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main(method):
    p = argparse.ArgumentParser(description=f'{method.upper()} tanpa library eksternal')
    p.add_argument('--input',type=Path,default=ROOT/'dataset/noisy')
    p.add_argument('--output',type=Path)
    p.add_argument('--mask_output',type=Path)
    p.add_argument('--window',type=int,default=3)
    if method != 'smf':
        p.add_argument('--wf','--WF',dest='WF',type=int)
        p.add_argument('--wd','--WD',dest='WD',type=int)
        p.add_argument('--nd','--ND',dest='ND',type=int,default=3)
        p.add_argument('--td','--TD',dest='TD',type=float)
        p.add_argument('--adaptive-wd',action='store_true')
        p.add_argument('--max_iter',type=int,default=100)
    if method == 'ipsmf':
        p.add_argument('--gp','--GP',dest='GP',type=int,default=5)
    a = p.parse_args()
    try:
        validate_window(a.window)
        params = dict(window=a.window) if method == 'smf' else dict(
            WF=a.WF if a.WF is not None else a.window,WD=a.WD,ND=a.ND,TD=a.TD,max_iter=a.max_iter)
        if method != 'smf' and a.adaptive_wd and a.WD is not None:
            raise ValueError('Gunakan --wd atau --adaptive-wd, bukan keduanya.')
        if method == 'ipsmf':
            params['GP'] = a.GP
        tag = f'smf_w{a.window}'
        if method != 'smf':
            validate_window(params['WF'])
            if a.WD is not None:
                validate_window(a.WD)
            if a.ND < 1 or a.max_iter < 1:
                raise ValueError('ND dan max_iter wajib positif.')
            if a.TD is not None and (not isfinite(a.TD) or not 0 < a.TD <= 255):
                raise ValueError('TD wajib positif <=255.')
            tag = f'{method}_wf{params["WF"]}_wd{a.WD if a.WD is not None else "adaptive"}_nd{a.ND}_td{a.TD}_iter{a.max_iter}'
        if method == 'ipsmf':
            if not 1 <= a.GP <= params['WF']**2-1:
                raise ValueError('GP di luar jumlah tetangga jendela.')
            tag += f'_gp{a.GP}'
        output = a.output or ROOT/'experiments'/tag/'restored'
        masks = a.mask_output or ROOT/'experiments'/tag/('mask_perubahan' if method=='smf' else 'mask_deteksi')
        n = process_folder(method,a.input,output,masks,**params)
    except (ValueError,OSError) as error:
        p.error(str(error))
    print(f'Selesai: {n} citra.')
