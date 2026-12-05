"""Ringkasan 10 crop dan kolase citra utuh, hanya Python standar."""
import argparse
import csv
from collections import defaultdict
import html
import json
import math
from pathlib import Path
from statistics import mean, stdev
import struct
import zlib
from src.image_io import GrayImage, load_gray, save_gray

ROOT = Path(__file__).resolve().parents[1]
RUNS = ('smf_w3','psmf_wf3','ipsmf_gp3','ipsmf_gp5')
LABELS = ('SMF','PSMF','IPSMF (GP=3)','IPSMF (GP=5)')
CONDITIONS = tuple((rate,ratio) for rate in ('30','60') for ratio in ('25:75','50:50','75:25'))


def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as handle:
        return list(csv.DictReader(handle))


def png_crc(path):
    raw=path.read_bytes()
    if raw[:8]!=b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'Bukan PNG: {path}')
    pos=8
    while pos+12<=len(raw):
        size=struct.unpack_from('>I',raw,pos)[0]
        end=pos+size+12
        if end>len(raw):
            break
        kind=raw[pos+4:pos+8];data=raw[pos+8:pos+8+size]
        if zlib.crc32(kind+data)&0xffffffff!=struct.unpack_from('>I',raw,pos+8+size)[0]:
            raise ValueError(f'CRC salah: {path}')
        if kind==b'IEND':
            return
        pos=end
    raise ValueError(f'PNG terpotong: {path}')


def summarize(rows):
    """Tolak jumlah crop, pasangan, baseline, dan kelompok yang tidak lengkap."""
    if len(rows)!=240:
        raise ValueError('Diperlukan tepat 240 baris untuk 10 crop x 6 kondisi x 4 konfigurasi.')
    crops={r['crop_id'] for r in rows}
    if len(crops)!=10:
        raise ValueError('Diperlukan tepat 10 crop berbeda.')
    keys=set();groups=defaultdict(list);baselines={}
    for row in rows:
        condition=(row['noise_percent'],row['rasio'])
        run=row['run_name']
        key=(row['crop_id'],*condition,run)
        if condition not in CONDITIONS or run not in RUNS or key in keys or row['seed']!='42':
            raise ValueError('Duplikat atau kondisi/seed tidak sesuai protokol.')
        keys.add(key)
        mse=float(row['mse_global_hasil']);psnr=float(row['psnr_global_hasil_db']);ssim=float(row['ssim_global_hasil'])
        if not (math.isfinite(mse) and mse>=0 and math.isfinite(ssim) and -1.000001<=ssim<=1.000001):
            raise ValueError('Nilai metrik tidak valid.')
        expected=10*math.log10(255**2/mse) if mse else math.inf
        if not math.isclose(psnr,expected,rel_tol=1e-10,abs_tol=1e-9):
            raise ValueError('PSNR tidak sesuai MSE global.')
        # Rata-rata infinity tidak memberikan tabel numerik yang informatif.
        if not math.isfinite(psnr):
            raise ValueError('Ada PSNR infinity; laporkan kasus sempurna terpisah sebelum merata-ratakan.')
        bk=(row['crop_id'],*condition)
        baseline=tuple(float(row[k]) for k in ('mse_global_input','psnr_global_input_db','ssim_global_input'))
        if bk in baselines and baseline!=baselines[bk]:
            raise ValueError('Baseline berbeda antar metode pada input sama.')
        baselines[bk]=baseline
        groups[(*condition,run)].append(row)
    summary=[]
    for rate,ratio in CONDITIONS:
        for run in RUNS:
            group=groups[(rate,ratio,run)]
            if {r['crop_id'] for r in group}!=crops or len(group)!=10:
                raise ValueError('Kelompok tidak mencakup tepat 10 crop.')
            psnr=[float(r['psnr_global_hasil_db']) for r in group]
            ssim=[float(r['ssim_global_hasil']) for r in group]
            applicable=run!='smf_w3'
            summary.append(dict(noise_percent=rate,rasio_salt_pepper=ratio,run_name=run,n=10,
                psnr_mean_db=mean(psnr),psnr_sd_db=stdev(psnr),ssim_mean=mean(ssim),ssim_sd=stdev(ssim),
                restorasi_complete=sum(r['stop_reason']=='complete' for r in group) if applicable else '',
                restorasi_parsial=sum(r['stop_reason']!='complete' for r in group) if applicable else '',
                unresolved_pixels_total=sum(int(r['unresolved_pixels']) for r in group) if applicable else ''))
    return summary


