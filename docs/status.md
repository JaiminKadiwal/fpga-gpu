# Status

## Built and verified

| Block | Files | Verification |
|---|---|---|
| Tensor core package | `rtl/pkg/tmac_pkg.sv` | used by every tensor block and the Python models |
| MAC, PE, array | `rtl/tensor/mac.sv`, `pe.sv`, `systolic_array.sv` | SV TB, cocotb, formal no-overflow proof |
| Tile control | `rtl/tensor/ctrl.sv`, `skew_feeder.sv` | cocotb vs contract and delay-line models, 3 and 2 sizes |
| Tile engine | `rtl/tensor/tile_engine.sv` | cocotb vs NumPy, 4 sizes incl. N=4 DW=16 K=4 (the transform size) |

Numbers in [verification.md](verification.md).

## Next

1. **Video**: answer Q1 to Q5 in [questions.md](questions.md), then `rtl/video/` (VGA timing,
   framebuffer, palette, scanout) and the wiring. First result on a monitor: a test pattern.
2. **Transform unit**: Q6, Q7, then a wrapper around `tile_engine` with the fixed-point shift.
3. **CPU and firmware**: Q8, then C running on the board, printing over UART.
4. **Perspective divide and rasterizer**: questions to be written.
5. **Game**: in C, plus a Vivado utilization and timing report.

Waiting on review: T005 to T011 (Q9).
