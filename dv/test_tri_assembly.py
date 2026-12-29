"""tri_assembly: every output on every clock against a dictionary of corners and the clock table in docs/geometry.md."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

from geometry_model import triangle


@cocotb.test()
async def random_triangles(dut):
    r = random.Random(1)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.wr_en_i.value = dut.tri_valid_i.value = dut.corners_done_i.value = dut.out_ready_i.value = 0
    dut.rst_i.value = 1
    await RisingEdge(dut.clk_i)
    await RisingEdge(dut.clk_i)
    corners = {}
    tri, age = None, 0                          # the triangle taken, and the clocks since: 1 to 3 read, 4 on offer
    checks = resets = 0
    seen = dict(drawn=0, dropped=0, empty_last=0, stalled=0)

    async def edge():
        await RisingEdge(dut.clk_i)
        await Timer(1, unit="ns")

    async def write(num, c):
        x, y = c or (r.randrange(-32768, 32768), r.randrange(-32768, 32768))
        dut.wr_en_i.value, dut.wr_num_i.value, dut.wr_ok_i.value = 1, num, int(c is not None)
        dut.wr_x_i.value, dut.wr_y_i.value = x & 0xFFFF, y & 0xFFFF
        corners[num] = c

    some = lambda: None if r.random() < 0.15 else (r.randrange(-32768, 32768), r.randrange(-32768, 32768))
    await Timer(1, unit="ns")
    dut.rst_i.value = 0
    for num in range(256):
        await write(num, some())
        await edge()
    dut.wr_en_i.value = 0

    for n in range(40000):
        # Corners are only rewritten while no triangle is being read; geometry guarantees that.
        dut.wr_en_i.value = 0
        rewrite = (tri is None or age >= 4) and r.random() < 0.3
        if rewrite:
            num, c = r.getrandbits(8), some()
            x, y = c or (1, 2)
            dut.wr_en_i.value, dut.wr_num_i.value, dut.wr_ok_i.value = 1, num, int(c is not None)
            dut.wr_x_i.value, dut.wr_y_i.value = x & 0xFFFF, y & 0xFFFF
        valid, done, ready, rst = r.random() < 0.7, r.random() < 0.8, r.random() < 0.4, r.random() < 0.003
        nums, color, cull, last = [r.getrandbits(8) for _ in range(3)], r.getrandbits(4), r.getrandbits(1), int(r.random() < 0.2)
        dut.tri_valid_i.value, dut.corners_done_i.value, dut.out_ready_i.value, dut.rst_i.value = (
            int(valid), int(done), int(ready), int(rst))
        dut.tri_num_i.value = sum(v << (8 * i) for i, v in enumerate(nums))
        dut.tri_color_i.value, dut.tri_cull_i.value, dut.tri_last_i.value = color, cull, last
        await Timer(1, unit="ns")

        out = tri["out"] if tri and age == 4 else None
        dropped = tri is not None and age == 4 and out is None
        exp = int(done and (tri is None or dropped)), int(out is not None)
        got = int(dut.tri_ready_o.value), int(dut.out_valid_o.value)
        assert got == exp, f"clock {n}, triangle {tri}, age {age}: ready, valid got {got} exp {exp}"
        checks += 2
        if out:
            xs, ys = int(dut.out_x_o.value), int(dut.out_y_o.value)
            got = [(xs >> 16 * i & 0xFFFF, ys >> 16 * i & 0xFFFF) for i in range(3)]
            assert got == [(x & 0xFFFF, y & 0xFFFF) for x, y in out], f"clock {n}, {tri}: got {got}"
            got = int(dut.out_color_o.value), int(dut.out_cull_o.value), int(dut.out_last_o.value)
            assert got == tri["rest"], f"clock {n}, {tri}: color, cull, last got {got}"
            checks += 9
            seen["stalled"] += not ready

        await RisingEdge(dut.clk_i)
        if rewrite:
            corners[num] = c
        if rst:
            tri, resets = None, resets + 1
            continue_taken = False
        else:
            continue_taken = valid and exp[0]
        if tri and age == 4:
            if dropped or ready:
                seen["dropped" if dropped else "empty_last" if out == [(0, 0)] * 3 else "drawn"] += 1
                tri = None
        elif tri:
            age += 1
        if continue_taken:
            tri = dict(out=triangle([corners[i] for i in nums], last), rest=(color, cull, last))
            age = 1
        await Timer(1, unit="ns")
    assert min(seen.values()) > 0 and resets > 0, f"vacuous pass: {seen}"
    dut._log.info(f"PASS - {checks} checks performed ({seen}, {resets} resets)")
