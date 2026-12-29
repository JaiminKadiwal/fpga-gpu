"""uart_rx: a sender in Python with its own bit time, up to 3% fast or slow (1.5% at 16 clocks per bit) and at any phase, plus noise on the line, bytes
without a stop bit and resets. Every byte must come out once and nothing else may."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

from cpu_model import SEED, edge
from video_model import params

BIT = params(dict(CLKS_PER_BIT=219))["CLKS_PER_BIT"]


@cocotb.test()
async def random_bytes(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10000, unit="ps").start())
    dut.rst_i.value, dut.rx_i.value = 1, 1
    await edge(dut)
    await edge(dut)
    dut.rst_i.value = 0
    got = []

    async def listen():
        while True:
            await RisingEdge(dut.clk_i)
            if int(dut.out_valid_o.value):
                got.append(int(dut.out_data_o.value))
    cocotb.start_soon(listen())

    async def hold(level, bits):
        dut.rx_i.value = level
        await Timer(max(1, round(bits * BIT * 10000)), unit="ps")

    checks, kinds = 0, dict(good=0, no_stop=0, noise=0, reset=0)
    for n in range(300 if BIT < 100 else 80):
        off = 0.03 if BIT > 100 else 0.015
        speed, data = r.uniform(1 - off, 1 + off), r.choice([0, 255, 0x55, 0xAA, r.getrandbits(8), r.getrandbits(8)])
        kind = r.choices(list(kinds), [8, 1, 1, 1])[0]
        kinds[kind] += 1
        exp = []
        if kind == "noise":
            await hold(0, r.uniform(0.05, 0.4))             # over before the middle of a start bit
        else:
            await hold(0, speed)
            for i in range(8):
                await hold(data >> i & 1, speed)
                if kind == "reset" and i == 5:
                    dut.rst_i.value = 1
                    dut.rx_i.value = 1
                    await edge(dut)
                    dut.rst_i.value = 0
                    break
            else:
                await hold(int(kind == "good"), speed)
                exp = [data] * (kind == "good")
        if kind != "good" or r.random() < 0.5:
            await hold(1, r.uniform(1.6, 4))
            assert got == exp, f"byte {n}, {kind}, {data:#x}: received {got}, exp {exp}"
            got.clear()
        else:                                               # the next start bit follows at once
            assert got == exp, f"byte {n}, {data:#x}, before its stop bit ended: received {got}, exp {exp}"
            got.clear()
        checks += 1
    assert min(kinds.values()) > 0, f"vacuous pass: {kinds}"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {kinds})")
