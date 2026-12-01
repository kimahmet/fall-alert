import struct
import unittest

from fall_alert import CSI_MAGIC, FallDetector, MotionMeter, parse_frame


def fake_frame(iq, port=5500, mac=b"\xaa" * 6):
    payload = struct.pack("<HbB6sHHHH", CSI_MAGIC, -40, 0x80, mac, 1, 0, 0, 0)
    payload += struct.pack(f"<{len(iq)}h", *iq)
    udp = struct.pack(">HHHH", 5500, port, 8 + len(payload), 0) + payload
    ip = bytes([0x45, 0, 0, 0, 0, 0, 0, 0, 64, 17]) + bytes(10)
    eth = bytes(12) + b"\x08\x00"
    return eth + ip + udp


def run(detector, samples, rate=10):
    return [detector.update(m, i / rate) for i, m in enumerate(samples)]


class Tests(unittest.TestCase):
    def test_parse(self):
        amps = parse_frame(fake_frame([3, 4, 0, 5]))
        self.assertEqual(amps, [5.0, 5.0])
        self.assertIsNone(parse_frame(fake_frame([3, 4], port=53)))
        self.assertIsNone(parse_frame(fake_frame([3, 4]), mac_filter=b"\xbb" * 6))

    def test_meter_ignores_gain_change(self):
        m = MotionMeter()
        m.update([1, 2, 3])
        self.assertEqual(m.update([2, 4, 6]), 0.0)
        self.assertGreater(m.update([6, 4, 2]), 0.0)

    def test_fall_fires_once(self):
        d = FallDetector(spike=0.5, still=0.1, still_secs=8)
        out = run(d, [0.05] * 50 + [0.9] * 5 + [0.02] * 120)
        self.assertEqual(out.count(True), 1)

    def test_keeps_moving_is_not_fall(self):
        d = FallDetector(spike=0.5, still=0.1, still_secs=8)
        out = run(d, [0.9] * 5 + [0.3] * 200)
        self.assertNotIn(True, out)


if __name__ == "__main__":
    unittest.main()
