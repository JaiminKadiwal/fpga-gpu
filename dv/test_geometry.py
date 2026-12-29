"""geometry: whole frames sent in order over the three ports, with random gaps, stalls on the triangle output and resets
in the middle. Every triangle that comes out is compared with dv/geometry_model.py, and the clock counts with
docs/geometry.md."""
import math
import random
from collections import deque

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

from geometry_model import corner, signed, transform, triangle

FOCUS = 120 / math.tan(math.radians(30))


def camera(r):
    """A random rotation in front of, around or behind the camera, as a Q4.12 matrix."""
    a, b, c = (r.uniform(0, 2 * math.pi) for _ in range(3))
    sa, ca, sb, cb, sc, cc = math.sin(a), math.cos(a), math.sin(b), math.cos(b), math.sin(c), math.cos(c)
    rot = [[ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc],
           [sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc],
           [-sb, cb * sc, cb * cc]]
    move = [r.uniform(-3, 3), r.uniform(-3, 3), r.choice([4, 6, 2, 1, 0.3, -1])]
    m = [rot[i] + [move[i] / 16] for i in range(3)]
    rows = [[(FOCUS * m[0][k] + 160 * m[2][k]) / 256 for k in range(4)],
            [(FOCUS * m[1][k] + 120 * m[2][k]) / 256 for k in range(4)], [0] * 4, m[2]]
    return [[round(v * 4096) for v in row] for row in rows]


class Bench:
    def __init__(self, dut, seed):
        self.dut, self.r = dut, random.Random(seed)
        self.clock = self.checks = self.taken = self.resets = 0
        self.matrix = [[0] * 4 for _ in range(4)]
        self.corners, self.unsure = {}, set()   # unsure: numbers written since the last triangle, lost in a reset
        self.expected = deque()                 # triangles on their way out: clock taken, corners, color/cull/last
        self.kinds = dict(drawn=0, dropped=0, empty_last=0, stalled=0)
        self.stall = 0.5
        self.on_offer = None

    async def start(self):
        cocotb.start_soon(Clock(self.dut.clk_i, 10, unit="ns").start())
        self.idle_inputs()
        self.dut.out_ready_i.value = 0
        self.dut.rst_i.value = 1
        await RisingEdge(self.dut.clk_i)
        await Timer(1, unit="ns")
        self.dut.rst_i.value = 0

    def idle_inputs(self):
        """Nothing valid, junk on the data."""
        d, r = self.dut, self.r
        d.mat_valid_i.value = d.vtx_valid_i.value = d.tri_valid_i.value = 0
        d.mat_row_i.value, d.mat_col_i.value, d.mat_data_i.value = r.randrange(4), r.randrange(4), r.getrandbits(16)
        d.vtx_num_i.value, d.vtx_i.value = r.getrandbits(8), r.getrandbits(48)
        d.tri_num_i.value, d.tri_color_i.value = r.getrandbits(24), r.getrandbits(4)
        d.tri_cull_i.value, d.tri_last_i.value = r.getrandbits(1), r.getrandbits(1)

    async def tick(self, ready_port=None):
        """One clock: choose out_ready, check the output, return whether ready_port was high on the edge."""
        d = self.dut
        ready = self.r.random() >= self.stall
        d.out_ready_i.value = int(ready)
        await Timer(1, unit="ns")
        taken = ready_port is not None and int(ready_port.value) == 1
        # A triangle taken at clock v is on offer, or dropped, at v + 4.
        while self.expected and self.expected[0][1] is None and self.clock >= self.expected[0][0] + 4:
            self.expected.popleft()
            self.kinds["dropped"] += 1
        due = bool(self.expected) and self.clock >= self.expected[0][0] + 4
        got = int(d.out_valid_o.value)
        assert got == int(due), f"clock {self.clock}: out_valid got {got}, exp {int(due)}, queue {list(self.expected)[:2]}"
        self.checks += 1
        if due:
            _, exp, rest = self.expected[0]
            xs, ys = int(d.out_x_o.value), int(d.out_y_o.value)
            out = [(signed(xs >> 16 * i), signed(ys >> 16 * i)) for i in range(3)]
            assert out == exp, f"clock {self.clock}: corners got {out} exp {exp}"
            got = int(d.out_color_o.value), int(d.out_cull_o.value), int(d.out_last_o.value)
            assert got == rest, f"clock {self.clock}: color, cull, last got {got} exp {rest}"
            self.checks += 9
            if ready:
                self.expected.popleft()
                self.kinds["empty_last" if exp == [(0, 0)] * 3 else "drawn"] += 1
            else:
                self.kinds["stalled"] += 1
        await RisingEdge(d.clk_i)
        await Timer(1, unit="ns")
        self.clock += 1
        return taken

    async def send(self, port, note, limit=2000):
        """Hold one valid until its ready. Returns the clock on whose edge it was taken."""
        valid, ready = getattr(self.dut, port + "_valid_i"), getattr(self.dut, port + "_ready_o")
        valid.value = 1
        for _ in range(limit):
            if await self.tick(ready):
                self.idle_inputs()
                return self.clock - 1
        raise AssertionError(f"{note} never taken")

    async def matrix_entry(self, row, col, value):
        d = self.dut
        d.mat_row_i.value, d.mat_col_i.value, d.mat_data_i.value = row, col, value & 0xFFFF
        await self.send("mat", "matrix entry")
        if row != 2:
            self.matrix[row][col] = value

    async def vertex(self, num, xyz):
        self.dut.vtx_num_i.value = num
        self.dut.vtx_i.value = sum((v & 0xFFFF) << (16 * i) for i, v in enumerate(xyz))
        self.unsure.add(num)
        at = await self.send("vtx", "vertex")
        self.corners[num] = corner(*transform(self.matrix, xyz))
        return at

    async def triangle(self, nums, color=1, cull=0, last=0):
        d = self.dut
        d.tri_num_i.value = sum(n << (8 * i) for i, n in enumerate(nums))
        d.tri_color_i.value, d.tri_cull_i.value, d.tri_last_i.value = color, cull, last
        at = await self.send("tri", "triangle", limit=20000)
        self.unsure.clear()
        self.expected.append((at, triangle([self.corners[n] for n in nums], last), (color, cull, last)))
        self.taken += 1
        return at

    async def drain(self):
        for _ in range(5):
            await self.tick()
        while self.expected:
            await self.tick()

    async def reset(self):
        self.idle_inputs()
        self.dut.rst_i.value = 1
        self.dut.out_ready_i.value = 0
        await RisingEdge(self.dut.clk_i)
        await Timer(1, unit="ns")
        self.dut.rst_i.value = 0
        self.clock += 1
        self.resets += 1
        self.expected.clear()
        self.matrix = [[0] * 4 for _ in range(4)]
        for num in self.unsure:
            self.corners.pop(num, None)
        self.unsure.clear()


