"""MSE, PSNR dan SSIM lokal Gaussian: hanya Python standar."""
import argparse
from array import array
import math
from pathlib import Path
from src.image_io import load_gray
from src.common import validate_image

SSIM_WINDOW = 11
SSIM_SIGMA = 1.5
SSIM_L = 255.0
SSIM_C1 = (0.01*SSIM_L)**2
SSIM_C2 = (0.03*SSIM_L)**2


def _validate_pair_arrays(*images):
    for image in images:
        validate_image(image)
    if any(image.shape != images[0].shape for image in images[1:]):
        raise ValueError('Ukuran citra yang dibandingkan harus sama.')


def _gaussian_kernel_1d(size=SSIM_WINDOW,sigma=SSIM_SIGMA):
    if type(size) is not int or size < 1 or size%2==0 or not math.isfinite(sigma) or sigma<=0:
        raise ValueError('Window Gaussian wajib positif ganjil dan sigma positif finite.')
    kernel = [math.exp(-(i-size//2)**2/(2*sigma*sigma)) for i in range(size)]
    total = sum(kernel)
    return [v/total for v in kernel]


def _gaussian_filter_valid(pixels,width,height,kernel):
    """Gaussian separable valid; array d menjaga memori tetap terukur."""
    size = len(kernel)
    ow, oh = width-size+1, height-size+1
    horizontal = array('d',[0.0])*(ow*height)
    for y in range(height):
        for x in range(ow):
            index = y*width+x
            horizontal[y*ow+x] = sum(pixels[index+i]*k for i,k in enumerate(kernel))
    result = array('d',[0.0])*(ow*oh)
    for y in range(oh):
        for x in range(ow):
            index = y*ow+x
            result[index] = sum(horizontal[index+i*ow]*k for i,k in enumerate(kernel))
    return result


def compute_ssim(img_a,img_b,window=SSIM_WINDOW,sigma=SSIM_SIGMA):
    """Mean SSIM: Gaussian11 sigma1.5, L255, population covariance, valid.

    Definisi matematis sama dengan versi lama; tidak memakai SSIM siap pakai.
    SSIM mengukur struktur citra, bukan keterbacaan huruf/OCR.
    """
    _validate_pair_arrays(img_a,img_b)
    kernel = _gaussian_kernel_1d(window,sigma)
    if min(img_a.shape)<window:
        raise ValueError(f'Ukuran citra minimal {window}x{window}.')
    x,y = img_a.pixels,img_b.pixels
    def blur(values):
        return _gaussian_filter_valid(values,img_a.width,img_a.height,kernel)
    mx,my = blur(x),blur(y)
    xx = blur(array('d',(v*v for v in x)))
    yy = blur(array('d',(v*v for v in y)))
    xy = blur(array('d',(a*b for a,b in zip(x,y))))
    total = 0.0
    for a,b,c,d,e in zip(mx,my,xx,yy,xy):
        vx,vy,cov = c-a*a,d-b*b,e-a*b
        total += ((2*a*b+SSIM_C1)*(2*cov+SSIM_C2))/((a*a+b*b+SSIM_C1)*(vx+vy+SSIM_C2))
    return total/len(mx)


def measure(clean,candidate,changed=None):
    _validate_pair_arrays(clean,candidate)
    total = selected = count = 0
    for i,(a,b) in enumerate(zip(clean.pixels,candidate.pixels)):
        error = (a-b)**2
        total += error
        if changed is not None and changed[i]:
            selected += error
            count += 1
    mse = total/len(clean.pixels)
    return dict(mse_global=mse,mse_berubah=selected/count if count else None,
                psnr_global_db=10*math.log10(255**2/mse) if mse else math.inf,
                ssim_global=compute_ssim(clean,candidate) if min(clean.shape)>=11 else None)


def evaluate_pair(clean,noisy,restored):
    _validate_pair_arrays(clean,noisy,restored)
    changed = bytearray(a!=b for a,b in zip(clean.pixels,noisy.pixels))
    result = dict(jumlah_piksel_berubah=sum(changed))
    for label,candidate in [('input',noisy),('hasil',restored)]:
        for key,value in measure(clean,candidate,changed).items():
            key = key.replace('_db',f'_{label}_db') if key.endswith('_db') else key+'_'+label
            result[key] = value
    result['metric_note'] = '' if any(changed) else 'empty_changed_mask'
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('clean','noisy','restored'):
        parser.add_argument('--'+name,type=Path,required=True)
    args = parser.parse_args(argv)
    try:
        result = evaluate_pair(load_gray(args.clean),load_gray(args.noisy),load_gray(args.restored))
    except (OSError,ValueError) as error:
        parser.error(str(error))
    for key,value in result.items():
        print(f'{key}: {value}')


if __name__ == '__main__':
    main()
