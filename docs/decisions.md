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

### D014: Firmware sorts the triangles, no depth buffer

*Status: Accepted (2026-12-28). Answers Q3.*

The CPU sends triangles far to near and the rasterizer draws them in that order, so near ones paint over far
ones. A 16-bit depth buffer doesn't fit. An 8-bit one at 320 x 240 does, but takes 19 BRAM36, which brings the
design to about 48 of 50, and needs a depth value per pixel. Cost: CPU time for the sort, and a wrong picture
where triangles cut through each other or overlap in a cycle, so scenes have to avoid that. A single convex object
such as a cube needs no sort, only skipping the faces that point away.

### D015: Edge functions over the bounding box

*Status: Accepted (2026-12-28). Answers Q10.*

The rasterizer visits every pixel of the triangle's bounding box, one per clock, and draws it if three edge
functions agree. They are exact integers and need no divide, so a shared edge can be proven free of gaps. Walking
scanlines wastes fewer clocks but needs a rounded slope per edge. Cost: at least half of the visited pixels are
empty, and a thin diagonal sliver is the worst case. If a scene runs out of time, leaving each row once the
triangle has ended is an upgrade that changes no port.

### D016: Corners are 16 bits with 4 fraction bits

*Status: Accepted (2026-12-28). Answers Q11.*

Signed Q12.4: steps of 1/16 pixel, from -2,048 to 2,047.94. Whole-pixel corners would make slow motion jump 2
monitor pixels at a time. x and y together fit one 32-bit CPU write. The edge values are 33 bits signed, from the
worst case: a tested pixel lies in the bounding box, so an edge value is at most width x height =
65,535 x 65,535, just under 2^32, plus the sign. Cost: 33-bit adders, and triangles past the range have to be dropped or cut by
whoever sends them.

### D017: Pixels are tested at their center, with the top-left rule

*Status: Accepted (2026-12-28). Answers Q12.*

Pixel (x, y) is tested at (x + 0.5, y + 0.5). An edge value of 0 counts as inside only on a left edge or a flat top
edge, so two triangles on opposite sides of a shared edge never both draw a pixel and never leave a gap. In
hardware, 1 is subtracted from the other edges during setup, and each pixel then needs only three sign bits. Counting
zero as inside everywhere would be free, but the edge would belong to whichever triangle came last. Cost: a small
check per edge in setup.

### D018: One bit per triangle chooses whether back faces are drawn

*Status: Accepted (2026-12-28). Answers Q13.*

Setup needs the sign of the triangle's area anyway, to know which side of the edges is inside. Clockwise on the
screen is the front and is always drawn. Counterclockwise is the back: skipped when the triangle's cull bit is set, drawn when it
is not. Zero area is never drawn. Solid objects set the bit and pay only setup time for hidden faces; flat objects
leave it clear. Cost: one more input bit, and two paths to test.

### D019: Setup cuts the bounding box to the screen

*Status: Accepted (2026-12-28). Answers Q14.*

Only pixels on the screen are visited. The corners don't change, so the edges stay exact, and a triangle fully off
the screen ends after setup. Having the sender cut triangles would need divides and would round the new corners.
Blocking the writes instead could cost 16.8 M clocks for one triangle. Cost: 4 comparisons.

### D020: A frame starts with one triangle that covers the screen

*Status: Accepted (2026-12-28). Answers Q15.*

Corners (0, 0), (640, 0) and (0, 480) in the background color. Its bounding box is cut to the screen (D019) and every
pixel center there is inside, so it takes the same 76,800 clocks as a separate clear block, plus setup, with no extra
hardware. That leaves about 343,200 clocks per frame for the scene. Cost: a sender that forgets it sees the picture
from two swaps ago.

### D021: The rasterizer does the swap handshake

*Status: Accepted (2026-12-28). Answers Q16.*

