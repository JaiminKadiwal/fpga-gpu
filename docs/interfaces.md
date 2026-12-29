# Interfaces

Every block's ports, widths, and what each signal means in time.

## Conventions

- One clock, `clk_i`. Synchronous, active-high reset `rst_i` on every block with control state; it zeroes
  the registers unless the table says otherwise. Both are left out of the tables below.
- **Pulse**: high for exactly one cycle. **Level**: held until changed.
- **Lane buses are packed**: `logic [N-1:0][W-1:0] bus`, lane `i` = `bus[i]` = bits `i*W` to
  `i*W + W-1`. Lanes are raw bits on ports; the MAC reads them as signed (two's complement). See
  decision T010 for why ports are not unpacked arrays.
- `c_o[r][c]` is `[N-1:0][N-1:0][ACC_W-1:0]`: element (r, c) is flat lane `r*N + c`.
- Sizes: `N` (array is N x N), `DW` (operand bits), `K` (products per output). Derived with
  `tmac_pkg`: `ACC_W = acc_w(DW, K)`, `LATENCY = tile_latency(N, K) = 2(N-1) + K + 1`.

## mac

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `a_i`, `b_i` | in | DW, signed | operands, sampled on the edge |
| `clear_i` | in | 1 | level: next edge writes 0 to the accumulator and the product register. Beats `en_i` |
| `en_i` | in | 1 | level: next edge stores `a*b` and adds the product stored before it |
| `acc_o` | out | ACC_W, signed | registered accumulator; a product shows up on the second enabled edge after its operands |

Priority on each edge: `rst_i`, then `clear_i`, then `en_i`, else hold.

## pe

`mac` ports plus:

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `a_o` | out | DW | `a_i` one cycle later (east neighbour), updates only when `en_i` |
| `b_o` | out | DW | `b_i` one cycle later (south neighbour), updates only when `en_i` |

`clear_i` clears only the MAC (accumulator and product), not the relays.

## systolic_array

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `en_i` | in | 1 | global enable to every PE |
| `clear_i` | in | 1 | global accumulator clear |
| `a_i` | in | N lanes x DW | `a_i[r]` enters row r (west edge) this cycle |
| `b_i` | in | N lanes x DW | `b_i[c]` enters column c (north edge) this cycle |
| `c_o` | out | N x N x ACC_W | `c_o[r][c]` = PE(r,c)'s accumulator |

No handshake inside. The caller must present the skewed wavefront (that's `skew_feeder`'s job).

## ctrl

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `start_i` | in | 1 | taken only when `busy_o` = 0; ignored otherwise |
| `clear_o` | out | 1 | pulse on the cycle start is taken (`en_o` is 0 then) |
| `en_o` | out | 1 | level: high for the LATENCY cycles of FEED + DRAIN |
| `load_o` | out | 1 | level: high for K cycles from the start cycle on; the source presents step 0 in the start cycle, then one step per cycle |
| `done_o` | out | 1 | pulse: `LATENCY + 1` = 2(N-1) + K + 2 cycles after the start cycle; `c_o` is the finished tile |
| `busy_o` | out | 1 | level: FEED, DRAIN or DONE |

`clear_o` and `load_o` react to `start_i` in the same cycle; the other outputs depend only on the state. Cycle table in
[tensor_core.md](tensor_core.md).

## skew_feeder

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `en_i` | in | 1 | shift the delay lines (the array enable, plus the start cycle) |
| `load_i` | in | 1 | `data_i` is a real step this cycle; when 0 every lane takes 0 |
| `data_i` | in | N lanes x DW | one unskewed step: lane i = element (i, k) |
| `data_o` | out | N lanes x DW | lane i = lane i's input from 1 + i enabled cycles ago |

## tile_engine

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `start_i` | in | 1 | run one tile (see `ctrl`) |
| `busy_o` | out | 1 | a tile is in flight |
| `load_o` | out | 1 | present step k now: k = 0 in the start cycle, then 1, 2, ... K-1 |
| `a_col_i` | in | N lanes x DW | `a_col_i[i]` = A[i][k] (column k of A) |
| `b_row_i` | in | N lanes x DW | `b_row_i[j]` = B[k][j] (row k of B) |
| `done_o` | out | 1 | pulse: `c_o` = A x B |
| `c_o` | out | N x N x ACC_W | `c_o[i][j]` = C[i][j], held until the next accepted start |

`load_o` rises in the same cycle as the accepted `start_i`, so step 0 must be ready before the source
raises `start_i`, and `start_i` must not depend on `load_o` (combinational loop). A source can read
`load_o` and drive the operands in the same cycle.

## Video

Contracts and cycle table in [video.md](video.md). RGB is 12 bits, `{r, g, b}`, 4 each. Sizes are parameters so the
tests can also run on a small screen; the defaults are 640 x 480 and 320 x 240.

| Block | Port | Dir | Width | Meaning |
|---|---|---|---|---|
| `clock_gen` | `clk12_i` | in | 1 | 12 MHz board clock (no reset input) |
| | `clk_o` | out | 1 | 25.175 MHz |
| | `rst_o` | out | 1 | level: high until the clock is stable, synchronous to `clk_o` |
| `vga_timing` | `x_o`, `y_o` | out | 10 | position, 0 to 799 and 0 to 524 |
| | `active_o` | out | 1 | level: x < 640 and y < 480 |
| | `hsync_n_o`, `vsync_n_o` | out | 1 | level: low during sync |
| | `vblank_start_o` | out | 1 | pulse at x = 0, y = 480 |
| `framebuffer` | `wr_en_i` | in | 1 | write one pixel this clock |
| | `wr_addr_i` | in | 17 | y x 320 + x in the back picture; 76,800 and up is ignored |
| | `wr_data_i` | in | 4 | color number |
| | `front_i` | in | 1 | picture on screen; writes go to the other |
| | `rd_en_i`, `rd_addr_i` | in | 1, 17 | read this pixel of the front picture |
| | `rd_data_o` | out | 4 | the pixel, one clock later |
| `swap_ctrl` | `swap_req_i` | in | 1 | level: picture finished, held until `swap_ack_o` |
| | `vblank_start_i` | in | 1 | from `vga_timing` |
| | `swap_ack_o` | out | 1 | level: swapped, held until `swap_req_i` drops |
| | `front_o` | out | 1 | level: picture on screen, 0 after reset |
| `palette` | `wr_en_i`, `wr_idx_i`, `wr_rgb_i` | in | 1, 4, 12 | change one color, on screen from the next clock |
| | `idx_i` | in | 4 | color number |
| | `rgb_o` | out | 12 | same clock; 16 default colors after reset |
| `test_pattern` | `x_i`, `y_i` | in | 10 | position |
| | `idx_o` | out | 4 | color number, one clock later like the framebuffer |
| `scanout` | `pattern_i` | in | 1 | level: show the test pattern instead of the framebuffer |
| | `vga_rgb_o` | out | 12 | to the pins, 0 outside the visible area |
| | `vga_hsync_n_o`, `vga_vsync_n_o` | out | 1 | to the pins, aligned with the color; 1 (idle) in reset |

`scanout` also has the matching inputs and outputs for `vga_timing`, `framebuffer`, `palette` and `test_pattern`. `video` brings
out the write ports, the swap handshake, `pattern_i`, `vblank_start_o` and the VGA pins. `framebuffer` and
`test_pattern` have no reset: they hold only pixels, and `scanout` blanks the pins for the first clocks after one.

## Geometry

Contract, order rules and clock table in [geometry.md](geometry.md). The three inputs use ready/valid: hold `valid` and the data
until `ready`. No `ready` depends on a `valid`.

| Port of `geometry` | Dir | Width | Meaning |
|---|---|---|---|
| `mat_valid_i`, `mat_ready_o` | in, out | 1 | one matrix entry |
| `mat_row_i`, `mat_col_i`, `mat_data_i` | in | 2, 2, 16 | which entry, and its value in Q4.12 |
| `vtx_valid_i`, `vtx_ready_o` | in, out | 1 | one vertex |
| `vtx_num_i`, `vtx_i` | in | 8, 3 lanes x 16 | the corner number to store it under, and x, y, z in Q8.8 |
| `tri_valid_i`, `tri_ready_o` | in, out | 1 | one triangle |
| `tri_num_i` | in | 3 lanes x 8 | its corner numbers |
| `tri_color_i`, `tri_cull_i`, `tri_last_i` | in | 4, 1, 1 | passed on to the rasterizer |
| `out_*` | | | drives the rasterizer's triangle port below |

| Between the blocks | Width | Meaning |
|---|---|---|
| `flush_i` | 1 | level: a triangle is waiting, start with the vertices there are |
| `empty_o` | 1 | level: no vertex anywhere in `vertex_transform` |
| `out_x_o`, `out_y_o`, `out_w_o` | 34 | X, Y, W of one vertex, signed, 20 fraction bits, with ready/valid |
| `out_valid_o` of `persp_divide` | 1 | pulse: number, `ok`, x and y of a finished corner, 17 clocks after its input was taken |
| `busy_o` of `persp_divide` | 1 | level: a vertex is being divided, or its result is on the outputs |
| `corners_done_i` | 1 | level: every vertex taken so far is stored |

## CPU system

Contract, register map and clock table in [cpu.md](cpu.md).

| Port of `cpu_system` | Dir | Width | Meaning |
|---|---|---|---|
| `mat_*`, `vtx_*`, `tri_*` | | | drive the three input ports of `geometry` above |
| `pal_wr_en_o`, `pal_wr_idx_o`, `pal_wr_rgb_o` | out | 1, 4, 12 | to the write port of `palette` |
| `swap_ack_i`, `vblank_start_i` | in | 1 | from the video path, counted |
| `buttons_i` | in | 8 | level: debounced, 1 while pressed |
| `uart_rx_i`, `uart_tx_o` | in, out | 1 | serial lines, 1 when idle |
| `trap_o` | out | 1 | level: the core has stopped, until reset |

| Between the blocks | Width | Meaning |
|---|---|---|
| `mem_valid_i`, `mem_ready_o` | 1 | the core's access, held until `ready`, which lasts one clock |
| `mem_addr_i`, `mem_wdata_i`, `mem_wstrb_i`, `mem_rdata_o` | 32, 32, 4, 32 | one `wstrb` bit per byte; 0 means a read |
| `ram_en_o`, `pal_en_o`, `error_clear_o`, `rx_ready_o`, `bad_o` of `cpu_bus` | 1 | pulse: this access is accepted in this clock; `bad_o` for one that does nothing |
| `queue_valid_o`, `tx_valid_o` of `cpu_bus` | 1 | level: a write to this FIFO, held until there is room |
| `queue_ready_i`, `tx_ready_i` | 1 | level: room in the FIFO |
| `ram_rdata_i` of `cpu_bus`, `rdata_o` of `cpu_ram` | 32 | the word read, one clock after `en`; not meaningful after a write |
| `en_i`, `wstrb_i`, `addr_i`, `wdata_i` of `cpu_ram` | 1, 4, 13, 32 | an access in this clock; `addr_i` counts words, `wstrb_i` as above |
| `reg_i`, `rdata_o` of `sys_regs` (`regs_rdata_i` of `cpu_bus`) | 2, 32 | register number, and its value in the same clock |
| `bad_i`, `error_clear_i` of `sys_regs` | 1 | pulse: set and clear `ERROR`; setting wins |
| `rx_valid_i`, `rx_data_i` of `cpu_bus` | 1, 8 | level: the oldest received byte, taken by `rx_ready_o` |
| `in_*`, `out_*` of `fifo` | 1, 1, WIDTH | ready/valid at both ends; a byte written in clock t is at an empty FIFO's output in t + 1 |
| `in_reg_i`, `in_data_i` of `gpu_queue` | 5, 32 | word number in the map (0 to 15 matrix, 16 to 18 the others) and the data |
| `in_valid_i`, `in_ready_o`, `in_data_i` of `uart_tx` | 1, 1, 8 | one byte; ready when idle |
| `out_valid_o`, `out_data_o` of `uart_rx` | 1, 8 | pulse: a byte has arrived |
| `btn_i`, `buttons_o` of `buttons` | N, 8 | pins, and debounced levels |

`gpu` has the clock, reset, `buttons_i`, the UART lines, `trap_o` and the VGA pins. `FILE` is the program's hex file and `CLKS_PER_BIT` the UART speed.

## Rasterizer

Contract and cycle table in [raster.md](raster.md). `FB_W` and `FB_H` are parameters, 320 and 240 by default:
each at most 512, and FB_W x FB_H at most 131,072.

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `in_valid_i` | in | 1 | level: a triangle is on the inputs; hold it and them until `in_ready_o` |
| `in_ready_o` | out | 1 | level: waiting for a triangle; it is taken on the edge where both are 1 |
| `x_i`, `y_i` | in | 3 lanes x 16 | corners 0 to 2, signed Q12.4 pixels |
| `color_i` | in | 4 | color number |
| `cull_i` | in | 1 | skip this triangle if it is seen from behind |
| `last_i` | in | 1 | final triangle of the frame: swap after it |
| `wr_en_o`, `wr_addr_o`, `wr_data_o` | out | 1, 17, 4 | to `framebuffer`: y x 320 + x and the color |
| `swap_req_o`, `swap_ack_i` | out, in | 1 | to and from `swap_ctrl` |

There is no wait signal on the writes: the framebuffer takes one every clock. `in_ready_o` doesn't depend on
`in_valid_i`. `tri_setup` and `pixel_walker` have no reset: every triangle loads their registers before use, and
`wr_addr_o` means nothing while `wr_en_o` is 0.
