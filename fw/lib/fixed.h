// fixed.h: whole-number math. Turns are Q4.12 (4096 = 1), positions Q8.8 (256 = 1), angles 256 steps per turn.
#pragma once
#include <stdint.h>

#define ONE    4096                     // 1.0 as a turn entry or a sine
#define UNIT   256                      // 1.0 as a position

typedef struct {                        // where an object is and how it is turned; also the camera
    int32_t turn[3][3];
    int32_t move[3];
} pose_t;

extern const int16_t sine_table[256];
static inline int32_t sine(uint8_t angle)   { return sine_table[angle]; }
static inline int32_t cosine(uint8_t angle) { return sine_table[(uint8_t)(angle + 64)]; }

void pose_at(pose_t *p, int32_t x, int32_t y, int32_t z);           // not turned
void pose_turn_x(pose_t *p, uint8_t angle);                         // turns that happen in place: move stays. The axes are
void pose_turn_y(pose_t *p, uint8_t angle);                         // those of the space the pose is in, not the object's own
void pose_turn_z(pose_t *p, uint8_t angle);
void pose_combine(pose_t *out, const pose_t *a, const pose_t *b);   // b first, then a. out is not a or b
