"""PNG grayscale 8-bit non-interlaced, tanpa dependensi eksternal.

Filter scanline PNG 0..4 didukung. Citra RGB, palette, 16-bit, dan Adam7
ditolak secara eksplisit; tidak dikonversi diam-diam.
"""
from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

SIGNATURE = b'\x89PNG\r\n\x1a\n'


@dataclass
class GrayImage:
    width: int
    height: int
    pixels: bytearray

    def __post_init__(self):
        if (type(self.width) is not int or type(self.height) is not int
                or self.width < 1 or self.height < 1
                or not isinstance(self.pixels, bytearray)
                or len(self.pixels) != self.width * self.height):
            raise ValueError('Citra wajib berukuran positif dengan bytearray width*height.')

    @property
    def shape(self):
        return self.height, self.width

    def copy(self):
        return GrayImage(self.width, self.height, self.pixels.copy())

    def crop(self, box):
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= self.width and 0 <= y0 < y1 <= self.height):
            raise ValueError('Koordinat crop di luar citra.')
        data = bytearray()
        for y in range(y0, y1):
            data.extend(self.pixels[y*self.width+x0:y*self.width+x1])
        return GrayImage(x1-x0, y1-y0, data)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p-a), abs(p-b), abs(p-c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def load_gray(path):
    raw = Path(path).read_bytes()
    if raw[:8] != SIGNATURE:
        raise ValueError(f'{path}: bukan PNG.')
    pos, header, ended, idat = 8, None, False, bytearray()
    while pos < len(raw):
        if pos + 12 > len(raw):
            raise ValueError('Chunk PNG terpotong.')
        size = struct.unpack_from('>I', raw, pos)[0]
        kind = raw[pos+4:pos+8]
        end = pos + 12 + size
        if end > len(raw):
            raise ValueError('Data PNG terpotong.')
        data = raw[pos+8:pos+8+size]
        crc = struct.unpack_from('>I', raw, pos+8+size)[0]
        if zlib.crc32(kind+data) & 0xffffffff != crc:
            raise ValueError('CRC PNG tidak cocok.')
        if header is None and kind != b'IHDR':
            raise ValueError('IHDR harus chunk pertama.')
        if kind == b'IHDR':
            if header is not None or size != 13:
                raise ValueError('IHDR tidak valid.')
            header = struct.unpack('>IIBBBBB', data)
        elif kind == b'IDAT':
            idat.extend(data)
        elif kind == b'IEND':
            if size:
                raise ValueError('IEND tidak valid.')
            ended = True
            break
        elif not kind[0] & 32:
            raise ValueError(f'Chunk kritis PNG tidak didukung: {kind!r}')
        pos = end
    if not ended or not header or not idat:
        raise ValueError('PNG tidak lengkap.')
    w, h, depth, color, compression, filtering, interlace = header
    if (depth, color, compression, filtering, interlace) != (8, 0, 0, 0, 0):
        raise ValueError(f'{path}: wajib PNG grayscale 8-bit non-interlaced.')
    if not w or not h or w*h > 100_000_000:
        raise ValueError('Dimensi PNG tidak didukung.')
    expected = h * (w+1)
    decoder = zlib.decompressobj()
    try:
        decoded = decoder.decompress(idat, expected+1)
    except zlib.error as error:
        raise ValueError('Stream kompresi PNG tidak valid.') from error
    if len(decoded) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError('Ukuran data scanline PNG tidak valid.')
    pixels, previous = bytearray(), bytearray(w)
    for y in range(h):
        start = y*(w+1)
        mode = decoded[start]
        row = bytearray(decoded[start+1:start+1+w])
        if mode not in range(5):
            raise ValueError('Filter scanline PNG tidak valid.')
        if mode:
            for x in range(w):
                left = row[x-1] if x else 0
                up = previous[x]
                upper_left = previous[x-1] if x else 0
                prediction = (left if mode == 1 else up if mode == 2 else
                              (left+up)//2 if mode == 3 else _paeth(left, up, upper_left))
                row[x] = (row[x]+prediction) & 255
        pixels.extend(row)
        previous = row
    return GrayImage(w, h, pixels)


def save_gray(image, path):
    if not isinstance(image, GrayImage):
        raise ValueError('Input wajib GrayImage.')
    def chunk(kind, data):
        return struct.pack('>I', len(data))+kind+data+struct.pack('>I', zlib.crc32(kind+data)&0xffffffff)
    raw = bytearray()
    for y in range(image.height):
        raw.append(0)
        raw.extend(image.pixels[y*image.width:(y+1)*image.width])
    header = struct.pack('>IIBBBBB', image.width, image.height, 8, 0, 0, 0, 0)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(SIGNATURE+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))


def save_mask(mask, width, height, path):
    save_gray(GrayImage(width, height, bytearray(255 if p else 0 for p in mask)), path)
