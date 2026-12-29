# fpga-gpu

A small 3D graphics pipeline for the Digilent Cmod A7-35T (`xc7a35tcpg236-1`), in progress.

**Working in simulation:** a RISC-V CPU runs compiled C that turns a cube and draws it through the whole graphics pipeline, from 3D
vertices to the VGA pins. The complete design meets timing in Vivado at 25.175 MHz with 3,308 LUTs, 20 DSPs and 29.5 block RAMs. It has not
run on the board yet.

**Planned:** an original game in C.

The design lives in [docs/](docs/README.md); progress is in [docs/status.md](docs/status.md).

## Built so far

| Block | What it is | Verification |
|---|---|---|
| `mac`, `pe`, `systolic_array` | N x N output-stationary signed MAC array | SV testbench, cocotb vs Python and NumPy, formal no-overflow proof |
| `ctrl`, `skew_feeder` | tile FSM and operand skew with zero padding | cocotb vs cycle-contract and delay-line models, random resets |
| `tile_engine` | one start, K operand steps in, C = A x B out, tiles back to back | cocotb vs NumPy at 5 sizes including N = 4, DW = 16, K = 4 (the transform size) |
| `geometry` | 4 x 4 matrix x vertices on the tile engine, exact long division by w, 256-corner memory, triangles by corner number | cocotb vs exact models on every clock, formal proofs of the ordering rules and, at a small width, of the divide |
| `rasterizer` | exact integer edge functions, 1/16 pixel corners, top-left fill rule, one pixel tested per clock | cocotb vs an exact model on every clock, formal proof of no write outside the picture |
| `video` | double-buffered 320 x 240 framebuffer, 16-color palette, VGA 640 x 480 scanout, swap at vertical blanking | cocotb vs a Python model: every pin on every clock |
| `cpu_system` | PicoRV32 with 32 KB of RAM, a bus that does every access exactly once, a 1,024-word queue to the geometry unit, UART, counters, buttons | cocotb vs the register map on every clock, a C self-test on the real core, formal proofs that no access is repeated and no word lost |
| `gpu` + `fw/` | everything together, with a small C graphics library | the compiled program runs in simulation; every VGA pin on every clock vs a Python model |

The array comes from [tensor-mac](https://github.com/JaiminKadiwal/tensor-mac) and is re-verified here.

## Pipeline

```
 RISC-V + C firmware --> queue --> transform (4x4 matrix x 4 vertices per tile on tile_engine)
                     --> perspective divide --> corner memory --> triangle rasterizer
                     --> framebuffer (BRAM, 2 x 320x240, 4 bpp) --> palette --> VGA 640x480
```

## Quick start

Tools: Icarus Verilog, Verilator, Yosys, SymbiYosys, z3, Python 3 with `requirements.txt`.

```bash
pip install -r requirements.txt
make            # lint + SV testbench + every cocotb run + formal proof
make firmware   # only after changing the C code: needs GCC for RISC-V (docs/firmware.md)
```

## Layout

```
rtl/      files.f (compile order)  pkg/  tensor/  geom/  raster/  video/  cpu/  platform/  top/
fw/       lib/  cube/  selftest/   C library and programs, with their compiled hex files
boards/   cmod_a7/                 board top, demos, pins, Vivado build
tb/  dv/  formal/                  testbench, cocotb tests, formal jobs
docs/                              spec, arch, interfaces, decisions, questions, verification, status
```

## Third-party code

[PicoRV32](https://github.com/YosysHQ/picorv32), the RISC-V core, by Claire Xenia Wolf, under the ISC license. An unchanged copy is in
[third_party/picorv32](third_party/picorv32/README.md).

## License

MIT, except `third_party/`
