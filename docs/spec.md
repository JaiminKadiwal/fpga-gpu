# Requirements

Each requirement is testable and names how it is checked. Status: **Met** (verified, see
[verification.md](verification.md)), **Open** (not built yet), **Proposed** (waiting on a question in
[questions.md](questions.md)).

## System

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| S1 | Runs on the Digilent Cmod A7-35T (`xc7a35tcpg236-1`) within 20,800 LUTs, 90 DSPs, 50 BRAM36 | Vivado utilization report | Open |
| S2 | Drives a VGA monitor at 640 x 480, 60 Hz | monitor locks; scope on hsync/vsync | Open |
| S3 | Shows an original game whose logic runs as C firmware on a soft CPU | on the board | Open |
| S4 | Draws flat-shaded triangles transformed by a 4 x 4 matrix with perspective | framebuffer vs a C reference renderer | Open |
| S5 | Every RTL block has a self-checking regression against a separate model, run by `make` | `make` | Met for the tensor core |
| S6 | Open-source simulation and formal flow; Vivado only for synthesis and the board | `make` runs without Vivado | Met |

## Tensor core (`tile_engine`)

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| T1 | C = A x B exactly for signed DW-bit A (N x K), B (K x N), any N >= 1, K >= 1 | `test_tile_engine` at N/DW/K = 2/8/8, 1/8/3, 2/8/1, 3/8/4, 4/16/4 | Met |
| T2 | Accumulator never overflows: `ACC_W = 2DW + ceil(log2 K)`, at least 2DW + 1 | formal proof `formal/mac.sby` | Met (DW = 8, K = 8) |
| T3 | `done_o` exactly `2(N-1) + K + 2` cycles after the cycle `start_i` is taken, for one cycle | `test_ctrl`, `test_tile_engine` | Met |
| T4 | `c_o` holds the finished tile from `done_o` until the next accepted start | `test_tile_engine` | Met |
| T5 | `start_i` ignored while `busy_o` = 1 | `test_ctrl`, `test_tile_engine` | Met |
| T6 | Tiles run back to back with no reset between them | `test_tile_engine` (300 tiles, 0 to 2 idle cycles apart) | Met |
| T7 | `load_o` high for exactly K cycles per tile, starting in the start cycle; operand ports ignored when it is low | `test_tile_engine` | Met |
| T8 | Sync active-high `rst_i` returns to idle with zeroed registers from any state | `test_ctrl`, `test_skew_feeder`, `test_mac`, `test_pe`, `test_tile_engine` (resets mid-tile) | Met |
| T9 | N, DW, K per instance; derived widths can't be set by hand | `tmac_pkg` functions as `localparam`s | Met |

## Transform unit, video, rasterizer, CPU, firmware

Requirements are written when each block's questions are answered. Proposed numbers so far
(two 320 x 240 framebuffers at 4 bits per pixel, Q8.8 vertices) are in [decisions.md](decisions.md) and
[questions.md](questions.md).
