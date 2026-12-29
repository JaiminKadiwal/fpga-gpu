// uart.h: text to and keys from the PC, 115,200 baud. Up to 64 characters are sent in the background; more make the program wait.
#pragma once
#include <stdint.h>

void print(const char *text);
void print_number(int32_t n);
int  read_key(void);                    // the next character, -1 if none
