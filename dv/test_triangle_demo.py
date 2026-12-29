"""triangle_demo: one whole 640 x 480 frame at the VGA pins, after the swap that shows the first drawn picture,
against the triangle model, the default palette and the frame timing. Saves the frame as sim/triangle.png."""
from pathlib import Path

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from raster_model import coverage
from video_model import DEFAULT_PALETTE, SIZES, Screen, frame_pins, save_png

W, H = 320, 240
TRIANGLE = [(160.5, 20.25), (290, 200.75), (40.125, 170)]
BACKGROUND, YELLOW = 9, 12
screen = Screen(SIZES)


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
    exp = frame_pins(screen, picture)
    wrong = np.argwhere(got.reshape(exp.shape) != exp)
    assert len(wrong) == 0, f"{len(wrong)} wrong pin values, first at y, x, (rgb, hs, vs) = {wrong[0]}"
    assert inside.sum() > 1000
    dut._log.info(f"PASS - {got.size} checks performed ({inside.sum()} of {W * H} pixels in the triangle)")
