#include "gfx.h"

static uint32_t frames_sent;

// Screen x = 160 + zoom * x / z and y = 120 + zoom * y / z, with zoom = 120 / tan(30 degrees) = 207.8 pixels for a view of 60
// degrees. The matrix holds zoom and center divided by 256 (docs/geometry.md); here they are 16-bit fractions.
#define ZOOM     53209
#define CENTER_X 40960
#define CENTER_Y 30720

int gfx_object(const pose_t *v) {
    int32_t m[3][4];
    // A move in Q8.8 is a 4th column entry in Q4.12 divided by 16, so all four columns are handled the same.
    for (int c = 0; c < 4; c++) {
        int32_t x = c < 3 ? v->turn[0][c] : v->move[0];
        int32_t y = c < 3 ? v->turn[1][c] : v->move[1];
        int32_t z = c < 3 ? v->turn[2][c] : v->move[2];
        m[0][c] = (int32_t)(((int64_t)ZOOM * x + (int64_t)CENTER_X * z + 32768) >> 16);
        m[1][c] = (int32_t)(((int64_t)ZOOM * y + (int64_t)CENTER_Y * z + 32768) >> 16);
        m[2][c] = z;
        for (int r = 0; r < 3; r++)
            if (m[r][c] != (int16_t)m[r][c]) return 0;
    }
    for (int c = 0; c < 4; c++) {
        MATRIX(0, c) = (uint32_t)m[0][c];
        MATRIX(1, c) = (uint32_t)m[1][c];
        MATRIX(3, c) = (uint32_t)m[2][c];
    }
    return 1;
}

void gfx_clear(int color) {
    // X = x, Y = y, W = 1: a vertex value of 2.5 is 640 pixels.
    for (int c = 0; c < 4; c++) {
        MATRIX(0, c) = c == 0 ? ONE : 0;
        MATRIX(1, c) = c == 1 ? ONE : 0;
        MATRIX(3, c) = c == 3 ? ONE / 16 : 0;
    }
    gfx_vertex(253, 0, 0, 0);
    gfx_vertex(254, 640, 0, 0);
    gfx_vertex(255, 0, 480, 0);
    gfx_triangle(GFX_TRI(253, 254, 255, color));
}

void gfx_end_frame(void) {
    TRIANGLE = GFX_TRI(255, 255, 255, 0) | TRIANGLE_LAST;       // no area: draws nothing, only ends the frame
    frames_sent++;
    while (frames_sent - SWAPS > 1) {}
}
