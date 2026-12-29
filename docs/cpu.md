# CPU system

Runs the C program and feeds the geometry unit. Decisions D030 to D041; ports in [interfaces.md](interfaces.md#cpu-system).

```
 [ picorv32 ] <--> [ cpu_bus ] --+--> [ cpu_ram ]    32 KB: program and data
                   which block?  +--> [ gpu_queue ]  FIFO, 1,024 words --> geometry: matrix, vertex, triangle
                   when is it    +--> [ sys_regs ]   palette, SWAPS, REFRESHES, BUTTONS, ERROR
                   done?         +--> [ uart ]       64-byte FIFO each way <--> USB serial
```

| File | Does |
|---|---|
| `third_party/picorv32/picorv32.v` | the core, unedited (D031) |
| `rtl/cpu/cpu_bus.sv` | finds the block an address belongs to, makes the CPU wait, flags bad accesses |
| `rtl/cpu/cpu_ram.sv` | 8,192 words of 32 bits with byte writes; starts with the program from a hex file |
| `rtl/cpu/gpu_queue.sv` | FIFO in block RAM; hands its words to the geometry unit's three ports in order |
| `rtl/cpu/sys_regs.sv` | two counters, buttons, error flag |
| `rtl/cpu/uart_tx.sv`, `uart_rx.sv` | one byte to and from the serial line |
| `rtl/cpu/fifo.sv` | small FIFO for the UART, after the one in verified-rtl-blocks |
| `rtl/platform/buttons.sv` | synchronizer and debounce |
| `rtl/cpu/cpu_system.sv` | connects all of these |
| `rtl/top/gpu.sv` | `cpu_system`, geometry, rasterizer and video: the whole GPU |
| `boards/cmod_a7/gpu_top.sv` | the board top: `gpu`, clock, pins |

`cube_feeder` and `video_demo` stay as a board test that needs no CPU.

## Core options

Multiply, divide and fast shifts on (D036). The clock counter instruction `rdcycle` is on, to measure programs. Interrupts are off: the program reads
`REFRESHES`, `BUTTONS` and the UART when it wants to. Compressed instructions are off. An illegal instruction or a misaligned access stops the core
for good and raises `trap_o`, which lights an LED on the board.

## Register map

All registers are 32 bits wide. Unused bits read as 0 and are ignored when written.

| Address | Name | Access | Meaning |
|---|---|---|---|
| `0x0000_0000` to `0x0000_7FFF` | RAM | read, write | bytes and halfwords too |
| `0x1000_0000` to `0x1000_003C` | `MATRIX` | write, queued | entry (row, column) at 4 x (4 x row + column); Q4.12 in 15:0 |
| `0x1000_0040` | `VERTEX_XY` | write, queued | x in 15:0, y in 31:16, Q8.8 |
| `0x1000_0044` | `VERTEX_Z` | write, queued | z in 15:0, corner number in 23:16; sends the vertex with the last `VERTEX_XY` |
| `0x1000_0048` | `TRIANGLE` | write, queued | corner numbers in 7:0, 15:8, 23:16, color in 27:24, `cull` in 28, `last` in 29 |
| `0x2000_0000` to `0x2000_003C` | `PALETTE` | write | color number at address / 4; red in 11:8, green in 7:4, blue in 3:0 |
| `0x3000_0000` | `SWAPS` | read | pictures shown since reset |
| `0x3000_0004` | `REFRESHES` | read | vertical blankings since reset, 60 per second |
| `0x3000_0008` | `BUTTONS` | read | bit n is 1 while button n is pressed, 0 if there is no such button |
| `0x3000_000C` | `ERROR` | read, write | 1 after a bad access; any write clears it |
| `0x4000_0000` | `UART` | read, write | write: send bits 7:0. Read: take the next received byte, or -1 if there is none |

A **bad access** is an address not in this table, a read of a write-only register, a write to a read-only one, or a write of less than 32 bits to any register. It
changes nothing, reads as 0 and sets `ERROR`. The core doesn't show the size of a read, so a byte read of a register counts as a full one.

## Bus timing

The core holds address, data and `valid` until it sees `ready`. Every access takes effect on exactly one clock edge, the **accept** edge.

| Clock | What happens |
|---|---|
| t | the core raises `valid`; `cpu_bus` decodes the address. If the block can take it, it is accepted at the end of this clock |
| t + 1 | `ready` is high for this one clock, with the read data |
| t + 2 | the earliest next `valid` |

- Only two writes can wait: to a full `gpu_queue` and to a full UART send FIFO. The access then stays in clock t until there is room.
- `ready` comes only after an accept, and an accept can't happen while `ready` is high. So no write is lost and none is done twice.
- A full queue always empties in the end: the longest wait is for a picture swap, at most one refresh.
- With one clock of waiting per access an add takes 4 clocks, a multiply 6, a load or store 7 and a divide 40. `fw/selftest` measures these.

## Queue

- One word is 34 bits: 2 bits for the kind (matrix, `VERTEX_XY`, `VERTEX_Z`, triangle) and 32 of data. For a matrix entry, bits 19:16 hold row and column.
- A word accepted at the end of clock t is at the output in clock t + 2, if the queue was empty. After that one word per clock.
- The word at the output drives one `valid`, so the geometry unit never sees two at once, and it is held until `ready`.
- `VERTEX_XY` goes to a register inside the queue block in one clock. `VERTEX_Z` offers the vertex, with x and y from there.

## Frames

The program sends its triangles, the final one with `last`, and counts the frame. Then it waits until `SWAPS` is at most 1 behind its own count. So
at most one finished frame waits in the queue while the program works on the next.

`SWAPS` counts when `swap_ack` rises, `REFRESHES` on `vblank_start`. Both wrap around after 2^32.

## UART and buttons

- 8 data bits, no parity, 1 stop bit, 219 clocks per bit.
- The receiver goes through two flip-flops, checks the start bit again in its middle and samples every bit in its middle. A byte without a stop bit is dropped, and so is a byte that finds the FIFO full.
- All buttons are read together every 5 ms (125,875 clocks). A level counts once two reads in a row agree.
- The number of buttons is a parameter: 2 now, the board's own, up to 8 (D038).

## Reset

Power-up only: `clock_gen` holds `rst_i` until the clock is stable. A reset empties both kinds of FIFO, drops the access in progress and restarts the core at address 0. RAM keeps its
contents, so the startup code sets all variables again and a second reset gives the same run.

## Cost

Measured in the routed `gpu_top`, Vivado 2026.1: 1,666 LUTs, 4 DSPs and 9 BRAM36, of which the core takes 1,430 LUTs and the DSPs, the RAM 8 BRAM36 and the queue 1.
