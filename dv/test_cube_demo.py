"""cube_demo: the turning cube through the whole pipeline. The first pictures are compared pixel by pixel with a picture drawn by
the Python models, on every clock at the VGA pins at FRAME_STEP = 1, and in the framebuffer at larger steps, which show
all six faces. Saves the pictures the design made as sim/cube_<matrix>.png."""
import math
import sys
from pathlib import Path

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

from geometry_model import corner, signed, transform
from raster_model import area2, box, coverage, skipped
from video_model import DEFAULT_PALETTE, SIZES, Screen, frame_pins, params, save_png

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "boards" / "cmod_a7"))
import cube_matrices  # noqa: E402

STEP = params(dict(FRAME_STEP=1))["FRAME_STEP"]
W, H = 320, 240
BACKGROUND = 9
CUBE = [(x, y, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
FACES = {(0, -1): 5, (0, 1): 8, (1, -1): 11, (1, 1): 12, (2, -1): 13, (2, 1): 14}     # (axis, side): color
screen = Screen(SIZES)
PALETTE = np.array(DEFAULT_PALETTE)


def stored_matrices():
    words = [signed(int(w, 16)) for w in (ROOT / "boards/cmod_a7/cube_matrices.hex").read_text().split()]
    return [[words[f * 16 + 4 * r:f * 16 + 4 * r + 4] for r in range(4)] for f in range(256)]


def outward(axis, side):
    """The face's corners in order around it, clockwise on the screen (y down) when it is seen from outside."""
    u, v = (axis + 1) % 3, (axis + 2) % 3
    ring = []
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        p = [0, 0, 0]
        p[axis], p[u], p[v] = side, a, b
        ring.append(CUBE.index(tuple(p)))
    # y is down and z points away, so clockwise on the screen turns around an axis that points away from the viewer: into
    # the cube. This ring turns around +axis, which is inward when side is -1.
    ring = ring if side < 0 else ring[::-1]
    first = ring.index(min(ring))               # cut from the lowest number, as cube_feeder does: same clock count
    return ring[first:] + ring[:first]


def draw(matrix):
    """The picture of color numbers, and the colors of the faces that show. The faces are cut along either diagonal: same pixels."""
    corners = [corner(*transform(matrix, [256 * c for c in p])) for p in CUBE]
    picture = np.full((H, W), BACKGROUND)
    faces = set()
    for (axis, side), color in FACES.items():
        a, b, c, d = outward(axis, side)
        for t in ((a, b, c), (a, c, d)):
            t = [corners[i] for i in t]
            if area2(t) > 0:
                picture[coverage(t, W, H)] = color
                faces.add(color)
    return picture, faces


async def start(dut):
    cocotb.start_soon(Clock(dut.clk_i, 10, unit="ns").start())
    dut.pattern_i.value = 0
    dut.rst_i.value = 1
    await FallingEdge(dut.clk_i)
    await FallingEdge(dut.clk_i)
    dut.rst_i.value = 0


@cocotb.test()
async def matrices(dut):
    """The stored matrices against the geometry they stand for: each cube corner is turned, moved and projected in floating point."""
    await Timer(1, unit="ns")
    stored = stored_matrices()
    assert stored == [cube_matrices.matrix(f) for f in range(256)], "cube_matrices.hex is not what the script writes"
    checks, worst, clocks, xs, ys = 0, 0, 0, [], []
    for f, m in enumerate(stored):
        drawing = 0                             # clocks the rasterizer needs, docs/raster.md
        corners = [corner(*transform(m, [256 * c for c in p])) for p in CUBE]
        for axis, side in FACES:
            i, j, k, n = outward(axis, side)
            for t in ((i, j, k), (i, k, n)):
                t = [corners[c] for c in t]
                drawing += 3 if skipped(t, 1) else 5 + len(box(t, W, H))
        clocks = max(clocks, drawing)
        a = 2 * math.pi * f / 256
        for point, got in zip(CUBE, corners):
            x, y, z = point
            y, z = y * math.cos(2 * a) - z * math.sin(2 * a), y * math.sin(2 * a) + z * math.cos(2 * a)
            x1, z1 = x * math.cos(a) + z * math.sin(a), z * math.cos(a) - x * math.sin(a) + 4
            focus = 120 * math.sqrt(3)
            exact = 160 + focus * x1 / z1, 120 + focus * y / z1
            worst = max(worst, *(abs(g / 16 - e) for g, e in zip(got, exact)))
            xs, ys = xs + [got[0] / 16], ys + [got[1] / 16]
            checks += 2
    assert worst < 0.5, f"a corner is {worst:.3f} pixels off"
    dut._log.info(f"PASS - {checks} checks performed (largest corner error {worst:.3f} pixels; cube within x {min(xs)} to "
                  f"{max(xs)}, y {min(ys)} to {max(ys)}, at most {clocks} clocks to draw)")


@cocotb.test(skip=STEP != 1)
async def at_the_pins(dut):
    """Three frames in a row on every clock: each must show the next picture, so every refresh swaps."""
    await start(dut)
    rgb, hs, vs = dut.vga_rgb_o, dut.vga_hsync_n_o, dut.vga_vsync_n_o
    # Picture 0 is swapped in at the first vertical blanking, frame 1 shows it. Pins are 2 clocks behind.
    for _ in range(screen.frame + 2):
        await FallingEdge(dut.clk_i)
    checks, shown = 0, []
    for f, matrix in enumerate(stored_matrices()[:3]):
        got = np.zeros((screen.frame, 3), dtype=np.int64)
        for n in range(screen.frame):
            got[n] = int(rgb.value), int(hs.value), int(vs.value)
            await FallingEdge(dut.clk_i)
        got = got.reshape(screen.lines, screen.line, 3)
        save_png(ROOT / "sim" / f"cube_{f:03d}.png", got[:screen.h, :screen.w, 0])
        picture, _ = draw(matrix)
        wrong = np.argwhere(got != frame_pins(screen, PALETTE[picture]))
        assert len(wrong) == 0, f"picture {f}: {len(wrong)} wrong pin values, first at y, x, (rgb, hs, vs) = {wrong[0]}"
        checks += got.size
        shown.append(picture)
    moved = [int((a != b).sum()) for a, b in zip(shown, shown[1:])]
    assert min(moved) > 100, f"pictures too alike to notice a missing swap: {moved}"
    dut._log.info(f"PASS - {checks} checks performed (pixels that change from picture to picture: {moved})")


@cocotb.test(skip=STEP == 1)
async def all_faces(dut):
    """One picture after the other in the framebuffer, read when the pictures swap, far apart in the loop."""
    await start(dut)
    stored, faces, checks = stored_matrices(), set(), 0
    memory = dut.u_video.u_fb.mem
    pictures = 4                                # enough to see every face at the steps the Makefile uses
    for n in range(pictures):
        await RisingEdge(dut.swap_ack)
        await FallingEdge(dut.clk_i)
        assert int(dut.u_video.front.value) == (n + 1) % 2, f"picture {n} did not swap"
        base = W * H * int(dut.u_video.front.value)
        got = np.array([int(memory[base + i].value) for i in range(W * H)]).reshape(H, W)
        f = n * STEP % 256
        save_png(ROOT / "sim" / f"cube_{f:03d}.png", PALETTE[got].repeat(2, axis=0).repeat(2, axis=1))
        picture, visible = draw(stored[f])
        wrong = np.argwhere(got != picture)
        assert len(wrong) == 0, f"matrix {f}: {len(wrong)} wrong pixels, first at y, x = {wrong[0]}"
        faces |= visible
        checks += got.size
    assert faces == set(FACES.values()), f"faces never seen: {set(FACES.values()) - faces}"
    dut._log.info(f"PASS - {checks} checks performed ({pictures} pictures, all {len(faces)} faces seen)")
