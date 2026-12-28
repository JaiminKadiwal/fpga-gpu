"""framebuffer: random writes, reads and picture swaps against two Python dictionaries. Addresses favor the
first and last pixels and go past the end, where a write must change nothing in either picture."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from video_model import params

P = params(dict(WIDTH=320, HEIGHT=240))
PIXELS = P["WIDTH"] * P["HEIGHT"]
HOT = [0, 1, P["WIDTH"] - 1, P["WIDTH"], PIXELS - 2, PIXELS - 1]


@cocotb.test()
async def two_pictures(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    rng = random.Random(3)
    pics = [{}, {}]
    front = checks = beyond = clocks = 0
    expected = None                       # None until the first read: the memory starts unknown
    dut.front_i.value = 0
    dut.wr_en_i.value = 0
    dut.rd_en_i.value = 0
    await FallingEdge(dut.clk_i)

    async def clock(wr=None, rd=None):
        nonlocal expected, checks, clocks
        clocks += 1
        dut.wr_en_i.value = int(wr is not None)
        dut.wr_addr_i.value, dut.wr_data_i.value = wr or (rng.choice(HOT), rng.randrange(16))
        dut.rd_en_i.value = int(rd is not None)
        dut.rd_addr_i.value = rng.choice(HOT) if rd is None else rd
        if rd is not None:
            expected = pics[front][rd]
        if wr and wr[0] < PIXELS:
            pics[1 - front][wr[0]] = wr[1]
        await FallingEdge(dut.clk_i)
        if expected is not None:          # a clock without a read holds the last value
            got = int(dut.rd_data_o.value)
            assert got == expected, f"clock {clocks}: read {rd} front {front} got {got} exp {expected}"
            checks += 1

    for front in (0, 1):                  # known values in the pixels used most, in both pictures
        dut.front_i.value = front
        for a in HOT:
            await clock(wr=(a, rng.randrange(16)))
    for _ in range(20_000):
        if rng.random() < 0.02:
            front = 1 - front
            dut.front_i.value = front
        wr = rd = None
        if rng.random() < 0.6:
            a = rng.choice(HOT) if rng.random() < 0.5 else rng.randrange(PIXELS)
            if rng.random() < 0.2:        # past the end, up to the largest address the port can carry
                a = rng.choice([PIXELS, PIXELS + 1, min(2 * PIXELS - 1, 2**17 - 1), 2**17 - 1, rng.randrange(PIXELS, 2**17)])
                beyond += 1
            wr = (a, rng.randrange(16))
        if rng.random() < 0.7:
            rd = rng.choice(HOT) if rng.random() < 0.5 else rng.choice(list(pics[front])[-50:])
        await clock(wr, rd)
    assert checks > 0 and beyond > 100, "vacuous pass"
    dut._log.info(f"PASS - {checks} checks performed ({P['WIDTH']} x {P['HEIGHT']}, {beyond} writes past the end)")
