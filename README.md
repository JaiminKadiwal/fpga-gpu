# fpga-gpu

A small 3D graphics pipeline for the Artix-7 (Digilent Cmod A7-35T, `xc7a35tcpg236-1`): a vertex
transform unit built on a systolic MAC array, a triangle rasterizer, a 320x240 framebuffer with VGA
scanout, and a RISC-V soft core running C firmware.

Work in progress. Only the blocks below exist and are verified so far.

## Current state

| Block | What it is | Verification |
|---|---|---|
| `mac` | signed DW x DW multiply + accumulator, sync clear and enable | SV testbench, cocotb vs Python model, formal no-overflow proof |
| `pe` | output-stationary processing element | cocotb vs reference model |
| `systolic_array` | N x N grid of PEs, C = A x B | cocotb vs NumPy |

These three blocks come from [tensor-mac](https://github.com/JaiminKadiwal/tensor-mac), re-verified here.

## Planned pipeline

```
 RISC-V + C firmware --> transform unit (4x4 matrix x vertex, on the MAC array)
                     --> perspective divide --> triangle rasterizer
                     --> framebuffer (BRAM, 320x240, 8 bpp) --> palette --> VGA 640x480
```

## Quick start

Tools: Icarus Verilog, Verilator, Yosys, SymbiYosys, z3, Python 3 with `requirements.txt`.

```bash
pip install -r requirements.txt
make            # lint + SV testbench + cocotb regressions + formal proof
```

## License

MIT
