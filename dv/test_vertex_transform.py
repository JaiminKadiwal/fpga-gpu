"""vertex_transform: every output on every clock against a model written from the order and timing rules in
docs/geometry.md. Vertices, matrix entries, flushes, stalls and resets all come at random."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

from geometry_model import signed, transform


class Model:
    def __init__(self):
        self.matrix = [[0] * 4 for _ in range(4)]
        self.group, self.closed = [], False     # vertices as taken: number and X, Y, W with the matrix of that moment
        self.engine, self.age = [], 0           # the group in the engine and the clocks since its start, which is 0
        self.results = []

    def outputs(self):
        """Before the clock edge. The start is clock t + 1, the results are ready at t + 13."""
        if self.engine and self.age == 12:
            self.results, self.engine = self.engine, []
            self.ending = True                  # the engine is busy for this one more clock
        else:
            self.ending = False
        if self.closed and self.group and not self.engine and not self.results and not self.ending:
            self.engine, self.age = list(self.group), 0
        waiting = bool(self.group)
        return dict(vtx_ready_o=int(not self.closed), mat_ready_o=int(not waiting and not self.engine and not self.ending),
                    out_valid_o=int(bool(self.results)),
                    empty_o=int(not waiting and not self.engine and not self.results))

    def step(self, mat, vtx, flush, take):
        """The clock edge. mat and vtx are None unless their valid is high."""
        ready = not self.closed
        mat_ready = not self.group and not self.engine and not self.ending
        close = bool(self.group) and (flush or mat is not None)
        if take and self.results:
            self.results.pop(0)
        if mat is not None and mat_ready:
            row, col, value = mat
            if row != 2:
                self.matrix[row][col] = value
        if vtx is not None and ready:           # an entry taken on the same edge counts as before the vertex
            self.group.append((vtx[0], transform(self.matrix, vtx[1])))
        self.closed = self.closed or close or len(self.group) == 4
        if self.engine:
            self.age += 1
            if self.age == 4:                   # 4 load clocks, then the next group is collected
                self.group, self.closed = [], False


def value(r):
    return r.choice([-32768, 32767, 0, 1, -1]) if r.random() < 0.1 else r.randrange(-32768, 32768)


@cocotb.test()
async def random_traffic(dut):
    r = random.Random(1)
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    for port in (dut.mat_valid_i, dut.vtx_valid_i, dut.flush_i, dut.out_ready_i):
        port.value = 0
    dut.rst_i.value = 1
    await RisingEdge(dut.clk_i)
    await RisingEdge(dut.clk_i)
    m = Model()
    checks = results = resets = 0
    sizes = {1: 0, 2: 0, 3: 0, 4: 0}
    odds = {}
    for n in range(60000):
        if n % 200 == 0:                        # change the mix: crowded, sparse, stalled
            odds = dict(mat=r.choice([0, 0.02, 0.5]), vtx=r.choice([0.1, 0.5, 1]), flush=r.choice([0, 0.05, 0.5]),
                        take=r.choice([0.05, 0.5, 1]))
        await Timer(1, unit="ns")
        mat = (r.randrange(4), r.randrange(4), value(r)) if r.random() < odds["mat"] else None
        vtx = (r.getrandbits(8), [value(r) for _ in range(3)]) if r.random() < odds["vtx"] else None
        flush, take, rst = int(r.random() < odds["flush"]), int(r.random() < odds["take"]), int(r.random() < 0.002)
        row, col, data = mat or (r.randrange(4), r.randrange(4), value(r))
        num, xyz = vtx or (r.getrandbits(8), [value(r) for _ in range(3)])
        dut.mat_valid_i.value, dut.vtx_valid_i.value = int(mat is not None), int(vtx is not None)
        dut.mat_row_i.value, dut.mat_col_i.value, dut.mat_data_i.value = row, col, data & 0xFFFF
        dut.vtx_num_i.value, dut.vtx_i.value = num, sum((v & 0xFFFF) << (16 * i) for i, v in enumerate(xyz))
        dut.flush_i.value, dut.out_ready_i.value, dut.rst_i.value = flush, take, rst
        await Timer(1, unit="ns")
        before = bool(m.results)
        exp = m.outputs()
        if m.results and not before:
            sizes[len(m.results)] += 1
        for name, val in exp.items():
            got = int(getattr(dut, name).value)
            assert got == val, f"clock {n}: {name} got {got} exp {val}"
            checks += 1
        if m.results:
            got = (int(dut.out_num_o.value), tuple(signed(int(p.value), 34) for p in (dut.out_x_o, dut.out_y_o, dut.out_w_o)))
            assert got == m.results[0], f"clock {n}: number, (X, Y, W) got {got} exp {m.results[0]}"
            checks += 4
            results += take
        await RisingEdge(dut.clk_i)
        m.step(mat, vtx, flush, take)
        if rst:
            m, resets = Model(), resets + 1
    assert min(sizes.values()) > 0 and resets > 0, f"vacuous pass: {sizes}"
    dut._log.info(f"PASS - {checks} checks performed ({results} vertices, groups by size {sizes}, {resets} resets)")


@cocotb.test()
async def largest_sums(dut):
    """The largest and smallest sums the inputs can make, and the largest from positive inputs alone."""
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    for port in (dut.mat_valid_i, dut.vtx_valid_i, dut.flush_i):
        port.value = 0
    dut.out_ready_i.value = 1
    dut.rst_i.value = 1
    await RisingEdge(dut.clk_i)
    checks = 0
    for a, b in ((-32768, -32768), (-32768, 32767), (32767, 32767)):
        await Timer(1, unit="ns")
        dut.rst_i.value = 0
        matrix = [[a, a, a, 32767 if a * b > 0 else -32768]] * 4     # the 4th vertex value is positive
        for i in range(16):
            dut.mat_valid_i.value, dut.mat_row_i.value, dut.mat_col_i.value = 1, i // 4, i % 4
            dut.mat_data_i.value = matrix[i // 4][i % 4] & 0xFFFF
            await Timer(1, unit="ns")
            assert int(dut.mat_ready_o.value) == 1
            await RisingEdge(dut.clk_i)
            await Timer(1, unit="ns")
        dut.mat_valid_i.value = 0
        dut.vtx_valid_i.value, dut.vtx_num_i.value = 1, 7
        dut.vtx_i.value = sum((b & 0xFFFF) << (16 * i) for i in range(3))
        await RisingEdge(dut.clk_i)
        await Timer(1, unit="ns")
        dut.vtx_valid_i.value, dut.flush_i.value = 0, 1
        for _ in range(20):
            if int(dut.out_valid_o.value):
                break
            await RisingEdge(dut.clk_i)
            await Timer(1, unit="ns")
        assert int(dut.out_valid_o.value) == 1, "no result"
        got = tuple(signed(int(p.value), 34) for p in (dut.out_x_o, dut.out_y_o, dut.out_w_o))
        exp = transform(matrix, (b, b, b))
        assert abs(exp[0]) > 3 * (1 << 30), "not an extreme sum"
        assert got == exp, f"{a} x {b}: got {got} exp {exp}"
        checks += 3
        dut.flush_i.value = 0
        await RisingEdge(dut.clk_i)
    dut._log.info(f"PASS - {checks} checks performed")
