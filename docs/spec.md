# Requirements

Each requirement is testable and names how it is checked. Status: **Met** (verified, see
[verification.md](verification.md)), **Open** (not built yet), **Proposed** (waiting on a question in
[questions.md](questions.md)).

## System

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| S1 | Runs on the Digilent Cmod A7-35T (`xc7a35tcpg236-1`) within 20,800 LUTs, 90 DSPs, 50 BRAM36 | Vivado utilization report | Met in Vivado |
| S2 | Drives a VGA monitor at 640 x 480, 60 Hz | monitor locks; scope on hsync/vsync | Open |
| S3 | Shows an original game whose logic runs as C firmware on a soft CPU | on the board | Open |
| S4 | Draws flat-shaded triangles transformed by a 4 x 4 matrix with perspective | `test_cube_demo`: pictures vs a Python model | Met in simulation |
| S5 | Every RTL block has a self-checking regression against a separate model, run by `make` | `make` | Met |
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

## Rasterizer

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| R1 | Writes exactly the covered pixels, by the top-left rule at pixel centers, for any corners in signed Q12.4 | `test_rasterizer` | Met |
| R2 | Triangles that share an edge write each pixel exactly once | `test_rasterizer` (`shared_edges`) | Met |
| R3 | Never writes outside the picture | formal proof `formal/rasterizer.sby` | Met (320 x 240) |
| R4 | 5 + P clocks for a box of P pixels, 3 for a skipped triangle | `test_rasterizer`, every clock | Met |
| R5 | Skips zero-area triangles, and back faces when `cull` is set | `test_rasterizer` | Met |
| R6 | Does the swap handshake after a triangle with `last`; no write and no triangle taken during it | `test_rasterizer`, formal proof | Met |
| R7 | Meets 25.175 MHz on the Cmod A7-35T | Vivado timing report | Met |

## Geometry

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| G1 | X, Y, W are exact for any Q4.12 matrix and Q8.8 vertex | `test_vertex_transform` | Met |
| G2 | Corners are floor(4096 X / W) and floor(4096 Y / W), exactly | `test_persp_divide` at 34 bits; formal proof for every input at 6 bits | Met |
| G3 | A triangle is dropped exactly when a corner has W <= 0 or lies outside the rasterizer's range | `test_persp_divide`, `test_tri_assembly`, `test_geometry` | Met |
| G4 | A dropped triangle with `last` set still reaches the rasterizer, without area | `test_tri_assembly`, formal proof `formal/geometry.sby` | Met |
| G5 | Every vertex uses the matrix from when it was taken, every triangle the corners sent before it, for any number of vertices | `test_geometry` | Met |
| G6 | A triangle on offer doesn't change until it is taken; no corner is written while a triangle reads | formal proof | Met |
| G7 | 17 clocks per vertex, 4 per triangle | `test_geometry`, every block test | Met |
| G8 | Meets 25.175 MHz on the Cmod A7-35T | Vivado timing report | Met |

## CPU and firmware

| ID | Requirement | Checked by | Status |
|---|---|---|---|
| C1 | Runs C compiled for RV32IM from 32 KB of RAM, with byte, halfword and word access | `test_cpu_ram`, `test_cpu_system` (`fw/selftest`) | Met |
| C2 | Every access takes effect exactly once and is answered; only a write to a full FIFO waits | formal proof `formal/cpu_bus.sby`, `test_cpu_bus` | Met |
| C3 | Matrix entries, vertices and triangles reach the geometry unit in the order written, none lost, repeated or changed | formal proof `formal/gpu_queue.sby` (8 words), `test_gpu_queue`, `test_cpu_system` | Met |
| C4 | A bad access changes nothing, reads as 0 and sets `ERROR` | `test_cpu_bus`, `test_cpu_system` | Met |
| C5 | UART at 115,200 baud both ways, 64 bytes each way in the background | `test_uart_tx`, `test_uart_rx`, `test_cpu_system` | Met in simulation |
| C6 | Buttons without bounce: a level counts once two reads 5 ms apart agree | `test_buttons`, at 20 clocks between reads | Met in simulation; the 125,875 clocks for 5 ms by calculation |
| C7 | The program is at most one finished frame ahead of the screen | `test_cpu_system` (`fw/cube`) | Met |
| C8 | The cube computed in C moves on every refresh | `test_gpu`: three refreshes at the pins, and the drawing time for all 256 angles from the clock counts in raster.md | Met in simulation |
| C9 | The whole GPU meets 25.175 MHz on the Cmod A7-35T | Vivado timing report | Met |

## Video

The video path follows [video.md](video.md).
