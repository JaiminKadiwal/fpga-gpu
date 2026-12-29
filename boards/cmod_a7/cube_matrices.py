"""Writes cube_matrices.hex: one Q4.12 matrix per frame, 256 frames of 16 entries, row by row. Run it after changing the
view or the motion. The format is in docs/geometry.md: rows 0 and 1 hold the zoom and the screen center divided by 256, and
column 3 is divided by 16."""
import math
from pathlib import Path

FRAMES = 256
DISTANCE = 4                                    # cube center to camera; its half size is 1
FOCUS = 120 / math.tan(math.radians(30))        # pixels: 60 degrees over 240 rows


def matrix(frame):
    """Turn around x twice per loop and then around y once, move away from the camera, project."""
    turn = 2 * math.pi * frame / FRAMES
    cx, sx, cy, sy = math.cos(2 * turn), math.sin(2 * turn), math.cos(turn), math.sin(turn)
    x = [cy, sy * sx, sy * cx, 0]
    y = [0, cx, -sx, 0]
    z = [-sy, cy * sx, cy * cx, DISTANCE / 16]
    rows = [[(FOCUS * a + 160 * c) / 256 for a, c in zip(x, z)],
            [(FOCUS * b + 120 * c) / 256 for b, c in zip(y, z)],
            [0, 0, 0, 0],
            z]
    entries = [[round(v * 4096) for v in row] for row in rows]
    assert all(-32768 <= v <= 32767 for row in entries for v in row), f"frame {frame}: an entry does not fit Q4.12"
    return entries


if __name__ == "__main__":
    lines = [f"{v & 0xFFFF:04x}" for frame in range(FRAMES) for row in matrix(frame) for v in row]
    Path(__file__).with_name("cube_matrices.hex").write_text("\n".join(lines) + "\n", newline="\n")
