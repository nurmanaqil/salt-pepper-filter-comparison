"""SMF: median seluruh piksel sekali, padding reflect, Python standar."""
from src.common import validate_image, validate_window, local_median
from src.image_io import GrayImage


def smf_filter(image, window=3):
    validate_image(image)
    validate_window(window)
    values = local_median(image.pixels, image.width, image.height, window)
    result = GrayImage(image.width, image.height, bytearray(round(v) for v in values))
    return result, bytearray(a != b for a,b in zip(result.pixels,image.pixels))


def main():
    from src.filter_cli import main as run
    run('smf')


if __name__ == '__main__':
    main()
