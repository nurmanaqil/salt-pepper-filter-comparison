"""Operasi median, detektor bersama, dan restorasi sinkron: Python standar."""
from array import array
from math import isfinite
from src.image_io import GrayImage


def validate_image(image):
    if not isinstance(image, GrayImage):
        raise ValueError('Input wajib GrayImage grayscale 8-bit.')


def validate_window(window):
    if type(window) is not int or window < 3 or window % 2 == 0:
        raise ValueError('Jendela wajib integer ganjil >= 3.')


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    if not n:
        raise ValueError('Median membutuhkan setidaknya satu nilai.')
    return (ordered[(n-1)//2] + ordered[n//2]) / 2


def reflect(index, length):
    if length == 1:
        return 0
    period = 2*(length-1)
    index %= period
    return index if index < length else period-index


def window_axes(width, height, window):
    radius = window//2
    xs = [tuple(reflect(x+d, width) for d in range(-radius, radius+1)) for x in range(width)]
    ys = [tuple(reflect(y+d, height)*width for d in range(-radius, radius+1)) for y in range(height)]
    return xs, ys


def local_median(pixels, width, height, window):
    xs, ys = window_axes(width, height, window)
    out = array('d', [0.0]) * (width*height)
    for y, offsets in enumerate(ys):
        for x, columns in enumerate(xs):
            values = sorted(pixels[row+col] for row in offsets for col in columns)
            out[y*width+x] = values[len(values)//2]
    return out


def detect_impulses(image, WD=None, ND=3, TD=None, return_info=False):
    """RE: selisih terhadap median3 >= TI40; WD dan TD adaptif.

    Deteksi hanya mengganti piksel yang BARU ditandai. Restorasi kemudian
    dimulai dari input noisy asli, bukan citra kerja deteksi.
    """
    validate_image(image)
    if WD is not None:
        validate_window(WD)
    if type(ND) is not int or ND < 1:
        raise ValueError('ND wajib integer positif.')
    if TD is not None and (type(TD) not in (int, float) or not isfinite(TD) or not 0 < TD <= 255):
        raise ValueError('TD wajib angka positif <= 255.')
    pixels, width, height = image.pixels, image.width, image.height
    work = array('d', iter(pixels))
    initial = local_median(work, width, height, 3)
    RE = sum(abs(a-b) >= 40 for a,b in zip(work, initial)) / len(pixels)
    wd_mode, td_mode = ('adaptive' if WD is None else 'override'), ('adaptive' if TD is None else 'override')
    WD = (3 if RE <= 0.25 else 5) if WD is None else WD
    TD = 65-50*RE if TD is None else TD
    mask = bytearray(len(pixels))
    for iteration in range(ND):
        med = initial if iteration == 0 and WD == 3 else local_median(work, width, height, WD)
        new_count = 0
        for i in range(len(pixels)):
            if not mask[i] and abs(work[i]-med[i]) >= TD:
                mask[i] = 1
                work[i] = med[i]
                new_count += 1
        if not new_count:
            break
    info = dict(RE=RE, WD=WD, wd_mode=wd_mode, TD=TD, td_mode=td_mode, ND=ND)
    return (mask, info) if return_info else mask


def restore_progressive(image, mask, WF=3, GP=1, combine_mean=False, max_iter=100):
    """Jendela tetap, pembaruan serentak; piksel tertunda dicoba lagi iterasi berikut."""
    validate_image(image)
    validate_window(WF)
    if not isinstance(mask, bytearray) or len(mask) != len(image.pixels) or any(v not in (0,1) for v in mask):
        raise ValueError('Mask wajib bytearray 0/1 berukuran sama dengan citra.')
    if type(GP) is not int or not 1 <= GP <= WF*WF-1:
        raise ValueError('GP wajib integer 1..WF*WF-1.')
    if type(max_iter) is not int or max_iter < 1:
        raise ValueError('max_iter wajib integer positif.')
    width, height = image.width, image.height
    out = array('d', iter(image.pixels))
    remaining = mask.copy()
    pending = array('I', (i for i,v in enumerate(mask) if v))
    xs, ys = window_axes(width, height, WF)
    iterations, total_used, min_used = 0, 0, None
    stop = 'complete'
    detected = len(pending)
    while pending:
        if iterations >= max_iter:
            stop = 'max_iter'
            break
        updated = out[:]
        fixed, postponed = array('I'), array('I')
        for index in pending:
            y, x = divmod(index, width)
            values = [out[row+col] for row in ys[y] for col in xs[x] if not remaining[row+col]]
            count = len(values)
            if count < GP:
                postponed.append(index)
                continue
            med = median(values)
            updated[index] = (med+sum(values)/count)/2 if combine_mean else med
            fixed.append(index)
            total_used += count
            min_used = count if min_used is None else min(min_used, count)
        if not fixed:
            stop = 'no_progress'
            break
        for index in fixed:
            remaining[index] = 0
        out, pending = updated, postponed
        iterations += 1
    resolved = detected-len(pending)
    restored = GrayImage(width, height, bytearray(max(0,min(255,round(v))) for v in out))
    return restored, dict(recovery_iterations=iterations, resolved_pixels=resolved,
                         unresolved_pixels=len(pending), stop_reason=stop,
                         avg_clean_neighbors_used=total_used/resolved if resolved else None,
                         min_clean_neighbors_used=min_used)
