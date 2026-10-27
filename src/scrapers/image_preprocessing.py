"""Compact dataset images without cropping or changing annotation geometry."""
from pathlib import Path

from PIL import Image, ImageOps

MAX_IMAGE_EDGE = 512
JPEG_QUALITY = 90


def prepare_image(path: Path) -> bool:
    """Save RGB JPEG, max 512px long edge, in place. Never upscale/recompress twice."""
    path = Path(path)
    with Image.open(path) as source:
        # Already prepared JPEGs are left byte-for-byte unchanged on reruns.
        if (max(source.size) <= MAX_IMAGE_EDGE and source.mode == 'RGB'
                and source.format == 'JPEG' and not source.getexif().get(274)):
            return False
        image = ImageOps.exif_transpose(source)
        if image.mode in ('RGBA', 'LA') or 'transparency' in image.info:
            foreground = image.convert('RGBA')
            image = Image.new('RGB', foreground.size, 'white')
            image.paste(foreground, mask=foreground.getchannel('A'))
        else:
            image = image.convert('RGB')
        image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)
    temporary = path.with_suffix(path.suffix + '.tmp')
    try:
        image.save(temporary, format='JPEG', quality=JPEG_QUALITY, optimize=True)
        with Image.open(temporary) as check:
            check.verify()
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return True
