// The turning cube, computed by the CPU. It moves one step per picture and stands still while button 0 is held or after
// the key p, until p comes again. Prints the clocks the CPU spends on a frame.
#include "gfx.h"
#include "uart.h"

// Corner n is at +1 on axis 0, 1, 2 where bit 0, 1, 2 of n is set, else at -1.
static const uint32_t triangles[12] = {
    GFX_TRI(0, 2, 6, RED),     GFX_TRI(0, 6, 4, RED),           // x = -1
    GFX_TRI(1, 5, 7, GREEN),   GFX_TRI(1, 7, 3, GREEN),         // x = 1
    GFX_TRI(0, 4, 5, BLUE),    GFX_TRI(0, 5, 1, BLUE),          // y = -1
    GFX_TRI(2, 3, 7, YELLOW),  GFX_TRI(2, 7, 6, YELLOW),        // y = 1
    GFX_TRI(0, 1, 3, CYAN),    GFX_TRI(0, 3, 2, CYAN),          // z = -1
    GFX_TRI(4, 6, 7, MAGENTA), GFX_TRI(4, 7, 5, MAGENTA),       // z = 1
};

int main(void) {
    uint32_t frame = 0;
    uint8_t  angle = 0;
    int      paused = 0;

    print("cube\n");
    PALETTE(DARK_BLUE) = 0x027;

    for (;;) {
        uint32_t start = clock_count();
        pose_t cube;

        gfx_clear(DARK_BLUE);
        pose_at(&cube, 0, 0, 4 * UNIT);
        pose_turn_x(&cube, 2 * angle);
        pose_turn_y(&cube, angle);
        gfx_object(&cube);                      // always near enough
        for (int n = 0; n < 8; n++)
            gfx_vertex(n, n & 1 ? UNIT : -UNIT, n & 2 ? UNIT : -UNIT, n & 4 ? UNIT : -UNIT);
        for (int n = 0; n < 12; n++) gfx_triangle(triangles[n]);
        uint32_t clocks = clock_count() - start;
        gfx_end_frame();

        if ((frame & 63) == 0) {
            print("frame ");
            print_number(frame);
            print(", ");
            print_number(clocks);
            print(" clocks\n");
        }
        if (ERROR) {
            print("bad access\n");
            ERROR = 0;
        }
        frame++;
        if (read_key() == 'p') paused = !paused;
        if (!paused && !(BUTTONS & 1)) angle++;
    }
}
