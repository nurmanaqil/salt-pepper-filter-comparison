"""Enam figur 2x3 bergaya IEEE; Python standar dan font native Windows.

PNG grayscale 600 dpi, lebar 7.16 inci; Times New Roman 9 pt.
Tidak mengubah hasil filter atau metrik. Caption disimpan terpisah.
"""
import argparse
import ctypes
from ctypes import wintypes as wt
import json
from pathlib import Path
import struct
import zlib
from src.image_io import GrayImage, load_gray, save_gray
from evaluasi.laporan import read_csv, resize_whole, CONDITIONS, RUNS

ROOT=Path(__file__).resolve().parents[1]
DPI=600
WIDTH=4296
GAP=72
TILE=(WIDTH-2*GAP)//3
LABEL_HEIGHT=102
ROW_GAP=54
HEIGHT=2*(TILE+LABEL_HEIGHT)+ROW_GAP


def serif_label(value,points=9,dpi=DPI):
    """Rasterisasi Times New Roman melalui GDI Windows, bukan paket eksternal."""
    if not hasattr(ctypes,'WinDLL'):
        raise OSError('Renderer label memerlukan Windows GDI dan font Times New Roman.')
    gdi=ctypes.WinDLL('gdi32',use_last_error=True)
    class Size(ctypes.Structure):
        _fields_=[('cx',wt.LONG),('cy',wt.LONG)]
    class Header(ctypes.Structure):
        _fields_=[('size',wt.DWORD),('width',wt.LONG),('height',wt.LONG),
                  ('planes',wt.WORD),('bits',wt.WORD),('compression',wt.DWORD),
                  ('image_size',wt.DWORD),('xppm',wt.LONG),('yppm',wt.LONG),
                  ('colors',wt.DWORD),('important',wt.DWORD)]
    gdi.CreateCompatibleDC.argtypes=[wt.HDC];gdi.CreateCompatibleDC.restype=wt.HDC
    gdi.CreateFontW.argtypes=[ctypes.c_int]*5+[wt.DWORD]*8+[wt.LPCWSTR]
    gdi.CreateFontW.restype=wt.HANDLE
    gdi.SelectObject.argtypes=[wt.HDC,wt.HANDLE];gdi.SelectObject.restype=wt.HANDLE
    gdi.GetTextExtentPoint32W.argtypes=[wt.HDC,wt.LPCWSTR,ctypes.c_int,ctypes.POINTER(Size)]
    gdi.GetTextExtentPoint32W.restype=wt.BOOL
    gdi.CreateDIBSection.argtypes=[wt.HDC,ctypes.POINTER(Header),wt.UINT,ctypes.POINTER(ctypes.c_void_p),wt.HANDLE,wt.DWORD]
    gdi.CreateDIBSection.restype=wt.HANDLE
    gdi.SetBkMode.argtypes=[wt.HDC,ctypes.c_int]
    gdi.SetTextColor.argtypes=[wt.HDC,wt.DWORD]
    gdi.TextOutW.argtypes=[wt.HDC,ctypes.c_int,ctypes.c_int,wt.LPCWSTR,ctypes.c_int]
    gdi.TextOutW.restype=wt.BOOL
    gdi.GdiFlush.argtypes=[]
    gdi.DeleteObject.argtypes=[wt.HANDLE]
    gdi.DeleteDC.argtypes=[wt.HDC]
    dc=gdi.CreateCompatibleDC(None)
    if not dc:raise ctypes.WinError(ctypes.get_last_error())
    font=bitmap=old_font=old_bitmap=None
    try:
        font=gdi.CreateFontW(-round(points*dpi/72),0,0,0,400,0,0,0,1,0,0,4,0,'Times New Roman')
        if not font:raise ctypes.WinError(ctypes.get_last_error())
        old_font=gdi.SelectObject(dc,font)
        size=Size()
        if not gdi.GetTextExtentPoint32W(dc,value,len(value),ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        w,h=size.cx+8,size.cy+4
        header=Header(40,w,-h,1,32,0,w*h*4,0,0,0,0)
        bits=ctypes.c_void_p()
        bitmap=gdi.CreateDIBSection(dc,ctypes.byref(header),0,ctypes.byref(bits),None,0)
        if not bitmap:raise ctypes.WinError(ctypes.get_last_error())
        old_bitmap=gdi.SelectObject(dc,bitmap)
        ctypes.memset(bits,255,w*h*4)
        gdi.SetBkMode(dc,1);gdi.SetTextColor(dc,0)
        if not gdi.TextOutW(dc,4,0,value,len(value)):
            raise ctypes.WinError(ctypes.get_last_error())
        gdi.GdiFlush()
        raw=ctypes.string_at(bits,w*h*4)
        return GrayImage(w,h,bytearray(raw[0::4]))
    finally:
        if old_bitmap:gdi.SelectObject(dc,old_bitmap)
        if old_font:gdi.SelectObject(dc,old_font)
        if bitmap:gdi.DeleteObject(bitmap)
        if font:gdi.DeleteObject(font)
        gdi.DeleteDC(dc)


def paste(canvas,image,x,y):
    if x<0 or y<0 or x+image.width>canvas.width or y+image.height>canvas.height:
        raise ValueError('Panel/label di luar canvas.')
    for row in range(image.height):
        start=(y+row)*canvas.width+x
        canvas.pixels[start:start+image.width]=image.pixels[row*image.width:(row+1)*image.width]


def build_figure(images,labels):
    if len(images)!=6 or len(labels)!=6:
        raise ValueError('Figur memerlukan enam panel dan label.')
    canvas=GrayImage(WIDTH,HEIGHT,bytearray([255])*(WIDTH*HEIGHT))
    for i,(image,label) in enumerate(zip(images,labels)):
        x=(i%3)*(TILE+GAP)
        y=(i//3)*(TILE+LABEL_HEIGHT+ROW_GAP)
        paste(canvas,resize_whole(image,TILE),x,y)
        paste(canvas,label,x+(TILE-label.width)//2,y+TILE+(LABEL_HEIGHT-label.height)//2)
    return canvas


def save_dpi(image,path,dpi=DPI):
    save_gray(image,path)
    raw=path.read_bytes()
    ppm=round(dpi/0.0254)
    data=struct.pack('>IIB',ppm,ppm,1)
    chunk=struct.pack('>I',9)+b'pHYs'+data+struct.pack('>I',zlib.crc32(b'pHYs'+data)&0xffffffff)
    path.write_bytes(raw[:33]+chunk+raw[33:])


def preview(image,width=1500):
    height=round(image.height*width/image.width)
    columns=[x*image.width//width for x in range(width)]
    result=bytearray()
    for y in range(height):
        start=(y*image.height//height)*image.width
        result.extend(image.pixels[start+x] for x in columns)
    return GrayImage(width,height,result)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=ROOT/'experiments/standard/rekap_semua.csv')
    p.add_argument('--output',type=Path,default=ROOT/'experiments/laporan_final/figur_ieee')
    p.add_argument('--crop-id',default='e01-022_x281_y661_1920x1920')
    a=p.parse_args(argv)
    if a.output.exists():p.error('Folder output sudah ada; gunakan folder baru.')
    rows=[r for r in read_csv(a.input) if r['crop_id']==a.crop_id]
    index={(r['noise_percent'],r['rasio'],r['run_name']):r for r in rows}
    if len(rows)!=24 or len(index)!=24:p.error('Diperlukan 24 hasil lengkap untuk crop terpilih.')
    labels=[serif_label(f'({letter})') for letter in 'abcdef']
    a.output.mkdir(parents=True)
    captions=['# Caption figur IEEE','',
        'Ganti nomor Fig. sesuai urutan dalam naskah. Setiap figur adalah satu citra sumber, bukan rata-rata 10 citra.',
        'Label (a)-(f) memakai Times New Roman 9 pt pada ukuran cetak dua kolom 7.16 inci. Gambar PNG grayscale 600 dpi.',
        'Semua bidang citra ditampilkan utuh. Hanya skala penyajian berubah; metrik dan data asli tidak berubah.','']
    tex=['% Memerlukan \\usepackage{graphicx}; gunakan figur yang relevan saja.']
    entries=[]
    for n,(rate,ratio) in enumerate(CONDITIONS,1):
        sample=index[(rate,ratio,RUNS[0])]
        paths=[sample['clean_path'],sample['noisy_path']]+[index[(rate,ratio,run)]['restored_path'] for run in RUNS]
        images=[load_gray(path) for path in paths]
        if any(im.shape!=(1920,1920) for im in images):raise ValueError('Dimensi sumber harus 1920x1920.')
        figure=build_figure(images,labels)
        stem=f'fig{n}_noise{rate}_salt{ratio.replace(":","_pepper")}'
        save_dpi(figure,a.output/(stem+'.png'))
        save_gray(preview(figure),a.output/(stem+'_preview.png'))
        caption=(f'Visual comparison of full-frame handwritten-image restoration at {rate}% salt-and-pepper '
                 f'noise density and a salt:pepper ratio of {ratio}. (a) Clean reference; (b) noisy image; '
                 '(c) SMF; (d) PSMF; (e) IPSMF with GP=3; (f) IPSMF with GP=5. '
                 'Panel (f) is a partial restoration: the algorithm stopped with no_progress, leaving '
                 f'{index[(rate,ratio,"ipsmf_gp5")]["unresolved_pixels"]} detected pixels unresolved.')
        captions += [f'**Fig. {n}.** '+caption,'']
        captions += [f'Bahasa Indonesia: Perbandingan restorasi citra tulisan tangan utuh pada densitas derau {rate}% '
                     f'dan rasio salt:pepper {ratio}. (a) Citra bersih; (b) citra berderau; (c) SMF; (d) PSMF; '
                     '(e) IPSMF GP=3; (f) IPSMF GP=5. Panel (f) merupakan restorasi parsial.','']
        tex += ['\\begin{figure*}[!t]','\\centering',f'\\includegraphics[width=7.16in]{{{stem}.png}}',
                '\\caption{'+caption.replace('no_progress','no\\_progress')+'}',f'\\label{{fig:noise{rate}-ratio{ratio.replace(":","-")}}}',
                '\\end{figure*}','']
        entries.append(dict(figure=n,noise_percent=int(rate),salt_pepper=ratio,filename=stem+'.png',
                            width_pixels=WIDTH,height_pixels=HEIGHT,dpi=DPI,width_inches=WIDTH/DPI,
                            height_inches=HEIGHT/DPI,label_font='Times New Roman',label_points=9,crop_id=a.crop_id))
        print(stem+'.png',flush=True)
    (a.output/'captions.md').write_text('\n'.join(captions),encoding='utf-8')
    (a.output/'figures.tex').write_text('\n'.join(tex),encoding='utf-8')
    (a.output/'specifications.json').write_text(json.dumps(entries,indent=2),encoding='utf-8')
    print('Selesai:',a.output,flush=True)


if __name__=='__main__':main()
