"""Reference model of the geometry unit, written from docs/geometry.md with exact integers and fractions."""
import math
from fractions import Fraction


def signed(v, bits=16):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def transform(matrix, vertex):
    """X, Y, W of one vertex. matrix[row][column] in 1/4096, vertex x, y, z in 1/256, 4th value 16."""
    v = list(vertex) + [16 * 256]
    return tuple(sum(matrix[row][k] * v[k] for k in range(4)) for row in (0, 1, 3))


def corner(x, y, w):
    """Screen position in 1/16 pixel, or None if it can't be drawn: w <= 0, or outside -2,048 to 2,048 pixels."""
    if w <= 0:
        return None
    pixels = [Fraction(256 * v, w) for v in (x, y)]
    if any(p < -2048 or p >= 2048 for p in pixels):
        return None
    return tuple(math.floor(p * 16) for p in pixels)


def triangle(corners, last):
    """What the rasterizer gets for three corners: their positions, three equal corners, or None if nothing is sent."""
    if None not in corners:
        return list(corners)
    return [(0, 0)] * 3 if last else None
