# fpga-gpu

A small 3D graphics pipeline for the Digilent Cmod A7-35T (`xc7a35tcpg236-1`), in progress.

**Working in simulation:** the matrix engine, a triangle rasterizer and the VGA video path. A demo that draws
one triangle through the rasterizer and the video path meets timing in Vivado but has not run on the board yet.

**Planned:** vertex transforms on the matrix engine, and a RISC-V soft core running
an original game in C.

The design lives in [docs/](docs/README.md); progress is in [docs/status.md](docs/status.md).

## Built so far

| Block | What it is | Verification |
|---|---|---|
| `mac`, `pe`, `systolic_array` | N x N output-stationary signed MAC array | SV testbench, cocotb vs Python and NumPy, formal no-overflow proof |
| `ctrl`, `skew_feeder` | tile FSM and operand skew with zero padding | cocotb vs cycle-contract and delay-line models, random resets |
| `tile_engine` | one start, K operand steps in, C = A x B out, tiles back to back | cocotb vs NumPy at 5 sizes including N = 4, DW = 16, K = 4 (the transform size) |
| `rasterizer` | exact integer edge functions, 1/16 pixel corners, top-left fill rule, one pixel tested per clock | cocotb vs an exact model on every clock, formal proof of no write outside the picture |
| `video` | double-buffered 320 x 240 framebuffer, 16-color palette, VGA 640 x 480 scanout, swap at vertical blanking | cocotb vs a Python model: every pin on every clock |

The array comes from [tensor-mac](https://github.com/JaiminKadiwal/tensor-mac) and is re-verified here.

## Planned pipeline

```
 RISC-V + C firmware --> transform (4x4 matrix x 4 vertices per tile on tile_engine)
                     --> perspective divide --> triangle rasterizer
                     --> framebuffer (BRAM, 2 x 320x240, 4 bpp) --> palette --> VGA 640x480
```

## Quick start

Tools: Icarus Verilog, Verilator, Yosys, SymbiYosys, z3, Python 3 with `requirements.txt`.

```bash
pip install -r requirements.txt
make            # lint + SV testbench + every cocotb run + formal proof
```

## Layout

```
rtl/      files.f (compile order)  pkg/  tensor/  raster/  video/  platform/   (geom/, cpu/ to come)
boards/   cmod_a7/                 board top, pins, Vivado build
tb/  dv/  formal/                  testbench, cocotb tests, formal jobs
docs/                              spec, arch, interfaces, decisions, questions, verification, status
```

## License

MIT
