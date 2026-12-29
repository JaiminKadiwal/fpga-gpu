# Geometry

Turns 3D vertices into triangles for the rasterizer. Decisions D003 and D023 to D029. Ports are in
[interfaces.md](interfaces.md#geometry).

```
 matrix ----> [ vertex_transform ]  X, Y, W   [ persp_divide ]  x, y, ok   [ tri_assembly ]
 vertex ---->   4 at a time,      ---------->   one at a time, ---------->   corner memory   ----> rasterizer
                tile_engine                     17 clocks                    3 reads
 triangle (3 corner numbers, color, cull, last) --------------------------->
```

| File | Does |
|---|---|
| `rtl/geom/vertex_transform.sv` | holds the matrix, collects up to 4 vertices, runs the matrix engine, hands out the results one by one |
| `rtl/geom/persp_divide.sv` | X / W and Y / W, and whether the corner can be drawn |
| `rtl/geom/tri_assembly.sv` | the 256 corners; looks up three per triangle and drops triangles that can't be drawn |
| `rtl/geom/geometry.sv` | connects the three |
| `boards/cmod_a7/cube_feeder.sv` | sends the cube every frame without a CPU (D028), for `video_demo` |
| `boards/cmod_a7/cube_matrices.py` | writes the 256 matrices to `cube_matrices.hex` |

## Math

The camera looks along z: x points right, y down, z away from the viewer. A vertex is (x, y, z), Q8.8, and the unit adds the 4th value 16 (D023).

- **Transform**: X, Y and W are matrix rows 0, 1 and 3 times (x, y, z, 16). Exact, 34 bits, 20 of them fraction. Row 2 would
  give a depth, which nothing uses (D014): writes to it are ignored.
- **Divide**: x = floor(4096 X / W), signed Q12.4 pixels, and the same for y. 4096 is the 256 of D023 times 16 for the fraction bits.
- **Drawable** (D026): W > 0, and -8 W <= X < 8 W, and the same for Y. That is exactly the rasterizer's corner range.
- **In hardware**: X + 8 W is divided instead of X. It is never negative for a drawable corner, so the long division needs no
  signs, and the first result bit is inverted to take the 8 off again.

Rounding down moves every corner by 1/32 pixel on average, all in the same direction, so shapes keep their form. Rounding to nearest
would need an extra clock, an adder and a check for overflow at the end of the range.

## Order

The sender sends things in the order they depend on each other, one at a time, and never waits for anything but `ready`:

- **Matrix entries** are taken only when no vertex is waiting for the engine or inside it. Every vertex uses the matrix as it was when the vertex was taken.
- **Triangles** are taken only when every vertex taken before is in the corner memory.
- **Two valids on the same clock** break the one-at-a-time rule, but the result is defined: a matrix entry taken together with a vertex applies to
  that vertex, and a triangle taken together with a vertex does not wait for it.
- **Groups of 4 are invisible.** A matrix entry or a triangle that is waiting starts the engine with the 1 to 3 vertices there are. So no
  flag marks the last vertex, and a sender that forgets one can't hang the unit.
- A corner keeps its value until it is sent again, so unchanged objects need no new vertices. A number that was never sent gives an unknown corner.
- A dropped triangle with `last` set is sent on with three equal corners. The rasterizer skips it and still swaps the pictures (D021).
- Reset drops everything in progress and sets the matrix to 0. Corners already stored stay.

## Timing

| From | To | Clocks |
|---|---|---|
| 4th vertex taken, end of clock t | matrix engine starts | t + 1 |
| | `vtx_ready` high again, for the next group | t + 5 |
| | results ready (the engine's 12 clocks, [tensor_core.md](tensor_core.md)) | t + 13 |
| | `mat_ready` high again, if no new vertex came | t + 14 |
| | corner written, 1st to 4th vertex | t + 30, t + 47, t + 64, t + 81 |
| divider takes a vertex, end of clock u | 16 result bits, one per clock | u + 1 to u + 16 |
| | corner written, next vertex taken | u + 17 |
| triangle taken, end of clock v | three reads | v + 1 to v + 3 |
| | triangle offered to the rasterizer, or dropped and `tri_ready` high again | v + 4 |

- While one group is divided, the next 4 vertices are collected. The divider sets the pace: **17 clocks per vertex**, 1.48 M per second.
- While the rasterizer draws, one more triangle can wait at its input.

## The cube

Each frame `cube_feeder` sends:

1. A plain screen matrix, 3 vertices and the background triangle (D020). With 1, 1 and 1/16 in the matrix, W is 1 and a vertex value of 2.5 is
   exactly 640 pixels, so the background needs no hardware of its own.
2. The frame's cube matrix, 8 vertices and 12 triangles with `cull` set and a color per face. The 12th has `last` set.

The cube has half size 1 at distance 4 with a 60 degree view. In one loop it turns twice around one axis and once around another, which shows all 6
faces. From the Python model: it stays between x = 60 and 260 and y = 22 and 218, and needs at most 77,611 clocks to draw (`test_cube_demo` prints both). With the background that is
154,416 of 420,000, so it moves on every refresh.

`cube_demo` holds the feeder, geometry, rasterizer and video path. `video_demo`, the board top, shows it instead
of the still triangle while BTN0 is held. `triangle_demo` stays as a test.

Synthesis and timing results, and how each block is tested, are in [verification.md](verification.md).