def table_rows(summary,metric):
    index={(r['noise_percent'],r['rasio_salt_pepper'],r['run_name']):r for r in summary}
    return [[f'{rate}% ({ratio})']+[index[(rate,ratio,run)][metric] for run in RUNS] for rate,ratio in CONDITIONS]


def table_svg(rows,metric):
    psnr=metric=='PSNR'
    title=f'TABEL {"I" if psnr else "II"}. PERBANDINGAN RATA-RATA {metric}{" (dB)" if psnr else ""} PADA 10 CITRA'
    precision=3 if psnr else 4
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="640" viewBox="0 0 1100 640">',
           '<rect width="1100" height="640" fill="white"/>',
           '<g font-family="Times New Roman,serif" fill="black" text-anchor="middle">',
           f'<text x="550" y="30" font-size="20">{title}</text>',
           '<text x="550" y="58" font-size="18">TULISAN TANGAN DENGAN VARIASI DENSITAS DAN RASIO SALT:PEPPER</text>',
           '<path d="M25 80H1075 M25 155H1075" stroke="black" fill="none"/>']
    xs=(140,380,580,780,980)
    for x,label in zip(xs,('Skenario','SMF','PSMF','IPSMF','IPSMF')):
        parts.append(f'<text x="{x}" y="113" font-size="23" font-weight="bold">{label}</text>')
    parts.extend(['<text x="780" y="140" font-size="21">(GP = 3)</text>',
                  '<text x="980" y="140" font-size="21">(GP = 5)*</text>'])
    for i,row in enumerate(rows):
        y=193+i*56
        best=max(row[1:])
        for x,value in zip(xs,row):
            text=value if isinstance(value,str) else f'{value:.{precision}f}'
            bold=' font-weight="bold"' if not isinstance(value,str) and value==best else ''
            parts.append(f'<text x="{x}" y="{y}" font-size="23"{bold}>{html.escape(text)}</text>')
        parts.append(f'<path d="M25 {y+22}H1075" stroke="#a0a0a0"/>')
    parts+=['</g>',
            '<g font-family="Times New Roman,serif" font-size="18">',
            '<text x="25" y="565">Setiap sel: rata-rata 10 citra. Tebal: nilai tertinggi pada baris yang sama.</text>',
            '<text x="25" y="596">*GP5: seluruh 60 hasil bersifat parsial (no_progress); tetap dimasukkan tanpa pengecualian.</text>',
            '</g></svg>']
    return '\n'.join(parts)


