"""Capture, decode and export four digital channels. Python 3.9+."""
import argparse
import binascii
import csv
from pathlib import Path

N = 2048
RATES = (25000, 50000, 100000)


def parse(raw):
    if raw.startswith(b"ERR "):
        raise ValueError(raw[:32].decode("ascii", errors="replace").strip())
    if (len(raw) != N + 8 or raw[:4] != b"LA1 " or raw[4] not in b"123456789"
            or raw[5] != 10):
        raise ValueError("invalid or incomplete LA1 frame")
    data = raw[6:-2]
    if binascii.crc_hqx(data, 65535) != int.from_bytes(raw[-2:], "big"):
        raise ValueError("CRC mismatch")
    if max(data) > 15:
        raise ValueError("sample outside 4-bit range")
    mode, rate = divmod(raw[4] - ord("1"), 3)
    return data, RATES[rate], 512 if mode else None


def capture(device, command):
    import serial
    with serial.Serial(device, 38400, timeout=5, write_timeout=1) as port:
        port.reset_input_buffer()
        port.write(command.encode("ascii"))
        header = port.read_until(b"\n", 32)
        if header != b"LA1 " + command.encode("ascii") + b"\n":
            raise ValueError(f"board response: {header!r}")
        raw = header + port.read(N + 2)
        parse(raw)
        return raw


def uart(data, rate, baud=9600):
    """8N1 on CH0. Resynchronise on falling edges after the last stop bit."""
    if baud <= 0 or rate < baud * 4:
        raise ValueError("UART needs at least four samples per bit")
    step = rate / baud
    i = 1
    while i < len(data):
        if (data[i-1] & 1) and not (data[i] & 1):
            times = [i + round((j + 0.5) * step) for j in range(10)]
            if times[-1] >= len(data):
                break
            bits = [data[t] & 1 for t in times]
            if not bits[0]:
                value = sum(b << j for j, b in enumerate(bits[1:9]))
                yield i, f"UART 0x{value:02X}" if bits[9] else "UART stop error"
                i = times[-1]
        i += 1


def spi(data):
    """Mode 0, MSB first. CH0 SCK, CH1 MOSI, CH2 active-low select."""
    count = value = 0
    selected = False
    for i in range(1, len(data)):
        prev, curr = data[i-1], data[i]
        if curr & 4:
            selected = False
            count = value = 0
        elif prev & 4:
            selected = True
        elif selected and not (prev & 1) and curr & 1:
            value = value * 2 + ((curr >> 1) & 1)
            count += 1
            if count == 8:
                yield i, f"SPI MOSI 0x{value:02X}"
                count = value = 0


def i2c(data):
    """CH0 SCL, CH1 SDA. Decode 7-bit address, data and ACK."""
    active = False
    first = True
    count = value = 0
    for i in range(1, len(data)):
        a, b = data[i-1], data[i]
        if a & b & 1 and (a ^ b) & 2:
            active = not (b & 2)
            first = True
            count = value = 0
            yield i, "I2C START" if active else "I2C STOP"
        elif active and not (a & 1) and b & 1:
            if count < 8:
                value = value * 2 + ((b >> 1) & 1)
                count += 1
            else:
                tag = f"addr 0x{value >> 1:02X} {'R' if value & 1 else 'W'}" if first else f"data 0x{value:02X}"
                yield i, f"I2C {tag} {'NACK' if b & 2 else 'ACK'}"
                first = False
                count = value = 0


def demo():
    # Synthetic UART 'Hi' at 9600 baud, plus three independent square waves.
    bits = [1] * 8
    for byte in b"Hi":
        bits += [0] + [(byte >> b) & 1 for b in range(8)] + [1]
    data = bytes((bits[i * 9600 // 100000] if i * 9600 // 100000 < len(bits) else 1)
                 | ((i // 24 % 2) << 1) | ((i // 80 % 2) << 2)
                 | ((i // 155 % 2) << 3) for i in range(N))
    return b"LA1 3\n" + data + binascii.crc_hqx(data, 65535).to_bytes(2, "big")


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--device")
    group.add_argument("--file", type=Path)
    group.add_argument("--demo", action="store_true")
    p.add_argument("--cmd", choices=list("123456789"), default="3")
    p.add_argument("--save", type=Path)
    p.add_argument("--csv", type=Path)
    p.add_argument("--decode", choices=["uart", "spi", "i2c"])
    p.add_argument("--baud", type=int, default=9600)
    a = p.parse_args()
    raw = demo() if a.demo else a.file.read_bytes() if a.file else capture(a.device, a.cmd)
    data, rate, trigger = parse(raw)
    if a.save:
        a.save.write_bytes(raw)
    print(f"{len(data)} samples, nominal {rate} Sa/s, trigger={trigger}")
    if a.csv:
        with a.csv.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["time_us", "CH0", "CH1", "CH2", "CH3"])
            for i, v in enumerate(data):
                writer.writerow([(i - (trigger or 0)) * 1000000 // rate,
                                 *((v >> b) & 1 for b in range(4))])
    if a.decode:
        items = {"uart": uart(data, rate, a.baud), "spi": spi(data), "i2c": i2c(data)}
        for pos, label in items[a.decode]:
            print(f"{(pos - (trigger or 0)) * 1e6 / rate:9.1f} us  {label}")


if __name__ == "__main__":
    main()
