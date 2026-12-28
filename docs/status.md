# Status

## Built and verified

| Block | Files | Verification |
|---|---|---|
| Tensor core package | `rtl/pkg/tmac_pkg.sv` | used by every tensor block and the Python models |
| MAC, PE, array | `rtl/tensor/mac.sv`, `pe.sv`, `systolic_array.sv` | SV TB, cocotb, formal no-overflow proof |
| Tile control | `rtl/tensor/ctrl.sv`, `skew_feeder.sv` | cocotb vs contract and delay-line models, 3 and 2 sizes |
| Tile engine | `rtl/tensor/tile_engine.sv` | cocotb vs NumPy, 5 sizes incl. N=4 DW=16 K=4 (the transform size) |
| Video path | `rtl/video/` | cocotb vs a pixel model, every pin on every clock, 640 x 480 and a small screen |
| Board demo | `boards/cmod_a7/`, `rtl/platform/clock_gen.sv` | cocotb for the drawing part; Vivado build meets timing, **not yet run on the board** |

Numbers in [verification.md](verification.md).

## Next

1. **Rasterizer**: one fixed triangle on the screen. Q3, plus questions to be written.
2. **Transform and perspective divide**: Q6, Q7, then a rotating cube.
3. **CPU system**: Q8 (PicoRV32 recommended, to be confirmed then), C on the board, printing over UART.
4. **Game**: in C, plus a Vivado utilization and timing report.

**Open, parked 2026-12-28 (no cable):** `video_demo` has never run on the board. Still to do: program it, see the test
pattern on the monitor, then the framebuffer (hold BTN0).

Waiting on review: T005 to T008, T010 and T011 (Q9).
