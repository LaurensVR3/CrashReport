#!/usr/bin/env python3
"""Draw CrashReport's icon (tools/crashreport.ico) with the standard library only: a red warning triangle
with a white "!" on a dark rounded square. Run once after changing the design:
    python3 tools/icon.py
"""
import struct
import zlib
from pathlib import Path

SIZES = (256, 64, 48, 32, 16)
SUPER = 4  # samples per pixel per axis, for smooth edges
BG, RED, WHITE = (31, 36, 48), (229, 57, 53), (255, 255, 255)


def inside_rounded_square(x, y, r=0.18):
    cx, cy = min(max(x, r), 1 - r), min(max(y, r), 1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def inside_triangle(x, y):
    (ax, ay), (bx, by), (cx, cy) = (0.5, 0.14), (0.9, 0.84), (0.1, 0.84)
    def side(px, py, qx, qy):
        return (qx - px) * (y - py) - (qy - py) * (x - px)
    s1, s2, s3 = side(ax, ay, bx, by), side(bx, by, cx, cy), side(cx, cy, ax, ay)
    return (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0)


def inside_mark(x, y):
    bar = abs(x - 0.5) <= 0.045 and 0.36 <= y <= 0.63
    dot = (x - 0.5) ** 2 + (y - 0.73) ** 2 <= 0.05 ** 2
    return bar or dot


def colour(x, y):
    if inside_mark(x, y) and inside_triangle(x, y):
        return WHITE + (255,)
    if inside_triangle(x, y):
        return RED + (255,)
    if inside_rounded_square(x, y):
        return BG + (255,)
    return (0, 0, 0, 0)


def render(size: int) -> bytes:
    rows = []
    for py in range(size):
        row = bytearray([0])  # PNG filter: none
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(SUPER):
                for sx in range(SUPER):
                    c = colour((px + (sx + 0.5) / SUPER) / size, (py + (sy + 0.5) / SUPER) / size)
                    for i in range(3):
                        acc[i] += c[i] * c[3]
                    acc[3] += c[3]
            alpha = acc[3] / SUPER ** 2
            row += bytes([round(acc[i] / acc[3]) if acc[3] else 0 for i in range(3)] + [round(alpha)])
        rows.append(bytes(row))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def main():
    images = [render(s) for s in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, data = b"", b""
    for size, png in zip(SIZES, images):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    out = Path(__file__).resolve().parent / "crashreport.ico"
    out.write_bytes(header + entries + data)
    (out.with_suffix(".png")).write_bytes(images[0])  # the desktop window's header (D31) and a preview
    print(out)


if __name__ == "__main__":
    main()
