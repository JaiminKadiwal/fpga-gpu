"""draw_demo: every picture must arrive whole (each pixel once, in order, right color), with no write while a
swap is requested or acknowledged. The acknowledge comes and goes after random delays."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from video_model import params

P = params(dict(WIDTH=320, HEIGHT=240, BOX=40))
W, H, BOX = P["WIDTH"], P["HEIGHT"], P["BOX"]
PICTURES = 3 if W == 320 else 150


def bounce(frame, room):
    """Position after `frame` steps of 1 pixel back and forth over 0 .. room."""
    t = frame % (2 * room)
    return t if t <= room else 2 * room - t


def color(x, y, frame):
    bx, by = bounce(frame, W - BOX), bounce(frame, H - BOX)
    if bx <= x < bx + BOX and by <= y < by + BOX:
        return 5
    if x in (0, W - 1) or y in (0, H - 1):
        return 15
    return 9 if (x // 16 + y // 16) % 2 else 0


@cocotb.test()
async def whole_pictures(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    rng = random.Random(7)
    dut.rst_i.value = 1
    dut.swap_ack_i.value = 0
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0
    checks = 0
    for frame in range(PICTURES):
        for n in range(W * H):
            got = (int(dut.wr_en_o.value), int(dut.swap_req_o.value), int(dut.wr_addr_o.value), int(dut.wr_data_o.value))
            exp = (1, 0, n, color(n % W, n // W, frame))
            assert got == exp, f"picture {frame} pixel {n}: en, req, addr, color got {got} exp {exp}"
            checks += 4
            await FallingEdge(dut.clk_i)
        for ack, req in ((0, 1), (1, 0)):          # request held until ack, then dropped; ack held until then
            for wait in range(rng.randint(1, 6)):
                if ack == 1 and wait == 0:
                    dut.swap_ack_i.value = 1
                    await FallingEdge(dut.clk_i)
                got = (int(dut.wr_en_o.value), int(dut.swap_req_o.value))
                assert got == (0, req), f"picture {frame} ack {ack}: en, req got {got} exp {(0, req)}"
                checks += 2
                if ack == 1 or wait:
                    await FallingEdge(dut.clk_i)
        dut.swap_ack_i.value = 0
        await FallingEdge(dut.clk_i)
    assert checks > 0, "vacuous pass: no checks performed"
    dut._log.info(f"PASS - {checks} checks performed ({PICTURES} pictures of {W} x {H})")
