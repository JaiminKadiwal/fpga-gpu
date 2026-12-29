"""gpu_queue: every output on every clock against a Python list of the words written and the clock each was written in."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from cpu_model import MATRIX, SEED, TRIANGLE, VERTEX_XY, VERTEX_Z, edge, queued
from video_model import params

DEPTH = params(dict(DEPTH=1024))["DEPTH"]
REGISTERS = [*MATRIX, VERTEX_XY, VERTEX_Z, TRIANGLE]


@cocotb.test()
async def random_traffic(dut):
    r = random.Random(SEED)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.in_valid_i.value = dut.mat_ready_i.value = dut.vtx_ready_i.value = dut.tri_ready_i.value = 0
    dut.rst_i.value = 1
    await edge(dut)
    await edge(dut)
    dut.rst_i.value = 0
    waiting, xy, offered = [], None, False      # (address, data) in order; the vertex half held; the oldest one is at the output
    offer = None
    checks = resets = full = 0
    sent = dict(mat=0, vtx=0, tri=0)
    clocks = 60000
    for n in range(clocks):
        # The CPU and the geometry unit take turns being the slow one, so the queue runs full and empty.
        fast = (n // (3 * DEPTH + 20)) % 2
        rst = r.random() < 0.0002 * (1 + 40 // DEPTH)
        if offer is None and r.random() < (0.95 if fast else 0.3):
            pick = r.random()
            address = r.choice(MATRIX) if pick < 0.3 else VERTEX_XY if pick < 0.5 else VERTEX_Z if pick < 0.75 else TRIANGLE
            offer = address, r.getrandbits(32)
        valid = offer is not None
        address, data = offer or (r.choice(REGISTERS), r.getrandbits(32))
        ready = {p: r.random() < (0.05 if fast else 0.9) for p in ("mat", "vtx", "tri")}
        dut.rst_i.value, dut.in_valid_i.value = int(rst), int(valid)
        dut.in_reg_i.value, dut.in_data_i.value = REGISTERS.index(address), data
        for p in ready:
            getattr(dut, f"{p}_ready_i").value = int(ready[p])
        await Timer(1, unit="ns")

        room = len(waiting) < DEPTH
        full += not room
        assert int(dut.in_ready_o.value) == int(room), f"clock {n}: in_ready wrong with {len(waiting)} words waiting"
        out = queued(*waiting[0]) if offered else None
        for p in ready:
            assert int(getattr(dut, f"{p}_valid_o").value) == int(out is not None and out[0] == p), f"clock {n}: {p}_valid wrong, exp {out}"
        checks += 4
        if out:
            if out[0] == "mat":
                got = int(dut.mat_row_o.value), int(dut.mat_col_o.value), int(dut.mat_data_o.value)
            elif out[0] == "vtx":
                got = int(dut.vtx_num_o.value), int(dut.vtx_o.value)
                out = out[0], (out[1][0], out[1][1] << 32 | (xy or 0))
            else:
                nums = int(dut.tri_num_o.value)
                got = (nums & 255, nums >> 8 & 255, nums >> 16, int(dut.tri_color_o.value), int(dut.tri_cull_o.value), int(dut.tri_last_o.value))
            assert got == out[1], f"clock {n}: {out[0]} got {got} exp {out[1]}"
            checks += len(got)

        await edge(dut)
        written = len(waiting)                  # words that were there before this clock
        gone = 0
        if offered and (out is None or ready[out[0]]):
            gone = 1
            if out is None:
                xy = waiting[0][1]
            else:
                sent[out[0]] += 1
        if valid and room:
            waiting.append(offer)
            offer = None
        waiting = waiting[gone:]
        offered = written - gone > 0
        if rst:
            waiting, xy, offered, offer = [], None, False, None
            resets += 1
    assert min(sent.values()) > 100 and resets and full, f"vacuous pass: {sent}, {resets} resets, {full} clocks full"
    dut._log.info(f"PASS - {checks} checks performed (seed {SEED}, {sent}, {full} clocks full, {resets} resets)")


@cocotb.test()
async def one_word_per_clock(dut):
    """The clock table: into an empty queue in clock t, out in t + 2, then one word per clock."""
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.rst_i.value, dut.in_valid_i.value = 1, 0
    dut.mat_ready_i.value = dut.vtx_ready_i.value = dut.tri_ready_i.value = 1
    await edge(dut)
    dut.rst_i.value = 0
    checks = 0
    for n in range(100):
        dut.in_valid_i.value, dut.in_reg_i.value, dut.in_data_i.value = 1, 18, n
        await Timer(1, unit="ns")
        assert int(dut.tri_valid_o.value) == int(n >= 2), f"clock {n}"
        assert n < 2 or int(dut.tri_num_o.value) == n - 2, f"clock {n}"
        checks += 2
        await edge(dut)
    dut._log.info(f"PASS - {checks} checks performed")
