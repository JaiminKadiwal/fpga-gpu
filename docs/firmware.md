# Firmware

C for the CPU system: no C library, no interrupts. Registers are in [cpu.md](cpu.md#register-map). Decisions D033 to D041.

| File | Holds |
|---|---|
| `fw/lib/regs.h` | the registers by name, and the clock counter |
| `fw/lib/gfx.h` | clear, object, vertex, triangle, end of frame |
| `fw/lib/fixed.h` | fixed-point poses (turn and position), sine table |
| `fw/lib/uart.h` | print text and numbers, read a key |
| `fw/lib/start.S`, `link.ld`, `mem.c` | startup code, memory layout, the four memory functions GCC expects (`memcpy`, `memmove`, `memset`, `memcmp`) |
| `fw/cube/main.c` | the turning cube |
| `fw/selftest/main.c` | checks the CPU system from C, for `test_cpu_system` |
| `fw/<name>/<name>.hex` | the compiled program, committed, so that tests and Vivado need no RISC-V compiler |
| `fw/hex.py` | writes the hex file and checks that it matches the C code |

## Building

`make firmware` compiles every program in `PROGRAMS` (Makefile) and rewrites the hex files. It needs GCC for RISC-V: the Ubuntu package
`gcc-riscv64-unknown-elf`. If the compiler is not on the path: `make firmware RISCV=/path/to/bin/riscv64-unknown-elf-`.

The first line of a hex file holds the GCC version and a checksum of the C code and compiler flags. `make` compares the checksum, so a forgotten `make firmware` fails the
build. CI runs every test on the committed files, then compiles the C code itself and runs the system tests again on the result.

A new program is a folder `fw/<name>` with one or more `.c` files, its name in `PROGRAMS`, and, for the board, the default of `FILE` in
`rtl/top/gpu.sv` changed to its hex file.

## A frame

```c
gfx_clear(color);                       // background, over the whole picture
for each object, far to near:
    pose_at, pose_turn_x, _y, _z        // where it is
    pose_combine(&view, &camera, &pose) // as the camera sees it
    if (!gfx_object(&view)) continue;   // sends the matrix; 0 means too far away to draw
    gfx_vertex(number, x, y, z);        // numbers 0 to 252
    gfx_triangle(GFX_TRI(a, b, c, color));
gfx_end_frame();                        // waits if two finished frames are not on the screen yet
```

- **Ending a frame** sends one more triangle without area and with `last` set. The rasterizer skips it and still swaps the pictures (D021), so the program
  doesn't have to know which triangle is its final one.
- **Corner numbers can be used again** within a frame, for the next object: everything goes through one queue, in order.
- `camera` in `pose_combine` is the pose of the world as the camera sees it: moving the camera right by 1 is a move of the world by -1.

A camera at (cx, cy, cz) that has turned right by `a`: first move the world, then turn it the other way.

```c
pose_at(&move, -cx, -cy, -cz);
pose_at(&turn, 0, 0, 0);
pose_turn_y(&turn, -a);
pose_combine(&camera, &turn, &move);
```

## Numbers

| What | Format | 1.0 is |
|---|---|---|
| Turn entries, sine | Q4.12 | 4096 |
| Positions, vertices | Q8.8 | 256 |
| Angles | 8 bits, wraps around | a whole turn is 256 |

`gfx_object` builds the matrix of [geometry.md](geometry.md#math) for a 60 degree view. Rows 0 and 1 are zoom x (view row) + center x (depth row), with zoom / 256 and center / 256 as
16-bit fractions, and row 3 is the depth row. A position in Q8.8 is the 4th column of the matrix in Q4.12 divided by 16, so all four columns take the same formula. Every product is rounded to
nearest.

**Limits for a game:**

- An object's position as the camera sees it, in units, must keep 0.81 x + 0.63 z, 0.81 y + 0.47 z and z between -128 and 128, or the matrix doesn't fit in 16 bits.
  `gfx_object` then returns 0 and sends nothing: skip the object, or its triangles use the matrix of the one before.
- There is no clipping. A triangle with a corner behind the camera or far outside the screen is not drawn at all ([geometry.md](geometry.md)), so a large
  floor or wall has to be split into smaller triangles.
- Positions in the world, the camera's too, must stay within 2,000 units, or `pose_combine` overflows. Vertices go from -128 to just under 128 units; larger
  values wrap around.
- Colors start as the [default palette](video.md#default-palette). `gfx.h` has names for the bright ones, and `PALETTE(n)` changes one.

## Memory

32 KB from address 0: code, constants, starting values, variables, then the stack from the end down. The build fails if less than 2 KB is left for the stack. The cube takes
2,520 bytes and the self-test 4,888, without the stack.

## The cube

The cube of [geometry.md](geometry.md#the-cube), with its matrix computed in C for every picture. The CPU spends **3,378 of 420,000 clocks** on a frame, 0.8%: background, matrix,
8 vertices and 12 triangles. Drawing takes at most 154,416, so the cube moves on every refresh.

Holding button 0 stops it; the key `p` stops it and starts it again. It prints its clocks per frame every 64 pictures.
