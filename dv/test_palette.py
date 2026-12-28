"""palette: default colors after reset, then random writes, reads and resets against a Python list."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

from video_model import DEFAULT_PALETTE


@cocotb.test()
async def colors(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    rng = random.Random(4)
    dut.rst_i.value = 1
    dut.wr_en_i.value = 0
    dut.wr_idx_i.value = dut.wr_rgb_i.value = dut.idx_i.value = 0
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    model = list(DEFAULT_PALETTE)
    checks = 0
    for cycle in range(5_000):
        rst, wr = int(rng.random() < 0.01), int(rng.random() < 0.3)
        w_idx, w_rgb = rng.randrange(16), rng.randrange(4096)
        idx = cycle if cycle < 16 else rng.randrange(16)
        if cycle < 16:
            rst = wr = 0                          # first look at all 16 defaults
        dut.rst_i.value, dut.wr_en_i.value = rst, wr
        dut.wr_idx_i.value, dut.wr_rgb_i.value, dut.idx_i.value = w_idx, w_rgb, idx
        await Timer(1, unit="ns")
        got = int(dut.rgb_o.value)                # same clock, before this clock's write lands
        assert got == model[idx], f"cycle {cycle}: color {idx} got {got:03x} exp {model[idx]:03x}"
        checks += 1
        if rst:
            model = list(DEFAULT_PALETTE)
        elif wr:
            model[w_idx] = w_rgb
        await FallingEdge(dut.clk_i)
    assert checks > 0, "vacuous pass: no checks performed"
    dut._log.info(f"PASS - {checks} checks performed")
