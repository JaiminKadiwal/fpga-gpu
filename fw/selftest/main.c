// Checks the core, the memory, the startup code and the registers from C. Prints one line per part, then stops the core.
// dv/test_cpu_system.py runs it, sends it two keys, and compares every line.
#include <stddef.h>
#include "fixed.h"
#include "gfx.h"
#include "uart.h"

void *memmove(void *to, const void *from, size_t n);             // fw/lib/mem.c
int   memcmp(const void *a, const void *b, size_t n);

static volatile int32_t started = 1234567;      // set by start.S
static volatile int32_t zeroed;
static int failed;

static void check(const char *part, int ok) {
    print(part);
    print(ok ? " ok\n" : " FAILED\n");
    failed |= !ok;
}

static int memory(void) {
    static volatile union { uint32_t w[2]; uint16_t h[4]; uint8_t b[8]; int8_t sb[8]; int16_t sh[4]; } m;
    m.w[0] = 0x11223344;
    m.w[1] = 0xAABBCCDD;
    int ok = m.b[0] == 0x44 && m.b[3] == 0x11 && m.h[1] == 0x1122 && m.sb[4] == (int8_t)0xDD && m.sh[3] == (int16_t)0xAABB;
    m.b[1] = 0x99;
    ok &= m.w[0] == 0x11229944;
    m.h[1] = 0x5566;
    ok &= m.w[0] == 0x55669944 && m.w[1] == 0xAABBCCDD;
    m.b[7] = 0x01;
    ok &= m.w[1] == 0x01BBCCDD;
    return ok;
}

// The memory functions a compiler may call: a move over itself in both directions, and a compare.
static int memory_functions(void) {
    static char a[] = "0123456789";
    volatile size_t n = 6;                      // so that the compiler can't work them out itself
    memmove(a + 2, a, n);
    int ok = memcmp(a, "0101234589", 10) == 0;
    memmove(a, a + 2, n);
    ok &= memcmp(a, "0123454589", n + 4) == 0;
    return ok && memcmp(a, "0123455", n + 1) < 0 && memcmp(a, "0123444", n) > 0;
}

static int arithmetic(void) {
    volatile int32_t a = -123456, b = 789;
    volatile uint32_t u = 4000000000u;
    return a * b == -97406784 && a / b == -156 && a % b == -372 && u / 7 == 571428571u && u % 7 == 3
        && (int64_t)a * a == 15241383936ll && a >> 4 == -7716 && u >> 13 == 488281;
}

static int poses(void) {
    pose_t a, b, c;
    pose_at(&a, 256, -512, 768);
    pose_turn_x(&a, 64);                        // a quarter turn: y to z, z to -y
    pose_at(&b, 100, 200, 300);
    pose_combine(&c, &a, &b);
    return c.move[0] == 356 && c.move[1] == -812 && c.move[2] == 968 && c.turn[1][2] == -4096 && c.turn[2][1] == 4096
        && sine(64) == 4096 && sine(192) == -4096 && cosine(0) == 4096 && sine(128) == 0 && sine(10) == 995;
}

// Turning around each axis by a quarter: x to y to z to x. Then the camera example of docs/firmware.md: 2 units right of the
// world's center and turned a quarter to the right, it sees a thing 3 units further right straight ahead.
static int turns(void) {
    pose_t p, turn, move, camera, view;
    pose_at(&p, 0, 0, 0);
    pose_turn_z(&p, 64);
    int ok = p.turn[1][0] == 4096 && p.turn[0][1] == -4096 && p.turn[2][2] == 4096;
    pose_at(&p, 0, 0, 0);
    pose_turn_y(&p, 64);
    ok &= p.turn[0][2] == 4096 && p.turn[2][0] == -4096;

    pose_at(&turn, 0, 0, 0);
    pose_turn_y(&turn, -64);
    pose_at(&move, -2 * UNIT, 0, 0);
    pose_combine(&camera, &turn, &move);
    pose_at(&p, 5 * UNIT, 0, 0);
    pose_combine(&view, &camera, &p);
    return ok && view.move[0] == 0 && view.move[1] == 0 && view.move[2] == 3 * UNIT;
}

// Objects too far away for the matrix are refused, and nothing of them is sent. Uses the screen matrix's limits: 128 units.
static int range(void) {
    pose_t p;
    static const int16_t far[4][3] = {{-300, 0, 40}, {0, 300, 40}, {0, 0, 128}, {200, 0, 0}};
    int ok = 1;
    for (int n = 0; n < 4; n++) {
        pose_at(&p, far[n][0] * UNIT, far[n][1] * UNIT, far[n][2] * UNIT);
        ok &= gfx_object(&p) == 0;
    }
    return ok;
}

// Clocks per instruction, as docs/cpu.md gives them: ten of each between two reads of the clock counter.
#define CLOCKS_OF_TEN(instruction) ({                                                                   \
    uint32_t start, end, a = 100, b = 7;                                                                \
    __asm__ volatile("csrr %0, 0xC00\n.rept 10\n" instruction "\n.endr\ncsrr %1, 0xC00"                \
                     : "=&r"(start), "=&r"(end), "+&r"(a) : "r"(b), "r"(&timed) : "memory");             \
    end - start; })
static uint32_t timed;

static void timing(void) {
    print("clocks for ten: add ");
    print_number(CLOCKS_OF_TEN("add %2, %2, %3"));
    print(", mul ");
    print_number(CLOCKS_OF_TEN("mul %2, %2, %3"));
    print(", load ");
    print_number(CLOCKS_OF_TEN("lw %2, 0(%4)"));
    print(", store ");
    print_number(CLOCKS_OF_TEN("sw %2, 0(%4)"));
    print(", divide ");
    print_number(CLOCKS_OF_TEN("divu %2, %2, %3"));
    print("\n");
}

static int registers(void) {
    int ok = ERROR == 0 && BUTTONS == 0 && read_key() == -1;
    ok &= REG(0x30000010) == 0 && ERROR == 1;   // no such register
    ERROR = 0;
    ok &= ERROR == 0;
    *(volatile uint8_t *)0x20000000 = 1;        // a byte write to a register
    ok &= ERROR == 1;
    ERROR = 0;
    uint32_t before = clock_count();
    return ok && clock_count() - before < 100 && ERROR == 0;
}

int main(void) {
    check("variables", started == 1234567 && zeroed == 0);
    started = 0;                                // a second run after a reset must find the starting value again
    zeroed = 1;
    check("memory", memory() && memory_functions());
    check("arithmetic", arithmetic());
    check("poses", poses());
    check("turns", turns());
    check("range", range());
    timing();
    check("registers", registers());

    // More than the queue holds: the core has to wait until the geometry unit takes some.
    for (uint32_t n = 0; n < 1300; n++) TRIANGLE = n * 0x12345 & 0x3FFFFFFF;
    print("queue sent\n");

    // More than the UART FIFO holds.
    for (int n = 0; n < 12; n++) print("0123456789");

    for (int n = 0; n < 2; n++) {
        int key;
        while ((key = read_key()) < 0) {}
        print(n ? ", key " : "\nkey ");
        print_number(key);
    }
    print(", buttons ");
    print_number(BUTTONS);
    print(", refreshes ");
    print_number(REFRESHES);
    print(", pictures ");
    print_number(SWAPS);
    print(", lowest ");
    print_number(INT32_MIN);
    print(failed ? "\nFAILED\n" : "\nall ok\n");
    return 0;                                   // start.S stops the core
}
