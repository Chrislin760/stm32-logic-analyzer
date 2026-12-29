#ifndef LA_TRIGGER_H
#define LA_TRIGGER_H
#include <stdint.h>

enum { POINTS = 2048, PRE = 512 };
typedef struct {
    uint8_t data[POINTS];
    unsigned cursor, filled, remaining;
    uint8_t previous, armed, rising;
} Capture;

static inline void begin(Capture *c, int immediate, int rising) {
    c->cursor = c->filled = 0;
    c->previous = 0;
    c->armed = !immediate;
    c->rising = rising;
    c->remaining = immediate ? POINTS : 0;
}

// Caller stops on the first true result. cursor then points at the oldest sample.
static inline int feed(Capture *c, uint8_t bits) {
    if (c->armed && c->filled >= PRE) {
        unsigned before = c->previous & 1u, now = bits & 1u;
        if (before != now && now == c->rising) {
            c->armed = 0;
            c->remaining = POINTS - PRE;
        }
    }
    c->previous = bits;
    c->data[c->cursor] = bits;
    c->cursor = (c->cursor + 1) % POINTS;
    if (c->filled < PRE) ++c->filled;
    return !c->armed && --c->remaining == 0;
}

static inline uint16_t crc_step(uint16_t crc, uint8_t byte) {
    crc ^= (uint16_t)byte << 8;
    for (unsigned i = 0; i < 8; ++i)
        crc = (uint16_t)((crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0));
    return crc;
}
#endif
