"""Encode a monochrome raster as a TSPL job."""
from .model import Label


def bitmap_job(label: Label, image, copies: int = 1) -> bytes:
    label.validate()
    if type(copies) is not int or not 1 <= copies <= 99:
        raise ValueError("Copies must be between 1 and 99")
    if image.size != label.size or image.mode != "1":
        raise ValueError("Raster must match label dimensions and use 1-bit mode")
    # Pillow packs rows MSB first. Pad unused right-edge bits white (1).
    stride = (image.width + 7) // 8
    raster = bytearray(image.tobytes())
    if image.width % 8:
        pad_mask = (1 << (8 - image.width % 8)) - 1
        for row in range(image.height):
            raster[(row + 1) * stride - 1] |= pad_mask
    assert len(raster) == stride * image.height
    header = (
        f"SIZE {label.width_mm:g} mm,{label.height_mm:g} mm\r\n"
        f"GAP {label.gap_mm:g} mm,0 mm\r\n"
        "DIRECTION 1\r\nCLS\r\n"
        f"BITMAP 0,0,{stride},{image.height},0,"
    )
    return header.encode("ascii") + raster + f"\r\nPRINT {copies},1\r\n".encode("ascii")
