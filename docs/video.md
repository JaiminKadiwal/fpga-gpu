# Video

Shows the finished picture on a VGA monitor, 640 x 480 at 60 Hz. Decisions D009 to D013. Ports are in
[interfaces.md](interfaces.md#video).

```
 drawing side                                                        monitor side
 wr_en, wr_addr, wr_data --> [ framebuffer: 2 pictures ] --> [ palette ] --> r, g, b
                               ^ which one    ^ rd_addr         ^
 swap_req --> [ swap_ctrl ] ---+         [ scanout ]        [ test_pattern ] (instead of the framebuffer)
 swap_ack <--      ^                          ^
                   +--- vblank_start ---- [ vga_timing ] ------------------> hsync, vsync (delayed to match)
```

Everything runs on one clock (D011), 25.175 MHz from the board's 12 MHz: 12 x 50.875 / 24.25.

## Blocks

| File | Does |
|---|---|
| `rtl/platform/clock_gen.sv` | MMCM, and a reset that stays high until the clock is stable |
| `rtl/video/vga_timing.sv` | counts pixels and lines, makes the sync pulses |
| `rtl/video/framebuffer.sv` | one 153,600 x 4 memory: picture 0 at address 0, picture 1 at 76,800 |
| `rtl/video/swap_ctrl.sv` | decides which picture is on screen |
| `rtl/video/palette.sv` | 16 registers: color number in, 12-bit RGB out |
| `rtl/video/test_pattern.sv` | the 16 default colors as 8 x 2 blocks with a 1-pixel white border, no memory needed |
| `rtl/video/scanout.sv` | asks for the right pixel at the right time and drives the VGA pins |
| `rtl/video/video.sv` | wires these together, except `clock_gen` |

## VGA timing

| | Visible | Front porch | Sync (low) | Back porch | Total |
|---|---|---|---|---|---|
| Horizontal, pixels | 0 to 639 | 640 to 655 | 656 to 751 | 752 to 799 | 800 |
| Vertical, lines | 0 to 479 | 480 to 489 | 490 to 491 | 492 to 524 | 525 |

One frame is 800 x 525 = 420,000 clocks, 59.94 per second. `vblank_start` is high for one clock, at x = 0, y = 480.

## One pixel through the pipeline

The memory answers one clock after it gets an address, and the pins are registered. So a pixel reaches the pins 2
clocks after `vga_timing` names it, and the sync pulses are delayed by the same 2.

| Clock | What happens |
|---|---|
| t | `vga_timing` gives (x, y); scanout sends `rd_addr = (y / 2) x 320 + (x / 2)`, and the framebuffer adds 76,800 when `front` is 1 |
| t + 1 | the color number comes back, the palette turns it into RGB in the same clock |
| t + 2 | RGB, hsync and vsync are on the pins; RGB is 0 outside the visible area |

Each stored pixel covers 2 x 2 screen pixels, so it is read 4 times. The read port has nothing else to do, so no
line buffer is needed.

## Swapping pictures

`front` is the picture on screen; writes always go to the other one. The handshake has four steps:

1. The drawing side finishes the picture and raises `swap_req`.
2. At the next `vblank_start` the pictures swap and `swap_ack` goes high.
3. The drawing side sees `swap_ack` and lowers `swap_req`.
4. `swap_ack` goes low. Drawing can start on the new back picture.

The drawing side must not write between steps 1 and 4: the finished picture would be damaged. Both signals are held
levels. If drawing ever moves to a faster clock, each needs a two-flop synchronizer, and the framebuffer write
port needs that clock and a synchronized copy of `front`.

The new back picture holds the frame from two swaps ago, so it has to be cleared before drawing. Reset does not
clear the memory.

## Palette writes

A palette write changes the picture already on screen, from the next clock. Write in vertical blanking, for example
right after `swap_ack` rises (36,000 clocks), or the frame changes color partway down.

## Board demo

`boards/cmod_a7/` builds a test for the display path: the test pattern, and while BTN0 is held, the framebuffer.
`draw_demo` stands in for the rasterizer. It redraws the whole picture every frame, a red box bouncing over a
checkerboard, and swaps it in. The VGA Pmod on JA gets the top 2 bits of each channel (D012).

## Default palette

Loaded by reset, so there is a picture before any firmware runs. Hex `rgb`, one digit per channel.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 000 | 555 | AAA | 500 | A00 | F00 | 050 | 0A0 | 0F0 | 005 | 00A | 00F | FF0 | 0FF | F0F | FFF |
| black | dark gray | light gray | red, dark to bright | | | green | | | blue | | | yellow | cyan | magenta | white |
