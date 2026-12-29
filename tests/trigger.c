#include "../firmware/trigger.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    Capture c;
    for (int rising = 0; rising <= 1; ++rising) {
        begin(&c, 0, rising);
        for (int i = 0; i < 5151; ++i)
            assert(!feed(&c, (i & 14) | !rising));
        for (int i = 0; i < POINTS - PRE; ++i)
            assert(feed(&c, rising) == (i == POINTS - PRE - 1));
        for (int i = 0; i < PRE; ++i)
            assert(c.data[(c.cursor + i) % POINTS] == (((5151 - PRE + i) & 14) | !rising));
        assert(c.data[(c.cursor + PRE) % POINTS] == rising);
    }
    begin(&c, 1, 0);
    for (int i = 0; i < POINTS; ++i) assert(feed(&c, i & 15) == (i == POINTS - 1));
    uint16_t crc = 0xffff;
    for (const char *p = "123456789"; *p; ++p) crc = crc_step(crc, *p);
    assert(crc == 0x29b1);
    puts("trigger, wraparound, immediate capture, CRC: OK");
}
