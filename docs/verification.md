# Verification

Every block is checked against a model written separately from the RTL, with a printed check count
(a pass with 0 checks fails). `make` reproduces the results table. The broken versions further down
were applied by hand and are not part of `make`.

## Results

| Block | How | Sizes (N/DW/K) | Result |
|---|---|---|---|
| `mac` | SV testbench: signed corners, accumulate over K, clear while enabled | -/8/8 | 18 checks |
| `mac` | cocotb, constrained random vs a Python model | -/8/8 | 10,000 checks, 0 mismatches |
| `mac` | formal: accumulator never overflows for up to K non-zero products per clear, with any number of zero products around them (shadow accumulator + magnitude-vs-depth invariant); a cover shows the worst-case sum is reachable | -/8/8 | proven, k-induction |
| `pe` | cocotb vs a two-chain model (MAC contract + relay contract) | -/8/8 | 10,000 checks |
| `systolic_array` | cocotb, hand-skewed tiles vs NumPy, random pauses with junk on the ports, clear or reset between tiles | 2/8/8, 3/8/4 | 2,500 and 5,000 checks |
| `ctrl` | cocotb, random starts (also while busy) and resets vs a contract model, 5 outputs every cycle | 2/-/8, 1/-/3, 3/-/4 | 25,000 checks each |
| `skew_feeder` | cocotb, random enable/load/data/reset vs per-lane delay models | 2/8/-, 4/16/- | 10,000 and 20,000 checks |
| `tile_engine` | cocotb, 300 tiles vs NumPy with 0 to 2 idle cycles between them, the largest and smallest possible sums, junk on ports when not loading, starts while busy, result hold, exact latency, 15 resets mid-tile | 2/8/8, 1/8/3, 2/8/1, 3/8/4, 4/16/4 | 6,007 / 3,000 / 3,934 / 6,949 / 9,637 checks |
| `vga_timing` | cocotb, all 6 outputs every clock vs the frame table, random resets | 32 x 24 screen, 8 whole frames | 86,400 checks |
| `framebuffer` | cocotb, random writes, reads and swaps vs two Python dictionaries, 2,417 writes past the end | 320 x 240, 16 x 12 | 20,000 checks each |
| `swap_ctrl` | cocotb, random requests, vblanks and resets vs the four-step handshake | | 20,000 checks |
| `palette` | cocotb, random writes, reads and resets vs a list | | 5,000 checks |
| `video` | cocotb, pins, `vblank_start` and `swap_ack` every clock vs a pixel model; pictures drawn in random order while the other is shown, palette, pattern switch and resets at random | 32 x 24 screen, 120 frames of clocks | 719,232 checks |
| `video` | cocotb, one whole frame of test pattern and one of a random picture: every pixel, hsync, vsync and `vblank_start` | 640 x 480 | 3,360,004 checks |
| `rasterizer` | cocotb, all outputs every clock vs an exact model and the cycle table: cases worked out by hand, the largest corners, random triangles (tiny, slivers, both windings, zero area, partly and fully off screen), random gaps and swap delays, resets while drawing, during the request and after the swap | 32 x 24 (4,000 random triangles), 320 x 240 (60) | 2,313,089 and 4,761,991 checks |
| `rasterizer` | cocotb, shared edges: triangles cut into three and rectangles cut in two write each pixel exactly once | 32 x 24 (400 of each), 320 x 240 (12 of each) | 58,765 and 178,797 pixels, plus 1,118,716 and 2,844,498 checks on every clock |
| `rasterizer` | formal: no write outside the picture, no write or new triangle during a swap, request held until acknowledged, waiting after any reset; covers reach a write to the last pixel and a whole swap | 320 x 240 (covers 8 x 4) | proven, k-induction |
| `vertex_transform` | cocotb, every output on every clock vs a model of the order and timing rules: random vertices, matrix entries, flushes, stalls and resets, groups of 1 to 4; the largest and smallest sums the inputs can make | | 329,273 checks |
| `persp_divide` | cocotb, every clock and result bit vs exact fractions: both ends of the range, one step inside and outside, W from its lowest to its highest value, resets at random clocks | 34 bits | 365,939 checks |
| `persp_divide` | formal: result and "can be drawn" flag match their definition for every input | 6 bits | proven, k-induction |
| `tri_assembly` | cocotb, every output on every clock vs a dictionary of corners: dropped triangles, dropped ones with `last`, stalls, resets | | 176,993 checks |
| `geometry` | cocotb, 500 whole frames vs exact models, objects in front of, around and behind the camera, gaps, stalls, 55 resets mid-frame; the clock table for 1, 2, 3, 4, 8 and 40 vertices | | 194,479 checks |
| `geometry` | formal: no matrix change or new vertex while the engine loads, results never overwritten, no corner write while a triangle reads, a triangle on offer doesn't change, `last` never lost. The matrix engine is replaced by its timing contract with open results | | proven, k-induction |
| `cube_demo` | cocotb, three frames in a row at the VGA pins, each the next picture; the stored matrices vs the cube turned in floating point, largest corner error 0.085 pixels | 640 x 480 | 3,784,096 checks |
| `cube_demo` | cocotb, pictures in the framebuffer far apart in the loop, all 6 faces seen in each run | `FRAME_STEP` 51, 113 | 4 pictures, 311,296 checks each |
| `triangle_demo` | cocotb, one whole frame at the VGA pins, from the triangle's corners to the colors | 640 x 480 | 1,260,000 checks |
| `cpu_bus` | cocotb, every output on every clock vs the register map: every register read and written, all byte patterns, unmapped addresses and near misses, full FIFOs, accesses back to back, resets mid-access | | 968,600 checks, 47,582 accesses |
| `cpu_bus` | formal: every access is done exactly once and then answered, by one block, and only a write to a full FIFO waits | | proven, k-induction |
| `cpu_ram` | cocotb, random byte, halfword and word accesses vs a Python dictionary; the starting contents vs the hex file | 32 KB | 10,866 checks |
| `gpu_queue` | cocotb, every output on every clock vs a list: random writes and stalls, full and empty, resets; the two-clock delay and one word per clock | 1,024 and 8 words | 390,613 and 391,251 checks |
| `gpu_queue` | formal: no word lost, repeated, changed or overtaken, an offer is held until taken | 8 words | proven, k-induction |
| `sys_regs`, `fifo` | cocotb, every output on every clock vs counters and a list, resets; the counters wrap around at 2^32 | FIFO of 64 and 5 | 80,000 checks; 55,683 and 53,751 |
| `uart_tx` | cocotb, the line on every clock vs the frame format, back to back, resets mid-byte | 219 and 16 clocks per bit | 87,600 and 32,000 checks |
| `uart_rx` | cocotb, a sender up to 3% fast or slow (1.5% at 16), noise, bytes without a stop bit, resets mid-byte | 219 and 16 clocks per bit | 80 and 300 cases |
| `buttons` | cocotb, bouncing presses vs a list of reads | 2 and 8 buttons, 20 clocks between reads | 8,000 checks each |
| `cpu_system` | cocotb, `fw/selftest` on the real core: memory, arithmetic, clocks per instruction, startup code, poses and their limits, registers, 1,300 triangles into the queue of 1,024, 120 characters into the UART, two keys; 11 runs, 5 of them cut off by a reset (a write waiting for the full queue or the full UART FIFO, a received byte not read yet, and random moments); 70 bytes into a receive FIFO of 64 | 16 clocks per bit | 9,915 and 64 checks |
| `cpu_system` | cocotb, `fw/cube`: 292 frames of everything sent to the geometry unit; matrices and vertices vs a Python model, the triangles equal in every frame and checked as a picture in every 8th, all 6 faces; one frame ahead and no more; pause by button and key | 16 clocks per bit | 2,856,498 checks |
| `gpu` | cocotb, the compiled `fw/cube` on the whole design: three refreshes in a row at the VGA pins, each the next picture, the writes behind them and the printed text. The matrix model vs the cube turned in floating point for all 256 angles: largest corner error 0.096 pixels, at most 154,416 of 420,000 clocks to draw | 640 x 480 | 3,780,199 and 4,352 checks |

