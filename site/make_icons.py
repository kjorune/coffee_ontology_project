"""커피 열매 두 알과 잎을 그려 앱 아이콘 PNG를 만든다. 표준 라이브러리만 쓴다."""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent / "icons"
CREAM, STEM, LEAF, CHERRY, SHADE = (250, 247, 242), (92, 74, 54), (47, 93, 42), (178, 44, 40), (138, 28, 30)
SAMPLES = 3


def color_at(x, y):
    """가운데를 0으로 둔 -1~1 좌표에서 색을 고른다. 중요한 그림은 반지름 0.75 안에 있다."""
    for cx, cy, radius in ((-.27, .27, .3), (.29, .33, .3)):
        distance = math.hypot(x - cx, y - cy)
        if distance < .055:
            return SHADE
        if distance < radius:
            return CHERRY
    # 잎은 두 원이 겹치는 모양이고 가운데 잎맥을 바탕색으로 남긴다.
    lx, ly = x - .2, y + .36
    along, across = lx * .9 - ly * .44, lx * .44 + ly * .9
    if math.hypot(along, across + .3) < .52 and math.hypot(along, across - .3) < .52:
        return CREAM if abs(across) < .014 and along < .3 else LEAF
    for x1, y1, x2, y2 in ((-.2, -.2, -.27, 0), (-.2, -.2, .27, .06)):
        t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / ((x2 - x1) ** 2 + (y2 - y1) ** 2)))
        if math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1)) < .028:
            return STEM
    return CREAM


def png(size, zoom):
    raw = bytearray()
    steps = [(i + .5) / SAMPLES for i in range(SAMPLES)]
    for row in range(size):
        raw.append(0)
        for column in range(size):
            found = [color_at(((column + dx) / size * 2 - 1) * zoom, ((row + dy) / size * 2 - 1) * zoom)
                     for dx in steps for dy in steps]
            raw += bytes(round(sum(color[i] for color in found) / len(found)) for i in range(3))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, size, zoom in (("icon-192", 192, .82), ("icon-512", 512, .82), ("maskable-512", 512, 1.05),
                             ("apple-touch-icon", 180, .92), ("favicon-48", 48, .74)):
        (OUT / f"{name}.png").write_bytes(png(size, zoom))
