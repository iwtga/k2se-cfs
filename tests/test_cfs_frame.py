import unittest

from cfs.frame import crc8, parse_frame, parse_request_line, FrameError

# Real frames captured from klippy.log on a K2 SE, CFS fw 1.4.2.
TEMP_HUMIDITY = bytes.fromhex("f7 01 09 00 0a 19 3d 00 00 00 00 b1")
REMAIN_PERCENT = bytes.fromhex("f7 01 07 00 03 64 64 64 64 4c")
ACK_ONLY = bytes.fromhex("f7 01 03 00 10 cd")


class Crc8Test(unittest.TestCase):
    def test_matches_frames_seen_on_the_bus(self):
        # CRC covers length, status, function and data: not head or address.
        for frame in (TEMP_HUMIDITY, REMAIN_PERCENT, ACK_ONLY):
            self.assertEqual(crc8(frame[2:-1]), frame[-1], frame.hex(" "))


class ParseFrameTest(unittest.TestCase):
    def test_splits_fields(self):
        f = parse_frame(TEMP_HUMIDITY)
        self.assertEqual(f.addr, 0x01)
        self.assertEqual(f.status, 0x00)
        self.assertEqual(f.func, 0x0A)
        self.assertEqual(f.data, bytes([0x19, 0x3D, 0, 0, 0, 0]))

    def test_frame_without_data(self):
        self.assertEqual(parse_frame(ACK_ONLY).data, b"")

    def test_rejects_bad_crc(self):
        broken = TEMP_HUMIDITY[:-1] + b"\x00"
        with self.assertRaisesRegex(FrameError, "crc"):
            parse_frame(broken)

    def test_rejects_wrong_head(self):
        with self.assertRaisesRegex(FrameError, "head"):
            parse_frame(b"\xf6" + TEMP_HUMIDITY[1:])

    def test_rejects_length_mismatch(self):
        with self.assertRaisesRegex(FrameError, "length"):
            parse_frame(TEMP_HUMIDITY[:-2] + TEMP_HUMIDITY[-1:])


class ParseRequestLineTest(unittest.TestCase):
    def test_request_as_logged_by_serial_485(self):
        # Requests are logged without head and CRC: addr len status func data.
        f = parse_request_line("0x1 0x5 0xff 0xd 0xf 0x1")
        self.assertEqual((f.addr, f.status, f.func, f.data), (1, 0xFF, 0x0D, bytes([0x0F, 0x01])))

    def test_rejects_length_mismatch(self):
        with self.assertRaises(FrameError):
            parse_request_line("0x1 0x9 0xff 0xd")


if __name__ == "__main__":
    unittest.main()