class Abort(Exception):
    pass


@cocotb.test()
async def random_frames(dut):
    b = Bench(dut, 1)
    await b.start()
    r = b.r
    reasons = dict(behind=0, off_range=0, fine=0)
    frames = 0
    while frames < 500:
        frames += 1
        b.stall = r.choice([0, 0.3, 0.9])
        gap = r.choice([0, 0, 0.3])
        stop = r.randrange(5, 60) if r.random() < 0.15 else None     # reset after this many transfers
        sent = 0

        async def between():
            nonlocal sent
            sent += 1
            if sent == stop:
                for _ in range(r.randrange(40)):
                    await b.tick()
                await b.reset()
                raise Abort
            while r.random() < gap:
                await b.tick()

        try:
            for part in range(r.choice([1, 1, 2, 3])):
                wild = r.random() < 0.1
                m = [[r.randrange(-32768, 32768) for _ in range(4)] for _ in range(4)] if wild else camera(r)
                entries = [(i, j) for i in range(4) for j in range(4)]
                if part and r.random() < 0.3:
                    entries = r.sample(entries, 3)                   # change only a few entries
                for i, j in entries:
                    await b.matrix_entry(i, j, m[i][j])
                    await between()
                for _ in range(r.randrange(0 if b.corners else 3, 14)):
                    size = r.choice([1, 1, 1, 100])
                    xyz = [max(-32768, min(32767, round(r.uniform(-1, 1) * size * 256))) for _ in range(3)]
                    num = r.getrandbits(8)
                    await b.vertex(num, xyz)
                    w = transform(b.matrix, xyz)[2]
                    reasons["behind" if w <= 0 else "fine" if b.corners[num] else "off_range"] += 1
                    await between()
                good = [n for n, c in b.corners.items() if c]
                for _ in range(r.choice([0, 0, 1, 2, 4, 7])):        # none: the next matrix comes right behind the vertices
                    pool = good if good and r.random() < 0.7 else list(b.corners)
                    await b.triangle([r.choice(pool) for _ in range(3)], r.getrandbits(4), r.getrandbits(1), 0)
                    await between()
            await b.triangle([r.choice(list(b.corners)) for _ in range(3)], r.getrandbits(4), r.getrandbits(1), 1)
        except Abort:
            pass
    await b.drain()
    assert min(*b.kinds.values(), *reasons.values(), b.resets) > 0, f"vacuous pass: {b.kinds} {reasons}"
    dut._log.info(f"PASS - {b.checks} checks performed ({frames} frames, {b.taken} triangles {b.kinds}, "
                  f"vertices {reasons}, {b.resets} resets)")


@cocotb.test()
async def clock_counts(dut):
    """The timing table: vertices offered without a gap, a triangle waiting right behind them, no stalls."""
    b = Bench(dut, 2)
    await b.start()
    b.stall = 0
    identity = [[4096 if i == j else 0 for j in range(4)] for i in range(3)] + [[0, 0, 0, 256]]
    for i in range(16):
        await b.matrix_entry(i // 4, i % 4, identity[i // 4][i % 4])
    checks = 0
    # The last corner of n vertices is written n x 17 clocks after the first result, which is ready 13 clocks after the 4th vertex
    # is taken. The triangle is taken one clock after the write. A group that isn't full starts one clock later.
    for n in (4, 8, 40, 1, 2, 3):
        ats = [await b.vertex(i, (i * 16, 256, 0)) for i in range(n)]
        at = await b.triangle((0, 0, 0))
        first_ready = ats[min(n, 4) - 1] + 13 + (1 if n < 4 else 0)
        assert at == first_ready + 17 * n + 1, f"{n} vertices: triangle taken at {at}, first result at {first_ready}"
        checks += 1
        await b.drain()
    # The background corners of docs/geometry.md come out exact.
    for num, xyz in enumerate(((0, 0, 0), (640, 0, 0), (0, 480, 0))):
        await b.vertex(num, xyz)
    assert [b.corners[i] for i in range(3)] == [(0, 0), (640 * 16, 0), (0, 480 * 16)]
    await b.triangle((0, 1, 2), last=1)
    await b.drain()
    dut._log.info(f"PASS - {b.checks + checks} checks performed (17 clocks per vertex)")
