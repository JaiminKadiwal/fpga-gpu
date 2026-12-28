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
| `draw_demo` | cocotb, every picture whole, right colors, no write during a swap | 320 x 240, 40 x 24 | 921,634 and 578,046 checks |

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
| `draw_demo`: draws during a request; box turns late; doesn't wait for ack to drop | `test_draw_demo` | write during a swap; wrong picture |

In the three reset mutants the registers also start at 0, so the failure comes from the missing reset and not
from unknown values at power-up.

## Board build

`video_demo` for the Cmod A7-35T, Vivado 2026.1, by `boards/cmod_a7/build.tcl`. **Not yet run on the board.**

| Clock | Setup slack | Hold slack | BRAM36 | DSP |
|---|---|---|---|---|
| 25.175 MHz (39.7 ns) | 29.7 ns | 0.107 ns | 20 of 50 | 0 |

`clock_gen` uses the Xilinx MMCM and is only checked by this build, not in simulation.

## How to run

```bash
make                    # lint, SV testbench, every cocotb run, formal
make cocotb             # just the cocotb runs listed in COCOTB_RUNS
vivado -mode batch -source boards/cmod_a7/build.tcl    # writes build/video_demo.bit
cd dv && MODULE=test_tile_engine TOPLEVEL=tile_engine PARAMS=N=3,K=4 python sim.py
```

`PARAMS` sets the RTL parameters (through `dv/sim.py`) and the Python model's sizes (through
`dv/tmac_model.py`) from the same string, so the two can't disagree. `test_mac` and `test_pe` are the exception: they are fixed at DW = 8, K = 8.
