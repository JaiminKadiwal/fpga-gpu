"""swap_ctrl: random requests, vblank pulses and resets against the four-step handshake in docs/video.md.
Requests also drop early or stay up for a long time: at most one swap per request, and only at vblank."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge


@cocotb.test()
async def handshake(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    rng = random.Random(2)
    dut.rst_i.value = 1
    dut.vblank_start_i.value = 0
    dut.swap_req_i.value = 0
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    req = ack = front = 0
    checks = swaps = held = 0
    for cycle in range(10_000):
        got = (int(dut.swap_ack_o.value), int(dut.front_o.value))
        assert got == (ack, front), f"cycle {cycle}: ack, front got {got} exp {(ack, front)}"
        checks += 2
        rst = int(rng.random() < 0.005)
        vblank = int(rng.random() < 0.2)
        if rng.random() < 0.15:
            req ^= 1
        dut.rst_i.value, dut.vblank_start_i.value, dut.swap_req_i.value = rst, vblank, req
        held += req and ack and vblank          # a second vblank while the request is still up
        if rst:
            ack = front = 0
        elif req and vblank and not ack:
            ack, front = 1, 1 - front
            swaps += 1
        elif not req:
            ack = 0
        await FallingEdge(dut.clk_i)
    assert swaps > 100 and held > 100, "vacuous pass: too few swaps or long requests"
    dut._log.info(f"PASS - {checks} checks performed ({swaps} swaps, {held} vblanks during a held request)")
