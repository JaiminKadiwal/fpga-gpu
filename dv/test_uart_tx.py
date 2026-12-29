"""uart_tx: the line and ready on every clock against the frame in docs/cpu.md, back to back, with gaps and with resets mid-byte."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import SEED, edge
from video_model import params

BIT = params(dict(CLKS_PER_BIT=219))["CLKS_PER_BIT"]


@cocotb.test()
async def random_bytes(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.rst_i.value, dut.in_valid_i.value = 1, 0
    await edge(dut)
    line, checks, sent, resets = [], 0, 0, 0    # line: what the pin shows in the clocks to come
    for n in range(100 * 10 * BIT if BIT < 100 else 20 * 10 * BIT):
        rst, valid, data = r.random() < 0.05 / BIT, r.random() < 0.5 if n % 3000 < 1500 else r.random() < 0.02, r.choice([0, 255, 0x55, r.getrandbits(8)])
        dut.rst_i.value, dut.in_valid_i.value, dut.in_data_i.value = int(rst), int(valid), data
        await Timer(1, unit="ns")
        got = int(dut.in_ready_o.value), int(dut.tx_o.value)
        exp = not line, line[0] if line else 1
        assert got == exp, f"clock {n}: ready, tx got {got} exp {exp}"
        checks += 2
        await edge(dut)
        if rst:
            line, resets = [], resets + 1
        elif line:
            line.pop(0)
        elif valid:
            line = [b for b in [0] + [data >> i & 1 for i in range(8)] + [1] for _ in range(BIT)]
            sent += 1
    assert sent > 10 and resets, "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {sent} bytes, {resets} resets)")
