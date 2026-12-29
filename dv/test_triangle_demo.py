"""triangle_demo: one whole 640 x 480 frame at the VGA pins, after the swap that shows the first drawn picture,
against the triangle model, the default palette and the frame timing. Saves the frame as sim/triangle.png."""
import struct
import zlib
from pathlib import Path

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from raster_model import coverage
from video_model import DEFAULT_PALETTE, SIZES, Screen

W, H = 320, 240
TRIANGLE = [(160.5, 20.25), (290, 200.75), (40.125, 170)]
BACKGROUND, YELLOW = 9, 12
screen = Screen(SIZES)


def save_png(path, rgb12):
    """rgb12: height x width of 12-bit colors."""
    h, w = rgb12.shape
    rows = np.stack([(rgb12 >> s & 15) * 17 for s in (8, 4, 0)], axis=-1).astype(np.uint8)
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r.tobytes() for r in rows))) + chunk(b"IEND", b""))


@cocotb.test()
async def one_frame(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.pattern_i.value = 0
    dut.rst_i.value = 1
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0
    rgb, hs, vs = dut.vga_rgb_o, dut.vga_hsync_n_o, dut.vga_vsync_n_o
    # The picture is swapped in at the first vertical blanking; frame 1 shows it. Pins are 2 clocks behind.
    for _ in range(screen.frame + 2):
        await FallingEdge(dut.clk_i)
    got = np.zeros((screen.frame, 3), dtype=np.int64)
    for n in range(screen.frame):
        got[n] = int(rgb.value), int(hs.value), int(vs.value)
        await FallingEdge(dut.clk_i)

    shown = got[:, 0].reshape(screen.lines, screen.line)[:screen.h, :screen.w]
    save_png(Path(__file__).resolve().parent.parent / "sim" / "triangle.png", shown)

    inside = coverage([(int(x * 16), int(y * 16)) for x, y in TRIANGLE], W, H)
    picture = np.where(inside, DEFAULT_PALETTE[YELLOW], DEFAULT_PALETTE[BACKGROUND])
    exp = np.zeros((screen.lines, screen.line, 3), dtype=np.int64)
    exp[:screen.h, :screen.w, 0] = picture.repeat(2, axis=0).repeat(2, axis=1)
    exp[:, :, 1] = [int(x not in screen.hs) for x in range(screen.line)]
    exp[:, :, 2] = [[int(y not in screen.vs)] for y in range(screen.lines)]
    wrong = np.argwhere(got.reshape(exp.shape) != exp)
    assert len(wrong) == 0, f"{len(wrong)} wrong pin values, first at y, x, (rgb, hs, vs) = {wrong[0]}"
    assert inside.sum() > 1000
    dut._log.info(f"PASS - {got.size} checks performed ({inside.sum()} of {W * H} pixels in the triangle)")
