#include <cstdint>

#ifndef EXPECTED_GENERATED
#error EXPECTED_GENERATED must be provided by the PE experiment harness
#endif

extern "C" uint32_t generated_value(uint32_t seed);
extern "C" float generated_sqrt(float value);

__attribute__((noinline)) int clone_left(int value) {
    return value * 37 + 11;
}

__attribute__((noinline)) int clone_right(int value) {
    return value * 37 + 11;
}

__attribute__((used, noinline)) int runtime_dead_path(int value) {
    static const unsigned char cold_payload[8192] = {9, 8, 7, 6, 5, 4, 3, 2};
    return value + cold_payload[value & 7];
}

__attribute__((used)) const unsigned char runtime_dead_table[8192] = {16, 14, 12, 10, 8, 6, 4, 2};

int main() {
    volatile int left = clone_left(7);
    volatile int right = clone_right(7);
    if (generated_value(17u) != EXPECTED_GENERATED)
        return 11;
    if (generated_sqrt(9.0f) != 3.0f)
        return 13;
    volatile uint32_t checksum = 0;
    for (uint32_t i = 0; i != 2000000u; ++i)
        checksum ^= generated_value(i);
    (void)checksum;
    return left == 270 && right == 270 ? 0 : 12;
}
