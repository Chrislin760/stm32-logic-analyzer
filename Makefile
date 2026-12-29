PREFIX ?= arm-none-eabi-
CFLAGS = -std=c11 -Wall -Wextra -Werror -Os -ffreestanding -fno-builtin
.PHONY: test firmware clean
test:
	mkdir -p build
	$(CC) $(CFLAGS) -fsyntax-only firmware/main.c
	$(CC) -std=c11 -Wall -Wextra -Werror tests/trigger.c -o build/test_trigger
	./build/test_trigger
	python3 -m unittest discover -s tests -v
firmware:
	mkdir -p build
	$(PREFIX)gcc $(CFLAGS) -mcpu=cortex-m3 -mthumb -nostdlib -T firmware/f103.ld firmware/main.c -lgcc -o build/analyzer.elf
	$(PREFIX)objcopy -O binary build/analyzer.elf build/analyzer.bin
	$(PREFIX)size build/analyzer.elf
clean:
	rm -f build/test_trigger build/analyzer.bin build/analyzer.elf
