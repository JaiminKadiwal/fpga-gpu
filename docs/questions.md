# Open design questions

Each question lists the options, what each costs, and a recommendation. When answered, the
answer and its reasoning move to [decisions.md](decisions.md) and the question is marked with the
decision number. Ordered by what blocks the next piece of work.

## Video (next to build)

### Q1: Framebuffer size and color depth

| Option | Memory | BRAM36 | Look |
|---|---|---|---|
| A. 320 x 240, 8 bits per pixel through a 256-color palette | 76,800 B | 19 | each pixel shown 2 x 2 on 640 x 480; 256 colors chosen by firmware |
| B. 320 x 240, 4 bits per pixel, 16-color palette | 38,400 B | 10 | same resolution, 16 colors; leaves room for a second buffer (Q2) |
| C. 160 x 120, 12 bits per pixel direct color | 28,800 B | 10 | 4 x 4 blocks on screen, 4,096 colors, no palette |
| D. No framebuffer: draw each pixel as it is scanned out (like VGA Pong) | 0 | 0 | only works for a few objects per line; triangles from a CPU don't fit |

Recommendation: **A**. 3D needs shading levels per color, which 16 colors starve; 160 x 120 makes
triangle edges very blocky. A costs 19 of 50 blocks, which still fits.

*Answer:*

### Q2: Tearing: what does the screen show while a frame is being drawn?

| Option | Cost | Effect |
|---|---|---|
| A. One buffer, firmware only draws during vertical blanking | 0 extra BRAM | blanking is 45 lines x 800 = 36,000 pixel clocks (1.4 ms): enough to clear and draw a small scene at 1 pixel/clock, not a busy one |
| B. One buffer, draw any time | 0 | visible tearing when objects move |
| C. Two buffers, swap at vertical blanking | second buffer: 19 more BRAM36 with Q1-A (38 total), 10 with Q1-B | no tearing at any drawing speed; with Q1-A that plus palette, CPU RAM and the divide table is 48 of 50 |

Recommendation: **A first**, measure, move to **C with Q1-B** only if scenes don't fit in blanking.

*Answer:*

### Q3: Hidden surfaces: which triangle wins when two overlap?

| Option | Cost | Notes |
|---|---|---|
| A. Painter's algorithm: firmware sorts triangles far to near, hardware just draws in order | CPU time for a sort (a few hundred triangles) | fails only for intersecting or cyclically overlapping triangles |
| B. 16-bit depth buffer | 38 BRAM36: does not fit with a framebuffer | exact per pixel |
| C. 8-bit depth buffer at 160 x 120 | 5 BRAM36 | coarse; z-fighting artifacts |

Recommendation: **A**. B doesn't fit; C's artifacts are worse than painter's failure cases for a
small game.

*Answer:*

### Q4: VGA scanout interface

Proposed contract between scanout and framebuffer: scanout drives `fb_addr` (17 bits, y x 320 + x)
and reads `fb_data` (8 bits) one clock later (BRAM read latency); a `vblank` level tells the drawing
side when it may write (Q2-A). Scanout reads each framebuffer pixel for 2 x 2 screen pixels
(`x = h_count / 2`, `y = v_count / 2`).

Open details: do pixel and line doubling read the BRAM again for every screen pixel, or keep a
320-pixel line buffer and read each row once? Reuse the Pong `vga_timing` design (in VHDL there) as
the reference for the SV version?

*Answer:*

## Clocks

### Q5: One clock or two?

| Option | Effect |
|---|---|
| A. Everything on the 25.175 MHz pixel clock (like VGA Pong) | no clock crossings; transform 8.3 M vertices/s and fill 25 M pixels/s are still 70x and 5x what 60 fps needs; CPU at 25 MHz |
| B. 25.175 MHz for scanout, ~100 MHz for CPU, transform and raster | 4x faster drawing and CPU; the dual-port framebuffer is the crossing for pixels, `vblank` needs a 2-flop synchronizer, timing closure at 100 MHz is real work |

Recommendation: **A**. The margins say speed isn't the limit yet; one clock removes a whole class of
bugs. Switch to B only if the CPU or fill rate measures too slow.

*Answer:*

## Transform unit

### Q6: Vertex and matrix number format (DW = 16)

| Option | Range | Step | Notes |
|---|---|---|---|
| A. Everything Q8.8 | -128 to 127.996 | 1/256 | one format; a rotation entry like cos 30 = 0.866 becomes 222/256 = 0.867, error 0.14% |
| B. Matrix Q2.14, vertices Q10.6 | matrix -2 to 2, vertex -512 to 512 | 1/16,384 and 1/64 | better rotation precision and wider world; product is Q12.20, shift by 14 to get Q10.6 back |

Both give `ACC_W = 34` at K = 4. Recommendation: **A** to start (simplest to debug, error well under a
pixel), B if the world needs coordinates past 127.

*Answer:*

### Q7: How do vertices reach the transform unit?

A. The CPU writes 4 vertices and the matrix into registers and starts a tile. B. The CPU writes a
vertex list into a BRAM buffer and the transform unit streams through it on its own.
Recommendation: **A** first (simple, testable from C), B when vertex counts grow.

*Answer:*

## CPU

### Q8: Which RISC-V core?

| Option | Size | Speed | Notes |
|---|---|---|---|
| A. PicoRV32 | ~1,000 to 2,000 LUTs | ~4 cycles per instruction | one Verilog file, widely used, easy to simulate with Icarus |
| B. VexRiscv | ~1,000 to 2,500 LUTs | ~1 cycle per instruction | generated from SpinalHDL; faster, more setup |
| C. Our own RV32I | unknown | unknown | most resume value, most time; risk to the schedule |

Recommendation: **A** to get firmware running; C later as its own project if time allows.

*Answer:*

## Tensor core review

### Q9: Review the tile control decisions T005 to T011

Made while building `ctrl` and `skew_feeder` (2026-12-10): clear on start (T005), delay line per
lane (T006), `load_o` (T007), zero padding instead of a per-tile reset (T008), N = 1 skip (T009),
packed ports (T010), one compile list (T011). Each needs a yes, or a change. Reasoning in
[decisions.md](decisions.md#tensor-core) and [tensor_core.md](tensor_core.md).

*Answer:*
