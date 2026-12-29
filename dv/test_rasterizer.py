"""rasterizer: every output on every clock against dv/raster_model.py and the cycle table in docs/raster.md.
Runs on a 32 x 24 picture with thousands of triangles, and at 320 x 240 with fewer."""
import random

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from raster_model import area2, box, coverage, skipped
from video_model import params

P = params(dict(FB_W=320, FB_H=240))
W, H = P["FB_W"], P["FB_H"]
SMALL = W < 100
LOW, HIGH = -32768, 32767


class Bench:
    def __init__(self, dut, seed):
        self.dut, self.rng, self.seed = dut, random.Random(seed), seed
        self.checks = self.clocks = self.pixels = self.sent = 0
        self.resets = dict(draw=0, request=0, release=0)

    def junk(self):
        """Nothing valid: random values on every triangle input."""
        d, r = self.dut, self.rng
        d.in_valid_i.value = 0
        d.x_i.value, d.y_i.value = r.getrandbits(48), r.getrandbits(48)
        d.color_i.value, d.cull_i.value, d.last_i.value = r.getrandbits(4), r.getrandbits(1), r.getrandbits(1)

    async def start(self):
        cocotb.start_soon(Clock(self.dut.clk_i, 10, unit="ns").start())
        self.junk()
        self.dut.swap_ack_i.value = 0
        self.dut.rst_i.value = 1
        await FallingEdge(self.dut.clk_i)
        self.dut.rst_i.value = 0
        self.expect(ready=1)

    def expect(self, ready=0, req=0, write=None, note=""):
        d = self.dut
        note = f"seed {self.seed}, triangle {self.sent}, clock {self.clocks}: {note}"
        got = int(d.in_ready_o.value), int(d.swap_req_o.value), int(d.wr_en_o.value)
        exp = ready, req, int(write is not None)
        assert got == exp, f"{note}: ready, swap_req, wr_en got {got} exp {exp}"
        self.checks += 3
        if write is not None:
            got = int(d.wr_addr_o.value), int(d.wr_data_o.value)
            assert got == write, f"{note}: address, color got {got} exp {write}"
            self.checks += 2

    async def clock(self, **exp):
        await FallingEdge(self.dut.clk_i)
        self.clocks += 1
        self.expect(**exp)

    async def reset(self, where, note):
        """One clock of reset. swap_ctrl shares it, so the acknowledge drops on the same edge."""
        self.dut.rst_i.value = 1
        await self.clock(ready=1, note=f"{note} reset in {where}")
        self.dut.rst_i.value = 0
        self.dut.swap_ack_i.value = 0
        self.junk()
        self.resets[where] += 1

    async def draw(self, c, color=5, cull=0, last=0, gap=0, reset_in=None):
        """Send one triangle and check every clock until the rasterizer is ready again. Returns its writes.
        reset_in = "draw", "request" or "release" resets once somewhere in that part instead of finishing."""
        d, r = self.dut, self.rng
        self.sent += 1
        note = f"corners {c} cull {cull} last {last}"
        for _ in range(gap):
            await self.clock(ready=1, note=note + " waiting")
        d.x_i.value = sum((p[0] & 0xFFFF) << (16 * i) for i, p in enumerate(c))
        d.y_i.value = sum((p[1] & 0xFFFF) << (16 * i) for i, p in enumerate(c))
        d.color_i.value, d.cull_i.value, d.last_i.value, d.in_valid_i.value = color, cull, last, 1

        visited = [] if skipped(c, cull) else box(c, W, H)
        inside = coverage(c, W, H)
        written = [(x, y) for x, y in visited if inside[y, x]]
        assert skipped(c, cull) or len(written) == inside.sum(), "model: a covered pixel is outside the box"
        plan = [None] * (4 if visited else 2)                      # setup clocks t + 1 ...
        plan += [(y * W + x, color) if inside[y, x] else None for x, y in visited]
        reset_at = r.randrange(len(plan)) if reset_in == "draw" else None
        for n, write in enumerate(plan):
            if n == reset_at:
                return await self.reset("draw", note)
            await self.clock(write=write, note=f"{note} clock t + {n + 1}")
            self.junk()
            d.in_valid_i.value = r.getrandbits(1)                  # not ready: must be ignored
        self.pixels += len(written)
        if last:
            for _ in range(r.choice([0, 1, 5])):
                await self.clock(req=1, note=note + " request")
                d.in_valid_i.value = r.getrandbits(1)
            await self.clock(req=1, note=note + " request")
            if reset_in == "request":
                return await self.reset("request", note)
            d.swap_ack_i.value = 1
            await self.clock(note=note + " acknowledged")
            for _ in range(r.choice([0, 0, 3])):
                await self.clock(note=note + " acknowledged")
            if reset_in == "release":
                return await self.reset("release", note)
            d.swap_ack_i.value = 0
        d.in_valid_i.value = 0
        await self.clock(ready=1, note=note + " done")
        return written

    def corner(self):
        """A corner coordinate: around the screen, sometimes exactly on a pixel center, sometimes far away."""
        r, kind = self.rng, self.rng.random()
        size = r.choice((W, H))
        if kind < 0.35:
            return r.randrange(-4, size + 4) * 16 + 8
        if kind < 0.93:
            return r.randrange(-8 * 16, (size + 8) * 16)
        return r.choice((LOW, HIGH, r.randrange(LOW, HIGH + 1)))

    def triangle(self):
        r = self.rng
        c = [(self.corner(), self.corner()) for _ in range(3)]
        kind = r.random()
        if kind < 0.25:                                            # tiny: a few pixels at most
            x, y = r.randrange(W * 16), r.randrange(H * 16)
            c = [(x + r.randrange(-24, 25), y + r.randrange(-24, 25)) for _ in range(3)]
        elif kind < 0.35:                                          # sliver: two corners almost together
            c[2] = (min(max(c[1][0] + r.randrange(-9, 10), LOW), HIGH), min(max(c[1][1] + r.randrange(-9, 10), LOW), HIGH))
        elif kind < 0.40:                                          # corners on one line
            (x, y), dx, dy = c[0], r.randrange(-90, 91), r.randrange(-90, 91)
            x, y = min(max(x, -9999), 9999), min(max(y, -9999), 9999)
            c = [(x, y), (x + dx, y + dy), (x + 3 * dx, y + 3 * dy)]
        return c


