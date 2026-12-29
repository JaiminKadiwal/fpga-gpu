#include "uart.h"
#include "regs.h"

void print(const char *text) {
    while (*text) UART = (uint8_t)*text++;
}

void print_number(int32_t n) {
    char digits[12];
    int i = sizeof digits - 1;
    uint32_t left = n < 0 ? -(uint32_t)n : (uint32_t)n;
    digits[i] = 0;
    do {
        digits[--i] = '0' + left % 10;
        left /= 10;
    } while (left);
    if (n < 0) digits[--i] = '-';
    print(&digits[i]);
}

int read_key(void) {
    return (int32_t)UART;
}
