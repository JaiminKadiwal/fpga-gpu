"""persp_divide: every handshake output on every clock and every result bit against dv/geometry_model.py."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from geometry_model import corner, signed

LOW, HIGH = -(1 << 33), (1 << 33) - 1


class Bench:
    def __init__(self, dut, seed):
        self.dut, self.rng = dut, random.Random(seed)
        self.checks = self.good = self.bad = self.resets = 0

    def junk(self):
        d, r = self.dut, self.rng
        d.num_i.value = r.getrandbits(8)
        for port in (d.x_i, d.y_i, d.w_i):
            port.value = r.getrandbits(34)

    def expect(self, ready, valid, note=""):
        d = self.dut
        got = int(d.in_ready_o.value), int(d.out_valid_o.value), int(d.busy_o.value)
        exp = ready, valid, int(valid or not ready)
        assert got == exp, f"{note}: ready, valid, busy got {got} exp {exp}"
        self.checks += 3

    async def start(self):
        cocotb.start_soon(Clock(self.dut.clk_i, 10, unit="ns").start())
        self.dut.in_valid_i.value = 0
        self.junk()
        self.dut.rst_i.value = 1
        await FallingEdge(self.dut.clk_i)
        self.dut.rst_i.value = 0
        self.expect(1, 0, "reset")

    async def divide(self, x, y, w, reset_at=None):
        """Take one input; check 16 busy clocks and the result on the 17th, which is where the next one may be taken."""
        d, r = self.dut, self.rng
        num, exp = r.getrandbits(8), corner(x, y, w)
        note = f"x {x} y {y} w {w}"
        d.num_i.value, d.in_valid_i.value = num, 1
        d.x_i.value, d.y_i.value, d.w_i.value = (v & ((1 << 34) - 1) for v in (x, y, w))
        for clock in range(1, 18):
            await FallingEdge(d.clk_i)
            self.junk()
            d.in_valid_i.value = r.getrandbits(1) if clock < 17 else 0
            self.expect(int(clock == 17), int(clock == 17), f"{note} clock u + {clock}")
            if clock == reset_at:
                d.rst_i.value = 1
                await FallingEdge(d.clk_i)
                d.rst_i.value, d.in_valid_i.value = 0, 0
                self.expect(1, 0, f"{note} reset")
                self.resets += 1
                return
        got = int(d.num_o.value), int(d.ok_o.value)
        assert got == (num, int(exp is not None)), f"{note}: number, ok got {got} exp {num}, {exp}"
        self.checks += 2
        if exp is None:
            self.bad += 1
        else:
            got = signed(int(d.x_o.value)), signed(int(d.y_o.value))
            assert got == exp, f"{note}: got {got} exp {exp}"
            self.checks += 2
            self.good += 1

    async def idle(self, clocks):
        for _ in range(clocks):
            await FallingEdge(self.dut.clk_i)
            self.expect(1, 0, "idle")


@cocotb.test()
async def range_ends(dut):
    """W at 0, 1 and its ends; X and Y on both ends of the range, one step inside and one step outside."""
    b = Bench(dut, 1)
    await b.start()
    clip = lambda v: min(max(v, LOW), HIGH)
    for w in (LOW, -4096, -1, 0, 1, 2, 3, 4095, 4096, 4097, 1 << 20, (1 << 30) - 1, 1 << 30, (1 << 30) + 1, HIGH):
        ends = {clip(s * 8 * w + e) for s in (-1, 1) for e in (-1, 0, 1)} | {-1, 0, 1, LOW, HIGH}
        for v in sorted(ends):
            await b.divide(v, 0, w)
            await b.divide(0, v, w)
            await b.divide(v, clip(-v), w)
    # Written down by hand: 640 and 480 pixels exactly, then 1/3 of 256 pixels and minus that, rounded down.
    for x, y, w, exp in ((5 << 19, 15 << 17, 1 << 20, (10240, 7680)), (1, -1, 3, (1365, -1366))):
        assert corner(x, y, w) == exp
        await b.divide(x, y, w)
    assert min(b.good, b.bad) > 0
    dut._log.info(f"PASS - {b.checks} checks performed ({b.good} corners drawable, {b.bad} not)")


@cocotb.test()
async def random_corners(dut):
    b = Bench(dut, 2)
    await b.start()
    r = b.rng
    for _ in range(6000):
        w = r.getrandbits(r.randrange(1, 34))
        if r.random() < 0.1:
            w = -w
        x, y = (min(max(int(r.uniform(-9, 9) * w) + r.randrange(-2, 3), LOW), HIGH) if r.random() < 0.9
                else r.randrange(LOW, HIGH + 1) for _ in range(2))
        await b.divide(x, y, w, reset_at=r.randrange(1, 18) if r.random() < 0.03 else None)
        await b.idle(r.choice([0, 0, 1, 4]))
    assert min(b.good, b.bad, b.resets) > 0
    dut._log.info(f"PASS - {b.checks} checks performed ({b.good} corners drawable, {b.bad} not, {b.resets} resets)")
