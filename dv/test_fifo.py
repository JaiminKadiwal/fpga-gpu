"""fifo: every output on every clock against a Python list."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import SEED, edge
from video_model import params

P = params(dict(WIDTH=8, DEPTH=64))


@cocotb.test()
async def random_traffic(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.rst_i.value, dut.in_valid_i.value, dut.out_ready_i.value = 1, 0, 0
    await edge(dut)
    held, checks, full, empty, resets = [], 0, 0, 0, 0
    for n in range(20000):
        filling = n // 300 % 2
        rst, push, pop, data = r.random() < 0.002, r.random() < 0.3 + 0.5 * filling, r.random() < 0.8 - 0.5 * filling, r.getrandbits(P["WIDTH"])
        dut.rst_i.value, dut.in_valid_i.value, dut.out_ready_i.value, dut.in_data_i.value = int(rst), int(push), int(pop), data
        await Timer(1, unit="ns")
        room, some = len(held) < P["DEPTH"], len(held) > 0
        got = int(dut.in_ready_o.value), int(dut.out_valid_o.value)
        assert got == (room, some), f"clock {n}, {len(held)} held: ready, valid got {got} exp {(room, some)}"
        assert not some or int(dut.out_data_o.value) == held[0], f"clock {n}: got {int(dut.out_data_o.value)} exp {held[0]}"
        checks += 2 + some
        full, empty, resets = full + (not room), empty + (not some), resets + rst
        await edge(dut)
        held = [] if rst else held[pop and some:] + [data] * (push and room)
    assert full and empty and resets, "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {full} clocks full, {empty} empty, {resets} resets)")
