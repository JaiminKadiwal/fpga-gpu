"""Reference model of the rasterizer, written from docs/raster.md with exact integers. It asks every pixel of the
screen on its own: no bounding box, no steps from pixel to pixel, no subtracted 1.
Top-left rule as geometry: move the pixel center right and down by an infinitely small amount, down far less than
right. A center on a left edge or a flat top edge then falls inside, on any other edge outside."""
import numpy as np


def area2(c):
    (x0, y0), (x1, y1), (x2, y2) = c
    return (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)


def skipped(c, cull):
    return area2(c) == 0 or (area2(c) < 0 and bool(cull))


def coverage(c, w, h):
    """Boolean h x w array: the pixels this triangle covers, whichever way it winds. Corners in 1/16 pixel."""
    py, px = np.mgrid[0:h, 0:w].astype(np.int64) * 16 + 8
    side = np.sign(area2(c))
    inside = np.full((h, w), side != 0)
    for (xa, ya), (xb, yb) in ((c[0], c[1]), (c[1], c[2]), (c[2], c[0])):
        value = side * ((xb - xa) * (py - ya) - (yb - ya) * (px - xa))
        right, down = side * (ya - yb), side * (xb - xa)       # change of value for a move right / down
        inside &= (value > 0) | ((value == 0) & ((right > 0) | ((right == 0) & (down > 0))))
    return inside


def box(c, w, h):
    """Screen pixels, row by row, whose center is between the smallest and largest corner in x and in y."""
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    cols = [i for i in range(w) if min(xs) <= 16 * i + 8 <= max(xs)]
    rows = [j for j in range(h) if min(ys) <= 16 * j + 8 <= max(ys)]
    return [(i, j) for j in rows for i in cols]
