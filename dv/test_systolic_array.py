import random
import math
import numpy as np
from tmac_model import acc_w, pack, params, tile_latency, unpack
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

# --- parameters: the same PARAMS that dv/sim.py passes to the RTL ---
P  = params()
N, DW, K = P["N"], P["DW"], P["K"]
ACC_W = acc_w(DW, K)
LO, HI = -(1 << (DW - 1)), 1 << (DW - 1)
N_CYCLES = 500
TOTAL = K + N - 1
LATENCY = tile_latency(N, K)
# One matmul per test iteration. For each:
#   1. draw random int8 matrices A (N x K) and B (K x N)
#   2. golden C = A @ B          (numpy, the independent model)
#   3. feed the tile into the array SKEWED over cycles, with random pauses (en_i low, junk on the ports)
#   4. hold enough cycles for the wavefront to fill + drain + accumulate
#   5. read every c_o[r][c], compare to golden C[r][c]
# The result must be settled by LATENCY cycles; exact cycle timing is checked in test_tile_engine and test_ctrl.

@cocotb.test()
async def array_matmul(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    check = 0
    rng = np.random.default_rng(4)
    for cycle in range(N_CYCLES):
        # tiles are separated by clear_i; every 10th one by a reset instead
        rst = cycle % 10 == 0
        dut.rst_i.value = int(rst)
        dut.clear_i.value = int(not rst)
        dut.en_i.value = int(rng.integers(2))          # clear beats enable, so either value must work
        dut.a_i.value = 0
        dut.b_i.value = 0
        await RisingEdge(dut.clk_i)
        await Timer(1, unit="ns")                      # read and change inputs off the edge
        dut.rst_i.value = 0
        dut.clear_i.value = 0
        cleared = unpack(dut.c_o.value, N*N, ACC_W)
        assert not any(cleared), f"tile {cycle} : c_o {cleared} not 0 after {'reset' if rst else 'clear'}"
        check += 1

        A = rng.integers(LO, HI, size=(N, K), dtype=np.int64)
        B = rng.integers(LO, HI, size=(K, N), dtype=np.int64)
        C = A @ B

        for cyc in range(LATENCY):
            a_lanes, b_lanes = [], []
            for r in range(N):
                temp = cyc -r
                if temp < 0 or temp >= K:
                    a_lanes.append(0)
                else :
                    a_lanes.append(int(A[r, temp]))
            for c in range(N):
                temp = cyc - c
                if temp < 0 or temp >= K:
                    b_lanes.append(0)
                else:
                    b_lanes.append(int(B[temp, c]))
            # a paused array must not take what is on its ports, nor add anything
            while rng.random() < 0.2:
                dut.en_i.value = 0
                dut.a_i.value = pack([int(x) for x in rng.integers(LO, HI, size=N)], DW)
                dut.b_i.value = pack([int(x) for x in rng.integers(LO, HI, size=N)], DW)
                await RisingEdge(dut.clk_i)
                await Timer(1, unit="ns")
            dut.en_i.value = 1
            dut.a_i.value = pack(a_lanes, DW)
            dut.b_i.value = pack(b_lanes, DW)
            await RisingEdge(dut.clk_i)
            await Timer(1, unit="ns")
        c_flat = unpack(dut.c_o.value, N*N, ACC_W)   # c_o[r][c] is lane r*N + c
        for r in range(N):
            for c in range(N):
                got = c_flat[r*N + c]   
                exp = int(C[r][c])                           
                assert got == exp, f"tile {cycle} : C[{r}][{c}] : got {got} : exp {exp}"
                check += 1                                              

    assert check != 0, "vacuous pass: no checks performed"
    dut._log.info(f"scoreboard OK: {check} Accumulators checked")