@cocotb.test()
async def directed(dut):
    """Cases worked out by hand, with the expected pixels written down here and not taken from the model."""
    b = Bench(dut, 1)
    await b.start()
    px = lambda *pts: [(int(x * 16), int(y * 16)) for x, y in pts]

    screen = await b.draw(px((0, 0), (2 * W, 0), (0, 2 * H)), color=9)
    assert len(screen) == W * H, "the background triangle must cover the screen"
    # Rows of 6, 5, 4, 3, 2, 1 pixels.
    assert len(await b.draw(px((0, 0), (6.5, 0), (0, 6.5)))) == 21
    # Edges exactly through pixel centers: left and top centers are in, right and bottom are out.
    assert await b.draw(px((2.5, 2.5), (5.5, 2.5), (2.5, 5.5))) == [(2, 2), (3, 2), (4, 2), (2, 3), (3, 3), (2, 4)]
    assert await b.draw(px((5.5, 2.5), (5.5, 5.5), (2.5, 5.5))) == [(4, 3), (3, 4), (4, 4)]
    # Back faces: drawn unless cull is set. Front faces ignore cull.
    front, back = px((3, 3), (9, 3), (3, 9)), px((3, 3), (3, 9), (9, 3))
    drawn = await b.draw(front, cull=1)
    assert len(drawn) > 0 and await b.draw(back, cull=0) == drawn and await b.draw(back, cull=1) == []
    # Nothing to draw: a point, a line, between two pixel centers, and off each side. The swap still happens.
    for c in (px((5, 5), (5, 5), (5, 5)), px((1, 1), (5, 5), (9, 9)), px((2.6, 2.6), (3.4, 2.7), (3, 3.4)),
              px((-9, 2), (-1, 2), (-1, 9)), px((W + 1, 2), (W + 9, 2), (W + 1, 9)),
              px((2, -9), (9, -1), (2, -1)), px((2, H + 1), (9, H + 1), (2, H + 9))):
        assert await b.draw(c, last=1) == []
    # The largest area there is, 65,535 x 65,535 in 1/16 pixel squared, on both sides of the diagonal.
    corners = [(LOW, LOW), (HIGH, LOW), (HIGH, HIGH), (LOW, HIGH)]
    for i in range(4):
        for order in ((0, 1, 2), (0, 2, 1)):
            await b.draw([corners[(i + k) % 4] for k in order])
    # Reset while drawing, during the request and after the swap; the triangle after it must come out whole.
    for where in ("draw", "request", "release"):
        await b.draw(front, last=1, reset_in=where)
        assert await b.draw(front) == drawn
    # All three corners at the same end of the range, where a box sum that is too narrow would wrap.
    for sx in (LOW, 0, HIGH):
        for sy in (LOW, 0, HIGH):
            if sx or sy:
                x, y = [[s, s + 6, s] if s == LOW else [s, s - 6, s] if s == HIGH else [0, 200, 100] for s in (sx, sy)]
                assert await b.draw(list(zip(x, y[1:] + y[:1]))) == []
    dut._log.info(f"PASS - {b.checks} checks performed (directed)")


