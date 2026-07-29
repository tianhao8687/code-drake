from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QImageReader

from .animation_config import ALL_ACTION_ASSETS
from .constants import STAGES

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class PngInfo:
    width: int
    height: int
    color_type: int
    has_transparent_pixel: bool


@dataclass(frozen=True)
class AnimatedImageInfo:
    width: int
    height: int
    format: str
    frame_count: int
    has_alpha: bool


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def inspect_rgba_png(path: Path) -> PngInfo:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"Not a PNG file: {path}")
    offset = len(PNG_SIGNATURE)
    width = height = color_type = bit_depth = interlace = None
    compressed = bytearray()
    while offset < len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        chunk_type = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        offset += 12 + length
        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", payload
            )
        elif chunk_type == b"IDAT":
            compressed.extend(payload)
        elif chunk_type == b"IEND":
            break

    if None in (width, height, bit_depth, color_type, interlace):
        raise ValueError(f"Missing PNG header: {path}")
    if bit_depth != 8 or color_type != 6 or interlace != 0:
        raise ValueError(
            f"Expected non-interlaced 8-bit RGBA PNG, got bit_depth={bit_depth}, "
            f"color_type={color_type}, interlace={interlace}: {path}"
        )

    bytes_per_pixel = 4
    stride = width * bytes_per_pixel
    inflater = zlib.decompressobj()
    first_chunk = inflater.decompress(bytes(compressed), stride + 1)
    if len(first_chunk) >= stride + 1:
        first_filter = first_chunk[0]
        first_scan = bytearray(first_chunk[1:stride + 1])
        for index in range(stride):
            left = first_scan[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            if first_filter == 1:
                first_scan[index] = (first_scan[index] + left) & 0xFF
            elif first_filter == 3:
                first_scan[index] = (first_scan[index] + (left // 2)) & 0xFF
            elif first_filter == 4:
                first_scan[index] = (first_scan[index] + _paeth(left, 0, 0)) & 0xFF
            elif first_filter not in {0, 2}:
                raise ValueError(f"Unsupported PNG filter {first_filter}: {path}")
        if any(first_scan[index] < 255 for index in range(3, stride, 4)):
            return PngInfo(width, height, color_type, True)
    raw = first_chunk + inflater.decompress(inflater.unconsumed_tail) + inflater.flush()
    previous = bytearray(stride)
    cursor = 0
    transparent = False
    for _ in range(height):
        filter_type = raw[cursor]
        cursor += 1
        scan = bytearray(raw[cursor:cursor + stride])
        cursor += stride
        for index in range(stride):
            left = scan[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            up = previous[index]
            upper_left = previous[index - bytes_per_pixel] if index >= bytes_per_pixel else 0
            if filter_type == 1:
                scan[index] = (scan[index] + left) & 0xFF
            elif filter_type == 2:
                scan[index] = (scan[index] + up) & 0xFF
            elif filter_type == 3:
                scan[index] = (scan[index] + ((left + up) // 2)) & 0xFF
            elif filter_type == 4:
                scan[index] = (scan[index] + _paeth(left, up, upper_left)) & 0xFF
            elif filter_type != 0:
                raise ValueError(f"Unsupported PNG filter {filter_type}: {path}")
        if any(scan[index] < 255 for index in range(3, stride, 4)):
            transparent = True
        previous = scan
    return PngInfo(width, height, color_type, transparent)


def validate_pet_assets(asset_directory: Path) -> list[PngInfo]:
    infos = []
    for stage in STAGES:
        path = asset_directory / stage.asset
        if not path.is_file():
            raise FileNotFoundError(f"Missing pet asset: {path}")
        info = inspect_rgba_png(path)
        if info.width < 256 or info.height < 256:
            raise ValueError(f"Pet asset is too small: {path} ({info.width}x{info.height})")
        if not info.has_transparent_pixel:
            raise ValueError(f"Pet asset has no transparent pixels: {path}")
        infos.append(info)
    return infos


def inspect_animated_webp(path: Path) -> AnimatedImageInfo:
    if not path.is_file():
        raise FileNotFoundError(f"Missing animated WebP: {path}")
    reader = QImageReader(str(path))
    if not reader.canRead():
        raise ValueError(f"Qt cannot read animated WebP: {path} ({reader.errorString()})")
    image_format = bytes(reader.format()).decode("ascii", errors="replace").lower()
    if image_format != "webp":
        raise ValueError(f"Expected WebP, got {image_format or 'unknown'}: {path}")
    if not reader.supportsAnimation():
        raise ValueError(f"WebP is not animated: {path}")
    frame_count = reader.imageCount()
    if frame_count < 2:
        raise ValueError(f"Animated WebP has too few frames ({frame_count}): {path}")
    size = reader.size()
    image = reader.read()
    if image.isNull():
        raise ValueError(f"Qt failed to decode first WebP frame: {path}")
    has_transparent_pixel = image.hasAlphaChannel() and any(
        image.pixelColor(x, y).alpha() < 255
        for x, y in (
            (0, 0),
            (max(0, image.width() - 1), 0),
            (0, max(0, image.height() - 1)),
            (max(0, image.width() - 1), max(0, image.height() - 1)),
        )
    )
    if not has_transparent_pixel:
        raise ValueError(f"Animated WebP has no transparent border: {path}")
    return AnimatedImageInfo(
        width=size.width(),
        height=size.height(),
        format=image_format,
        frame_count=frame_count,
        has_alpha=image.hasAlphaChannel(),
    )


def validate_action_assets(asset_directory: Path) -> list[AnimatedImageInfo]:
    infos = []
    for asset in ALL_ACTION_ASSETS:
        path = asset_directory / asset
        info = inspect_animated_webp(path)
        if info.width < 256 or info.height < 256:
            raise ValueError(f"Action asset is too small: {path} ({info.width}x{info.height})")
        if not info.has_alpha:
            raise ValueError(f"Action asset has no alpha channel: {path}")
        infos.append(info)
    return infos
