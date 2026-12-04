"""Helper jendela dan deteksi bersama PSMF/IPSMF."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

def _windows(img, w):
    r = w // 2
    padded = np.pad(img, r, mode="reflect")
    return sliding_window_view(padded, (w, w))


def _local_median(img, w):
    win = _windows(img, w)
    flat = win.reshape(img.shape[0], img.shape[1], -1)
    return np.median(flat, axis=-1)


def _masked_median(img, clean, w):
    val = _windows(img, w)
    cln = _windows(clean.astype(np.uint8), w).astype(bool)

    h, wd = img.shape
    val = val.reshape(h, wd, -1).astype(np.float32)
    cln = cln.reshape(h, wd, -1)

    cnt = cln.sum(axis=-1)
    val = np.where(cln, val, np.inf)
    val.sort(axis=-1)

    lo = np.clip((cnt - 1) // 2, 0, None)
    hi = np.clip(cnt // 2, 0, None)
    v_lo = np.take_along_axis(val, lo[..., None], axis=-1)[..., 0]
    v_hi = np.take_along_axis(val, hi[..., None], axis=-1)[..., 0]
    med = (v_lo + v_hi) / 2.0
    med[cnt == 0] = 0.0
    return med, cnt


def detect_impulses(image, WD=None, ND=3, TD=None, return_info=False):
    """Detektor bersama PSMF/IPSMF; None memilih WD dan TD dari estimasi RE."""
    if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8 or not image.size:
        raise ValueError('Input harus grayscale uint8 dua dimensi yang tidak kosong.')
    if WD is not None and (isinstance(WD, bool) or not isinstance(WD, int) or WD < 3 or WD % 2 == 0):
        raise ValueError('WD harus integer ganjil >= 3 atau None.')
    if isinstance(ND, bool) or not isinstance(ND, int) or ND < 1:
        raise ValueError('ND harus integer positif.')
    if TD is not None and (isinstance(TD, bool) or not np.isscalar(TD) or not np.isfinite(TD) or not 0 < TD <= 255):
        raise ValueError('TD harus angka positif <= 255 atau None.')
    work = image.astype(np.float32)
    RE = float(np.mean(np.abs(work - _local_median(work, 3)) >= 40))
    wd_mode = 'adaptive' if WD is None else 'override'
    td_mode = 'adaptive' if TD is None else 'override'
    WD = (3 if RE <= 0.25 else 5) if WD is None else WD
    TD = 65 - 50 * RE if TD is None else TD
    mask = np.zeros(image.shape, dtype=bool)

    for _ in range(ND):
        med = _local_median(work, WD)
        diff = np.abs(work - med)               
        new_flag = (~mask) & (diff >= TD)
        if not new_flag.any():
            break
        mask |= new_flag                         
        work = np.where(new_flag, med, work)    
    if return_info:
        return mask, {'RE': RE, 'WD': WD, 'wd_mode': wd_mode,
                      'TD': TD, 'td_mode': td_mode, 'ND': ND}
    return mask