# Font bitmap kecil untuk label PNG, sehingga tidak bergantung font OS/Pillow.
FONT={
'A':'01110/10001/10001/11111/10001/10001/10001','B':'11110/10001/10001/11110/10001/10001/11110',
'C':'01111/10000/10000/10000/10000/10000/01111','D':'11110/10001/10001/10001/10001/10001/11110',
'E':'11111/10000/10000/11110/10000/10000/11111','F':'11111/10000/10000/11110/10000/10000/10000',
'G':'01111/10000/10000/10111/10001/10001/01111','H':'10001/10001/10001/11111/10001/10001/10001',
'I':'11111/00100/00100/00100/00100/00100/11111','J':'00111/00010/00010/00010/10010/10010/01100',
'K':'10001/10010/10100/11000/10100/10010/10001','L':'10000/10000/10000/10000/10000/10000/11111',
'M':'10001/11011/10101/10101/10001/10001/10001','N':'10001/11001/10101/10011/10001/10001/10001',
'O':'01110/10001/10001/10001/10001/10001/01110','P':'11110/10001/10001/11110/10000/10000/10000',
'Q':'01110/10001/10001/10001/10101/10010/01101','R':'11110/10001/10001/11110/10100/10010/10001',
'S':'01111/10000/10000/01110/00001/00001/11110','T':'11111/00100/00100/00100/00100/00100/00100',
'U':'10001/10001/10001/10001/10001/10001/01110','V':'10001/10001/10001/10001/10001/01010/00100',
'W':'10001/10001/10001/10101/10101/10101/01010','X':'10001/10001/01010/00100/01010/10001/10001',
'Y':'10001/10001/01010/00100/00100/00100/00100','Z':'11111/00001/00010/00100/01000/10000/11111',
'0':'01110/10001/10011/10101/11001/10001/01110','1':'00100/01100/00100/00100/00100/00100/01110',
'2':'01110/10001/00001/00010/00100/01000/11111','3':'11110/00001/00001/01110/00001/00001/11110',
'4':'00010/00110/01010/10010/11111/00010/00010','5':'11111/10000/10000/11110/00001/00001/11110',
'6':'01110/10000/10000/11110/10001/10001/01110','7':'11111/00001/00010/00100/01000/01000/01000',
'8':'01110/10001/10001/01110/10001/10001/01110','9':'01110/10001/10001/01111/00001/00001/01110',
' ':'00000/00000/00000/00000/00000/00000/00000','.':'00000/00000/00000/00000/00000/00110/00110',
',':'00000/00000/00000/00000/00110/00110/00100',
':':'00000/00110/00110/00000/00110/00110/00000','=':'00000/00000/11111/00000/11111/00000/00000',
'-':'00000/00000/00000/11111/00000/00000/00000','/':'00001/00010/00010/00100/01000/01000/10000',
'(':'00010/00100/01000/01000/01000/00100/00010',')':'01000/00100/00010/00010/00010/00100/01000',
'%':'11001/11010/00100/01000/10110/00110/00000','_':'00000/00000/00000/00000/00000/00000/11111',
}


def text(canvas,x,y,value,scale=2):
    for char in value.upper():
        if char not in FONT:
            raise ValueError(f'Karakter label tidak didukung: {char}')
        for dy,line in enumerate(FONT[char].split('/')):
            for dx,bit in enumerate(line):
                if bit=='1':
                    for yy in range(scale):
                        start=(y+dy*scale+yy)*canvas.width+x+dx*scale
                        canvas.pixels[start:start+scale]=b'\x16'*scale
        x+=6*scale


