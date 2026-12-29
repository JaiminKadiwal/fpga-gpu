// regs.h: the registers the program sees. The map and its rules are in docs/cpu.md.
#pragma once
#include <stdint.h>

#define REG(address) (*(volatile uint32_t *)(address))

// Go through the queue to the geometry unit, in order. A write waits while the queue is full.
#define MATRIX(row, col) REG(0x10000000 + 16 * (row) + 4 * (col))   // Q4.12
#define VERTEX_XY        REG(0x10000040)                            // x | y << 16, Q8.8
#define VERTEX_Z         REG(0x10000044)                            // z | corner number << 16; sends the vertex
#define TRIANGLE         REG(0x10000048)                            // corner 0 | 1 << 8 | 2 << 16 | color << 24 | flags
#define TRIANGLE_CULL    (1u << 28)                                 // skip it when seen from behind
#define TRIANGLE_LAST    (1u << 29)                                 // end of the frame

// Act at once.
#define PALETTE(color)   REG(0x20000000 + 4 * (color))              // red << 8 | green << 4 | blue
#define SWAPS            REG(0x30000000)                            // pictures shown
#define REFRESHES        REG(0x30000004)                            // screen refreshes, 60 per second
#define BUTTONS          REG(0x30000008)                            // bit n: button n is pressed
#define ERROR            REG(0x3000000C)                            // 1 after a bad access; write to clear
#define UART             REG(0x40000000)                            // write: send. Read: next byte, -1 if none

static inline uint32_t clock_count(void) {                          // 25,175,000 per second
    uint32_t n;
    __asm__ volatile("csrr %0, 0xC00" : "=r"(n));                   // rdcycle
    return n;
}