@cocotb.test()
async def random_triangles(dut):
    b = Bench(dut, 2)
    await b.start()
    r = b.rng
    drawn = front = back = off = 0
    for n in range(4000 if SMALL else 60):
        c, cull = b.triangle(), r.getrandbits(1)
        last = int(r.random() < 0.15)
        parts = ["draw", "request", "release"] if last else ["draw"]
        reset_in = r.choice(parts) if r.random() < 0.08 else None
        written = await b.draw(c, r.getrandbits(4), cull, last, gap=r.choice([0, 0, 0, 1, 4]), reset_in=reset_in)
        drawn += bool(written)
        front += bool(written) and area2(c) > 0
        back += bool(written) and area2(c) < 0
        off += not written
    assert min(drawn, front, back, off, b.resets["draw"]) > 0 and (not SMALL or min(b.resets.values()) > 0), "vacuous pass: a case never happened"
    dut._log.info(f"PASS - {b.checks} checks performed ({n + 1} triangles: {front} front, {back} back, {off} with no "
                  f"pixels, {b.pixels} pixels written, resets {b.resets})")


@cocotb.test()
async def shared_edges(dut):
    """On top of the checks on every clock, the design's own writes are compared. A triangle cut into three around an inner point, and a
    rectangle cut along its diagonal: together the parts must write each pixel of the whole exactly once."""
    b = Bench(dut, 3)
    await b.start()
    r = b.rng
    once = pairs = 0
    seen = []

    async def monitor():
        while True:
            await FallingEdge(dut.clk_i)
            if int(dut.wr_en_o.value):
                seen.append(int(dut.wr_addr_o.value))

    async def writes(parts):
        seen.clear()
        for part in parts:
            order = r.sample(range(3), 3)                          # any corner first, any winding
            await b.draw([part[i] for i in order])
        await FallingEdge(dut.clk_i)
        return sorted(seen)

    cocotb.start_soon(monitor())
    wanted = 400 if SMALL else 12
    while pairs < wanted:
        a, q, c = [tuple(r.randrange(size) * 16 + r.choice([8, 8, 0, 3]) for size in (W, H)) for _ in range(3)]
        t = sorted((r.random(), r.random()))
        w = t[0], t[1] - t[0], 1 - t[1]
        p = tuple(round(sum(k * v[i] for k, v in zip(w, (a, q, c)))) for i in (0, 1))
        side = np.sign(area2([a, q, c]))
        parts = [[a, q, p], [q, c, p], [c, a, p]]
        if side == 0 or any(np.sign(area2(s)) == -side for s in parts):
            continue                                               # rounding put the inner point outside
        whole = await writes([[a, q, c]])
        got = await writes(parts)
        assert got == whole, f"{a} {q} {c} around {p}: parts wrote {len(got)} pixels, whole {len(whole)}"
        once += len(whole)

        x0, x1 = sorted(r.sample(range(W), 2))
        y0, y1 = sorted(r.sample(range(H), 2))
        k = [(16 * x + 8, 16 * y + 8) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        s = r.randrange(2)                                         # either diagonal, all edges through pixel centers
        got = await writes([[k[s], k[s + 1], k[s + 2]], [k[s], k[s + 2], k[(s + 3) % 4]]])
        exp = [y * W + x for y in range(y0, y1) for x in range(x0, x1)]
        assert got == exp, f"rectangle {x0},{y0} to {x1},{y1}: {len(got)} writes, expected {len(exp)} pixels once each"
        once += len(exp)
        pairs += 1
    assert once > 0
    dut._log.info(f"PASS - {b.checks} checks performed, and {once} pixels written exactly once ({pairs} triangles in three parts, {pairs} rectangles in two)")