def resize_whole(image,size):
    """Nearest neighbor seluruh bidang, hanya untuk tampilan; bukan input metrik."""
    if image.width!=image.height:
        raise ValueError('Kolase ini memerlukan citra persegi.')
    columns=[x*image.width//size for x in range(size)]
    pixels=bytearray()
    for y in range(size):
        offset=(y*image.height//size)*image.width
        pixels.extend(image.pixels[offset+x] for x in columns)
    return GrayImage(size,size,pixels)


def collage(rows,crop_id,rate,tile=480):
    selected=[r for r in rows if r['crop_id']==crop_id and r['noise_percent']==rate]
    index={(r['rasio'],r['run_name']):r for r in selected}
    gap=18;left=24;stride=tile+gap;top=132;row_height=tile+112
    canvas=GrayImage(left*2+stride*6-gap,top+row_height*3+34,
                     bytearray([246])*( (left*2+stride*6-gap)*(top+row_height*3+34)))
    text(canvas,left,18,f'CITRA UTUH - DERAU {rate}%',3)
    text(canvas,left,52,crop_id,2)
    text(canvas,left,78,'FULL FRAME 1920X1920 - TANPA CROP - DIPERKECIL HANYA UNTUK TAMPILAN',2)
    for j,label in enumerate(('CLEAN','NOISY','SMF','PSMF','IPSMF GP=3','IPSMF GP=5')):
        text(canvas,left+j*stride,108,label,3)
    cache={}
    for i,ratio in enumerate(('25:75','50:50','75:25')):
        y=top+i*row_height
        text(canvas,left,y,f'SALT:PEPPER {ratio}',2)
        sample=index[(ratio,RUNS[0])]
        paths=[sample['clean_path'],sample['noisy_path']]+[index[(ratio,run)]['restored_path'] for run in RUNS]
        for j,path in enumerate(paths):
            if path not in cache:
                cache[path]=resize_whole(load_gray(path),tile)
            image=cache[path];x=left+j*stride
            for yy in range(tile):
                start=(y+24+yy)*canvas.width+x
                canvas.pixels[start:start+tile]=image.pixels[yy*tile:(yy+1)*tile]
            if j==0:
                label='REFERENSI BERSIH';score=''
            else:
                r=sample if j==1 else index[(ratio,RUNS[j-2])]
                suffix='input' if j==1 else 'hasil'
                label=f'PSNR {float(r["psnr_global_"+suffix+"_db"]):.3f} DB'
                score=f'SSIM {float(r["ssim_global_"+suffix]):.4f}'
            text(canvas,x,y+tile+34,label,2)
            if score:text(canvas,x,y+tile+56,score,2)
            if j>=2 and index[(ratio,RUNS[j-2])]['stop_reason']=='no_progress':
                text(canvas,x,y+tile+78,'PARSIAL: '+index[(ratio,RUNS[j-2])]['unresolved_pixels']+' PIKSEL',2)
    text(canvas,left,canvas.height-24,'SKOR DARI CITRA PENUH. PIKSEL TERSISA SESUAI DETEKTOR, BUKAN TOTAL KESALAHAN.',2)
    return canvas


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'experiments/standard/rekap_semua.csv')
    parser.add_argument('--output',type=Path,default=ROOT/'experiments/laporan_final')
    parser.add_argument('--crop-id',help='Default crop pertama secara alfabetis, bukan dipilih dari skor.')
    a=parser.parse_args(argv)
    if a.output.exists():
        parser.error('Output sudah ada; gunakan folder baru agar tidak tertimpa.')
    rows=read_csv(a.input)
    summary=summarize(rows)
    crops=sorted({r['crop_id'] for r in rows});crop=a.crop_id or crops[0]
    if crop not in crops:parser.error('Crop tidak ditemukan.')
    for crop_id in crops:
        folder=a.input.parent/crop_id
        config=json.loads((folder/'config.json').read_text(encoding='utf-8'))
        if config['status']!='complete' or config['completed_results']!=24:
            raise ValueError('Masih ada crop yang belum selesai.')
        local=read_csv(folder/'evaluasi/rekap.csv')
        combined=[r for r in rows if r['crop_id']==crop_id]
        if len(local)!=24:
            raise ValueError('CSV per crop belum lengkap.')
        local_index={(r['run_name'],r['noise_percent'],r['rasio']):r for r in local}
        for row in combined:
            match=local_index[(row['run_name'],row['noise_percent'],row['rasio'])]
            for key in ('psnr_global_hasil_db','ssim_global_hasil','mse_global_hasil','restored_path','stop_reason','unresolved_pixels'):
                if match[key]!=row[key]:
                    raise ValueError('Rekap gabungan berbeda dari CSV per crop.')
    # Validasi input dan mask, tanpa menjalankan ulang filter atau SSIM.
    checked=set()
    for row in rows:
        target=Path(row['restored_path'])
        mask_dir='mask_perubahan' if row['metode']=='smf' else 'mask_deteksi'
        run_dir=next(p for p in target.parents if p.name==row['run_name'])
        mask_path=run_dir/mask_dir/target.relative_to(run_dir/'restored')
        for path in (Path(row['clean_path']),Path(row['noisy_path']),target,mask_path):
            if path not in checked:
                png_crc(path);checked.add(path)
    a.output.mkdir(parents=True)
    with (a.output/'ringkasan_mean_sd.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    md=['# Evaluasi 10 citra tulisan tangan','',
        '240 hasil: 10 crop x 6 kondisi x 4 konfigurasi. Seed 42. Setiap sel adalah rata-rata 10 citra.',
        'PSNR dirata-ratakan per citra dalam dB; bukan dihitung dari MSE rata-rata. Simpangan baku sampel tersedia pada ringkasan_mean_sd.csv.','']
    html_tables=[]
    for metric,key,precision in [('PSNR','psnr_mean_db',3),('SSIM','ssim_mean',4)]:
        values=table_rows(summary,key)
        svg=table_svg(values,metric)
        (a.output/f'tabel_{metric.lower()}.svg').write_text(svg,encoding='utf-8')
        with (a.output/f'tabel_{metric.lower()}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(['Skenario',*LABELS]);writer.writerows(values)
        md += [f'## Rata-rata {metric}'+(' (dB)' if metric=='PSNR' else ''),'',
               '| Skenario | SMF | PSMF | IPSMF GP3 | IPSMF GP5 |','|---|---:|---:|---:|---:|']
        for row in values:
            best=max(row[1:]);cells=[row[0]]+[f'**{v:.{precision}f}**' if v==best else f'{v:.{precision}f}' for v in row[1:]]
            md.append('| '+' | '.join(cells)+' |')
        md.append('')
        html_tables.append(svg)
    md += ['## Status dan batas interpretasi','',
           '- PSMF dan GP3 menyelesaikan seluruh piksel bertanda pada 60 input masing-masing.',
           '- Seluruh 60 hasil GP5 berhenti no_progress. Skor berasal dari hasil parsial dan semuanya tetap dimasukkan.',
           '- Complete tidak berarti gambar pulih sempurna; artinya piksel bertanda sudah diproses.',
           '- Hanya satu seed; 10 crop tidak otomatis berarti 10 penulis independen.',
           '- PSNR/SSIM tidak langsung mengukur keterbacaan. Periksa bentuk huruf dan latar secara visual.',
           '- GP5 memiliki mean PSNR tertinggi pada tiga kondisi 30%, tetapi GP3 tertinggi pada tiga kondisi 60%.',
           '- Pada 30% rasio75:25, SMF memiliki mean SSIM tertinggi meskipun mean PSNR lebih rendah.',
           '', '## Kolase citra utuh','',f'Crop dipilih secara tetap: {crop}.',
           'Dua PNG memuat derau 30% dan 60%, masing-masing tiga komposisi dan enam kolom: clean, noisy, SMF, PSMF, GP3, GP5.',
           'Seluruh bidang 1920x1920 ditampilkan; hanya skala tampilan diperkecil menjadi 480x480, tanpa memotong citra. Skor dihitung dari resolusi asli.',
           '', '## Validasi','',
           f'Validasi tepat 240 baris, 24 kelompok masing-masing 10 crop, seed/kondisi, baseline identik antar metode, konsistensi PSNR terhadap MSE, dan CRC {len(checked)} PNG terkait.',
           'MSE piksel dan SSIM tidak dihitung ulang; rata-rata berasal dari evaluasi lengkap yang tersedia.','']
    (a.output/'HASIL_EVALUASI.md').write_text('\n'.join(md),encoding='utf-8')
    for rate in ('30','60'):
        target=a.output/f'kolase_utuh_{crop}_noise{rate}.png'
        save_gray(collage(rows,crop,rate),target)
        print('Kolase:',target,flush=True)
    document='<!doctype html><html lang="id"><meta charset="utf-8"><title>Evaluasi 10 Citra</title><body style="margin:24px;background:white;font-family:serif">'
    document+=''.join(html_tables)
    document+='<h2>Kolase citra utuh</h2><p>Gambar diperkecil untuk tampilan; seluruh bidang citra tetap ditampilkan. Klik untuk membuka ukuran kolase penuh.</p>'
    for rate in ('30','60'):
        name=f'kolase_utuh_{crop}_noise{rate}.png'
        document+=f'<h3>Derau {rate}%</h3><a href="{name}"><img src="{name}" style="width:100%;max-width:1800px" alt="Kolase citra utuh derau {rate}%"></a>'
    document+='</body></html>'
    (a.output/'laporan.html').write_text(document,encoding='utf-8')
    (a.output/'validasi.json').write_text(json.dumps(dict(rows=240,crops=10,groups=24,n_per_group=10,png_crc_checked=len(checked),crop_kolase=crop,seed=42),indent=2),encoding='utf-8')
    print('Selesai:',a.output,flush=True)


if __name__=='__main__':main()
