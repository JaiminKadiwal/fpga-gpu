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
verified block beats a new one, and the throughput margin is 64x or more ([arch.md](arch.md)).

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
`top`), like the VGA Pong project. Board files (top level, pins, build script) moved to `boards/cmod_a7/` on
2026-12-28, so everything tied to one board is in one place. Shared formulas and types live in `rtl/pkg/`; sizes stay module
parameters. `rtl/files.f` is the one compile order for lint, simulation, cocotb and formal.

### D009: 320 x 240 framebuffer, 4 bits per pixel, 16-color palette

*Status: Accepted (2026-12-28). Answers Q1.*

Each pixel stores a 4-bit color number, and the palette turns it into a VGA color. The palette holds 12-bit colors (D012). Two pictures take 20
of the 50 BRAM36 and the whole design about 29. At 8 bits per pixel two pictures take 38 and the design about
48, which leaves no room to grow. Cost: 16 colors for the whole scene, for example a few base colors with 3 to 4
shades each. Firmware can change the palette, so the 16 can differ per level.

### D010: Two framebuffers, swapped at vertical blanking

*Status: Accepted (2026-12-28), with the video design. Answers Q2.*

The monitor shows one picture while the other is drawn, so a half-drawn picture never shows. One buffer
drawn only during blanking doesn't work at 1 pixel per clock: blanking is 36,000 pixel clocks and clearing
the picture takes 76,800. Cost: 10 more BRAM36, and a frame that takes too long to draw shows the old picture
once more.

### D011: One clock, 25.175 MHz

*Status: Accepted (2026-12-28). Answers Q5.*

The CPU, drawing and video all run on the pixel clock. A frame has 420,000 clocks; clearing takes 76,800, and
the rest covers the screen about 4 times, more than the first scenes need. The picture swap is a request and
acknowledge handshake of held levels, and the framebuffer has separate write and read ports, so moving the
drawing side to a faster clock later stays a contained change ([video.md](video.md#swapping-pictures)). Cost: drawing and CPU speed are capped at
25 MHz, and there is no clock crossing in the design.

### D012: 4 bits per color channel up to the pins

*Status: Accepted (2026-12-28).*

The palette and the VGA outputs carry 4 bits each of red, green and blue, so the 16 colors come from 4,096. The
VGA Pmod used for Pong has 2 bits per channel; the board top gives it the top 2 bits of each. A better adapter can
be fitted later by changing only the board top and the pin file. The default palette uses the levels 0, 5, 10 and
15, which look the same on both. Cost: 96 more palette bits.

### D013: Scanout reads the memory for every screen pixel

*Status: Accepted (2026-12-28), with the video design. Answers Q4.*

Each stored pixel is shown 2 x 2, so it is read 4 times. The read port has no other user, and one clock (D011)
leaves nothing to hide from it. Alternative: a 320-pixel line buffer that reads each row once. It costs a memory and
control logic, and only pays off if something else needs the read port.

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

`ACC_W = 2DW + ceil(log2 K)` (one spare bit at K = 1), derived from K worst-case products (see [tensor_core.md](tensor_core.md#number-format-and-accumulator-width)),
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

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9. Lane length changed
by T012.*

Lane i of a feeder is 1 + i registers: one edge register (T012), then i cycles of skew. The source
supplies plain, unskewed steps; the feeder alone knows about the wavefront. Alternatives: skewing in the source (pushes array geometry into every caller),
or one N-deep shift register per lane with taps (more registers for nothing).

### T007: `load_o` instead of `feed_en_o`

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

FEED lasts N + K - 1 cycles but only the first K - 1 carry real steps (step 0 comes in the start cycle,
T012); the rest let the delayed lanes empty. The controller says exactly when to present a step
(`load_o`, K cycles), so the source needs no counter of its own.

### T008: Zero padding flushes the pipe, so no reset between tiles

*Status: Proposed: made while building the tile control (2026-12-10), waiting for review in Q9.*

The array-only test reset the array before every tile because the relays keep old operands. With the
feeders padding zeros through FEED and DRAIN, every register that feeds a PE is 0 at DONE (argument in
[tensor_core.md](tensor_core.md#why-tiles-can-run-back-to-back-without-a-reset)). Tiles run back to
back with only the accumulator clear; the test checks 300 tiles and never resets between two finished ones.

### T009: N = 1 goes from FEED straight to DONE

*Status: Replaced by T012.*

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

### T012: Pipelined MAC and an operand register, imported from tensor-mac

*Status: Accepted (built and verified in tensor-mac, imported 2026-12-28 from its commit `9212a3f`).*

tensor-mac split its slowest path (operand source, `load_o` gate, multiply and add in one cycle) with two
registers, and this repo takes the same engine so the two don't drift apart:

- One on the product inside the MAC. With `use_dsp` both MAC registers sit inside the DSP48. This adds one cycle
  per tile.
- One on every operand, as the first stage of each feeder lane. `load_o` starts one cycle earlier, in the start
  cycle, so this one costs no time.

`done_o` moves from 2(N-1) + K + 1 to 2(N-1) + K + 2 cycles after the start: a transform tile (N = 4, K = 4)
takes 13 cycles instead of 12. DRAIN is now N cycles, so N = 1 needs no special case (replaces T009).
Feeder lane i is 1 + i registers instead of i (changes T006). The GPU runs at 25.175 MHz (D011) and doesn't need the extra speed.

Cost: step 0 must be ready in the same cycle as `start_i`, and each feeder has N more registers of DW bits.
Left out of the import: the stream top level, its FIFO and the UVM bench, which this design doesn't use.
