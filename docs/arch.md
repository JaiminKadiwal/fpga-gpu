# Architecture

A small 3D graphics pipeline on one Artix-7: a soft CPU runs the game in C and feeds triangles to
fixed-function hardware, which transforms, rasterizes and displays them. Blocks marked *(open)*
depend on questions in [questions.md](questions.md).

## Pipeline

```
 buttons --> [ CPU (RISC-V soft core) + C firmware ]          game logic, scene, sorting (open: Q3, Q6)
                     |  memory-mapped registers / commands (open: Q7)
                     v
             [ transform unit ]   4 x 4 matrix x 4 vertices per tile on tile_engine (N=4, K=4)
                     |            vertex format open: Q4
                     v
             [ perspective divide ]   x/w, y/w -> screen pixels
                     |
                     v
             [ triangle rasterizer ]  edge functions, flat shading, 1 pixel per clock
                     |  pixel writes
                     v
             [ framebuffer, dual-port BRAM ]   320 x 240, 8 bits per pixel (open: Q1, Q2)
                     |  pixel reads
                     v
             [ palette ] -> [ VGA scanout 640 x 480 @ 60 Hz, each pixel shown 2 x 2 ] --> monitor
```

Built and verified today: the tensor core (`tile_engine` and everything under it). See
[status.md](status.md).

## Clocks *(open: Q5)*

The board has a 12 MHz oscillator. VGA 640 x 480 @ 60 Hz needs a 25.175 MHz pixel clock from the
MMCM. Whether the rest of the design shares that clock or runs faster on its own is Q5.

## Throughput needed vs available

| Stage | Needed for 60 fps | Available | Margin |
|---|---|---|---|
| Transform | 2,000 vertices x 60 = 120 k/s | 4 vertices per 12 cycles: 8.3 M/s at 25 MHz, 33 M/s at 100 MHz | 70x to 275x |
| Fill (rasterizer) | 320 x 240 x 60 = 4.6 M pixels/s (one full-screen overdraw) | 1 pixel/clock: 25 M/s at 25 MHz | 5x at 25 MHz |
| Scanout | 640 x 480 x 60 (pixel clock) | fixed by VGA | exact |

## Memory budget (BRAM36 blocks, 36 Kb each, 50 on the chip)

| Use | Size | BRAM36 | Notes |
|---|---|---|---|
| Framebuffer 320 x 240 x 8 bit | 600 Kb | 19 | 76,800 bytes / 4,096 per block, rounded up |
| Palette 256 x 12 bit | 3 Kb | 1 | |
| CPU program + data, 32 KB | 256 Kb | 8 | size open with Q6 |
| Reciprocal table for divide | | 1 | |
| **Total so far** | | **~29 of 50** | a 16-bit depth buffer alone needs 76,800 x 16 bit: 38 blocks at 2,048 x 16 each, see Q3 |

## Resource budget (estimates, checked against Vivado later)

| Block | LUTs | DSPs | BRAM36 |
|---|---|---|---|
| RISC-V CPU + bus + UART | 2,000 to 3,500 | 4 | 8 |
| Transform unit (`tile_engine` N=4, DW=16) + wrapper | 500 to 1,500 | 16 | 0 |
| Perspective divide | ~300 | 2 | 1 |
| Rasterizer | 2,000 to 4,000 | 6 to 9 | 0 |
| Framebuffer, palette, VGA | ~400 | 0 | 20 |
| **Total** | **~6 k to 11 k of 20.8 k** | **~30 of 90** | **~29 of 50** |

## Folder layout

| Folder | Holds | State |
|---|---|---|
| `rtl/pkg/` | shared packages: formulas, types, config constants | `tmac_pkg.sv` |
| `rtl/tensor/` | matrix engine: `mac`, `pe`, `systolic_array`, `ctrl`, `skew_feeder`, `tile_engine` | built |
| `rtl/video/` | VGA timing, framebuffer, palette, scanout | next |
| `rtl/geom/` | transform wrapper, perspective divide | later |
| `rtl/raster/` | triangle setup, edge walker, pixel writer | later |
| `rtl/cpu/` | soft core, bus, memory-mapped registers | later |
| `rtl/platform/` | clocking (MMCM), reset sync, button sync and debounce | later |
| `rtl/top/` | `gpu_top`: everything wired to the pins | later |
| `rtl/files.f` | compile order, packages first | |
| `fw/` | C firmware and its build | later |
| `constr/` | Cmod A7 pin and clock constraints (`.xdc`) | later |
| `scripts/` | Vivado build script | later |
| `tb/`, `dv/`, `formal/` | SV testbench, cocotb tests, formal jobs | |
| `docs/` | this design | |

A folder is created when its first file is.
