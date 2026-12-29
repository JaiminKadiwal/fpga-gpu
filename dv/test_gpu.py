"""gpu: the compiled program fw/cube on the whole design. Every write that reaches the geometry unit and every pin on every clock
of three pictures is compared with Python models, and so is the text it prints. Saves the pictures as sim/gpu_<n>.png and reports the clocks the CPU spends on a frame."""
import math
import re
from pathlib import Path

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

import cube_model
from geometry_model import corner, transform
from test_cpu_system import CLOCK, receive
from raster_model import box, skipped
from test_cube_demo import FACES, draw, outward
from video_model import DEFAULT_PALETTE, SIZES, Screen, frame_pins, save_png

ROOT = Path(__file__).resolve().parent.parent
screen = Screen(SIZES)
PALETTE = np.array(DEFAULT_PALETTE)
PALETTE[cube_model.BACKGROUND] = 0x027                     # the program changes this one


def start(dut):
    cocotb.start_soon(Clock(dut.clk_i, CLOCK, unit="ns").start())
    dut.uart_rx_i.value, dut.buttons_i.value = 1, 0
    text = []
    cocotb.start_soon(receive(dut, text))
    return text


async def reset(dut):
    dut.rst_i.value = 1
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0


def drawing(matrix):
    """Clocks the rasterizer needs for the cube, docs/raster.md."""
    corners = [corner(*transform(matrix, [256 * c for c in p])) for p in cube_model.CUBE]
    total = 0
    for axis, side in FACES:
        a, b, c, d = outward(axis, side)
        for t in ((a, b, c), (a, c, d)):
            t = [corners[i] for i in t]
            total += 3 if skipped(t, 1) else 5 + len(box(t, 320, 240))
    return total


@cocotb.test()
async def the_math(dut):
    """The Python model of the matrices against a cube turned in floating point, and the time to draw it, for all 256 angles."""
    await Timer(1, unit="ns")
    worst, clocks = 0, 0
    for angle in range(256):
        a, m = 2 * math.pi * angle / 256, cube_model.matrix(angle)
        m[2] = [0] * 4
        clocks = max(clocks, drawing(m))
        for x, y, z in cube_model.CUBE:
            got = corner(*transform(m, [256 * x, 256 * y, 256 * z]))
            y, z = y * math.cos(2 * a) - z * math.sin(2 * a), y * math.sin(2 * a) + z * math.cos(2 * a)
            x, z = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a) + 4
            focus = 120 * math.sqrt(3)
            worst = max(worst, abs(got[0] / 16 - 160 - focus * x / z), abs(got[1] / 16 - 120 - focus * y / z))
    assert worst < 0.5, f"a corner is {worst:.3f} pixels off"
    background = 5 + 320 * 240
    assert clocks + background < screen.frame - 5000, "some angle can't be drawn in one refresh"
    dut._log.info(f"PASS - {256 * 17} checks performed (largest corner error {worst:.3f} pixels; at most {clocks + background} of "
                  f"{screen.frame} clocks to draw a frame)")


@cocotb.test()
async def pictures(dut):
    """Three refreshes in a row at the pins: each must show the next picture."""
    text, log = start(dut), []
    cocotb.start_soon(cube_model.watch(dut, dut.u_geometry, "i", "o", log))
    await reset(dut)
    rgb, hs, vs = dut.vga_rgb_o, dut.vga_hsync_n_o, dut.vga_vsync_n_o
    for _ in range(screen.frame + 2):
        await FallingEdge(dut.clk_i)
    checks, shown = 0, []
    for f in range(3):
        got = np.zeros((screen.frame, 3), dtype=np.int64)
        for n in range(screen.frame):
            got[n] = int(rgb.value), int(hs.value), int(vs.value)
            await FallingEdge(dut.clk_i)
        got = got.reshape(screen.lines, screen.line, 3)
        save_png(ROOT / "sim" / f"gpu_{f:03d}.png", got[:screen.h, :screen.w, 0])
        matrix = cube_model.matrix(f)
        matrix[2] = [0] * 4
        picture, _ = draw(matrix)
        wrong = np.argwhere(got != frame_pins(screen, PALETTE[picture]))
        assert len(wrong) == 0, f"picture {f}: {len(wrong)} wrong pin values, first at y, x, (rgb, hs, vs) = {wrong[0]}"
        checks += got.size
        shown.append(picture)
    moved = [int((a != b).sum()) for a, b in zip(shown, shown[1:])]
    assert min(moved) > 100, f"pictures too alike to notice a missing swap: {moved}"
    sent = cube_model.frames(log)
    assert len(sent) >= 4, f"only {len(sent)} frames sent"
    checks += sum(cube_model.check_frame(f, angle) for angle, f in enumerate(sent))
    printed = "".join(text)
    match = re.fullmatch(r"cube\nframe 0, (\d+) clocks\n", printed)
    assert match and int(dut.trap_o.value) == 0, f"printed {printed!r}"
    clocks = int(match[1])
    assert clocks < screen.frame, "the CPU needs more than one refresh for a frame"
    regs = dut.u_cpu.u_regs
    assert (int(regs.error.value), int(regs.refreshes.value), int(regs.swaps.value)) == (0, 4, 4), "error flag, refreshes, pictures"
    checks += 3
    dut._log.info(f"PASS - {checks} checks performed (pixels that change: {moved}; the CPU spends {clocks} of {screen.frame} clocks on a frame)")
