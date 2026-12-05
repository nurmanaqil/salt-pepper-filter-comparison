"""PSMF eksperimen: detektor bersama adaptif dan restorasi median minimum 1 GP.

Referensi keluarga metode: Wang & Zhang (1999). Konfigurasi detektor bersama
adalah kontrol eksperimen proyek; bukan klaim reproduksi persis paper.
"""
from src.common import detect_impulses, restore_progressive
MAX_RECOVERY_ITER = 100


def restore_image(image, mask, WF=3, max_iter=MAX_RECOVERY_ITER, return_info=False):
    restored, info = restore_progressive(image, mask, WF=WF, GP=1, max_iter=max_iter)
    return (restored,info) if return_info else restored


def psmf_filter(image, WD=None, WF=3, ND=3, TD=None, max_iter=MAX_RECOVERY_ITER, return_info=False):
    mask, detection = detect_impulses(image, WD=WD, ND=ND, TD=TD, return_info=True)
    restored, recovery = restore_image(image, mask, WF=WF, max_iter=max_iter, return_info=True)
    info = dict(**detection, WF=WF, detected_pixels=sum(mask), total_pixels=len(mask), **recovery)
    return (restored,mask,info) if return_info else (restored,mask)


def process_folder(input_dir, output_dir, mask_dir, **params):
    from src.filter_cli import process_folder as process
    return process('psmf', input_dir, output_dir, mask_dir, **params)


def main():
    from src.filter_cli import main as run
    run('psmf')


if __name__ == '__main__':
    main()
