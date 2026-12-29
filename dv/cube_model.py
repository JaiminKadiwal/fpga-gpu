"""What fw/cube must send for one picture, worked out from the motion and the number formats in docs/firmware.md, in Python, and
what a test needs to read it at the geometry unit's ports."""
import math

import numpy as np
from cocotb.triggers import RisingEdge

from geometry_model import corner, signed, transform
from raster_model import area2, coverage

BACKGROUND = 9
CUBE = [(x, y, z) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
SCREEN_MATRIX = [[4096, 0, 0, 0], [0, 4096, 0, 0], None, [0, 0, 0, 256]]

SINE = [round(4096 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
sine = lambda a: SINE[a % 256]
cosine = lambda a: SINE[(a + 64) % 256]
near = lambda v, bits: math.floor(v / (1 << bits) + 0.5)       # exact here: the products stay far below 2^53


def rotation(axis, angle):
    s, c = sine(angle), cosine(angle)
    i, j = (axis + 1) % 3, (axis + 2) % 3
    m = [[4096 * (r == k) for k in range(3)] for r in range(3)]
    m[i][i] = m[j][j] = c
    m[i][j], m[j][i] = -s, s
    return m


def turned(m, by):
    return [[near(sum(by[r][n] * m[n][k] for n in range(3)), 12) for k in range(3)] for r in range(3)]


def matrix(angle):
    """The cube's matrix: turn by 2 x angle around x, then by angle around y, 4 units in front of the camera, projected."""
    x, y, z = turned(turned(rotation(0, 0), rotation(0, 2 * angle)), rotation(1, angle))
    x, y, z = x + [0], y + [0], z + [4 * 256]
    zoom = round(120 / math.tan(math.radians(30)) / 256 * 65536)
    return [[near(zoom * a + 160 * 256 * c, 16) for a, c in zip(x, z)],
            [near(zoom * b + 120 * 256 * c, 16) for b, c in zip(y, z)],
            None, z]


async def watch(dut, block, valid_side, ready_side, log):
    """Everything the geometry unit takes, in order. The sides are the port endings: i, o at geometry and o, i at cpu_system."""
    port = lambda name, side: getattr(block, f"{name}_{side}")
    ports = [(p, port(f"{p}_valid", valid_side), port(f"{p}_ready", ready_side)) for p in ("mat", "vtx", "tri")]
    value = lambda name: int(port(name, valid_side).value)
    while True:
        await RisingEdge(dut.clk_i)
        if int(dut.rst_i.value):
            continue
        for p, valid, ready in ports:
            if not (int(valid.value) and int(ready.value)):
                continue
            if p == "mat":
                log.append((p, value("mat_row"), value("mat_col"), signed(value("mat_data"))))
            elif p == "vtx":
                v = value("vtx")
                log.append((p, value("vtx_num"), *(signed(v >> 16 * i & 0xFFFF) for i in range(3))))
            else:
                n = value("tri_num")
                log.append((p, (n & 255, n >> 8 & 255, n >> 16), value("tri_color"), value("tri_cull"), value("tri_last")))


def frames(log):
    """The log cut after every triangle with `last`."""
    out = [[]]
    for item in log:
        out[-1].append(item)
        if item[0] == "tri" and item[4]:
            out.append([])
    return out[:-1]


def split(frame):
    """One frame's writes as (matrix, vertices, triangles) for each matrix it uses."""
    parts, entries = [], None
    for i, item in enumerate(frame):
        if item[0] == "mat":
            if i == 0 or frame[i - 1][0] != "mat":
                parts.append(([[0] * 4 for _ in range(4)], {}, []))
                entries = parts[-1][0]
            entries[item[1]][item[2]] = item[3]
        elif item[0] == "vtx":
            parts[-1][1][item[1]] = item[2:]
        else:
            parts[-1][2].append(item[1:])
    return parts


def picture(frame):
    """The picture of color numbers a frame's writes stand for."""
    out = np.zeros((240, 320), dtype=int)
    for matrix, vertices, triangles in split(frame):
        corners = {n: corner(*transform(matrix, v)) for n, v in vertices.items()}
        for nums, color, cull, _ in triangles:
            t = [corners[n] for n in nums] if set(nums) <= set(corners) else None
            if t and area2(t) > 0:
                out[coverage(t, 320, 240)] = color
    return out


def faces(frame):
    """The cube's triangles in a frame, as sent."""
    return split(frame)[1][2]


def check_frame(frame, angle):
    """The background, then the cube at this angle, then the end of the frame. Returns the number of checks."""
    background, cube = split(frame)
    assert [background[0][r] for r in (0, 1, 3)] == [SCREEN_MATRIX[r] for r in (0, 1, 3)], "background matrix"
    assert [corner(*transform(background[0], v)) for v in background[1].values()] == [(0, 0), (640 * 16, 0), (0, 480 * 16)]
    assert background[2] == [(tuple(background[1]), BACKGROUND, 1, 0)]
    exp = matrix(angle)
    assert [cube[0][r] for r in (0, 1, 3)] == [exp[r] for r in (0, 1, 3)], f"angle {angle}: matrix {cube[0]}, exp {exp}"
    assert cube[1] == {n: tuple(256 * c for c in p) for n, p in enumerate(CUBE)}
    *faces, end = cube[2]
    assert len(faces) == 12 and all(t[2] == 1 and t[3] == 0 for t in faces) and end[3] == 1 and len(set(end[0])) == 1
    return 12 + 3 + 1 + 12 + 8 + 13             # entries and vertices and triangles compared
