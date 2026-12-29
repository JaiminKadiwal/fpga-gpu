# Architecture

A small 3D graphics pipeline on one Artix-7: a soft CPU runs the game in C and feeds triangles to
fixed-function hardware, which transforms, rasterizes and displays them.

## Pipeline

```
 buttons --> [ CPU (RISC-V soft core) + C firmware ]          game logic, scene, sorting (D014, D030)
                     |  matrix entries, vertices, triangles (D024, D027), through a queue (D034)
                     v
             [ transform unit ]   4 x 4 matrix x 4 vertices per tile on tile_engine (N=4, K=4)
                     |            matrix Q4.12, vertices Q8.8 (D023)
                     v
             [ perspective divide ]   x/w, y/w -> screen pixels, long division (D025)
                     |
                     v
             [ corner memory ]   256 corners; a triangle names three of them (D027)
                     |
                     v
             [ triangle rasterizer ]  edge functions, flat shading, 1 pixel per clock
                     |  pixel writes
                     v
             [ framebuffer, dual-port BRAM ]   2 x 320 x 240, 4 bits per pixel (D009, D010)
                     |  pixel reads
                     v
             [ palette ] -> [ VGA scanout 640 x 480 @ 60 Hz, each pixel shown 2 x 2 ] --> monitor
```

All of it is built and passes in simulation. The game is not written yet: the program is a turning cube. See [status.md](status.md).

## Clocks

The board has a 12 MHz oscillator. VGA 640 x 480 @ 60 Hz needs a 25.175 MHz pixel clock from the
MMCM. Everything runs on it (D011).

## Throughput needed vs available

| Stage | Needed for 60 fps | Available | Margin |
|---|---|---|---|
| Transform | 2,000 vertices x 60 = 120 k/s | 4 vertices per 13 cycles: 7.7 M/s | 64x |
| Perspective divide | 120 k/s | 17 clocks per vertex: 1.48 M/s | 12x |
| Fill (rasterizer) | 320 x 240 x 60 = 4.6 M pixels/s (one full-screen overdraw) | 1 pixel/clock: 25 M/s at 25 MHz | 5x at 25 MHz |
| Scanout | 640 x 480 x 60 (pixel clock) | fixed by VGA | exact |

## Memory budget (BRAM36 blocks, 36 Kb each, 50 on the chip)

| Use | Size | BRAM36 | Notes |
|---|---|---|---|
| Two framebuffers, 320 x 240 x 4 bit each | 600 Kb | 20 | as one 153,600 x 4 array, from Vivado 2026.1 synthesis (D009, D010) |
| Palette 16 x 12 bit | 192 b | 0 | small enough for LUTs or registers |
| CPU program + data, 32 KB | 256 Kb | 8 | D032 |
| Queue to the geometry unit, 1,024 x 34 bit | 34 Kb | 1 | D034 |
| Corner memory, 256 x 33 bit | 8 Kb | 0.5 | D027 |
| **Total so far** | | **29.5 of 50** | a 16-bit depth buffer alone needs 76,800 x 16 bit: 38 blocks at 2,048 x 16 each (D014) |

## Resources (measured, Vivado 2026.1, `gpu_top` routed)

| Block | LUTs | DSPs | BRAM36 |
|---|---|---|---|
| CPU system: PicoRV32 (1,430), bus, queue, registers, UART, RAM | 1,666 | 4 | 9 |
| Geometry: transform, divide, corner memory | 673 | 12 | 0.5 |
| Rasterizer | 871 | 4 | 0 |
| Framebuffer, palette, VGA | 90 | 0 | 20 |
| Buttons | 8 | 0 | 0 |
| **Total** | **3,308 of 20,800** | **20 of 90** | **29.5 of 50** |

## Folder layout

| Folder | Holds | State |
|---|---|---|
| `rtl/pkg/` | shared packages: formulas, types, config constants | `tmac_pkg.sv` |
| `rtl/tensor/` | matrix engine: `mac`, `pe`, `systolic_array`, `ctrl`, `skew_feeder`, `tile_engine` | built |
| `rtl/video/` | VGA timing, framebuffer, swap, palette, test pattern, scanout | built |
| `rtl/geom/` | `vertex_transform`, `persp_divide`, `tri_assembly`, `geometry` | built |
| `rtl/raster/` | `tri_setup`, `pixel_walker`, `rasterizer` | built |
| `rtl/cpu/` | bus, RAM, queue, registers, UART, `cpu_system` | built |
| `rtl/platform/` | `clock_gen` (MMCM and reset), `buttons` (synchronizer and debounce) | built |
| `rtl/top/` | `gpu`, everything but the clock and the pins | built |
| `third_party/picorv32/` | the RISC-V core, an unchanged copy (D031) | |
| `rtl/files.f` | compile order, packages first | |
| `fw/` | C library, programs and their hex files ([firmware.md](firmware.md)) | cube, self-test |
| `boards/cmod_a7/` | everything tied to the board: top level, pins (`.xdc`), Vivado build script, demos | `gpu_top`, `video_demo` |
| `tb/`, `dv/`, `formal/` | SV testbench, cocotb tests, formal jobs | |
| `docs/` | this design | |

A folder is created when its first file is.
