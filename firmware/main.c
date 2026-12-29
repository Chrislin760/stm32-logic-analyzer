// STM32F103C8, reset clock HSI 8 MHz. No vendor library or bootloader.
#include "trigger.h"
#include <stddef.h>

#define REG(addr) (*(volatile uint32_t *)(uintptr_t)(addr))
#define RCC 0x40021000u
#define PORTA 0x40010800u
#define UART 0x40013800u
#define TIM 0x40012c00u
#define DMA 0x40020000u
#define CH5 (DMA + 0x58u)
enum { HALF = 256, TC = 1u << 17, HT = 1u << 18, TE = 1u << 19 };
static volatile uint16_t samples[2 * HALF];
static Capture cap;

static void put(unsigned ch) {
    while (!(REG(UART) & (1u << 7))) {}
    REG(UART + 4) = ch;
}
static void text(const char *s) { while (*s) put((unsigned char)*s++); }
static void setup(void) {
    REG(RCC + 0x14) |= 1; // DMA1
    REG(RCC + 0x18) |= (1u << 2) | (1u << 11) | (1u << 14);
    REG(PORTA) = (REG(PORTA) & 0xffffu) | 0x44440000u; // PA4..7 floating
    REG(PORTA + 4) = (REG(PORTA + 4) & ~0xff0u) | 0x4a0u; // PA9 TX, PA10 RX
    REG(UART + 8) = 208; // 8 MHz / 38400, rounded
    REG(UART + 12) = (1u << 13) | (1u << 3) | (1u << 2);
}
static int collect(unsigned divider, int immediate, int rising) {
    begin(&cap, immediate, rising);
    REG(TIM) = 0;
    REG(TIM + 0x0c) = 0;
    REG(TIM + 0x28) = 0;
    REG(TIM + 0x2c) = divider - 1;
    REG(TIM + 0x14) = 1; // reload before enabling DMA requests
    REG(CH5) = 0;
    REG(DMA + 4) = 15u << 16;
    REG(CH5 + 4) = 2 * HALF;
    REG(CH5 + 8) = PORTA + 8;
    REG(CH5 + 12) = (uint32_t)(uintptr_t)samples;
    // High priority, halfword memory/peripheral, memory increment, circular, enable.
    REG(CH5) = (2u << 12) | (1u << 10) | (1u << 8) | (1u << 7) | (1u << 5) | 1u;
    REG(TIM + 0x0c) = 1u << 8; // TIM1_UP -> DMA1 channel 5
    REG(TIM) = 1;
    // SysTick polls a 10 ms countdown, no interrupts.
    REG(0xe000e014) = 79999;
    REG(0xe000e018) = 0;
    REG(0xe000e010) = 5;
    unsigned ticks = 0, expected = HT;
    int result = 0;
    while (!result) {
        if ((REG(0xe000e010) & (1u << 16)) && ++ticks >= 300) {
            result = -1;
            break;
        }
        unsigned flags = REG(DMA);
        if (flags & (TE | (expected == HT ? TC : HT))) { result = -2; break; }
        if (!(flags & expected)) continue;
        REG(DMA + 4) = expected;
        unsigned offset = expected == HT ? 0 : HALF;
        expected = expected == HT ? TC : HT;
        for (unsigned j = 0; j < HALF; ++j) {
            if (feed(&cap, (samples[offset + j] >> 4) & 15u)) {
                result = 1;
                break;
            }
        }
        // If the other half completed during processing our input may be stale.
        if (REG(DMA) & (TE | expected)) result = -2;
    }
    REG(TIM) = 0;
    REG(CH5) = 0;
    REG(0xe000e010) = 0;
    return result;
}
static void run(void) {
    static const unsigned divs[] = { 320, 160, 80 };
    setup();
    for (;;) {
        while (!(REG(UART) & (1u << 5))) {}
        unsigned cmd = REG(UART + 4) & 255u;
        if (cmd < '1' || cmd > '9') continue;
        unsigned mode = (cmd - '1') / 3;
        int status = collect(divs[(cmd - '1') % 3], mode == 0, mode == 1);
        if (status < 0) {
            text(status == -1 ? "ERR timeout\n" : "ERR dma\n");
            continue;
        }
        text("LA1 ");
        put(cmd);
        put('\n');
        uint16_t crc = 0xffff;
        for (unsigned i = 0; i < POINTS; ++i) {
            uint8_t b = cap.data[(cap.cursor + i) % POINTS];
            crc = crc_step(crc, b);
            put(b);
        }
        put(crc >> 8);
        put(crc & 255);
    }
}

extern uint32_t _stack, _bss, _end, _data, _edata, _load;
void reset(void) {
    uint32_t *src = &_load;
    for (uint32_t *p = &_data; p < &_edata;) *p++ = *src++;
    for (uint32_t *p = &_bss; p < &_end;) *p++ = 0;
    run();
    for (;;) {}
}
static void fault(void) { for (;;) {} }
__attribute__((used,section(".vectors")))
const uintptr_t vectors[] = {
    (uintptr_t)&_stack, (uintptr_t)reset, (uintptr_t)fault, (uintptr_t)fault,
    (uintptr_t)fault, (uintptr_t)fault, (uintptr_t)fault
};
