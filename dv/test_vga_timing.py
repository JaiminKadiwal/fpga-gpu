"""vga_timing: every output on every clock against the frame table in docs/video.md, with rare resets."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from video_model import SIZES, Screen, params

screen = Screen(params(SIZES))


@cocotb.test()
async def every_position(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    rng = random.Random(1)
    dut.rst_i.value = 1
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0
    outputs = (dut.x_o, dut.y_o, dut.active_o, dut.hsync_n_o, dut.vsync_n_o, dut.vblank_start_o)
    checks = frames = n = 0
    for cycle in range(12 * screen.frame):
        got = tuple(int(o.value) for o in outputs)
        assert got == screen.at(n), f"cycle {cycle}: x, y, active, hs, vs, vblank got {got} exp {screen.at(n)}"
        checks += len(got)
        rst = rng.random() < 1 / (3 * screen.frame)
        dut.rst_i.value = int(rst)
        n = 0 if rst else n + 1
        frames += n > 0 and n % screen.frame == 0
        await FallingEdge(dut.clk_i)
    assert checks > 0 and frames > 2, "vacuous pass: too few whole frames"
    dut._log.info(f"PASS - {checks} checks performed ({frames} whole frames of {screen.line} x {screen.lines})")
