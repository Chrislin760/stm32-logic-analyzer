import unittest
from host.analyzer import demo, parse, uart, spi, i2c


class DecoderTests(unittest.TestCase):
    def test_uart(self):
        data, rate, trigger = parse(demo())
        self.assertIsNone(trigger)
        self.assertEqual([s for _, s in uart(data, rate)], ["UART 0x48", "UART 0x69"])

    def test_bad_crc(self):
        packet = bytearray(demo())
        packet[200] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC"):
            parse(packet)

    def test_short_frame(self):
        with self.assertRaises(ValueError):
            parse(demo()[:-1])

    def test_trigger(self):
        self.assertEqual(parse(b"LA1 5\n" + demo()[6:])[1:], (50000, 512))

    def test_spi(self):
        data = [4, 0]
        for b in "10100101":
            v = int(b)*2
            data += [v, v+1, v]
        self.assertEqual([s for _, s in spi(data)], ["SPI MOSI 0xA5"])

    def test_i2c(self):
        data = [3, 1, 0]
        for b in "101000000" + "010110101":
            v = int(b)*2
            data += [v, v+1, v]
        data += [0, 1, 3]
        self.assertEqual([s for _, s in i2c(data)],
                         ["I2C START", "I2C addr 0x50 W ACK", "I2C data 0x5A NACK", "I2C STOP"])
