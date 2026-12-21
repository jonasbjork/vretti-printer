"""Render labels at the printer's dot resolution, independently of Qt."""
import base64
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .model import Element, Label

FONT_PATHS = (
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def font(size):
    for path in FONT_PATHS:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def image_value(path):
    """Embed a normalized image rather than storing a machine-specific path."""
    return prepare_image(path)[0]


def prepare_image(source):
    """Normalize a file or byte stream and return embedded PNG data and size."""
    with Image.open(source) as source:
        if source.width * source.height > 20_000_000:
            raise ValueError("Image exceeds the 20 megapixel import limit")
        image = ImageOps.exif_transpose(source).convert("RGBA")
        image.thumbnail((2400, 2400))
        data = BytesIO()
        image.save(data, format="PNG")
    return base64.b64encode(data.getvalue()).decode("ascii"), image.size


def render_element(element: Element):
    element.validate()
    w, h = element.width, element.height
    tile = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    if element.kind == "text":
        draw = ImageDraw.Draw(tile)
        draw.multiline_text((0, 0), element.value, font=font(element.font_size), fill="black", spacing=4)
    elif element.kind == "image":
        with Image.open(BytesIO(base64.b64decode(element.value, validate=True))) as image:
            image = ImageOps.contain(image.convert("RGBA"), (w, h))
            tile.alpha_composite(image, ((w-image.width)//2, (h-image.height)//2))
    elif element.kind == "qr":
        import qrcode
        qr = qrcode.QRCode(box_size=1, border=4)
        qr.add_data(element.value)
        qr.make(fit=True)
        code = qr.make_image(fill_color="black", back_color="white").convert("RGBA")
        scale = min(w // code.width, h // code.height)
        if scale < 1:
            raise ValueError("QR code is too small for its content")
        code = code.resize((code.width * scale, code.height * scale), Image.Resampling.NEAREST)
        tile = Image.new("RGBA", (w, h), "white")
        tile.alpha_composite(code, ((w-code.width)//2, (h-code.height)//2))
    elif element.kind == "barcode":
        from barcode import Code128
        # Code128 uses integer-width modules; never interpolate bars.
        pattern = Code128(element.value).build()[0]
        quiet = 10
        scale = w // (len(pattern) + 2 * quiet)
        if scale < 1:
            raise ValueError("Barcode is too narrow for its content")
        tile = Image.new("RGBA", (w, h), "white")
        draw = ImageDraw.Draw(tile)
        left = (w - len(pattern) * scale) // 2
        for index, bit in enumerate(pattern):
            if bit == "1":
                x = left + index * scale
                draw.rectangle((x, 0, x + scale - 1, h - 1), fill="black")
    return tile


def render_label(label: Label):
    label.validate()
    canvas = Image.new("RGBA", label.size, "white")
    for e in label.elements:
        if e.x < canvas.width and e.y < canvas.height:
            tile = render_element(e)
            canvas.alpha_composite(tile, (e.x, e.y))
        else:
            # Even off-page elements must be valid before printing.
            render_element(e)
    gray = canvas.convert("L")
    return gray.point(lambda v: 255 if v >= 128 else 0, mode="1")