The model in `dv/raster_model.py` asks every pixel of the screen on its own, with no bounding box and no steps, and
applies the top-left rule by moving the pixel center an infinitely small amount instead of subtracting 1.

The geometry models in `dv/geometry_model.py` use Python integers and fractions: no long division, no added 8 W. `cube_demo` saves its pictures as
`sim/cube_<matrix>.png`. `cube_feeder` has no test of its own; the `cube_demo` runs cover it.

The register map in `dv/cpu_model.py` is typed in from [cpu.md](cpu.md) and not shared with the RTL or the C header. `dv/cube_model.py` computes the
cube's matrices from the formats in [firmware.md](firmware.md). `test_gpu` saves what it sees at the pins as `sim/gpu_<picture>.png`. PicoRV32 itself has no
block test here: the programs run on it are its test. The random tests of the CPU system use seed 1; `SEED=2 make cocotb` tries another.

`test_pattern` and `scanout` have no test of their own; the two `video` runs cover them. The video models are in
`dv/video_model.py` and follow [video.md](video.md).

The model for `ctrl` counts cycles since the start, from the table in
[tensor_core.md](tensor_core.md), and never looks at the RTL's states.

## Do the tests have teeth?

Deliberately broken RTL, each run against the test that should catch it:

| Mutant | Caught by | How it failed |
|---|---|---|
| `mac`: clear/enable priority swapped | `test_mac` | mismatch |
| `mac`: `signed` removed | `test_mac` | mismatch on negative operands |
| `mac`: accumulate feedback deleted | `test_mac` | mismatch |
| `mac`: clear keeps the product in flight | `test_mac` | accumulator not 0 after clear |
| `mac`: product register ignores the enable | `test_mac` | mismatch after a pause |
| `mac`: product register bypassed | `test_mac` | product one cycle early |
| `mac`: ACC_W one bit narrower | formal | counterexample: eight (-128) x (-128) |
| `mac`: sum wraps one bit early | `test_tile_engine`, also at 4/16/4 | largest sum comes out negative (`test_mac` misses it: random operands never reach that sum) |
| `pe`: relays ignore reset | `test_pe`, `test_tile_engine` | relay not 0 after reset; wrong C in the tile after a reset mid-tile |
| `systolic_array`: enable ignored | `test_systolic_array` | wrong C after a pause (`test_tile_engine` misses it: the engine never pauses mid-tile) |
| `systolic_array`: clear ignored | `test_systolic_array`, `test_tile_engine` | old result added to the next tile |
| `ctrl`: clear for all of IDLE (the first draft) | `test_ctrl`, `test_tile_engine` | result not held while idle |
| `ctrl`: N = 1 skips DRAIN | `test_ctrl` N=1 | `en_o` low one cycle early |
| `ctrl`: tile one cycle too short | `test_ctrl`, `test_tile_engine` | `en_o` low, `done_o` high one cycle early |
| `ctrl`: no `load_o` with the start | `test_ctrl`, `test_tile_engine` | step 0 not taken |
| `ctrl`: `load_o` one cycle too long | `test_ctrl`, `test_tile_engine` | test tried to load a (K+1)th step |
| `skew_feeder`: every lane delayed 1 more cycle | `test_skew_feeder`, `test_tile_engine` | wrong C |
| `ctrl`: ignores reset while busy | `test_ctrl`, `test_tile_engine` | still busy after a reset mid-tile |
| `ctrl`: counter not cleared when a start follows done directly | `test_ctrl`, `test_tile_engine` | wrong load window |
| `skew_feeder`: ignores reset | `test_skew_feeder`, `test_tile_engine` | lane not 0 after reset; wrong C in the tile after a reset mid-tile |
| `skew_feeder`: no zero padding | `test_skew_feeder`, `test_tile_engine` | wrong C (operands fed twice) |
| engine: feeders not enabled in the start cycle | `test_tile_engine` | wrong C (step 0 lost) |
| `vga_timing`: line one clock short; frame one line short; hsync one pixel late; vsync one line long; `vblank_start` one line early | `test_vga_timing`, `test_video` | position, sync or pulse wrong |
| `vga_timing`: a second `vblank_start` in the frame (640 x 480) | `test_video` | pulse on the wrong clock |
| `framebuffer`: writes go to the picture on screen; no address limit | `test_framebuffer`, `test_video` | wrong pixel |
| `framebuffer`: limit one too high; read ignores its enable | `test_framebuffer` (`test_video` misses both) | wrong pixel; value not held |
| `swap_ctrl`: swaps on every vblank of a held request; doesn't wait for vblank; ack stays up | `test_swap_ctrl`, `test_video` | wrong `front` or `ack` |
| `palette`: two default colors swapped; reset keeps written colors | `test_palette`, `test_video` | wrong color |
| `test_pattern`: right border missing; rows swapped | `test_video` | wrong color |
| `scanout`: hsync one clock early; no black outside the picture; row not doubled; pattern switch not delayed | `test_video` | wrong pins |
| `scanout`: address one bit too narrow | `test_video` at 640 x 480 | wrong pixels in the lower part of the picture |
| `tri_setup`, fill rule: zero always inside; never inside; flat top edge forgotten; bottom instead of top; right instead of left | `test_rasterizer` | extra or missing pixels on an edge |
| `tri_setup`, signs: back edges not reversed; cull skips the front; cull ignored; step right negated | `test_rasterizer` | wrong pixels, or drawn when it should be skipped |
| `tri_setup`: zero area or empty box not skipped | `test_rasterizer` | wrong clock count; the empty box also fails the formal proof |
| `tri_setup`, box: first or last pixel on the limit missed; one pixel too many; not cut at the left, top or right; bottom limit one too high | `test_rasterizer` | wrong pixels or clock count; left, right and bottom also run against the formal proof, which fails |
| `tri_setup`, widths: edge value 32 bits; corner or point difference 16 bits; step 20 bits; box sum 16 bits | `test_rasterizer`, directed cases at the ends of the range | wrong pixels. The random triangles miss the 32-bit edge value and the 16-bit box sum |
| `pixel_walker`: third edge ignored; row start not advanced; stops after one row; next row one pixel late; address not moved at a row end | `test_rasterizer` | wrong pixel or address |
| `rasterizer`, start-up: edge counter not cleared; reset ignored while drawing, during a request or after the swap; state not reset | `test_rasterizer` | wrong edges; not ready after a reset (also fails the formal proof); unknown outputs |
| `rasterizer`: color not stored; ready while drawing; `last` lost on a skipped triangle; request not held; doesn't wait for ack to drop | `test_rasterizer` | wrong color or handshake; the last two also fail the formal proof |
| `vertex_transform`, order: matrix taken while vertices wait, or while the engine is busy; vertex taken into a closed group; start over results not handed out; no flush by a matrix entry, or by a triangle; `empty` ignores the engine, or the results | `test_vertex_transform`; `test_geometry` misses the matrix entry during a busy engine and `empty` without the results, which do no harm there | wrong ready or `empty`, wrong sums, or stuck. Taking a matrix entry while vertices wait, the closed group and the overwritten results also fail the formal proof |
| `vertex_transform`, data: 4th value 1; W from row 2; numbers from the next group; 4 results for every group; lane not cleared; group closed at 3; sums cut to 32 bits | `test_vertex_transform`, `test_geometry` (misses the 32 bits: only the directed largest sums reach them) | wrong sums, numbers or clock |
| `vertex_transform`: step, lane or matrix kept in a reset | `test_vertex_transform` | wrong ready, vertex or sums after a reset |
| `persp_divide`: one bit short; 8 not taken off; no low or no high limit; y limit ignored; X unsigned; remainder not subtracted; divisor not stored; count kept in a reset | `test_persp_divide`, formal | wrong result, flag or clock |
| `persp_divide`: high limit one step too far, low limit one step short | `test_persp_divide`, formal (`test_geometry` misses both) | wrong flag on the exact limit |
| `persp_divide`: number not stored; `busy` drops one clock early | `test_persp_divide`, `test_geometry` | wrong number; triangle taken too early |
| `tri_assembly`: `last` lost on a dropped triangle; corner 2 not checked; corners swapped; corner read twice; only 128 corners; bad corners sent on; cull not stored; a last triangle left out before it is read; doesn't wait for the corners; offer not held; reset ignored | `test_tri_assembly`, `test_geometry` | wrong triangle or clock; the first and the last four also fail the formal proof |
| `geometry`: triangles don't wait for the divider | `test_geometry`, formal | corner read before it is written |
| `cube_feeder`: frame stands still; no cull; `last` one triangle early; one triangle wound the wrong way; matrix entries one late; no background | `test_cube_demo` | wrong pixels |
| `swap_ctrl`: acknowledges but never swaps | `test_cube_demo` | wrong picture at the pins |
| `cpu_bus`: accepts again while `ready` is high; accepts during a reset; never answers a bad access | `test_cpu_bus`, formal | done twice or at the wrong time, or no answer |
| `cpu_bus`: ignores a full queue, or a full UART FIFO | `test_cpu_bus`, formal, `test_cpu_system` | the program gets past a full queue; text missing |
| `cpu_bus`: reading the program waits for a full queue; a read of a queue register counts as a write | `test_cpu_bus`, formal | wrong ready |
| `cpu_bus`: byte writes reach the registers; map one word too long; palette readable; any write clears `ERROR`; empty UART reads 0; RAM twice as large | `test_cpu_bus` (`test_cpu_system` also sees the byte writes and the empty UART) | wrong block, or wrong data |
| `gpu_queue`: one word too many; shows a word before it is written; reads the old pointer | `test_gpu_queue`, formal | wrong ready, word lost or repeated |
| `gpu_queue`: one word fewer; vertex not held; row and column swapped; x and y overwritten; not emptied by a reset | `test_gpu_queue` | wrong ready or data |
| `sys_regs`: a picture counted on every clock of the acknowledge | `test_sys_regs`, `test_cpu_system` | wrong count |
| `sys_regs`: clearing `ERROR` beats a new error | `test_sys_regs` | flag lost |
| `cpu_ram`: halfword writes one byte; lane 3 follows lane 2 | `test_cpu_ram` | wrong word |
| `uart_tx`: no stop bit; a bit one clock short | `test_uart_tx` | wrong line |
| `uart_rx`: a line that stays low is a new start; noise is a start; stop bit not checked; sampled at the edge of the bit | `test_uart_rx` | byte lost or invented. The first was a real bug, found by this test |
| `fifo`: accepts when full | `test_fifo`, `test_cpu_system` | wrong count |
| `buttons`: one read is enough | `test_buttons` | bounce gets through |
| `cpu_system`: no divider in the core; received bytes stay in the FIFO | `test_cpu_system` | the program stops; the same key twice |
| `cpu_system`: palette entry from the wrong bits. `gpu`: refreshes not connected | `test_gpu` | wrong background; count stays 0 |
| firmware: never waits for the swap, or waits for its own picture; turns rounded down, or the other way; variables not set again at a reset | `test_cpu_system` | wrong number of words waiting, wrong matrix, self-test fails |
| firmware: other triangles from the second frame on; far objects not refused | `test_cpu_system` | differs from frame 0; self-test fails |
| firmware: one triangle wound the wrong way | `test_gpu` | hole in the cube |

