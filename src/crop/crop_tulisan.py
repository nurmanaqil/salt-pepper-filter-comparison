"""Crop IAM deterministik tanpa resize; hanya modul standar Python."""
import argparse
import csv
import hashlib
from pathlib import Path
from src.image_io import GrayImage, load_gray, save_gray
from src.common import validate_image
BASE = Path(__file__).resolve().parents[2]


def detect_handwriting_bbox(image):
    validate_image(image)
    w,h = image.width,image.height
    row_sum = [sum(v<200 for v in image.pixels[y*w:(y+1)*w]) for y in range(h)]
    lines = [y for y,count in enumerate(row_sum) if count>w*0.4]
    groups = []
    for y in lines:
        if not groups or y>groups[-1][1]+5:
            groups.append([y,y])
        else:
            groups[-1][1]=y
    top = [g for g in groups if g[1]<h*0.45]
    bottom = [g for g in groups if g[0]>h*0.55]
    if not top or not bottom:
        raise ValueError('Garis pembatas formulir tidak ditemukan.')
    x0,y0,x1,y1 = 150,top[-1][1]+30,w-150,bottom[0][0]-30
    if x0>=x1 or y0>=y1:
        raise ValueError('Area aman formulir tidak valid.')
    ys,counts = [],[0]*(x1-x0)
    for y in range(y0,y1):
        columns = [x for x in range(x0,x1) if image.pixels[y*w+x]<180]
        if len(columns)>=5:
            ys.append(y)
        for x in columns:
            counts[x-x0]+=1
    xs = [x0+x for x,count in enumerate(counts) if count>=5]
    if not xs or not ys:
        raise ValueError('Tulisan tangan tidak ditemukan.')
    return (xs[0],ys[0],xs[-1],ys[-1]),(x0,y0,x1,y1)


def compute_square_crop(bbox,safe_bounds,size):
    if type(size) is not int or size<=0:
        raise ValueError('Ukuran crop wajib integer positif.')
    bx0,by0,bx1,by1 = bbox
    xmin,ymin,xmax,ymax = safe_bounds
    if size>xmax-xmin or size>ymax-ymin:
        raise ValueError('Ukuran crop melebihi area aman formulir.')
    x,y = (bx0+bx1)//2-size//2,(by0+by1)//2-size//2
    if size<=by1-by0+1:
        y=max(by0,min(y,by1+1-size))
    if size<=bx1-bx0+1:
        x=max(bx0,min(x,bx1+1-size))
    return max(xmin,min(x,xmax-size)),max(ymin,min(y,ymax-size))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=BASE/'dataset/original')
    p.add_argument('--output',type=Path,default=BASE/'dataset/clean')
    p.add_argument('--sizes',type=int,nargs='+',default=[1920])
    p.add_argument('--count',type=int)
    p.add_argument('--exclude-pages',nargs='*',default=[])
    a=p.parse_args()
    if a.output.exists() or any(size<16 for size in a.sizes) or (a.count is not None and a.count<1):
        p.error('Output harus baru, ukuran >=16, dan count positif.')
    prepared=[]
    for file in sorted(a.input.glob('*.png')):
        if file.stem in a.exclude_pages:
            continue
        image=load_gray(file)
        try:
            bbox,bounds=detect_handwriting_bbox(image)
            crops=[(size,*compute_square_crop(bbox,bounds,size)) for size in dict.fromkeys(a.sizes)]
        except ValueError as error:
            if a.count is None:
                p.error(str(error))
            print(f'Dilewati {file.name}: {error}')
            continue
        prepared.append((file,crops))
        if a.count is not None and len(prepared)==a.count:
            break
    if not prepared or (a.count is not None and len(prepared)!=a.count):
        p.error('Jumlah halaman valid tidak cukup.')
    rows=[]
    for file,crops in prepared:
        image=load_gray(file)
        for size,x,y in crops:
            crop_id=f'{file.stem}_x{x}_y{y}_{size}x{size}'
            target=a.output/f'size_{size}'/f'{crop_id}.png'
            save_gray(image.crop((x,y,x+size,y+size)),target)
            # Bukti resolusi asli: garis abu-abu, bukan anotasi JPEG/Pillow.
            evidence=image.copy()
            for xx in range(x,x+size):
                evidence.pixels[y*image.width+xx]=128
                evidence.pixels[(y+size-1)*image.width+xx]=128
            for yy in range(y,y+size):
                evidence.pixels[yy*image.width+x]=128
                evidence.pixels[yy*image.width+x+size-1]=128
            proof=target.parent/'bukti'/f'{crop_id}_lokasi.png'
            save_gray(evidence,proof)
            rows.append(dict(crop_id=crop_id,page_id=file.stem,x=x,y=y,width=size,height=size,
                crop_size=size,crop_file=target.relative_to(a.output).as_posix(),
                evidence_file=proof.relative_to(a.output).as_posix(),
                source_file=file.name,source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                output_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    with (a.output/'metadata_crop.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(f'Selesai: {len(rows)} crop.')


if __name__=='__main__':
    main()
