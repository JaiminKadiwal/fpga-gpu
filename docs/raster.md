# Rasterizer

Turns triangles into pixel writes for the back picture. Decisions D014 to D022. Ports are in [interfaces.md](interfaces.md#rasterizer).

```
              in_valid, in_ready
 triangle ---------------------------> [ control: state machine ] <--> swap_req, swap_ack
 x, y [3]  --> [ tri_setup ]                |  start, step
 color         area, back face, box,        v
 cull          3 edge values  ------> [ pixel_walker ] --> wr_en, wr_addr, wr_data --> framebuffer
 last                                  1 pixel per clock
```

| File | Does |
|---|---|
| `rtl/raster/tri_setup.sv` | from the corners: draw or skip, the box to visit, and each edge's first value and steps |
| `rtl/raster/pixel_walker.sv` | visits the box row by row, one pixel per clock, and writes the inside ones |
| `rtl/raster/rasterizer.sv` | takes triangles, runs the two blocks above, does the swap handshake |

## Math

Corners are signed Q12.4 (D016), so one pixel is 16 steps and pixel x is tested at 16x + 8. y points down.

- **Area x 2** = (x1 - x0)(y2 - y0) - (y1 - y0)(x2 - x0). Positive: clockwise, the front. Negative: the back, skipped if
  `cull` is set, otherwise drawn with every edge reversed. 0: skipped.
- **Edge** from corner a to corner b, dx = xb - xa, dy = yb - ya: E = dx (py - ya) - dy (px - xa). Inside is E >= 0 for
  all three.
- **Top-left rule** (D017): an edge is left when dy < 0, and a flat top when dy = 0 and dx > 0. Every other edge has 1
  subtracted from its E. A shared edge runs in opposite directions in its two triangles, so exactly one of them owns
  the zeros.
- **Steps**: one pixel right adds -16 dy, one row down adds 16 dx.
- **Box**: the pixels whose centers lie between the smallest and largest corner, then cut to the screen (D019): first =
  (min + 7) >> 4, last = (max - 8) >> 4. If first > last, there is nothing to visit.

| Value | Bits, signed | Why |
|---|---|---|
| dx, dy, px - xa, py - ya | 17 | difference of two 16-bit numbers |
| edge step | 21 | 17, times 16 |
| area, E | 33 | at most 65,535 x 65,535 < 2^32 (D016). It holds because every tested center is inside the corners' box |

## Timing

A triangle is taken at the end of clock t, where `in_valid` and `in_ready` are both high.

| Clock | What happens |
|---|---|
| t | corners, color, `cull` and `last` are stored |
| t + 1 | area and box are computed |
| t + 2 | skip, or compute edge 0 |
| t + 3, t + 4 | edges 1 and 2 |
| t + 5 | the first pixel is tested, and written in the same clock if it is inside |
| t + 4 + P | the last of the P pixels in the box |
| t + 5 + P | `in_ready` is high again |

- A triangle costs **5 + P clocks**, a skipped one **3** (`in_ready` high again at t + 3). There is no gap between rows.
- One pair of multipliers is shared by the area and the three edges, which is why setup takes 4 clocks. The area is
  edge 0 evaluated at corner 2, so it needs no logic of its own.
- With `last` set, `swap_req` rises where `in_ready` would have, also for a skipped triangle. The rasterizer holds it
  until `swap_ack` rises, lowers it, waits for `swap_ack` to fall, and then raises `in_ready`, 3 clocks after
  `swap_ack` rose. No pixel is written during any of this.
- Reset drops the triangle in progress and returns to waiting. Pixels already written stay in the framebuffer.

## Frame budget

| | Clocks |
|---|---|
| One frame | 420,000 |
| Screen-covering triangle (D020) | 76,805 |
| Left for the scene | 343,195 |
| Setup of 300 triangles | 1,500 |
| Average box for each of the 300 | about 1,139 pixels, 34 x 34 |

A frame that takes longer shows the old picture for one more refresh.

## Demo

`boards/cmod_a7/triangle_demo.sv` sends the same two triangles every frame: the background (D020) in color 9, then a
yellow one with corners (160.5, 20.25), (290, 200.75) and (40.125, 170), with `last` set. It holds the rasterizer and the whole
video path, so everything except the clock is simulated. The board top now shows the cube
([geometry.md](geometry.md#the-cube)), so this demo is a test only. `make cocotb` saves the frame it shows as
`sim/triangle.png`.
