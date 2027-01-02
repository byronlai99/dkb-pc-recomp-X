#include <stdint.h>
#include <math.h>

#define USED __attribute__((used))
#define NOINLINE __attribute__((noinline))

NOINLINE uint32_t generated_value(uint32_t seed) {
    uint32_t value = seed;
    for (uint32_t i = 0; i != 128; ++i)
        value = (value * 1664525u + 1013904223u) ^ (i * 97u);
    return value;
}

float generated_sqrt(float value) {
    return sqrtf(value);
}

NOINLINE USED uint32_t generated_dead_path(uint32_t seed) {
    static const unsigned char cold_payload[8192] = {1, 3, 5, 7, 11, 13, 17, 19};
    return seed + cold_payload[seed & 7u];
}

USED const unsigned char generated_dead_table[8192] = {2, 4, 6, 8, 10, 12, 14, 16};
