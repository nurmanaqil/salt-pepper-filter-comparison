"""IPSMF eksperimen: minimum GP dan pengganti (median+mean)/2.

Rujukan: Boo, Ibrahim & Toh (2009), DOI 10.1109/ICFCC.2009.87.
Detektor bersama, GP bervariasi, dan jendela restorasi tetap adalah konfigurasi
proyek; bukan klaim reproduksi persis seluruh parameter paper.
"""
from src.common import detect_impulses as _detect_impulses, restore_progressive
MAX_RECOVERY_ITER = 100


def detect_impulses(image, WD=None):
    return _detect_impulses(image, WD=WD, return_info=True)


def restore_image(image, mask, WF=3, GP=5, max_iter=MAX_RECOVERY_ITER):
    return restore_progressive(image, mask, WF=WF, GP=GP, combine_mean=True, max_iter=max_iter)


def ipsmf_filter(image, GP=5, WF=3, WD=None, ND=3, TD=None, max_iter=MAX_RECOVERY_ITER, return_info=False):
    mask, detection = _detect_impulses(image, WD=WD, ND=ND, TD=TD, return_info=True)
    restored, recovery = restore_image(image, mask, WF=WF, GP=GP, max_iter=max_iter)
    info = dict(**detection, WF=WF, GP=GP, detected_pixels=sum(mask), **recovery)
    return (restored,mask,info) if return_info else (restored,mask)


def process_folder(input_dir, output_dir, mask_dir, **params):
    from src.filter_cli import process_folder as process
    return process('ipsmf', input_dir, output_dir, mask_dir, **params)


def main():
    from src.filter_cli import main as run
    run('ipsmf')


if __name__ == '__main__':
    main()
