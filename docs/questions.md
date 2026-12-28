# Open design questions

Each question lists the options, what each costs, and a recommendation. When answered, the
answer and its reasoning move to [decisions.md](decisions.md) and the question is marked with the
decision number. Ordered by what blocks the next piece of work.

## Video (next to build)

### Q1: Framebuffer size and color depth

| Option | Memory | BRAM36 | Look |
|---|---|---|---|
| A. 320 x 240, 8 bits per pixel through a 256-color palette | 76,800 B | 19 | each pixel shown 2 x 2 on 640 x 480; 256 colors chosen by firmware |
| B. 320 x 240, 4 bits per pixel, 16-color palette | 38,400 B | 10 (two buffers: 20) | same resolution, 16 colors; leaves room for a second buffer (Q2) |
| C. 160 x 120, 12 bits per pixel direct color | 28,800 B | 10 | 4 x 4 blocks on screen, 4,096 colors, no palette |
| D. No framebuffer: draw each pixel as it is scanned out (like VGA Pong) | 0 | 0 | only works for a few objects per line; triangles from a CPU don't fit |

BRAM36 counts are from Vivado 2026.1 synthesis. The 10 and 19 need the RTL to split the memory into banks;
written as one plain array, Vivado takes 12 and 24. Two 4-bit buffers in one array take 20 as they are.

Recommendation: **B, together with Q2-C**. The two questions share one memory budget: A looks better in a
still picture, but two A buffers leave 2 of 50 blocks spare. The cost of B is shading: 16 colors for the whole
scene, for example a few base colors with 3 to 4 shades each. Firmware can change the palette, so the 16
can differ per level. C makes triangle edges very blocky.

*Answer:* **B** (2026-12-28), decision [D009](decisions.md).

### Q2: Tearing: what does the screen show while a frame is being drawn?

| Option | Cost | Effect |
|---|---|---|
| A. One buffer, firmware only draws during vertical blanking | 0 extra BRAM | does not fit at 1 pixel per clock: blanking is 45 lines x 800 = 36,000 pixel clocks (1.4 ms) and clearing 320 x 240 alone takes 76,800 |
| B. One buffer, draw any time | 0 | visible tearing when objects move |
| C. Two buffers, swap at vertical blanking | second buffer: 19 more BRAM36 with Q1-A (38 total), 10 with Q1-B (20 total) | no tearing at any drawing speed. With palette, CPU RAM and the divide table: 48 of 50 with Q1-A, 29 of 50 with Q1-B |

Recommendation: **C with Q1-B**. Drawing gets the whole frame, 800 x 525 = 420,000 clocks. Clearing takes
76,800 of them, which leaves 343,200, enough to cover the screen about 4 times. A frame that takes longer
shows the old picture for one more refresh instead of tearing. A could only work by clearing several pixels per
clock through a wider memory, and all drawing would still have to fit in what is left of the 1.4 ms.

*Answer:* **C** (2026-12-28), decision [D010](decisions.md).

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

Contract in [video.md](video.md): scanout reads the framebuffer again for every screen pixel (no line
buffer, because the read port is otherwise idle), pixels reach the pins 2 clocks after the timing counter, and
the swap uses a request and acknowledge handshake.

*Answer:* approved (2026-12-28), decision [D013](decisions.md).

## Clocks

### Q5: One clock or two?

| Option | Effect |
|---|---|
| A. Everything on the 25.175 MHz pixel clock (like VGA Pong) | no clock crossings; transform 7.7 M vertices/s and fill 25 M pixels/s are still 64x and 5x what 60 fps needs; CPU at 25 MHz |
| B. 25.175 MHz for scanout, ~100 MHz for CPU, transform and raster | 4x faster drawing and CPU; the dual-port framebuffer is the crossing for pixels, `vblank` needs a 2-flop synchronizer, timing closure at 100 MHz is real work |

Recommendation: **A**. The margins say speed isn't the limit yet; one clock removes a whole class of
bugs. Switch to B only if the CPU or fill rate measures too slow.

*Answer:* **A** (2026-12-28), decision [D011](decisions.md).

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

Recommendation: **A** to get firmware running; C later as its own project if time allows. To be confirmed
when the CPU work starts.

*Answer:*

## Tensor core review

### Q9: Review the tile control decisions T005 to T011

Made while building `ctrl` and `skew_feeder` (2026-12-10): clear on start (T005), delay line per
lane (T006), `load_o` (T007), zero padding instead of a per-tile reset (T008), N = 1 skip (T009,
since replaced by T012), packed ports (T010), one compile list (T011). Each needs a yes, or a change. Reasoning in
[decisions.md](decisions.md#tensor-core) and [tensor_core.md](tensor_core.md).

*Answer:*
