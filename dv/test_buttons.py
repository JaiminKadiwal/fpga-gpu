"""buttons: levels on every clock against a list of the reads every PERIOD clocks, with bouncing presses."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import SEED, edge
from video_model import params

P = params(dict(N=2, PERIOD=125875))
N, PERIOD = P["N"], P["PERIOD"]


@cocotb.test()
async def bouncing(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.rst_i.value, dut.btn_i.value = 1, 0
    await edge(dut)
    pins, last, level, clock = [0, 0], 0, 0, 0  # pins: the last two clocks, for the synchronizer
    checks, changes, resets, pressed = 0, 0, 0, 0
    for n in range(400 * PERIOD):
        if n % (5 * PERIOD) == 0:
            pressed = r.getrandbits(N)
        bouncing = n % (5 * PERIOD) < PERIOD
        pin = r.getrandbits(N) if bouncing or r.random() < 0.02 else pressed
        rst = r.random() < 0.02 / PERIOD
        dut.btn_i.value, dut.rst_i.value = pin, int(rst)
        await Timer(1, unit="ns")
        assert int(dut.buttons_o.value) == level, f"clock {n}: got {int(dut.buttons_o.value):b} exp {level:b}"
        checks += 1
        await edge(dut)
        clock += 1
        if clock % PERIOD == 0:
            read = pins[0]
            new = sum((read >> i & 1 if (read ^ last) >> i & 1 == 0 else level >> i & 1) << i for i in range(N))
            changes, last, level = changes + (new != level), read, new
        pins = [pins[1], pin]
        if rst:
            pins, last, level, clock, resets = [0, 0], 0, 0, 0, resets + 1
    assert changes > 20 and resets, "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {changes} changes, {resets} resets)")
