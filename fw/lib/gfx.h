// gfx.h: drawing. A frame is gfx_clear, then for every object gfx_object, its vertices and its triangles, then
// gfx_end_frame. There is no depth buffer: draw far things first.
#pragma once
#include <stdint.h>
#include "fixed.h"
#include "regs.h"

// Some colors of the default palette (docs/video.md); PALETTE(n) = 0xRGB changes color n.
enum { BLACK = 0, RED = 5, GREEN = 8, DARK_BLUE = 9, BLUE = 11, YELLOW = 12, CYAN = 13, MAGENTA = 14, WHITE = 15 };

#define GFX_TRI(a, b, c, color) ((a) | (b) << 8 | (c) << 16 | (color) << 24 | TRIANGLE_CULL)     // clockwise seen from the front

// Corners 253 to 255 belong to gfx_clear.
void gfx_clear(int color);                      // fills the new picture
int  gfx_object(const pose_t *view);            // the pose of the next vertices, as the camera sees it: x right, y down, z away.
                                                // Returns 0 and sends nothing if it is too far away for the matrix: skip the object
void gfx_end_frame(void);                       // shows the picture at the next refresh. Waits if the one before isn't shown yet

static inline void gfx_vertex(int number, int x, int y, int z) {    // Q8.8
    VERTEX_XY = (uint16_t)x | (uint32_t)y << 16;
    VERTEX_Z  = (uint16_t)z | (uint32_t)number << 16;
}
static inline void gfx_triangle(uint32_t t) { TRIANGLE = t; }       // from GFX_TRI
