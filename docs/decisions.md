# Design decisions

Every design choice, why it was made, and what it costs. Numbered, newest at the bottom of each
section, never deleted: a changed mind is a new decision that says which one it replaces.

Status: **Accepted** (decided), **Proposed** (made provisionally, waiting for review in
[questions.md](questions.md)), **Replaced by Dnnn**.

## System

### D001: Board: Digilent Cmod A7-35T

*Status: Accepted (2026-12-09).*

The board already on the bench (`xc7a35tcpg236-1`: 20,800 LUTs, 90 DSPs, 50 BRAM36, 512 KB
external SRAM, 12 MHz oscillator, no video connector). Every budget in [arch.md](arch.md) is sized
to it. Cost: BRAM is the tight resource, which drives Q1 to Q3.

### D002: Output is VGA, built in-house

*Status: Accepted (2026-12-09).*

640 x 480 at 60 Hz through a resistor DAC or Pmod VGA wired to the board's pins. The scanout block
and wiring are designed alongside the Pong project's `vga_timing`. Cost: the board has no VGA
connector, so wiring is part of the work; a monitor without a VGA input needs an active converter.

### D003: The tensor-mac systolic array is the transform engine

*Status: Accepted (2026-12-09).*

A vertex transform is a 4 x 4 matrix times a 4-vector. Four vertices side by side make a 4 x 4
matrix, so one N = 4, K = 4 tile transforms 4 vertices, which `tile_engine` already does. Reusing a
verified block beats a new one, and the throughput margin is 70x or more ([arch.md](arch.md)).

### D004: An original game in C firmware on a soft CPU

*Status: Accepted (2026-12-09).*

Game logic, scene setup and triangle sorting run as C on a RISC-V soft core; hardware does the
per-vertex and per-pixel work. No existing game is ported: memory (512 KB SRAM, 225 KB BRAM) rules
out anything like GTA, and a port would show someone else's code.

### D005: SystemVerilog, open-source simulation

*Status: Accepted (2026-12-10).*

Vivado synthesizes SystemVerilog directly, so VHDL is not needed for the FPGA. Icarus, Verilator,
cocotb and SymbiYosys all read SystemVerilog and not VHDL, so staying in SV keeps the whole
verification flow. Vivado is used for synthesis and the board only.

### D006: Separate repo, tensor-mac stays standalone

*Status: Accepted (2026-12-10).*

tensor-mac remains its own finished project. Its blocks are copied into `rtl/tensor/` here and
re-verified, so this repo stands alone for anyone who clones it.

### D007: Docs are the design

*Status: Accepted (2026-12-10).*

Every block goes questions, decisions, spec, interfaces, design file, then RTL and tests
([README.md](README.md)). There is no separate roadmap: [status.md](status.md) says what is built,
[questions.md](questions.md) says what is undecided.

### D008: Folders by function, packages first

*Status: Accepted (2026-12-10).*

`rtl/` is split by what a block does (`pkg`, `tensor`, `video`, `geom`, `raster`, `cpu`, `platform`,
`top`), like the VGA Pong project. Shared formulas and types live in `rtl/pkg/`; sizes stay module
parameters. `rtl/files.f` is the one compile order for lint, simulation, cocotb and formal.

## Tensor core

Moved from tensor-mac with their reasoning. Block design: [tensor_core.md](tensor_core.md).

### T001: Output-stationary dataflow

*Status: Accepted (built and verified in tensor-mac).*

Each PE keeps its own C[i][j]; A and B move. The accumulator that stays put is exactly the verified
`mac`, so the array is a grid of a proven cell: wiring and timing, no new arithmetic. Only DW-bit
operands cross between cells. Cost vs weight-stationary: B is re-fetched for every tile instead of
pinned and reused, which matters when the same weights serve a large batch. WS is the planned
comparison.

### T002: Accumulator width from the worst case

*Status: Accepted (built and verified in tensor-mac).*

`ACC_W = 2DW + ceil(log2 K)`, derived from K worst-case products (see [tensor_core.md](tensor_core.md#number-format-and-accumulator-width)),
as a `localparam`. A free parameter could be set one bit short and silently wrap on the worst input.
Proven by k-induction; narrowing it by one bit makes the proof fail with eight (-128) x (-128) products.

### T003: No handshake inside the array

*Status: Accepted (built and verified in tensor-mac).*

Every operand's arrival cycle is fixed by the skew, so cells never need to stall on their own. One
global enable freezes the whole grid. Flow control belongs at the edge.

### T004: Sizes are parameters, formulas live in a package

*Status: Accepted (2026-12-10).*

N, DW, K stay module parameters so each instance can be elaborated at its own size (the regression
runs 4 sizes, and the transform unit uses N = 4, DW = 16, K = 4). `tmac_pkg` holds what is derived from them
(`acc_w`, `tile_latency`, `cnt_w`) and the controller's state type. Before this, the ACC_W formula
was copied in 6 places and the copies had drifted (two Python models lacked the K <= 1 case).
Package functions assign to their own name instead of using `return`: Yosys 0.52 rejects `return`.

### T005: Clear on the accepted start, not in IDLE

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

`mac` gives clear priority over accumulate, so clearing in FEED cycle 0 would drop PE(0,0)'s first
product. The first `ctrl` draft cleared for all of IDLE, which wiped the result one cycle after DONE.
Now `clear_o` fires only on the cycle `start_i` is taken (`en_o` is 0 then). Result: `c_o` holds from
DONE until the next start, at no cost.

### T006: Skew with a delay line per lane

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

Lane i of a feeder is i registers. The source supplies plain, unskewed steps; the feeder alone knows
about the wavefront. Alternatives: skewing in the source (pushes array geometry into every caller),
or one N-deep shift register per lane with taps (more registers for nothing).

### T007: `load_o` instead of `feed_en_o`

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

FEED lasts N + K - 1 cycles but only the first K carry real steps; the rest let the delayed lanes
empty. The controller says exactly when to present a step (`load_o`, K cycles), so the source needs
no counter of its own.

### T008: Zero padding flushes the pipe, so no reset between tiles

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

The array-only test reset the array before every tile because the relays keep old operands. With the
feeders padding zeros through FEED and DRAIN, every register that feeds a PE is 0 at DONE (argument in
[tensor_core.md](tensor_core.md#why-tiles-can-run-back-to-back-without-a-reset)). Tiles run back to
back with only the accumulator clear; the test checks 300 in a row after one reset.

### T009: N = 1 goes from FEED straight to DONE

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

With one PE the last operand and the last MAC are the same cycle, so DRAIN would be 0 cycles long.
An FSM that always visits DRAIN for one cycle missed its exit compare and ran the counter on. Caught
by running the controller test at N = 1.

### T010: Packed lane buses on ports

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

Ports carry lanes as `logic [N-1:0][W-1:0]`, not unpacked arrays. Icarus 12 compiled unpacked array
ports between two modules without an error but never connected them: the feeder outputs and the
array's `c_o` read as X one level up. The array tested alone as a top level had hidden this, because
cocotb drove its ports directly. Packed buses connect in every tool. Lanes are raw bits on ports;
the MAC declares its inputs signed.

### T011: One compile list

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

`rtl/files.f` holds the compile order (package first) for lint, Icarus, cocotb and the formal job.
A glob of `rtl/*.sv` is alphabetical and would compile `tmac_pkg.sv` after the modules that import it.
