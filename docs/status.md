# Status

## Built and verified

| Block | Files | Verification |
|---|---|---|
| Tensor core package | `rtl/pkg/tmac_pkg.sv` | used by every tensor block and the Python models |
| MAC, PE, array | `rtl/tensor/mac.sv`, `pe.sv`, `systolic_array.sv` | SV TB, cocotb, formal no-overflow proof |
| Tile control | `rtl/tensor/ctrl.sv`, `skew_feeder.sv` | cocotb vs contract and delay-line models, 3 and 2 sizes |
| Tile engine | `rtl/tensor/tile_engine.sv` | cocotb vs NumPy, 5 sizes incl. N=4 DW=16 K=4 (the transform size) |
| Video path | `rtl/video/` | cocotb vs a pixel model, every pin on every clock, 640 x 480 and a small screen |
| Rasterizer | `rtl/raster/` | cocotb vs an exact model, every output on every clock; formal: no write outside the picture or during a swap |
| Geometry: transform, divide, corner memory | `rtl/geom/` | cocotb vs exact models, every output on every clock; formal: order rules, and the divide for every input at a small width |
| CPU system: PicoRV32, bus, RAM, queue, registers, UART, buttons | `rtl/cpu/`, `rtl/platform/buttons.sv`, `third_party/picorv32/` | cocotb vs the register map on every clock, and a self-test in C on the real core; formal: every access done once, no word lost in the queue |
| Whole GPU with C firmware | `rtl/top/gpu.sv`, `fw/`, `boards/cmod_a7/gpu_top.sv` | cocotb: the compiled cube program, three frames at the VGA pins and a whole turn of matrices vs a model; Vivado build meets timing, **not yet run on the board** |
| Board demo without the CPU: a turning cube | `boards/cmod_a7/`, `rtl/platform/clock_gen.sv` | cocotb: three frames at the VGA pins and eight more pictures vs a model; Vivado build meets timing, **not yet run on the board** |

Numbers in [verification.md](verification.md).

## Next

1. **Game**: in C, on `fw/lib` ([firmware.md](firmware.md)). A space flyer through living crystals: rules decided (D042 to D047), looks, ships and menu next.

**Open, parked 2026-12-28 (no cable):** `video_demo` has never run on the board. Still to do: program it, see the test
pattern on the monitor, then the turning cube (hold BTN0). After it `gpu_top`: the cube from C, and its text over UART.

Waiting on review: T005 to T008, T010 and T011 (Q9).
