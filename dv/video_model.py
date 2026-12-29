"""Reference model of the display path, written from docs/video.md: frame timing, default colors, test pattern."""
import os
import struct
import zlib

import numpy as np

SIZES = dict(H_ACTIVE=640, H_FRONT=16, H_SYNC=96, H_BACK=48, V_ACTIVE=480, V_FRONT=10, V_SYNC=2, V_BACK=33)

# docs/video.md, "Default palette"
DEFAULT_PALETTE = [0x000, 0x555, 0xAAA, 0x500, 0xA00, 0xF00, 0x050, 0x0A0,
                   0x0F0, 0x005, 0x00A, 0x00F, 0xFF0, 0x0FF, 0xF0F, 0xFFF]


def params(defaults):
    """This run's parameters: defaults overridden by PARAMS (env), the same string dv/sim.py gives the RTL."""
    p = dict(defaults)
    for item in filter(None, os.environ.get("PARAMS", "").split(",")):
        name, value = item.split("=")
        p[name.strip()] = int(value) if value.lstrip("-").isdigit() else value
    return p


class Screen:
    def __init__(self, p):
        self.w, self.h = p["H_ACTIVE"], p["V_ACTIVE"]
        self.line = p["H_ACTIVE"] + p["H_FRONT"] + p["H_SYNC"] + p["H_BACK"]
        self.lines = p["V_ACTIVE"] + p["V_FRONT"] + p["V_SYNC"] + p["V_BACK"]
        self.frame = self.line * self.lines
        self.hs = range(self.w + p["H_FRONT"], self.w + p["H_FRONT"] + p["H_SYNC"])
        self.vs = range(self.h + p["V_FRONT"], self.h + p["V_FRONT"] + p["V_SYNC"])

    def at(self, n):
        """Clock n after reset: x, y, visible, hsync_n, vsync_n, vblank_start."""
        y, x = divmod(n % self.frame, self.line)
        return (x, y, int(x < self.w and y < self.h), int(x not in self.hs), int(y not in self.vs),
                int(x == 0 and y == self.h))

    def pattern(self, x, y):
        """Test pattern color number: 8 x 2 blocks numbered 0 to 15 inside a 1-pixel border of 15."""
        if x in (0, self.w - 1) or y in (0, self.h - 1):
            return 15
        return min(x * 8 // self.w, 7) + (8 if 2 * y >= self.h else 0)


def frame_pins(screen, picture):
    """One frame at the pins, lines x clocks x (rgb, hsync_n, vsync_n), for a picture of 12-bit colors shown 2 x 2."""
    pins = np.zeros((screen.lines, screen.line, 3), dtype=np.int64)
    pins[:screen.h, :screen.w, 0] = picture.repeat(2, axis=0).repeat(2, axis=1)
    pins[:, :, 1] = [int(x not in screen.hs) for x in range(screen.line)]
    pins[:, :, 2] = [[int(y not in screen.vs)] for y in range(screen.lines)]
    return pins


def save_png(path, rgb12):
    """rgb12: height x width of 12-bit colors."""
    h, w = rgb12.shape
    rows = np.stack([(rgb12 >> s & 15) * 17 for s in (8, 4, 0)], axis=-1).astype(np.uint8)
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r.tobytes() for r in rows))) + chunk(b"IEND", b""))
