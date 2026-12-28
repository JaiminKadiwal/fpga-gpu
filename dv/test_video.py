"""video: the VGA pins on every clock against the model of docs/video.md.
random_drawing (small screen): a drawing side that writes pictures in random order, partly redraws them, tries
addresses past the end and swaps, while the palette, the test pattern switch and reset change at random.
full_frames (640 x 480): one frame of test pattern while a picture is written, a swap, one frame of that picture."""
import random

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from video_model import DEFAULT_PALETTE, SIZES, Screen, params

P = params(SIZES)
screen = Screen(P)
FULL = P["H_ACTIVE"] == 640
FB_W, PIXELS = screen.w // 2, (screen.w // 2) * (screen.h // 2)


async def start(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    for s in (dut.pattern_i, dut.wr_en_i, dut.wr_addr_i, dut.wr_data_i, dut.swap_req_i,
              dut.pal_wr_en_i, dut.pal_wr_idx_i, dut.pal_wr_rgb_i):
        s.value = 0
    dut.rst_i.value = 1
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0


def drawing_side(rng, stats):
    """Generator: gets swap_ack, gives (write or None, swap_req) for this clock. Follows the handshake rules."""
    ack = yield None, 0
    picture = 0
    while True:
        todo = [(a, rng.randrange(16)) for a in range(PIXELS)]
        rng.shuffle(todo)
        if picture >= 2:                                   # both pictures known: redraw only a part
            todo = todo[:rng.randrange(PIXELS)]
        todo += [(rng.randrange(PIXELS, 2**17), rng.randrange(16)) for _ in range(20)]
        while todo:
            ack = yield (todo.pop() if rng.random() < 0.9 else None), 0
        while not ack:
            ack = yield None, 1
        for _ in range(rng.choice([0, 3, 2 * screen.frame])):   # sometimes hold the request past a vblank
            ack = yield None, 1
        while ack:
            ack = yield None, 0
        for _ in range(rng.randrange(screen.frame)):       # start the next picture anywhere in the frame
            ack = yield None, 0
        picture += 1
        stats["swaps"] += 1


@cocotb.test(skip=FULL)
async def random_drawing(dut):
    rng = random.Random(5)
    await start(dut)
    stats = dict(swaps=0)
    pics = [[None] * PIXELS, [None] * PIXELS]              # None = never written, not checked
    front = ack = n = 0
    palette = list(DEFAULT_PALETTE)
    drawing = drawing_side(rng, stats)
    next(drawing)
    stage, pins = (0, 0, 1, 1), (0, 1, 1)                  # (color number, visible, hs, vs), (rgb, hs, vs)
    pattern = checks = from_memory = resets = 0
    busy_writes = [0, 0]                                   # writes while picture 0 / 1 is being shown
    for cycle in range(120 * screen.frame):
        x, y, visible, hs, vs, vblank = screen.at(n)
        got = (int(dut.vga_hsync_n_o.value), int(dut.vga_vsync_n_o.value), int(dut.swap_ack_o.value),
               int(dut.vblank_start_o.value))
        exp = (pins[1], pins[2], ack, vblank)
        assert got == exp, f"cycle {cycle} x {x} y {y}: hs, vs, ack, vblank got {got} exp {exp}"
        checks += 4
        if pins[0] is not None:
            rgb = int(dut.vga_rgb_o.value)
            assert rgb == pins[0], f"cycle {cycle}, 2 clocks after x {x - 2} y {y}: got {rgb:03x} exp {pins[0]:03x}"
            checks += 1

        # inputs for the coming clock edge
        rst = int(rng.random() < 1 / (30 * screen.frame))
        pattern ^= int(rng.random() < 1 / (2 * screen.frame))
        write, req = drawing.send(ack)
        pal = (rng.randrange(16), rng.randrange(4096)) if rng.random() < 0.005 else None
        dut.rst_i.value, dut.pattern_i.value, dut.swap_req_i.value = rst, pattern, req
        dut.wr_en_i.value, dut.pal_wr_en_i.value = int(write is not None), int(pal is not None)
        if write:
            dut.wr_addr_i.value, dut.wr_data_i.value = write
        if pal:
            dut.pal_wr_idx_i.value, dut.pal_wr_rgb_i.value = pal

        # model: what that edge does
        color, was_visible = stage[0], stage[1]
        pins = ((None if color is None else palette[color]) if was_visible else 0, stage[2], stage[3])
        if visible and not pattern:
            color = pics[front][(y // 2) * FB_W + x // 2]
            from_memory += color is not None
        else:
            color = screen.pattern(x, y) if visible else 0
        stage = (color, visible, hs, vs)
        if write and write[0] < PIXELS:
            pics[1 - front][write[0]] = write[1]
            busy_writes[front] += visible
        if pal:
            palette[pal[0]] = pal[1]
        if req and vblank and not ack:
            front, ack = 1 - front, 1
        elif not req:
            ack = 0
        n += 1
        if rst:
            n = front = ack = 0
            palette = list(DEFAULT_PALETTE)
            stage, pins = (0, 0, 1, 1), (0, 1, 1)
            drawing = drawing_side(rng, stats)
            next(drawing)
            resets += 1
        await FallingEdge(dut.clk_i)
    assert stats["swaps"] > 10 and from_memory > 1000 and resets > 0, f"vacuous pass: {stats} {from_memory} {resets}"
    assert min(busy_writes) > 100, f"drawing while the other picture is shown is not covered: {busy_writes}"
    dut._log.info(f"PASS - {checks} checks performed ({stats['swaps']} swaps, {resets} resets, "
                  f"{from_memory} pixels from memory, {sum(busy_writes)} writes during display)")


@cocotb.test(skip=not FULL)
async def full_frames(dut):
    picture = np.random.default_rng(6).integers(0, 16, PIXELS)
    data = [int(v) for v in picture]
    await start(dut)
    dut.pattern_i.value = 1
    n_clocks = 2 * screen.frame
    vblank = screen.h * screen.line                        # swap here, then show the memory
    rgb_o, hs_o, vs_o = dut.vga_rgb_o, dut.vga_hsync_n_o, dut.vga_vsync_n_o
    got = np.zeros((n_clocks, 3), dtype=np.int32)
    dut.wr_en_i.value = 1
    pulses = []                                            # clocks with vblank_start_o high
    for n in range(n_clocks + 2):
        if n >= 2:                                         # pins show the position of 2 clocks ago
            got[n - 2] = int(rgb_o.value), int(hs_o.value), int(vs_o.value)
        if int(dut.vblank_start_o.value):
            pulses.append(n)
        if n < PIXELS:
            dut.wr_addr_i.value = n
            dut.wr_data_i.value = data[n]
        elif n == PIXELS:
            dut.wr_en_i.value = 0
            dut.swap_req_i.value = 1
        elif n == vblank:
            assert int(dut.swap_ack_o.value) == 0
        elif n == vblank + 1:
            assert int(dut.swap_ack_o.value) == 1
            dut.swap_req_i.value = 0
            dut.pattern_i.value = 0
        await FallingEdge(dut.clk_i)

    assert pulses == [vblank, vblank + screen.frame], f"vblank_start_o high on clocks {pulses}"
    x, y = np.meshgrid(np.arange(screen.line), np.arange(screen.lines))
    visible = (x < screen.w) & (y < screen.h)
    colors = np.array(DEFAULT_PALETTE)
    bars = np.array([[screen.pattern(a, b) for a in range(screen.line)] for b in range(screen.lines)])
    stored = picture[np.minimum((y // 2) * FB_W + x // 2, PIXELS - 1)]
    hs, vs = ~np.isin(x, screen.hs), ~np.isin(y, screen.vs)
    exp = np.concatenate([np.stack([np.where(visible, colors[idx], 0), hs, vs], axis=-1).reshape(-1, 3)
                          for idx in (bars, stored)])
    wrong = np.argwhere(got != exp)
    if len(wrong):
        n, what = wrong[0]
        assert False, (f"{len(wrong)} wrong values, first: frame {n // screen.frame} x, y, ... {screen.at(int(n))} "
                       f"{('rgb', 'hsync_n', 'vsync_n')[what]} got {got[n, what]:#x} exp {exp[n, what]:#x}")
    dut._log.info(f"PASS - {got.size + n_clocks + 4} checks performed (2 frames of {screen.line} x {screen.lines})")
