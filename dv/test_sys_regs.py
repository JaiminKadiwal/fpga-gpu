"""sys_regs: all four registers on every clock against counters in Python."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import SEED, edge


@cocotb.test()
async def random_events(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    for s in ("reg_i", "bad_i", "error_clear_i", "swap_ack_i", "vblank_start_i", "buttons_i"):
        getattr(dut, s).value = 0
    dut.rst_i.value = 1
    await edge(dut)
    error = ack = checks = resets = pictures = 0
    dut.rst_i.value = 0
    swaps, refreshes = 2**32 - 5, 2**32 - 9     # start just before both wrap around
    dut.swaps.value, dut.refreshes.value = swaps, refreshes
    wrapped = [False, False]
    for n in range(20000):
        rst, bad, clear, vblank = (int(r.random() < p) for p in (0.002 * (n > 500), 0.05, 0.1, 0.1))
        new_ack = ack ^ (r.random() < 0.2)      # held for some clocks, up and down
        buttons = r.getrandbits(8)
        dut.rst_i.value, dut.bad_i.value, dut.error_clear_i.value = rst, bad, clear
        dut.vblank_start_i.value, dut.swap_ack_i.value, dut.buttons_i.value = vblank, new_ack, buttons
        for i, exp in enumerate((swaps, refreshes, buttons, error)):
            dut.reg_i.value = i
            await Timer(1, unit="ns")
            assert int(dut.rdata_o.value) == exp, f"clock {n}: register {i} got {int(dut.rdata_o.value)} exp {exp}"
            checks += 1
        await edge(dut)
        pictures += new_ack and not ack
        swaps, refreshes = swaps + (new_ack and not ack), refreshes + vblank
        wrapped = [w or v == 2**32 for w, v in zip(wrapped, (swaps, refreshes))]
        swaps, refreshes = swaps % 2**32, refreshes % 2**32
        error = 1 if bad else 0 if clear else error
        ack = new_ack
        if rst:
            swaps = refreshes = error = ack = 0
            resets += 1
    assert resets and pictures > 100 and all(wrapped), "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {resets} resets)")