In the reset mutants of `pe`, `ctrl`, `skew_feeder` and the geometry blocks the registers also start at 0, so the failure comes from the missing reset and not
from unknown values at power-up.

## Board build

Cmod A7-35T, Vivado 2026.1, by `boards/cmod_a7/build.tcl`. **Not yet run on the board.**

| Build | Setup slack | LUTs | Registers | BRAM36 | DSP |
|---|---|---|---|---|---|
| `gpu_top`: the GPU with its CPU, routed, 25.175 MHz (39.7 ns) | 19.5 ns (hold 0.037 ns) | 3,308 | 2,741 | 29.5 of 50 | 20 of 90 |
| `video_demo` with the stored cube, routed, 25.175 MHz | 19.6 ns (hold 0.046 ns) | 1,621 | 1,267 | 22.5 of 50 | 16 of 90 |
| `geometry` alone, synthesis only | | 771 | 1,104 | 0.5 | 12 |
| `rasterizer` alone, synthesis only | | 905 | 477 | 0 | 4 |

In `video_demo`, `cube_feeder` takes 2 of the BRAM36, the framebuffer 20 and the corner memory half of one. The engine's 4 multipliers for the unused matrix
row are removed, which leaves 12 of 16. The rasterizer's RTL has two multipliers. Vivado spends the other DSPs on a second copy of one product and on a subtraction.

`clock_gen` uses the Xilinx MMCM and is only checked by this build, not in simulation.

## How to run

```bash
make                    # lint, SV testbench, every cocotb run, formal
make cocotb             # just the cocotb runs listed in COCOTB_RUNS
make firmware           # compile the C programs again (needs GCC for RISC-V, see firmware.md)
vivado -mode batch -source boards/cmod_a7/build.tcl    # writes build/gpu_top/gpu_top.bit; -tclargs video_demo for the other
cd dv && MODULE=test_tile_engine TOPLEVEL=tile_engine PARAMS=N=3,K=4 python sim.py
cd dv && MODULE=test_cpu_system TOPLEVEL=cpu_system PARAMS=CLKS_PER_BIT=16,FILE=fw/selftest/selftest.hex python sim.py
```

`PARAMS` sets the RTL parameters (through `dv/sim.py`) and the Python model's sizes (through
`dv/tmac_model.py`) from the same string, so the two can't disagree. `test_mac` and `test_pe` are the exception: they are fixed at DW = 8, K = 8.