The final triangle of a frame carries a `last` bit. The rasterizer draws it, runs the swap handshake
([video.md](video.md#swapping-pictures)) and takes no triangle until that is over. The rule against writing during a swap is then kept by
hardware and can be proven, and the bit stays in order if a FIFO is added in front. The bit counts even when the
triangle itself is skipped. Cost: one input bit and two states.

### D022: Three rasterizer blocks and a 4-clock setup

*Status: Accepted (2026-12-28), with the rasterizer contract. Answers Q17.*

`tri_setup` multiplies, `pixel_walker` only adds, `rasterizer` holds the state machine and the swap handshake. Setup
shares one pair of multipliers over 4 clocks. Doing it all at once would take 8 multipliers and save about 3 clocks per triangle:
900 clocks for 300 triangles, 0.2% of a frame. The board demo draws one fixed triangle in place of the bouncing box.

### D023: Matrix Q4.12, vertices Q8.8, 4th vertex value 16

*Status: Accepted (2026-12-28). Answers Q6.*

The transform unit supplies the 4th value itself, so a vertex is x, y, z. With 16 instead of 1 there, a matrix entry below 8 can
hold a distance up to 128 in steps of 1/256. The matrix also holds the zoom and the screen center, divided by 256: screen
x = 256 x (row 1 result) / (row 4 result), so going to pixels after the divide is a shift. Against floating point the largest error is
0.66 pixels for a cube of half size 1 at distance 3, half that of Q8.8 everywhere, and 0.08 against 1.2 pixels for an object of half
size 30 at distance 90. Q2.14 can't hold a distance above 2. Cost: two formats, and whoever builds the matrix divides its 4th column by 16.

### D024: Vertices arrive one at a time over ready/valid

*Status: Accepted (2026-12-28). Answers Q7.*

The transform unit collects 4 vertices and starts the matrix engine by itself, so the sender knows nothing about groups of 4. The cube
feeder and later the CPU drive the same port. A vertex memory would save the CPU from sending unchanged objects again, but at
150 vertices that is about 1% of a frame, and it takes a BRAM36. It can be put in front of this port later. Cost: a flag on the last
vertex, for counts that are not a multiple of 4.

### D025: Long division, one result bit per clock

*Status: Accepted (2026-12-28). Answers Q18.*

x / w and y / w are computed side by side, about 18 clocks per vertex, from the matrix engine's full 34-bit sums. The result is
exact up to the final rounding to 1/16 pixel, so the tests compare every bit. No BRAM and no DSP; the block set aside for
a reciprocal table is free again. A CPU takes about 28 clocks to send a vertex, so the divider is not the limit. Cost: at
most about 1.4 M vertices per second, against 25 M with a table.

### D026: A triangle with an undrawable corner is dropped

*Status: Accepted (2026-12-28). Answers Q19.*

A corner is undrawable when w <= 0 (beside or behind the camera) or when its screen position is outside the rasterizer's range
(D016). Those two tests cover everything the divide can't handle, so there is no separate nearest distance. Cutting
the triangle at the camera would give the correct picture, but needs more divides and can turn one triangle into two; it can be
added later as a block of its own. Cost: a large triangle close to the camera vanishes as a whole, so floors and
walls have to be built from small pieces.

### D027: Finished corners stay in a memory, triangles name them by number

*Status: Accepted (2026-12-28). Answers Q20.*

The transform unit keeps up to 256 screen corners, 33 bits each: x, y and one bit that says the corner can be drawn (D026). A triangle is three corner numbers, a
color, `cull` and `last`: 30 bits, one CPU write. Each vertex is transformed once however many triangles use it, 8 instead of
36 for a cube. 256 corners hold a scene of about 300 triangles, so the CPU can sort across objects (D014).
Cost: half a BRAM36, 3 reads per triangle, and a triangle has to wait until its corners are finished.

### D028: The cube's matrices are stored, one per frame

*Status: Accepted (2026-12-28). Answers Q21.*

Until the CPU exists, a small block sends one of 256 matrices computed by a Python script each frame, then the same vertices and triangles
every time. One loop is 4.3 seconds. Building matrices in hardware would need a sine table and multiplies that the CPU makes useless.
Cost: 2 BRAM36 until then, and the cube only plays its loop.

### D029: Geometry contract

*Status: Accepted (2026-12-28). Answers Q22. Changes a detail of D024 and one of D025.*

`vertex_transform`, `persp_divide` and `tri_assembly` behind three ready/valid ports, with the order between them kept by hardware
([geometry.md](geometry.md)). Two details differ from the earlier decisions:

- No flag marks the last vertex (D024). A waiting triangle or matrix entry starts the engine with the vertices there are, so
  the sender has less to do and can't hang the unit.
- The divide rounds down instead of to nearest (D025). The error is below 1/16 pixel instead of 1/32, and on average every corner moves
  the same 1/32 pixel. It saves a clock, an adder and an overflow check.

The board top shows the cube instead of the still triangle.

### D030: PicoRV32 is the CPU

*Status: Accepted (2026-12-29). Answers Q8.*

A small RV32 core in one Verilog file: 917 LUTs by default and 2,019 with every option on, by its README. At 4 to 5 clocks per
instruction it runs about 80,000 to 105,000 instructions per frame, and sending 300 vertices and 300 triangles takes about 3% of a frame. It is simple
to simulate and to follow in a waveform. Cost: VexRiscv is about 2.3 times faster, and the project was archived in September 2026, so a bug in the core
is ours to fix. The bus, registers and C code don't depend on this core, so a faster one can replace it.

### D031: PicoRV32 is an unchanged copy in the repo

*Status: Accepted (2026-12-29). Answers Q23.*

`third_party/picorv32/` holds `picorv32.v` and its license at commit `ef203c2`, the last one before the project was archived. The only tag, v1.0, is from
2019 and lacks later bug fixes. A submodule or a download would leave a plain clone unable to build (D006). The file is never edited: options are parameters.
Cost: an update is a copy by hand.

### D032: 32 KB of block RAM for program and data

*Status: Accepted (2026-12-29). Answers Q24.*

One memory for code, constants, variables and the stack: 8 BRAM36, which brings the design to 28.5 of 50. 300 vertices and 300 triangles take 3 KB of it, and a
small game's code is guessed at 10 to 20 KB. The size is a parameter. Cost: a larger program needs a rebuild with 64 KB, or the slower SRAM outside the FPGA.

### D033: The program is part of the bitstream

*Status: Accepted (2026-12-29). Answers Q25.*

The firmware build writes a hex file that sets the memory's starting contents, and simulation loads the same file. No extra hardware and no loader. Cost: a change in the C code
needs a full Vivado build, about 95 seconds. A loader over UART can be added later in C, if the UART can receive.

### D034: A FIFO between the CPU and the geometry unit

*Status: Accepted (2026-12-29). Answers Q26.*

Matrix entries, vertices and triangles wait in one queue of 1,024 words, in the order the CPU wrote them, so the CPU prepares the next frame while this one is drawn.
At 300,000 clocks of drawing per frame that gives the CPU up to 420,000 clocks instead of about 120,000. One queue, because separate ones would let the next frame's
vertices overwrite corners that waiting triangles still need. A write stalls the CPU only when the queue is full, so nothing is lost. Cost: 1 BRAM36, up to one more
frame between a button and the screen, and the program has to wait for the swap once per frame so that it doesn't run ahead. Drawing itself gets no faster.

### D035: Register map

*Status: Accepted (2026-12-29). Answers Q27.*

The map in [cpu.md](cpu.md#register-map): every matrix entry, vertex half and triangle has its own address and goes through the FIFO; palette, counters, buttons and the
error flag act at once. `SWAPS` paces the frames and `REFRESHES` gives the game a steady 60 steps per second even when drawing takes too long. A bad access
reads as 0, writes nothing and sets `ERROR`, so it can't hang the CPU. Cost: a palette change shows in the middle of a picture unless the program times it.

### D036: The C code computes the matrices, with multiply and divide in the core

*Status: Accepted (2026-12-29). Answers Q28.*

Stored matrices can't follow a player. In C a matrix takes an estimated 3,000 to 4,000 clocks, so 10 objects take 7 to 10% of a frame. The core has its fast
multiplier, fast shifter and divider on: 1,488 LUTs and 4 DSPs in Vivado 2026.1 synthesis, against 935 and 0 for the plain core. Numbers are fixed point and sine
comes from a table. Cost: 553 LUTs, 359 of them for the divider, which only saves time in physics and in printing numbers.

### D037: UART both ways at 115,200 baud, with 64-byte FIFOs

*Status: Accepted (2026-12-29). Answers Q29.*

Sending shows what the program does on the board, where nothing else can be seen when the screen stays black. Receiving lets the PC keyboard control a game before buttons
are wired, and keeps a program loader possible (D033). 8 data bits, no parity, 1 stop bit, 219 clocks per bit, 0.2% slow. The FIFOs keep a line of text
from holding up the CPU for a fifth of a frame. Cost: about 150 LUTs (estimate). A received byte that finds its FIFO full is lost.

### D038: The number of buttons waits for the game

*Status: Accepted (2026-12-29). Answers Q30 for now.*

Which buttons are needed depends on the game. Until then the board's own 2 are connected. The register has room for 8 and the block takes the number as a
parameter, so adding buttons means pins and one number. Buttons that don't exist read as not pressed.

### D039: CPU system contract

*Status: Accepted (2026-12-29). Answers Q31.*

[cpu.md](cpu.md): `cpu_bus` accepts every access on exactly one clock edge and answers one clock later, and only a full FIFO makes an access wait. No interrupts: a game loop looks at
the counters, buttons and UART once per frame. A crashed program lights an LED. `cube_feeder` and `video_demo` stay as a board test without the CPU. Cost: one clock
of waiting per access, so an add takes 4 clocks instead of 3.

### D040: The compiled program is committed, and CI compiles it too

*Status: Accepted (2026-12-29). Answers Q32.*

`fw/<name>/<name>.hex` is in the repo, so tests and Vivado work without a RISC-V compiler. It carries a checksum of its C code and compiler flags, which `make` compares. CI runs every
test on the committed files, then installs GCC for RISC-V from Ubuntu, compiles the C code and runs the system tests on that. Cost: a generated file in the repo, and two GCC versions that may give different code, both tested.

### D041: The end of a frame is a triangle without area

*Status: Accepted (2026-12-29). Answers Q33.*

`gfx_end_frame` sends one extra triangle with three equal corners and `last` set. The rasterizer skips it and swaps (D021). Otherwise the program would have to mark its final triangle before
sending it, which is awkward when objects are drawn by separate functions. Cost: about 7 clocks and one queue word per frame.

### D042: The game is a space flyer with things that shatter

*Status: Accepted (2026-12-30). Answers Q34.*

A small ship flies through a field of crystals, and what it shoots breaks into spinning shards. Objects stand apart in open space, so drawing them far to near is
enough without a depth buffer, and flat triangles suit the look. Moving dots show the ground, because a floor under the camera would need clipping. Cost: more parts than a
puzzle (ship, shots, hits, a level), and objects have to leave the picture or break before they reach the camera.

### D043: One energy bar is both ammunition and health

*Status: Accepted (2026-12-30). Answers Q35.*

The player starts with 100 energy. A shot costs 2, a crash 25, and a broken crystal throws out 8 shards that give 1 back each when caught. At 0 the game is over. So shooting
is a choice, and the player has to fly into the wreckage. The values are a start, to be tuned by playing. Cost: the game must check the ship against every shard.

### D044: Five push buttons, and PC keys until they are wired

*Status: Accepted (2026-12-30). Answers Q36.*

Up, down, left, right and fire are five buttons on a breadboard, on free pins with the FPGA's pull-up resistors, so the board needs no PC. This settles the number that D038
left open. Until they are wired, a Python script on the PC sends key presses and releases over UART, and the game treats both the same. Cost: wiring, five more pins in the
board top, and a small script.

### D045: The camera flies behind the ship

*Status: Accepted (2026-12-30). Answers Q37.*

The ship is on the screen and the camera follows about half of its movement. The player sees the shards reach the ship, which D043 depends on, and things pass the ship before
they vanish at the camera. Cost: one more object to draw, about 10,000 clocks (estimate), and a sight in front of the ship for aiming.

### D046: The level is made of hand-made pieces

*Status: Accepted (2026-12-30). Answers Q38.*

The obstacles (D047) come in about 10 pieces of 6 seconds each. The first minute
always has the same order, from easy to hard. After that the pieces come shuffled and faster until the energy runs out. So every piece can be tested to be playable, and a
demo always starts the same. Cost: the pieces have to be designed, about 1 KB of the 32 KB.

### D047: Living crystals that grow with the player's energy

*Status: Accepted (2026-12-30). Answers Q39.*

The story: the crystals are alive and feed on energy, and the ship carries the last of it through their field. The fuller the energy bar, the larger they grow: harder to
pass, but with more shards to catch. At low energy they are small, which gives a chance to recover. Three kinds: a bloom (shoot its core and the petals fly off), thorns (a ring
of spikes with a gap to fly through) and a star burr (three shots, many shards). A higher score brings new kinds and colors. Points grow with energy too, so that staying low
on purpose doesn't pay. Everything is solid, so the hardware doesn't change. Cost: sizes change during play, so every piece must be passable at the largest size.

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
